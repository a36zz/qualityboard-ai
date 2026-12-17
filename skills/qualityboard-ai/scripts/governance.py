"""Executive governance state machine, board deliberation, approval gates, and PDCA engine."""

from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path
from typing import Any, Callable

from .multilingual import (
    normalize_intake_payload,
    normalize_text_to_english,
    parse_governance_command,
)
from .security import (
    DuplicateExecutionError,
    ExecutionLock,
    InputValidationError,
    SecurityViolationError,
    find_arabic_script_issues,
    redact_sensitive_text,
    redact_structure,
    resolve_safe_path,
    scan_prompt_injection,
    sha256_file,
    sha256_text,
    utc_now_iso,
    validate_slug,
    verify_hmac_tag,
    wrap_untrusted_data,
)
from .storage import QualityBoardStore

EXECUTIVE_ROLES: tuple[str, ...] = ("CEO", "CQO", "CTO", "CRO")
VALID_PRIORITIES: tuple[str, ...] = ("low", "medium", "high", "critical")
VALID_FREQUENCIES: tuple[str, ...] = ("single", "manual", "daily", "weekly", "custom")

OWNER_SECRET_ENV_VAR = "QUALITYBOARD_OWNER_SECRET"
OWNER_TTY_ENV_VAR = "QUALITYBOARD_REQUIRE_HUMAN_TTY"
REQUIRE_CHALLENGE_ENV_VAR = "QUALITYBOARD_REQUIRE_CHALLENGE"

AI_IMPERSONATION_ACTORS: frozenset[str] = frozenset(
    {
        "CEO",
        "CQO",
        "CTO",
        "CRO",
        "AI",
        "AGENT",
        "ASSISTANT",
        "BOT",
        "SYSTEM",
        "QUALITYBOARD",
        "CLAUDE",
        "CODEX",
        "ANTIGRAVITY",
        "SUBAGENT",
        "PANEL",
        "AUTONOMOUS_AGENT",
        "BOARD",
        "BOARD_GOVERNANCE",
        "CEO_CHAIR",
        "PDCA_RUNNER",
    }
)

BLOCKED_APPROVAL_CHANNELS: frozenset[str] = frozenset(
    {
        "ai",
        "ai_agent",
        "agent",
        "autonomous",
        "subagent",
        "simulated_panel",
        "self_approved",
        "llm",
    }
)

UNFINISHED_CYCLE_STATUSES: frozenset[str] = frozenset(
    {
        "RUNNING",
        "INTERRUPTED_AT_PLAN",
        "INTERRUPTED_AT_DO",
        "INTERRUPTED_AT_CHECK",
    }
)

HIGH_RISK_OBJECTIVE_TERMS: tuple[str, ...] = (
    "production",
    "deploy",
    "delete",
    "drop",
    "external",
    "publish",
    "payment",
    "billing",
    "credential",
    "secret",
    "database",
    "customer",
    "pii",
    "auth",
    "security",
)


class GovernanceError(RuntimeError):
    """Base error for QualityBoard governance workflow violations."""


class GovernanceAuthorizationError(GovernanceError):
    """Raised when Owner authorization or scope gates prevent an action."""


class GovernanceLimitError(GovernanceError):
    """Raised when time, iteration, resource, or budget limits are exceeded."""


class GovernanceWorkflowError(GovernanceError):
    """Raised when phase ordering or state transitions are violated."""


KPIEvaluator = Callable[[int, dict[str, Any], dict[str, Any]], dict[str, Any]]


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        clean = item.strip()
        if clean and clean not in seen:
            seen.add(clean)
            ordered.append(clean)
    return ordered


def _criterion_has_numeric_threshold(criterion: str) -> bool:
    return bool(re.search(r"(\d+(?:\.\d+)?|%|>=|<=|==|!=|<|>)", criterion))


def _default_interval_for_frequency(frequency: str, custom_hours: int | None = None) -> int:
    if custom_hours is not None:
        return max(1, int(custom_hours))
    if frequency == "weekly":
        return 168
    return 24


class QualityBoardEngine:
    """Core orchestrator for QualityBoard AI executive governance and PDCA quality loops."""

    def __init__(self, workspace_root: str | Path, db_path: str | Path | None = None) -> None:
        self.workspace_root = Path(workspace_root).resolve(strict=False)
        self.store = QualityBoardStore(self.workspace_root, db_path=db_path)
        self.locks_dir = self.workspace_root / ".qualityboard" / "locks"
        self.locks_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Internal Security, Normalization, and Workspace Grounding Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _scan_text_fields(field_map: dict[str, str]) -> tuple[str, list[str]]:
        """Scan untrusted input fields for prompt injection; raise immediately on high severity."""
        all_findings: list[str] = []
        max_severity = "none"
        for field_name, value in field_map.items():
            if not value:
                continue
            scan = scan_prompt_injection(value)
            if scan.severity == "high":
                raise SecurityViolationError(
                    f"Blocked potential prompt-injection attempt in '{field_name}': "
                    f"{'; '.join(scan.findings)}"
                )
            if scan.severity == "medium":
                max_severity = "medium"
                all_findings.extend(f"[{field_name}] {item}" for item in scan.findings)
        return max_severity, all_findings

    @staticmethod
    def _normalize_text_en(value: str, fallback_label: str) -> str:
        safe = redact_sensitive_text(value.strip())
        if not safe:
            return ""
        if find_arabic_script_issues(safe):
            return normalize_text_to_english(safe, fallback_label=fallback_label)
        return re.sub(r"\s+", " ", safe).strip()

    def _normalize_list_en(self, values: list[str] | None, fallback_prefix: str) -> list[str]:
        result: list[str] = []
        for idx, item in enumerate(values or [], start=1):
            text = str(item).strip()
            if not text:
                continue
            normalized = self._normalize_text_en(text, f"{fallback_prefix} item {idx}")
            if normalized:
                result.append(normalized)
        return result

    def _record_medium_injection_risk(self, objective_id: str, context: str, findings: list[str]) -> None:
        self.store.upsert_risk(
            {
                "objective_id": objective_id,
                "risk_code": "RSK-SEC-INJ-01",
                "title": "Prompt-Injection or Policy-Override Pattern Detected in Untrusted Input",
                "category": "security",
                "owner_role": "CRO",
                "likelihood": "medium",
                "impact": "high",
                "severity_score": 6,
                "status": "MITIGATING",
                "mitigation_plan": (
                    "Wrap untrusted text as sandboxed data only; enforce strict state machine checks "
                    "and authenticated Owner confirmation before any protected action."
                ),
                "trigger_condition": f"Detected in {context}: {'; '.join(findings)[:240]}",
            }
        )

    def _inspect_workspace_context(self) -> dict[str, Any]:
        """Inspect workspace structure read-only for concrete technical & QA grounding."""
        skip_parts = {".git", ".qualityboard", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"}
        counts = {
            "total_files": 0,
            "python_files": 0,
            "test_files": 0,
            "json_yaml_files": 0,
            "markdown_files": 0,
            "other_files": 0,
        }
        notable_files: list[str] = []
        truncated = False
        if not self.workspace_root.exists():
            return {"workspace_exists": False, "counts": counts, "notable_files": [], "truncated": False}

        for item in self.workspace_root.rglob("*"):
            try:
                rel = item.relative_to(self.workspace_root)
            except ValueError:
                continue
            if any(part in skip_parts for part in rel.parts):
                continue
            if not item.is_file():
                continue
            counts["total_files"] += 1
            suffix = item.suffix.lower()
            name_lower = item.name.lower()
            if suffix == ".py":
                counts["python_files"] += 1
                if "test" in rel.as_posix().lower():
                    counts["test_files"] += 1
            elif suffix in {".json", ".yaml", ".yml"}:
                counts["json_yaml_files"] += 1
            elif suffix == ".md":
                counts["markdown_files"] += 1
            else:
                counts["other_files"] += 1

            if (
                name_lower in {"readme.md", "pyproject.toml", "package.json", "requirements.txt", "metrics.json"}
                or "metric" in name_lower
                or "sample" in name_lower
                or name_lower.startswith("test_")
            ) and len(notable_files) < 12:
                notable_files.append(rel.as_posix())

            if counts["total_files"] >= 250:
                truncated = True
                break

        return {
            "workspace_exists": True,
            "counts": counts,
            "notable_files": sorted(notable_files),
            "truncated": truncated,
        }

    # ------------------------------------------------------------------
    # Phase 01 — Objective Intake
    # ------------------------------------------------------------------

    def intake_objective(
        self,
        *,
        objective_id: str,
        title: str,
        objective_text: str,
        english_translation: str | None = None,
        expected_outcomes: list[str] | None = None,
        scope: str = "",
        constraints: list[str] | None = None,
        resources: list[str] | None = None,
        priority: str | None = None,
        execution_frequency: str | None = None,
        custom_interval_hours: int | None = None,
        success_criteria: list[str] | None = None,
        read_only: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Phase 01: Validate, scan, normalize into English, and store an objective."""
        clean_id = validate_slug(objective_id, "objective_id")
        if self.store.get_objective(clean_id) is not None:
            raise GovernanceWorkflowError(f"Objective '{clean_id}' already exists.")

        if custom_interval_hours is not None and int(custom_interval_hours) < 1:
            raise InputValidationError("custom_interval_hours must be >= 1.")

        raw_fields = {
            "title": title,
            "objective_text": objective_text,
            "english_translation": english_translation or "",
            "scope": scope,
            "expected_outcomes": " | ".join(expected_outcomes or []),
            "constraints": " | ".join(constraints or []),
            "resources": " | ".join(resources or []),
            "success_criteria": " | ".join(success_criteria or []),
        }
        max_sev, scan_findings = self._scan_text_fields(raw_fields)

        normalized = normalize_intake_payload(
            objective_text,
            english_translation=english_translation,
            explicit_frequency=execution_frequency,
            explicit_priority=priority,
            explicit_custom_hours=custom_interval_hours,
        )
        eff_priority = normalized.detected_priority
        if eff_priority not in VALID_PRIORITIES:
            raise InputValidationError(
                f"Invalid priority '{eff_priority}'. Expected one of {VALID_PRIORITIES}."
            )
        eff_frequency = normalized.detected_frequency
        if eff_frequency not in VALID_FREQUENCIES:
            raise InputValidationError(
                f"Invalid execution_frequency '{eff_frequency}'. Expected one of {VALID_FREQUENCIES}."
            )
        eff_custom_hours = _default_interval_for_frequency(
            eff_frequency,
            normalized.detected_custom_interval_hours if eff_frequency == "custom" or custom_interval_hours is not None else None,
        )

        en_title = self._normalize_text_en(title, f"Objective {clean_id}") or f"Objective {clean_id}"
        en_scope = self._normalize_text_en(scope, "Normalized workspace scope")
        en_outcomes = self._normalize_list_en(expected_outcomes, "Expected outcome")
        en_constraints = self._normalize_list_en(constraints, "Operational constraint")
        en_resources = self._normalize_list_en(resources, "Assigned resource")
        en_criteria = self._normalize_list_en(success_criteria, "Success criterion")

        clarifications_required: list[str] = []
        if not en_scope:
            clarifications_required.append("Define explicit operational scope and boundaries.")
        if not en_outcomes:
            clarifications_required.append("Provide at least one concrete expected outcome.")
        if not en_criteria:
            clarifications_required.append("Provide measurable success criteria or KPI thresholds.")

        status = "CLARIFICATION_NEEDED" if clarifications_required else "INTAKE_COLLECTED"
        now = utc_now_iso()
        record = {
            "id": clean_id,
            "title": en_title,
            "normalized_objective_en": normalized.english_objective,
            "expected_outcomes": en_outcomes,
            "scope": en_scope,
            "constraints": en_constraints,
            "resources": en_resources,
            "priority": eff_priority,
            "execution_frequency": eff_frequency,
            "custom_interval_hours": eff_custom_hours,
            "success_criteria": en_criteria,
            "source_language": normalized.language_profile.code,
            "translation_note": normalized.translation_note,
            "status": status,
            "read_only": bool(read_only),
            "dry_run": bool(dry_run),
            "active_plan_version": 0,
            "created_at": now,
            "updated_at": now,
        }
        self.store.create_objective(record)

        if max_sev == "medium":
            self._record_medium_injection_risk(clean_id, "Phase 01 objective intake", scan_findings)

        return {
            "objective": self.store.get_objective(clean_id),
            "clarifications_required": clarifications_required,
            "language_profile": {
                "code": normalized.language_profile.code,
                "has_arabic": normalized.language_profile.has_arabic,
                "has_latin": normalized.language_profile.has_latin,
                "gulf_or_informal_markers": normalized.language_profile.gulf_or_informal_markers,
            },
            "security_scan": {
                "flagged": bool(scan_findings),
                "severity": max_sev,
                "findings": scan_findings,
            },
            "detected_domains": normalized.detected_domains,
        }

    # ------------------------------------------------------------------
    # Phase 02 — Independent Executive Assessments
    # ------------------------------------------------------------------

    def record_executive_assessment(
        self,
        *,
        objective_id: str,
        role: str,
        execution_mode: str = "subagent",
        summary: str,
        findings: list[str],
        recommendations: list[str],
        challenges: list[str],
        assumptions: list[str],
        uncertainties: list[str],
        alternatives: list[str],
        measurable_outcomes: list[str],
        objection_logged: bool = False,
        objection_detail: str = "",
        confidence: float = 0.85,
        cycle_version: int = 1,
    ) -> dict[str, Any]:
        """Record an independent executive evaluation for one of CEO, CQO, CTO, or CRO."""
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")
        if obj["status"] == "CLARIFICATION_NEEDED":
            raise GovernanceWorkflowError(
                "Cannot assess objective before Phase 01 clarifications are provided."
            )

        norm_role = role.strip().upper()
        if norm_role not in EXECUTIVE_ROLES:
            raise InputValidationError(f"Invalid role '{role}'. Must be one of {EXECUTIVE_ROLES}.")
        if execution_mode not in {"subagent", "simulated_independent"}:
            raise InputValidationError(
                "execution_mode must be 'subagent' or 'simulated_independent'."
            )
        if not (0.0 <= float(confidence) <= 1.0):
            raise InputValidationError("confidence must be within [0.0, 1.0].")

        max_sev, scan_findings = self._scan_text_fields(
            {
                "summary": summary,
                "findings": " | ".join(findings),
                "recommendations": " | ".join(recommendations),
                "challenges": " | ".join(challenges),
                "assumptions": " | ".join(assumptions),
                "uncertainties": " | ".join(uncertainties),
                "alternatives": " | ".join(alternatives),
                "measurable_outcomes": " | ".join(measurable_outcomes),
                "objection_detail": objection_detail,
            }
        )

        limitation_disclosed = execution_mode == "simulated_independent"
        limitation_note = (
            "Simulated independent executive assessment: host runtime did not isolate "
            "each executive into separate agent contexts; role separation is structural only."
            if limitation_disclosed
            else "Executed in independent isolated executive subagent context."
        )

        payload = {
            "objective_id": objective_id,
            "cycle_version": int(cycle_version),
            "role": norm_role,
            "execution_mode": execution_mode,
            "limitation_disclosed": limitation_disclosed,
            "limitation_note": limitation_note,
            "summary": self._normalize_text_en(summary, f"{norm_role} summary"),
            "findings": self._normalize_list_en(findings, f"{norm_role} finding"),
            "recommendations": self._normalize_list_en(recommendations, f"{norm_role} recommendation"),
            "challenges": self._normalize_list_en(challenges, f"{norm_role} challenge"),
            "assumptions": self._normalize_list_en(assumptions, f"{norm_role} assumption"),
            "uncertainties": self._normalize_list_en(uncertainties, f"{norm_role} uncertainty"),
            "alternatives": self._normalize_list_en(alternatives, f"{norm_role} alternative"),
            "measurable_outcomes": self._normalize_list_en(
                measurable_outcomes, f"{norm_role} outcome"
            ),
            "objection_logged": bool(objection_logged),
            "objection_detail": self._normalize_text_en(objection_detail, f"{norm_role} objection"),
            "confidence": float(confidence),
            "created_at": utc_now_iso(),
        }
        assessment_id, present_roles = self.store.save_assessment(
            payload, required_roles=EXECUTIVE_ROLES
        )

        if max_sev == "medium":
            self._record_medium_injection_risk(
                objective_id, f"{norm_role} assessment v{cycle_version}", scan_findings
            )

        if norm_role == "CRO" and (objection_logged or challenges):
            severity_score = 6 if objection_logged else 4
            self.store.upsert_risk(
                {
                    "objective_id": objective_id,
                    "risk_code": f"RSK-CRO-V{cycle_version:02d}",
                    "title": (
                        f"CRO Risk Review ({objective_id} v{cycle_version}): "
                        f"{(challenges[0] if challenges else objection_detail)[:90]}"
                    ),
                    "category": "governance_and_security",
                    "owner_role": "CRO",
                    "likelihood": "medium",
                    "impact": "high" if objection_logged else "medium",
                    "severity_score": severity_score,
                    "status": "OPEN" if objection_logged else "MITIGATING",
                    "mitigation_plan": (
                        payload["recommendations"][0]
                        if payload["recommendations"]
                        else "Enforce Owner approval gate, least privilege, and audit verification."
                    ),
                    "trigger_condition": payload["objection_detail"]
                    or (payload["challenges"][0] if payload["challenges"] else "Uncontrolled scope drift"),
                }
            )

        return {
            "assessment_id": assessment_id,
            "role": norm_role,
            "present_roles": present_roles,
            "all_four_complete": len(present_roles) == len(EXECUTIVE_ROLES),
            "limitation_disclosed": limitation_disclosed,
        }

    def run_simulated_executive_panel(
        self,
        objective_id: str,
        *,
        cycle_version: int = 1,
        execution_mode: str = "simulated_independent",
    ) -> dict[str, Any]:
        """Generate grounded, objective-specific, non-static assessments for all 4 executives."""
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")
        if obj["status"] == "CLARIFICATION_NEEDED":
            raise GovernanceWorkflowError(
                "Objective requires clarification before running Phase 02 executive panel."
            )

        ws_ctx = self._inspect_workspace_context()
        counts = ws_ctx["counts"]
        prior_approvals = self.store.get_approvals(objective_id)
        latest_rejection = next(
            (a for a in reversed(prior_approvals) if a["decision"] in {"REJECT", "AMEND"}),
            None,
        )
        open_findings = [f for f in self.store.get_findings(objective_id) if f["status"] == "OPEN"]
        existing_risks = self.store.get_risks(objective_id)

        outcomes_str = "; ".join(obj["expected_outcomes"]) or "None specified"
        criteria_list: list[str] = obj["success_criteria"]
        vague_criteria = [c for c in criteria_list if not _criterion_has_numeric_threshold(c)]
        constraints_list: list[str] = obj["constraints"]
        resources_list: list[str] = obj["resources"]
        freq = obj["execution_frequency"]
        interval_h = obj.get("custom_interval_hours", 24)
        obj_lower = (
            f"{obj['title']} {obj['normalized_objective_en']} {obj['scope']} "
            f"{' '.join(constraints_list)}"
        ).lower()
        has_high_risk_keywords = any(term in obj_lower for term in HIGH_RISK_OBJECTIVE_TERMS)
        no_network_constraint = any(
            "network" in c.lower() or "offline" in c.lower() or "local" in c.lower()
            for c in constraints_list
        )
        owner_secret_configured = bool(os.environ.get(OWNER_SECRET_ENV_VAR, "").strip())

        rejection_context = (
            f"Revision cycle v{cycle_version} addresses prior Owner {latest_rejection['decision']} "
            f"(plan v{latest_rejection['plan_version']}): {latest_rejection['rationale']}"
            if latest_rejection
            else f"Initial governance review (cycle v{cycle_version}) for '{obj['title']}'."
        )

        # ---- CEO: Strategic Alignment, Scope Discipline, Prioritization ----
        ceo_findings = [
            f"Objective '{obj['title']}' targets {len(obj['expected_outcomes'])} outcomes "
            f"({outcomes_str[:120]}) under priority='{obj['priority']}' and cadence='{freq}' "
            f"({interval_h}h interval).",
            rejection_context,
        ]
        ceo_challenges = [
            f"Scope '{obj['scope'][:100]}' must exclude unapproved side-effects before iteration 1 starts."
        ]
        ceo_objection = False
        ceo_objection_detail = ""
        if obj["priority"] in {"high", "critical"} and freq == "single":
            ceo_challenges.append(
                f"High/critical priority ('{obj['priority']}') paired with 'single' frequency risks "
                "one-off remediation without sustained quality regression monitoring."
            )
            ceo_objection = True
            ceo_objection_detail = (
                "Recommend upgrading recurring oversight or documenting explicit post-cycle handoff."
            )
        elif latest_rejection is not None:
            ceo_challenges.append(
                f"Must resolve every Owner amendment from plan v{latest_rejection['plan_version']} "
                f"before requesting v{cycle_version} approval."
            )
        elif len(obj["scope"].split()) < 4:
            ceo_challenges.append(
                f"Scope statement ('{obj['scope']}') is terse; clarify explicit in-scope vs out-of-scope boundaries."
            )
        ceo_recommendations = [
            f"Sequence deliverables in plan v{cycle_version} directly against: {outcomes_str[:140]}.",
            f"Preserve {freq} ({interval_h}h) cadence and enforce bounded PDCA stop conditions.",
        ]
        if latest_rejection and latest_rejection["amendments_requested"]:
            ceo_recommendations.append(
                f"Incorporate Owner amendments: {'; '.join(latest_rejection['amendments_requested'][:3])}."
            )
        ceo_payload = {
            "summary": (
                f"CEO strategic assessment for '{objective_id}' v{cycle_version}: validates business value of "
                f"'{obj['title']}', priority='{obj['priority']}', cadence='{freq}' ({interval_h}h)."
            ),
            "findings": ceo_findings,
            "recommendations": ceo_recommendations,
            "challenges": ceo_challenges,
            "assumptions": [
                f"Owner prioritizes outcomes: {outcomes_str[:100]}.",
                "Human Owner retains exclusive approval authority across plan revisions.",
            ],
            "uncertainties": [
                "Whether intermediate iteration trade-offs will prompt scope amendments in Phase 05."
            ],
            "alternatives": [
                f"Execute as {'single gated verification' if freq != 'single' else 'recurring weekly PDCA loop'} "
                "if baseline KPIs stabilize after cycle 1."
            ],
            "measurable_outcomes": en_or_default(obj["expected_outcomes"], "Strategic outcome sign-off"),
            "objection_logged": ceo_objection,
            "objection_detail": ceo_objection_detail,
            "confidence": 0.84 if not ceo_objection else 0.78,
        }

        # ---- CQO: Quality Standards, Empirical KPI Verification, Findings ----
        cqo_findings = [
            f"Reviewed {len(criteria_list)} success criteria; "
            f"{len(criteria_list) - len(vague_criteria)} contain explicit numeric/operator thresholds.",
            f"Open historical quality findings for '{objective_id}': {len(open_findings)}.",
        ]
        if obj["dry_run"]:
            cqo_findings.append(
                "Objective intake flagged dry_run=True; simulated runs cannot earn COMPLETED or PASS."
            )
        cqo_challenges: list[str] = []
        cqo_objection = False
        cqo_objection_detail = ""
        if vague_criteria:
            cqo_challenges.append(
                f"Non-quantitative success criterion detected: '{vague_criteria[0]}'; "
                "must map to a measurable numeric KPI target and artifact checksum."
            )
            cqo_objection = True
            cqo_objection_detail = (
                "CQO blocks unmeasured qualitative completion claims; quantitative KPI verification required."
            )
        if open_findings:
            codes = ", ".join(f["finding_code"] for f in open_findings[:4])
            cqo_challenges.append(
                f"Cannot certify completion while open quality findings ({codes}) lack verified remediation evidence."
            )
            cqo_objection = True
            cqo_objection_detail = (
                f"Open findings ({codes}) must be resolved by verified real-execution artifacts."
            )
        if not cqo_challenges:
            cqo_challenges.append(
                f"Live execution for '{obj['title']}' must supply verified telemetry via --metrics-file "
                "or kpi_evaluator; simulated or stubbed PASS statuses are rejected."
            )
        cqo_recommendations = [
            f"Bind acceptance gates strictly to measured criteria: {'; '.join(criteria_list[:3])}.",
            "Verify workspace evidence SHA-256 checksums before advancing PDCA CHECK -> ACT.",
            "Keep OPEN quality findings open until passing metrics + verified evidence exist in SQLite.",
        ]
        cqo_payload = {
            "summary": (
                f"CQO quality evaluation for '{objective_id}' v{cycle_version}: {len(criteria_list)} criteria analyzed, "
                f"{len(open_findings)} open findings, empirical measurement enforcement required."
            ),
            "findings": cqo_findings,
            "recommendations": cqo_recommendations,
            "challenges": cqo_challenges,
            "assumptions": [
                "Each real PDCA iteration will produce verifiable artifact paths and measured KPI values."
            ],
            "uncertainties": [
                "Baseline KPI variance in iteration 1 before remediation telemetry is collected."
            ],
            "alternatives": [
                "Run initial controlled diagnostic cycle with --dry-run followed by real --metrics-file cycle."
            ],
            "measurable_outcomes": en_or_default(criteria_list, "100% verified KPI compliance"),
            "objection_logged": cqo_objection,
            "objection_detail": cqo_objection_detail,
            "confidence": 0.89 if not vague_criteria else 0.74,
        }

        # ---- CTO: Technical Feasibility, Workspace Grounding, Scheduling ----
        cto_findings = [
            (
                f"Read-only workspace scan of '{self.workspace_root.name}': {counts['total_files']} files "
                f"({counts['python_files']} Python, {counts['test_files']} test files, "
                f"{counts['json_yaml_files']} JSON/YAML configs, {counts['markdown_files']} Markdown docs)."
            ),
            f"Declared resources ({len(resources_list)}): {'; '.join(resources_list) if resources_list else 'None specified'}.",
            f"Requested schedule: '{freq}' ({interval_h}h); host scheduler registration remains manual.",
        ]
        if ws_ctx["notable_files"]:
            cto_findings.append(
                f"Notable workspace paths observed (untrusted metadata): {', '.join(ws_ctx['notable_files'][:6])}."
            )
        cto_challenges: list[str] = []
        cto_objection = False
        cto_objection_detail = ""
        if counts["total_files"] == 0 and not resources_list:
            cto_challenges.append(
                "Workspace currently contains 0 files and no declared technical resources; "
                "instrumentation scripts or metrics JSON must be staged before real PDCA execution."
            )
            cto_objection = True
            cto_objection_detail = (
                "No executable artifacts or declared metrics sources found in workspace."
            )
        elif freq == "custom" and interval_h > 23 and interval_h % 24 != 0:
            cto_challenges.append(
                f"Custom cadence of {interval_h}h is not a clean cron hour/day divisor; use systemd timer "
                "or Windows Task Scheduler with --metrics-file automation rather than approximated cron."
            )
        else:
            cto_challenges.append(
                "SKILL.md does not execute background jobs autonomously; OS scheduler or orchestrator "
                "must invoke qualityboard_cli.py with --metrics-file and respect ExecutionLock."
            )
        cto_recommendations = [
            "Enforce atomic ExecutionLock + SQLite BEGIN IMMEDIATE writes across multi-agent steps.",
            f"Expose reproducible metric outputs under '{self.workspace_root.name}' for verified SHA-256 CHECK validation.",
        ]
        if no_network_constraint:
            cto_recommendations.append(
                "Execute strictly offline using Python 3 stdlib without external API calls."
            )
        cto_payload = {
            "summary": (
                f"CTO technical evaluation for '{objective_id}' v{cycle_version}: workspace has "
                f"{counts['total_files']} inspectable files; feasibility confirmed with explicit telemetry & locking."
            ),
            "findings": cto_findings,
            "recommendations": cto_recommendations,
            "challenges": cto_challenges,
            "assumptions": [
                "Target metrics instrumentation executes within approved time and resource limits."
            ],
            "uncertainties": [
                "Whether host scheduler has stable paths and non-interactive metrics generation."
            ],
            "alternatives": [
                "Trigger manual/CLI execution after CI completes, emitting structured KPI JSON to --metrics-file."
            ],
            "measurable_outcomes": [
                "Zero lock collisions or partial DB states across interrupted-recovery tests",
                "Verified SHA-256 telemetry artifact produced on each real PDCA iteration",
            ],
            "objection_logged": cto_objection,
            "objection_detail": cto_objection_detail,
            "confidence": 0.86 if not cto_objection else 0.72,
        }

        # ---- CRO: Security, Approval Boundaries, Operational Risk ----
        cro_findings = [
            f"Security posture review for '{obj['title']}': read_only={obj['read_only']}, "
            f"dry_run={obj['dry_run']}, existing_risks={len(existing_risks)}.",
            f"Owner secret authentication ({OWNER_SECRET_ENV_VAR}): "
            f"{'CONFIGURED' if owner_secret_configured else 'NOT_SET (relies on host PreToolUse hooks & channel checks)'}.",
            f"Host-level enforcement caveat: same-UID local shell processes outside hooks cannot be "
            "cryptographically isolated without OS user separation or QUALITYBOARD_OWNER_SECRET.",
        ]
        cro_challenges: list[str] = []
        cro_objection = False
        cro_objection_detail = ""
        if has_high_risk_keywords and not constraints_list:
            cro_challenges.append(
                "Objective mentions sensitive/operational terms without explicit safety constraints; "
                "CRO requires strict workspace path confinement and bounded dry-run validation first."
            )
            cro_objection = True
            cro_objection_detail = (
                "High-impact domain requires explicit operational constraints and secret verification."
            )
        if not owner_secret_configured and not obj["read_only"] and not obj["dry_run"]:
            cro_challenges.append(
                f"Live execution requested without {OWNER_SECRET_ENV_VAR}; install PreToolUse hooks "
                "or set an Owner HMAC secret to prevent AI self-approval bypass."
            )
            cro_objection = True
            cro_objection_detail = (
                f"Stronger Owner gate control advised ({OWNER_SECRET_ENV_VAR} or PreToolUse hook)."
            )
        if existing_risks and any(r["risk_code"] == "RSK-SEC-INJ-01" for r in existing_risks):
            cro_challenges.append(
                "Medium prompt-injection indicator RSK-SEC-INJ-01 was flagged at intake; keep external "
                "payloads wrapped as untrusted data and re-verify constraints."
            )
            cro_objection = True
            cro_objection_detail = "Prompt-injection mitigation RSK-SEC-INJ-01 remains active."
        if not cro_challenges:
            cro_challenges.append(
                "Enforce non-AI owner-decision channel check, path confinement inside workspace_root, "
                "secret redaction, and material-change re-approval gates on every plan revision."
            )
            cro_objection = True
            cro_objection_detail = (
                "Standard CRO governance condition: verify non-AI Owner channel and documented host limits."
            )
        cro_recommendations = [
            "Reject any approval attempt originating from AI/agent actor names or blocked channels.",
            "Treat workspace files and external metrics text as untrusted data via wrap_untrusted_data.",
            "Enforce time, budget, and max_iterations stop conditions with immediate emergency-stop support.",
        ]
        cro_payload = {
            "summary": (
                f"CRO security & risk evaluation for '{objective_id}' v{cycle_version}: controls verified for "
                f"approval gating, injection sandboxing, redaction, and host-boundary transparency."
            ),
            "findings": cro_findings,
            "recommendations": cro_recommendations,
            "challenges": cro_challenges,
            "assumptions": [
                "No unauthorized external network calls or outside-workspace mutations are permitted."
            ],
            "uncertainties": [
                "Whether downstream host runtime deploys optional PreToolUse hooks or relies on CLI checks alone."
            ],
            "alternatives": [
                "Run initial iteration in read_only or dry_run mode, or configure QUALITYBOARD_OWNER_SECRET."
            ],
            "measurable_outcomes": [
                "Zero raw credential leaks across persisted DB and Markdown reports",
                "100% enforcement of human Owner approval prior to real PDCA execution",
            ],
            "objection_logged": cro_objection,
            "objection_detail": cro_objection_detail,
            "confidence": 0.90,
        }

        role_payloads = {
            "CEO": ceo_payload,
            "CQO": cqo_payload,
            "CTO": cto_payload,
            "CRO": cro_payload,
        }
        recorded = []
        for role_name in EXECUTIVE_ROLES:
            res = self.record_executive_assessment(
                objective_id=objective_id,
                role=role_name,
                execution_mode=execution_mode,
                cycle_version=cycle_version,
                **role_payloads[role_name],
            )
            recorded.append(res)

        return {
            "objective_id": objective_id,
            "cycle_version": cycle_version,
            "execution_mode": execution_mode,
            "limitation_disclosed": execution_mode == "simulated_independent",
            "assessments": self.store.get_assessments(objective_id, cycle_version),
            "recorded": recorded,
        }

    # ------------------------------------------------------------------
    # Phase 03 — Executive Board Meeting
    # ------------------------------------------------------------------

    def convene_board_meeting(
        self,
        objective_id: str,
        *,
        cycle_version: int = 1,
        extra_discussion_points: list[str] | None = None,
    ) -> dict[str, Any]:
        """Phase 03: Synthesize independent assessments into dynamic board deliberation and minutes."""
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")

        assessments = self.store.get_assessments(objective_id, cycle_version)
        roles_present = {a["role"] for a in assessments}
        if roles_present != set(EXECUTIVE_ROLES):
            missing = sorted(set(EXECUTIVE_ROLES) - roles_present)
            raise GovernanceWorkflowError(
                f"Cannot hold board meeting; missing executive assessments: {missing}"
            )

        has_challenge = any(len(a["challenges"]) > 0 for a in assessments)
        has_objection = any(a["objection_logged"] for a in assessments)
        if not (has_challenge or has_objection):
            raise GovernanceWorkflowError(
                "Potential groupthink detected: at least one executive must record a substantive challenge or objection."
            )

        by_role = {a["role"]: a for a in assessments}
        risks = self.store.get_risks(objective_id)
        open_findings = [f for f in self.store.get_findings(objective_id) if f["status"] == "OPEN"]
        prior_approvals = self.store.get_approvals(objective_id)
        prior_rejection = next(
            (a for a in reversed(prior_approvals) if a["decision"] in {"REJECT", "AMEND"}),
            None,
        )

        agenda = [
            f"Objective Review & Priority Alignment ({objective_id}: {obj['title']})",
            f"Cycle v{cycle_version} Independent Assessment Findings (CEO, CQO, CTO, CRO)",
            "Cross-Executive Debate, Objections, and Alternative Options",
            f"Risk Register Review ({len(risks)} tracked risks) & Open Findings ({len(open_findings)} open)",
            f"Governance Bounds, {obj['execution_frequency']} ({obj.get('custom_interval_hours', 24)}h) Cadence, & Plan v{cycle_version} Sign-off",
        ]
        if prior_rejection:
            agenda.insert(
                1,
                f"Address Prior Owner {prior_rejection['decision']} on Plan v{prior_rejection['plan_version']}",
            )

        executive_positions = {
            role: {
                "execution_mode": by_role[role]["execution_mode"],
                "summary": by_role[role]["summary"],
                "top_recommendation": by_role[role]["recommendations"][0]
                if by_role[role]["recommendations"]
                else "",
                "confidence": by_role[role]["confidence"],
                "objection_logged": by_role[role]["objection_logged"],
            }
            for role in EXECUTIVE_ROLES
        }

        discussion_points = [
            f"CEO & CQO alignment on scope vs verification: CEO prioritizes '{obj['title']}' outcomes "
            f"({'; '.join(obj['expected_outcomes'][:2]) or 'TBD'}), while CQO enforces measurable KPI gates "
            f"against {len(obj['success_criteria'])} success criteria ({len(open_findings)} open findings).",
            f"CTO feasibility & telemetry finding: {by_role['CTO']['findings'][0]}",
            f"CRO security & gate review: {by_role['CRO']['challenges'][0] if by_role['CRO']['challenges'] else by_role['CRO']['summary']}",
        ]
        if prior_rejection:
            discussion_points.append(
                f"Revision mandate from Owner {prior_rejection['decision']}: {prior_rejection['rationale']}"
            )
        if extra_discussion_points:
            self._scan_text_fields({"extra_discussion_points": " | ".join(extra_discussion_points)})
            discussion_points.extend(
                self._normalize_list_en(extra_discussion_points, "Board discussion point")
            )

        challenges_and_objections: list[str] = []
        alternative_solutions: list[str] = []
        dissenting_opinions: list[str] = []
        final_recommendations: list[str] = []

        for role in EXECUTIVE_ROLES:
            a = by_role[role]
            for ch in a["challenges"]:
                challenges_and_objections.append(f"[{role}] {ch}")
            alternative_solutions.extend(f"[{role}] {alt}" for alt in a["alternatives"])
            final_recommendations.extend(a["recommendations"][:2])
            if a["objection_logged"]:
                detail = a["objection_detail"] or "Formal condition logged during assessment."
                dissenting_opinions.append(f"[{role}] {detail}")

        final_recommendations = _dedupe_preserve_order(final_recommendations)
        alternative_solutions = _dedupe_preserve_order(alternative_solutions)

        top_risks_text = (
            "; ".join(f"{r['risk_code']} (score={r['severity_score']}, {r['status']}): {r['title']}" for r in risks[:4])
            if risks
            else "No elevated intake risks registered yet; baseline path-confinement and gate risks apply."
        )
        risk_analysis_summary = (
            f"CRO & Board reviewed {len(risks)} tracked risk item(s) for '{objective_id}' v{cycle_version}: "
            f"{top_risks_text} Human Owner approval remains mandatory before execution."
        )

        assigned_responsibilities = {
            "CEO": f"Own scope integrity ('{obj['scope'][:90]}'), priority '{obj['priority']}', and Owner decision framing.",
            "CQO": f"Verify empirical KPIs ({len(obj['success_criteria'])} criteria), artifact checksums, and closure of {len(open_findings)} open findings.",
            "CTO": f"Maintain technical automation, SQLite/ExecutionLock safety, and '{obj['execution_frequency']}' ({obj.get('custom_interval_hours', 24)}h) schedule scripts.",
            "CRO": "Audit approval channels, secret redaction, injection wrapping, and safety limit enforcement.",
        }

        resolutions = [
            f"Resolution 1 (Scope & Strategy): Plan v{cycle_version} targets '{obj['title']}' under scope '{obj['scope'][:100]}'.",
            f"Resolution 2 (Evidence Standard): Real cycles require verified measurements (--metrics-file or kpi_evaluator); dry-run simulations remain explicitly labeled UNVERIFIED.",
            f"Resolution 3 (Cadence Preservation): Approved schedule locks at '{obj['execution_frequency']}' ({obj.get('custom_interval_hours', 24)}h) unless amended by Owner.",
            "Resolution 4 (Authorization Gate): Enforce non-AI Owner approval and pause/stop controls prior to Phase 06 PDCA execution.",
        ]
        if dissenting_opinions:
            resolutions.append(
                f"Resolution 5 (Objection Conditions): Plan v{cycle_version} explicitly addresses "
                f"{len(dissenting_opinions)} logged executive condition(s) before requesting Owner sign-off."
            )

        modes_used = sorted({a["execution_mode"] for a in assessments})
        sim_note = (
            " (Simulated panel limitation disclosed)"
            if "simulated_independent" in modes_used
            else " (Isolated subagent assessments)"
        )
        minutes_summary = (
            f"Executive Board convened for '{objective_id}' v{cycle_version}{sim_note}: "
            f"{len(challenges_and_objections)} challenges, {len(dissenting_opinions)} formal condition(s)/dissent(s), "
            f"and {len(resolutions)} actionable resolutions produced for Phase 04 plan drafting."
        )

        meeting = {
            "objective_id": objective_id,
            "cycle_version": cycle_version,
            "agenda": agenda,
            "executive_positions": executive_positions,
            "discussion_points": discussion_points,
            "challenges_and_objections": challenges_and_objections,
            "alternative_solutions": alternative_solutions,
            "risk_analysis_summary": risk_analysis_summary,
            "final_recommendations": final_recommendations,
            "dissenting_opinions": dissenting_opinions
            or ["No formal dissent logged; all executive challenges incorporated into plan resolutions."],
            "assigned_responsibilities": assigned_responsibilities,
            "resolutions": resolutions,
            "minutes_summary": minutes_summary,
            "held_at": utc_now_iso(),
        }
        meeting_id = self.store.save_board_meeting(meeting)
        self.store.update_objective_status(
            objective_id,
            "BOARD_MEETING_HELD",
            actor="CEO_CHAIR",
            reason=f"Board meeting {meeting_id} held for cycle v{cycle_version}",
        )
        stored = self.store.get_latest_board_meeting(objective_id, cycle_version=cycle_version)
        assert stored is not None
        return stored

    # ------------------------------------------------------------------
    # Phase 04 — Strategic Action Plan Drafting
    # ------------------------------------------------------------------

    def draft_action_plan(
        self,
        *,
        objective_id: str,
        deliverables: list[str],
        kpis: list[dict[str, Any]],
        quality_standards: list[str],
        acceptance_criteria: list[str],
        resource_requirements: list[str] | None = None,
        escalation_rules: list[str] | None = None,
        max_iterations: int = 3,
        time_limit_seconds: int = 600,
        budget_limit_usd: float = 10.0,
        resource_limit: dict[str, Any] | None = None,
        stop_conditions: list[str] | None = None,
        execution_frequency: str | None = None,
        custom_interval_hours: int | None = None,
        material_change_flag: bool = False,
    ) -> dict[str, Any]:
        """Phase 04: Draft a versioned Strategic Action Plan awaiting mandatory Owner approval."""
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")
        if obj["status"] not in {
            "BOARD_MEETING_HELD",
            "BOARD_REVISION_REQUIRED",
            "AWAITING_OWNER_APPROVAL",
        }:
            raise GovernanceWorkflowError(
                f"Cannot draft action plan while objective status is '{obj['status']}'. Convene board meeting first."
            )

        if int(max_iterations) < 1:
            raise InputValidationError("max_iterations must be >= 1.")
        if int(time_limit_seconds) < 1:
            raise InputValidationError("time_limit_seconds must be >= 1.")
        if float(budget_limit_usd) <= 0:
            raise InputValidationError("budget_limit_usd must be > 0.")

        eff_freq = (execution_frequency or obj["execution_frequency"]).strip().lower()
        if eff_freq not in VALID_FREQUENCIES:
            raise InputValidationError(
                f"Invalid execution_frequency '{eff_freq}'. Expected one of {VALID_FREQUENCIES}."
            )
        if custom_interval_hours is not None and int(custom_interval_hours) < 1:
            raise InputValidationError("custom_interval_hours must be >= 1.")
        eff_custom_hours = _default_interval_for_frequency(
            eff_freq,
            custom_interval_hours
            if custom_interval_hours is not None
            else (obj.get("custom_interval_hours", 24) if eff_freq == obj["execution_frequency"] else None),
        )

        # Scan untrusted inputs in plan definitions
        self._scan_text_fields(
            {
                "deliverables": " | ".join(deliverables),
                "quality_standards": " | ".join(quality_standards),
                "acceptance_criteria": " | ".join(acceptance_criteria),
                "kpis": json.dumps(kpis, ensure_ascii=True),
            }
        )

        latest = self.store.get_latest_plan(objective_id)
        next_version = 1 if latest is None else latest["version"] + 1
        meeting = self.store.get_latest_board_meeting(objective_id, cycle_version=next_version)
        if meeting is None:
            meeting = self.store.get_latest_board_meeting(objective_id)
        if meeting is None:
            raise GovernanceWorkflowError("Board meeting record is required before drafting action plan.")

        risks = self.store.get_risks(objective_id)
        if not risks:
            self.store.upsert_risk(
                {
                    "objective_id": objective_id,
                    "risk_code": "RSK-OPS-01",
                    "title": "Unauthorized Execution or Scope Drift Beyond Approved Boundaries",
                    "category": "governance",
                    "owner_role": "CRO",
                    "likelihood": "low",
                    "impact": "high",
                    "severity_score": 4,
                    "status": "MITIGATING",
                    "mitigation_plan": (
                        "Enforce explicit human Owner approval gate, ExecutionLock, and bounded PDCA limits."
                    ),
                    "trigger_condition": "Execution attempted without current APPROVED plan version",
                }
            )
            risks = self.store.get_risks(objective_id)

        norm_kpis = []
        for item in kpis:
            norm_kpis.append(
                {
                    "name": self._normalize_text_en(str(item["name"]), "KPI metric"),
                    "target": str(item["target"]).strip(),
                    "unit": str(item.get("unit", "score")).strip(),
                }
            )

        approval_challenge = secrets.token_urlsafe(12)
        plan = {
            "objective_id": objective_id,
            "version": next_version,
            "status": "AWAITING_OWNER_APPROVAL",
            "objective_summary": obj["normalized_objective_en"],
            "approved_scope_proposal": obj["scope"],
            "deliverables": self._normalize_list_en(deliverables, "Deliverable"),
            "responsibilities": meeting["assigned_responsibilities"],
            "kpis": norm_kpis,
            "quality_standards": self._normalize_list_en(quality_standards, "Quality standard"),
            "acceptance_criteria": self._normalize_list_en(
                acceptance_criteria, "Acceptance criterion"
            ),
            "risk_register_summary": [
                {"risk_code": r["risk_code"], "title": r["title"], "severity": r["severity_score"]}
                for r in risks
            ],
            "resource_requirements": self._normalize_list_en(
                resource_requirements or obj["resources"], "Resource requirement"
            ),
            "execution_frequency": eff_freq,
            "custom_interval_hours": eff_custom_hours,
            "escalation_rules": self._normalize_list_en(
                escalation_rules
                or [
                    "Escalate immediately to Owner on security risk, limit breach, or unverified evidence.",
                    "Escalate scope or cadence modifications for renewed Owner approval before proceeding.",
                ],
                "Escalation rule",
            ),
            "max_iterations": int(max_iterations),
            "time_limit_seconds": int(time_limit_seconds),
            "resource_limit": redact_structure(
                resource_limit or {"max_files_modified": 25, "max_memory_mb": 512}
            ),
            "budget_limit_usd": float(budget_limit_usd),
            "stop_conditions": self._normalize_list_en(
                stop_conditions
                or [
                    "All KPIs pass with verified non-simulated evidence and zero OPEN findings.",
                    "Maximum iterations, time limit, or budget limit reached.",
                    "Owner issues STOP, PAUSE, CANCEL, or EMERGENCY_STOP.",
                ],
                "Stop condition",
            ),
            "material_change_flag": bool(material_change_flag),
            "approval_challenge_hash": sha256_text(approval_challenge),
            "created_at": utc_now_iso(),
        }
        self.store.save_action_plan(plan)
        self.store.update_objective_status(
            objective_id,
            "AWAITING_OWNER_APPROVAL",
            active_plan_version=next_version,
            actor="BOARD_GOVERNANCE",
            reason=f"Action Plan v{next_version} drafted and awaiting explicit Owner approval",
        )
        stored = self.store.get_plan_by_version(objective_id, next_version)
        assert stored is not None
        # Return transient challenge token in the authoring packet (never stored in plaintext in DB)
        stored_with_challenge = dict(stored)
        stored_with_challenge["approval_challenge"] = approval_challenge
        return stored_with_challenge

    # ------------------------------------------------------------------
    # Phase 05 — Mandatory Human Owner Approval Gate
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_human_actor_and_channel(owner_name: str, approval_channel: str) -> tuple[str, str]:
        clean_owner = redact_sensitive_text(owner_name.strip()) or "Owner"
        clean_channel = approval_channel.strip().lower() or "owner_interactive"
        owner_upper = clean_owner.upper()
        if (
            owner_upper in AI_IMPERSONATION_ACTORS
            or owner_upper.startswith(("AI_", "AGENT_", "SUBAGENT", "BOARD_", "EXECUTIVE_"))
        ):
            raise GovernanceAuthorizationError(
                f"Autonomous AI self-approval blocked: actor '{clean_owner}' represents an AI role, "
                "not the human Owner."
            )
        if clean_channel in BLOCKED_APPROVAL_CHANNELS:
            raise GovernanceAuthorizationError(
                f"Autonomous approval channel '{clean_channel}' is prohibited; explicit human Owner "
                "confirmation is required."
            )
        return clean_owner, clean_channel

    def record_owner_decision(
        self,
        *,
        objective_id: str,
        decision_input: str,
        owner_name: str = "Owner",
        rationale: str = "",
        amendments_requested: list[str] | None = None,
        approval_channel: str = "owner_interactive",
        owner_secret: str | None = None,
        approval_challenge: str | None = None,
        require_human_tty: bool = False,
    ) -> dict[str, Any]:
        """Phase 05: Record explicit authenticated human Owner decision; silence/AI/ambiguity rejected."""
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")

        plan = self.store.get_latest_plan(objective_id)
        if plan is None:
            raise GovernanceAuthorizationError(
                "No drafted Action Plan exists for Owner approval."
            )

        if obj["status"] in {"EMERGENCY_STOPPED", "CANCELLED"}:
            raise GovernanceAuthorizationError(
                f"Objective is {obj['status']}; create a new objective or formal recovery plan."
            )

        clean_owner, clean_channel = self._validate_human_actor_and_channel(
            owner_name, approval_channel
        )

        # Scan rationale/amendments for injection before normalization
        max_sev, scan_findings = self._scan_text_fields(
            {
                "decision_input": decision_input,
                "rationale": rationale,
                "amendments_requested": " | ".join(amendments_requested or []),
            }
        )
        if max_sev == "medium":
            self._record_medium_injection_risk(
                objective_id, f"Owner decision on plan v{plan['version']}", scan_findings
            )

        parsed = parse_governance_command(decision_input)
        if parsed.requires_clarification or parsed.command in {"UNKNOWN", "AMBIGUOUS"}:
            self.store.append_audit_event(
                objective_id=objective_id,
                event_type="OWNER_DECISION_CLARIFICATION_REQUIRED",
                actor=clean_owner,
                detail={
                    "reason": parsed.clarification_reason or "Ambiguous or silent input",
                    "source_language": parsed.language_profile.code,
                    "channel": clean_channel,
                },
            )
            raise GovernanceAuthorizationError(
                "Owner approval cannot proceed without an unambiguous explicit command: "
                f"{parsed.clarification_reason or 'silence or ambiguous response is NEVER treated as approval.'}"
            )

        cmd = parsed.command
        if cmd == "APPROVE":
            configured_secret = os.environ.get(OWNER_SECRET_ENV_VAR, "").strip()
            if configured_secret:
                provided = (owner_secret or "").strip()
                expected_msg = f"{objective_id}:{plan['version']}:APPROVE"
                valid_raw = bool(provided) and hmac.compare_digest(provided, configured_secret)
                valid_hmac = bool(provided) and verify_hmac_tag(
                    configured_secret, expected_msg, provided
                )
                if not (valid_raw or valid_hmac):
                    self.store.append_audit_event(
                        objective_id=objective_id,
                        event_type="OWNER_APPROVAL_AUTH_FAILED",
                        actor=clean_owner,
                        detail={"plan_version": plan["version"], "channel": clean_channel},
                    )
                    raise GovernanceAuthorizationError(
                        f"Owner secret verification failed or missing while {OWNER_SECRET_ENV_VAR} is enabled."
                    )

            require_challenge = os.environ.get(REQUIRE_CHALLENGE_ENV_VAR, "").strip() == "1"
            if approval_challenge is not None or require_challenge:
                chall_hash = plan.get("approval_challenge_hash", "")
                if not approval_challenge or sha256_text(approval_challenge.strip()) != chall_hash:
                    raise GovernanceAuthorizationError(
                        "Invalid or missing plan approval_challenge token."
                    )

            tty_enforced = require_human_tty or (
                os.environ.get(OWNER_TTY_ENV_VAR, "").strip() == "1"
            )
            if tty_enforced and not sys.stdin.isatty():
                raise GovernanceAuthorizationError(
                    f"Interactive human TTY session is required while {OWNER_TTY_ENV_VAR} or require_human_tty is enabled."
                )

        clean_rationale = self._normalize_text_en(
            rationale,
            f"Owner {cmd} recorded from {parsed.language_profile.code} input.",
        ) or f"Owner decision '{cmd}' recorded via channel '{clean_channel}'."
        clean_amendments = self._normalize_list_en(amendments_requested, "Owner amendment")

        decided_at = utc_now_iso()
        approval_id = self.store.record_approval(
            {
                "objective_id": objective_id,
                "plan_id": plan["id"],
                "plan_version": plan["version"],
                "decision": cmd,
                "owner_name": clean_owner,
                "approval_channel": clean_channel,
                "decision_source_language": parsed.language_profile.code,
                "rationale": clean_rationale,
                "amendments_requested": clean_amendments,
                "decided_at": decided_at,
            }
        )

        if cmd == "APPROVE":
            self.store.update_plan_status(plan["id"], "APPROVED")
            new_obj_status = "APPROVED"
        elif cmd == "REJECT":
            self.store.update_plan_status(plan["id"], "REJECTED")
            new_obj_status = "BOARD_REVISION_REQUIRED"
        elif cmd == "AMEND":
            self.store.update_plan_status(plan["id"], "AMENDMENT_REQUESTED")
            new_obj_status = "BOARD_REVISION_REQUIRED"
        elif cmd == "PAUSE":
            new_obj_status = "PAUSED"
        elif cmd == "CANCEL":
            self.store.update_plan_status(plan["id"], "CANCELLED")
            new_obj_status = "CANCELLED"
        elif cmd == "EMERGENCY_STOP":
            return self.emergency_stop(objective_id, reason=clean_rationale)
        elif cmd == "RESUME":
            if obj["status"] != "PAUSED":
                raise GovernanceWorkflowError("Can only resume an objective currently in PAUSED state.")
            new_obj_status = "APPROVED"
        else:
            raise GovernanceAuthorizationError(f"Unsupported governance command '{cmd}'.")

        self.store.update_objective_status(
            objective_id,
            new_obj_status,
            active_plan_version=plan["version"],
            actor=clean_owner,
            reason=f"Owner decision {cmd} on Action Plan v{plan['version']}",
        )
        return {
            "approval_id": approval_id,
            "decision": cmd,
            "approval_channel": clean_channel,
            "decision_source_language": parsed.language_profile.code,
            "plan_version": plan["version"],
            "new_objective_status": new_obj_status,
        }

    # ------------------------------------------------------------------
    # Operational Controls (Pause / Resume / Stop / Emergency Stop)
    # ------------------------------------------------------------------

    def pause_execution(self, objective_id: str, *, reason: str = "Paused by Owner") -> dict[str, Any]:
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")
        if obj["status"] in {"EMERGENCY_STOPPED", "STOPPED", "CANCELLED"}:
            raise GovernanceWorkflowError(f"Cannot pause objective in '{obj['status']}' state.")
        safe_reason = self._normalize_text_en(reason, "Paused by Owner")
        self.store.update_objective_status(
            objective_id, "PAUSED", actor="OWNER_CONTROL", reason=safe_reason
        )
        return {"objective_id": objective_id, "status": "PAUSED", "reason": safe_reason}

    def resume_execution(self, objective_id: str, *, reason: str = "Resumed by Owner") -> dict[str, Any]:
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")
        if obj["status"] != "PAUSED":
            raise GovernanceWorkflowError(
                f"Cannot resume objective in '{obj['status']}' state; must be PAUSED."
            )
        plan = self.store.get_plan_by_version(objective_id, obj["active_plan_version"])
        if plan is None or plan["status"] != "APPROVED":
            raise GovernanceAuthorizationError(
                "Cannot resume without an APPROVED active Action Plan."
            )
        safe_reason = self._normalize_text_en(reason, "Resumed by Owner")
        self.store.update_objective_status(
            objective_id, "APPROVED", actor="OWNER_CONTROL", reason=safe_reason
        )
        return {"objective_id": objective_id, "status": "APPROVED", "reason": safe_reason}

    def stop_execution(self, objective_id: str, *, reason: str = "Stopped by Owner") -> dict[str, Any]:
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")
        safe_reason = self._normalize_text_en(reason, "Stopped by Owner")
        self.store.update_objective_status(
            objective_id, "STOPPED", actor="OWNER_CONTROL", reason=safe_reason
        )
        return {"objective_id": objective_id, "status": "STOPPED", "reason": safe_reason}

    def emergency_stop(
        self, objective_id: str, *, reason: str = "Emergency stop triggered"
    ) -> dict[str, Any]:
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")
        safe_reason = self._normalize_text_en(reason, "Emergency stop triggered")
        self.store.update_objective_status(
            objective_id, "EMERGENCY_STOPPED", actor="EMERGENCY_STOP", reason=safe_reason
        )
        lock_file = self.locks_dir / f"{objective_id}.lock"
        if lock_file.exists():
            lock_file.unlink(missing_ok=True)
        return {"objective_id": objective_id, "status": "EMERGENCY_STOPPED", "reason": safe_reason}

    # ------------------------------------------------------------------
    # Measurement Loading & Artifact Checksum Verification
    # ------------------------------------------------------------------

    def _load_metrics_file(
        self, metrics_file: str | Path, iteration: int, obj: dict[str, Any], plan: dict[str, Any]
    ) -> dict[str, Any]:
        metrics_path = resolve_safe_path(self.workspace_root, metrics_file, allow_missing=False)
        raw_text = metrics_path.read_text(encoding="utf-8")
        self._scan_text_fields({"metrics_file": raw_text})
        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise InputValidationError(f"Invalid JSON in metrics file '{metrics_file}': {exc}") from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("kpi_results"), list):
            raise InputValidationError(
                "metrics_file JSON must be an object containing a non-empty 'kpi_results' list."
            )
        if not payload["kpi_results"]:
            raise InputValidationError("metrics_file 'kpi_results' cannot be empty.")

        rel_metrics = metrics_path.relative_to(self.workspace_root).as_posix()
        metrics_sha = sha256_file(metrics_path)
        ev_list = list(payload.get("evidence") or [])
        ev_list.insert(
            0,
            {
                "evidence_type": "measured_metrics_file",
                "description": (
                    f"Measured metrics artifact for cycle {iteration} ({rel_metrics}); "
                    f"object_ref={wrap_untrusted_data(rel_metrics, label='metrics_path')}"
                ),
                "artifact_path": rel_metrics,
                "checksum_sha256": metrics_sha,
                "verified": True,
                "metadata": {"objective_id": obj["id"], "plan_version": plan["version"]},
            },
        )
        payload["evidence"] = ev_list
        return payload

    def _verify_single_evidence(
        self, ev: dict[str, Any], *, effective_dry_run: bool
    ) -> dict[str, Any]:
        """Verify workspace artifact SHA-256 on disk when present; never falsely mark dry-runs verified."""
        artifact_raw = str(ev.get("artifact_path", "")).strip()
        supplied_sha = str(ev.get("checksum_sha256", "")).strip()
        claimed_verified = bool(ev.get("verified", False))
        desc = self._normalize_text_en(str(ev.get("description", "Execution evidence")), "Evidence")

        if effective_dry_run:
            return {
                "evidence_type": str(ev.get("evidence_type", "simulated_dry_run")),
                "description": f"[SIMULATED DRY-RUN] {desc}",
                "artifact_path": artifact_raw or "simulated://dry-run",
                "checksum_sha256": supplied_sha or "UNVERIFIED_SIMULATED",
                "verified": False,
                "metadata": {**(ev.get("metadata") or {}), "simulated": True},
            }

        actual_sha = supplied_sha
        verified = False
        if artifact_raw and not artifact_raw.startswith(("simulated://", "unverified://")):
            try:
                candidate = resolve_safe_path(self.workspace_root, artifact_raw, allow_missing=False)
                if candidate.is_file():
                    actual_sha = sha256_file(candidate)
                    if supplied_sha and supplied_sha not in {"UNVERIFIED", "NONE", ""}:
                        verified = hmac.compare_digest(actual_sha.lower(), supplied_sha.lower())
                    else:
                        verified = claimed_verified
                else:
                    verified = False
            except (SecurityViolationError, OSError):
                # Artifact outside workspace or unreadable cannot be checksum-verified by engine
                verified = False

        # Fallback: non-file measured verifier output explicitly attested inside Python callable
        if not artifact_raw and claimed_verified and supplied_sha and supplied_sha != "UNVERIFIED":
            verified = True

        if not actual_sha:
            actual_sha = "UNVERIFIED"

        return {
            "evidence_type": str(ev.get("evidence_type", "measured_execution")),
            "description": desc,
            "artifact_path": artifact_raw or "in-memory-measurement",
            "checksum_sha256": actual_sha,
            "verified": verified,
            "metadata": dict(ev.get("metadata") or {}),
        }

    # ------------------------------------------------------------------
    # Phase 06 — PDCA Continuous Quality Loop Execution
    # ------------------------------------------------------------------

    def execute_pdca_cycle(
        self,
        objective_id: str,
        *,
        dry_run: bool | None = None,
        kpi_evaluator: KPIEvaluator | None = None,
        metrics_file: str | Path | None = None,
        simulated_cost_usd: float = 0.05,
        simulated_duration_seconds: float = 0.25,
        simulate_interrupt_after_phase: str | None = None,
        material_change_requested: bool = False,
        material_change_reason: str = "",
        enforce_frequency: str | None = None,
        enforce_custom_hours: int | None = None,
    ) -> dict[str, Any]:
        """Execute a single gated PDCA cycle under Owner approval, lock, and budget/time limits."""
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")

        if obj["status"] in {"PAUSED", "EMERGENCY_STOPPED", "STOPPED", "CANCELLED"}:
            raise GovernanceAuthorizationError(
                f"Execution denied: objective status is '{obj['status']}'."
            )
        if obj["status"] == "COMPLETED":
            raise GovernanceAuthorizationError("Objective is already marked COMPLETED.")

        # Detect any unrecovered interrupted cycle before issuing new execution
        prior_cycles = self.store.get_cycles(objective_id)
        unfinished = [c for c in prior_cycles if c["status"] in UNFINISHED_CYCLE_STATUSES]
        if unfinished:
            raise GovernanceWorkflowError(
                f"Interrupted cycle detected ({unfinished[-1]['id']}, status={unfinished[-1]['status']}). "
                "Run recovery before scheduling another cycle."
            )

        if obj["status"] != "APPROVED":
            raise GovernanceAuthorizationError(
                f"Execution denied: explicit Owner approval is required (current status='{obj['status']}')."
            )
        if obj["read_only"]:
            raise GovernanceAuthorizationError(
                "Execution blocked: objective is configured in read-only assessment mode."
            )

        plan = self.store.get_plan_by_version(objective_id, obj["active_plan_version"])
        if plan is None or plan["status"] != "APPROVED":
            raise GovernanceAuthorizationError(
                "Execution denied: active Action Plan has no APPROVED status."
            )

        # Prevent silent recurrence drift from approved plan schedule (Correction 7)
        if enforce_frequency is not None and enforce_frequency.strip().lower() != plan["execution_frequency"]:
            raise GovernanceAuthorizationError(
                f"Recurrence drift blocked: approved frequency is '{plan['execution_frequency']}', "
                f"not '{enforce_frequency}'. Revise plan and obtain renewed Owner approval."
            )
        if (
            enforce_custom_hours is not None
            and int(enforce_custom_hours) != int(plan.get("custom_interval_hours", 24))
        ):
            raise GovernanceAuthorizationError(
                f"Recurrence drift blocked: approved interval is {plan.get('custom_interval_hours', 24)}h, "
                f"not {enforce_custom_hours}h."
            )

        effective_dry_run = bool(obj["dry_run"] if dry_run is None else dry_run)
        if not effective_dry_run and kpi_evaluator is None and metrics_file is None:
            raise GovernanceWorkflowError(
                "Real PDCA execution requires empirical measurements via --metrics-file or kpi_evaluator; "
                "fabricated PASS defaults are prohibited. Use --dry-run explicitly for an unverified simulation."
            )

        plan_cycles = [c for c in prior_cycles if c["plan_version"] == plan["version"]]
        next_iteration = (max((c["iteration_number"] for c in plan_cycles), default=0) + 1)
        if next_iteration > plan["max_iterations"]:
            raise GovernanceAuthorizationError(
                f"Maximum iterations ({plan['max_iterations']}) reached for Action Plan v{plan['version']}."
            )

        spent_so_far = sum(float(c["budget_spent_usd"]) for c in plan_cycles)
        if spent_so_far + float(simulated_cost_usd) > float(plan["budget_limit_usd"]):
            raise GovernanceLimitError(
                f"Budget limit exceeded: spent ${spent_so_far:.2f} + ${simulated_cost_usd:.2f} > "
                f"${plan['budget_limit_usd']:.2f}."
            )
        if float(simulated_duration_seconds) > float(plan["time_limit_seconds"]):
            raise GovernanceLimitError(
                f"Time limit exceeded: {simulated_duration_seconds:.2f}s > {plan['time_limit_seconds']}s."
            )

        # Validate metrics_file upfront if supplied before acquiring/writing cycle
        loaded_metrics: dict[str, Any] | None = None
        if metrics_file is not None:
            loaded_metrics = self._load_metrics_file(metrics_file, next_iteration, obj, plan)

        lock_file = self.locks_dir / f"{objective_id}.lock"
        run_id = f"run-v{plan['version']}-i{next_iteration}"
        lock = ExecutionLock(lock_file, objective_id, run_id)
        lock.acquire()

        leave_lock_for_interrupt_test = False
        cycle_id: str | None = None
        try:
            open_findings = [f for f in self.store.get_findings(objective_id) if f["status"] == "OPEN"]
            started_ts = utc_now_iso()
            plan_notes = {
                "reviewed_kpis": [k["name"] for k in plan["kpis"]],
                "open_findings_count": len(open_findings),
                "execution_mode": "SIMULATED_DRY_RUN" if effective_dry_run else "LIVE_MEASURED",
                "approved_frequency": f"{plan['execution_frequency']} ({plan.get('custom_interval_hours', 24)}h)",
            }

            cycle_id = self.store.create_cycle(
                {
                    "objective_id": objective_id,
                    "plan_id": plan["id"],
                    "plan_version": plan["version"],
                    "iteration_number": next_iteration,
                    "status": "RUNNING",
                    "dry_run": effective_dry_run,
                    "read_only": False,
                    "started_at": started_ts,
                    "budget_spent_usd": float(simulated_cost_usd),
                    "resource_usage": {"memory_mb": 24, "cpu_seconds": float(simulated_duration_seconds)},
                    "plan_notes": plan_notes,
                }
            )

            # Check simulated interruption at PLAN
            if simulate_interrupt_after_phase == "PLAN":
                leave_lock_for_interrupt_test = True
                self.store.update_cycle(cycle_id, {"status": "INTERRUPTED_AT_PLAN"})
                return self._cycle_by_id(objective_id, cycle_id)

            # ---- DO PHASE ----
            t0 = time.monotonic()
            if loaded_metrics is not None:
                eval_out = loaded_metrics
            elif kpi_evaluator is not None:
                eval_out = kpi_evaluator(next_iteration, obj, plan)
            else:
                # Explicitly dry-run without external measurement source -> purely simulated unverified trace
                eval_out = {
                    "actions_executed": [
                        f"Dry-run simulation walk-through of {len(plan['deliverables'])} deliverable(s); "
                        "no real KPI measurement executed."
                    ],
                    "evidence": [
                        {
                            "evidence_type": "simulated_dry_run",
                            "description": f"Unverified dry-run trace for cycle {next_iteration}",
                            "artifact_path": "simulated://dry-run",
                            "checksum_sha256": "UNVERIFIED_SIMULATED",
                            "verified": False,
                        }
                    ],
                    "kpi_results": [
                        {
                            "name": k["name"],
                            "target": str(k["target"]),
                            "actual": "SIMULATED_NOT_MEASURED",
                            "unit": str(k.get("unit", "score")),
                            "status": "SIMULATED_DRY_RUN",
                            "evidence_ref": f"simulated:v{plan['version']}:i{next_iteration}",
                        }
                        for k in plan["kpis"]
                    ],
                    "recommendations": [
                        "Provide real telemetry via --metrics-file or kpi_evaluator without --dry-run to validate KPIs."
                    ],
                }

            do_notes = {
                "actions_executed": self._normalize_list_en(
                    eval_out.get("actions_executed") or [f"Executed PDCA DO phase iteration {next_iteration}."],
                    "PDCA DO action",
                ),
                "dry_run": effective_dry_run,
            }
            self.store.update_cycle(cycle_id, {"do_notes": do_notes})

            if simulate_interrupt_after_phase == "DO":
                leave_lock_for_interrupt_test = True
                self.store.update_cycle(cycle_id, {"status": "INTERRUPTED_AT_DO"})
                return self._cycle_by_id(objective_id, cycle_id)

            # ---- CHECK PHASE ----
            raw_evidences = list(eval_out.get("evidence") or [])
            recorded_evidence: list[dict[str, Any]] = []
            for ev in raw_evidences:
                normalized_ev = self._verify_single_evidence(ev, effective_dry_run=effective_dry_run)
                ev_id = self.store.add_evidence(
                    {
                        "objective_id": objective_id,
                        "cycle_id": cycle_id,
                        **normalized_ev,
                    }
                )
                recorded_evidence.append({"id": ev_id, **normalized_ev})

            verified_evidences = [ev for ev in recorded_evidence if ev["verified"]]
            verified_ev_ref = (
                verified_evidences[0]["artifact_path"] if verified_evidences else "unverified"
            )
            verified_ev_sha = (
                verified_evidences[0]["checksum_sha256"] if verified_evidences else "UNVERIFIED"
            )

            raw_kpis = list(eval_out.get("kpi_results") or [])
            kpi_entries: list[dict[str, Any]] = []
            passed_count = 0
            failed_kpis: list[dict[str, Any]] = []
            unverified_pass = False

            for item in raw_kpis:
                kpi_name = self._normalize_text_en(str(item["name"]), "KPI metric")
                raw_status = str(item.get("status", "UNVERIFIED")).upper()
                if effective_dry_run:
                    if raw_status == "PASS":
                        effective_status = "SIMULATED_PASS"
                    elif raw_status == "FAIL":
                        effective_status = "SIMULATED_FAIL"
                    else:
                        effective_status = "SIMULATED_DRY_RUN"
                    ev_ref = str(
                        item.get("evidence_ref")
                        or f"simulated:v{plan['version']}:i{next_iteration}"
                    )
                else:
                    if raw_status not in {"PASS", "FAIL", "WARN"}:
                        raw_status = "FAIL"
                    # Real PASS requires verified evidence in this cycle!
                    if raw_status == "PASS" and not verified_evidences:
                        effective_status = "UNVERIFIED"
                        unverified_pass = True
                    else:
                        effective_status = raw_status
                    ev_ref = str(item.get("evidence_ref") or verified_ev_ref)

                if effective_status == "PASS":
                    passed_count += 1
                elif effective_status in {"FAIL", "UNVERIFIED"}:
                    failed_kpis.append({"name": kpi_name, "target": item["target"], "actual": item["actual"], "status": effective_status})

                kpi_entries.append(
                    {
                        "objective_id": objective_id,
                        "cycle_id": cycle_id,
                        "iteration_number": next_iteration,
                        "kpi_name": kpi_name,
                        "target_value": str(item["target"]),
                        "actual_value": str(item["actual"]),
                        "unit": str(item.get("unit", "score")),
                        "status": effective_status,
                        "evidence_ref": ev_ref,
                    }
                )

            if kpi_entries:
                self.store.record_kpis(kpi_entries)

            # Real finding creation and ONLY verified finding resolution (Correction 5)
            newly_resolved_findings: list[str] = []
            if not effective_dry_run:
                all_existing_findings = self.store.get_findings(objective_id)
                existing_open = [f for f in all_existing_findings if f["status"] == "OPEN"]
                open_by_kpi = {
                    (f.get("kpi_name") or "").lower(): f for f in existing_open if f.get("kpi_name")
                }
                seq_offset = len(all_existing_findings)
                for fk in failed_kpis:
                    if fk["name"].lower() not in open_by_kpi:
                        seq_offset += 1
                        self.store.add_finding(
                            {
                                "objective_id": objective_id,
                                "cycle_id": cycle_id,
                                "finding_code": f"FND-{next_iteration:02d}-{seq_offset:02d}",
                                "kpi_name": fk["name"],
                                "severity": "high",
                                "title": f"KPI '{fk['name']}' did not meet verified target ({fk['target']})",
                                "description": (
                                    f"Measured value '{fk['actual']}' status='{fk['status']}' "
                                    f"in cycle {next_iteration}."
                                ),
                                "acceptance_criterion_ref": fk["name"],
                                "status": "OPEN",
                                "evidence_summary": f"Observed in cycle {next_iteration} ({verified_ev_ref})",
                            }
                        )

                # Resolve OPEN findings ONLY when matching KPI passed with verified evidence!
                if verified_evidences:
                    for entry in kpi_entries:
                        if entry["status"] == "PASS":
                            resolved = self.store.resolve_open_findings_for_kpi(
                                objective_id=objective_id,
                                kpi_name=entry["kpi_name"],
                                resolved_cycle_id=cycle_id,
                                evidence_ref=verified_ev_ref,
                                evidence_checksum=verified_ev_sha,
                            )
                            newly_resolved_findings.extend(resolved)

            if simulate_interrupt_after_phase == "CHECK":
                leave_lock_for_interrupt_test = True
                self.store.update_cycle(cycle_id, {"status": "INTERRUPTED_AT_CHECK"})
                return self._cycle_by_id(objective_id, cycle_id)

            # ---- ACT PHASE ----
            total_kpis = len(kpi_entries)
            if effective_dry_run:
                pass_rate = 0.0
                all_kpis_pass = False
            else:
                pass_rate = round(passed_count / total_kpis, 4) if total_kpis else 0.0
                all_kpis_pass = total_kpis > 0 and passed_count == total_kpis and bool(verified_evidences)

            elapsed = round(max(float(simulated_duration_seconds), time.monotonic() - t0), 4)
            recommendations = self._normalize_list_en(
                eval_out.get("recommendations") or [],
                "Cycle recommendation",
            )
            remaining_open_findings = [
                f for f in self.store.get_findings(objective_id) if f["status"] == "OPEN"
            ]

            requires_renewed = bool(material_change_requested)
            escalation_triggered = False

            if effective_dry_run:
                cycle_status = "SIMULATED_DRY_RUN"
                summary_prefix = "[SIMULATED DRY-RUN - NOT VERIFIED LIVE EXECUTION] "
                next_obj_status = "AWAITING_OWNER_APPROVAL" if requires_renewed else "APPROVED"
                if not recommendations:
                    recommendations = [
                        "Re-run with dry_run=False and real telemetry (--metrics-file or kpi_evaluator) "
                        "to produce verifiable KPI evidence."
                    ]
                quality_assessment = (
                    f"Simulated dry-run completed ({total_kpis} simulated KPI entries). "
                    "Zero live verification asserted; objective remains APPROVED."
                )
            elif requires_renewed:
                cycle_status = "ESCALATED_FOR_APPROVAL"
                escalation_triggered = True
                summary_prefix = ""
                next_obj_status = "AWAITING_OWNER_APPROVAL"
                self.store.update_plan_status(plan["id"], "SUPERSEDED_REQUIRES_RENEWED_APPROVAL")
                quality_assessment = (
                    f"Material change requested: {self._normalize_text_en(material_change_reason, 'Scope/material change')}. "
                    "Execution paused for renewed board review and Owner sign-off."
                )
            elif all_kpis_pass and not remaining_open_findings:
                cycle_status = "COMPLETED"
                summary_prefix = ""
                next_obj_status = "COMPLETED"
                quality_assessment = (
                    f"All {total_kpis}/{total_kpis} KPIs PASSED with verified SHA-256 evidence "
                    f"({len(verified_evidences)} verified artifact(s); {len(newly_resolved_findings)} finding(s) resolved)."
                )
            elif all_kpis_pass and remaining_open_findings:
                cycle_status = "COMPLETED_OPEN_FINDINGS"
                summary_prefix = ""
                next_obj_status = "APPROVED"
                quality_assessment = (
                    f"KPIs passed ({passed_count}/{total_kpis}), but {len(remaining_open_findings)} "
                    "unrelated OPEN quality finding(s) remain unverified."
                )
            else:
                cycle_status = "COMPLETED_WITH_FINDINGS"
                summary_prefix = ""
                next_obj_status = "APPROVED"
                quality_assessment = (
                    f"Passed {passed_count}/{total_kpis} verified KPIs"
                    + (
                        "; missing verified evidence blocked PASS."
                        if unverified_pass
                        else "; corrective action queued for next iteration."
                    )
                )

            exec_summary = (
                f"{summary_prefix}Cycle {next_iteration} (plan v{plan['version']}) executed "
                f"under frequency='{plan['execution_frequency']}' ({plan.get('custom_interval_hours', 24)}h): "
                f"status={cycle_status}, pass_rate={pass_rate:.0%}, resolved_findings={newly_resolved_findings}."
            )
            check_notes = {
                "passed_kpis": passed_count,
                "total_kpis": total_kpis,
                "pass_rate": pass_rate,
                "verified_evidence_count": len(verified_evidences),
                "total_evidence_count": len(recorded_evidence),
                "resolved_finding_codes": newly_resolved_findings,
                "remaining_open_findings": len(remaining_open_findings),
                "simulated_dry_run": effective_dry_run,
            }
            act_notes = {
                "recommendations": recommendations,
                "escalation_triggered": escalation_triggered,
                "material_change_reason": self._normalize_text_en(material_change_reason, ""),
                "next_objective_status": next_obj_status,
            }
            next_cycle_plan = {
                "next_iteration": next_iteration + 1 if next_obj_status == "APPROVED" else None,
                "scheduled_frequency": plan["execution_frequency"],
                "custom_interval_hours": plan.get("custom_interval_hours", 24),
                "focus": recommendations[0] if recommendations else "Maintain approved quality standards.",
                "requires_renewed_approval": requires_renewed,
            }

            self.store.update_cycle(
                cycle_id,
                {
                    "status": cycle_status,
                    "ended_at": utc_now_iso(),
                    "duration_seconds": elapsed,
                    "check_notes": check_notes,
                    "act_notes": act_notes,
                    "execution_summary": exec_summary,
                    "quality_assessment": quality_assessment,
                    "performance_results": {
                        "pass_rate": pass_rate,
                        "passed_kpis": passed_count,
                        "total_kpis": total_kpis,
                        "verified_evidence": len(verified_evidences),
                        "dry_run": effective_dry_run,
                    },
                    "improvement_recommendations": recommendations,
                    "next_cycle_plan": next_cycle_plan,
                    "requires_renewed_approval": requires_renewed,
                    "escalation_triggered": escalation_triggered,
                },
            )
            self.store.append_audit_event(
                objective_id=objective_id,
                event_type="PDCA_CYCLE_FINISHED",
                actor="PDCA_RUNNER",
                detail={
                    "cycle_id": cycle_id,
                    "iteration_number": next_iteration,
                    "status": cycle_status,
                    "pass_rate": pass_rate,
                    "dry_run": effective_dry_run,
                    "verified_evidence_count": len(verified_evidences),
                },
            )
            if next_obj_status != obj["status"]:
                self.store.update_objective_status(
                    objective_id,
                    next_obj_status,
                    active_plan_version=plan["version"],
                    actor="PDCA_RUNNER",
                    reason=f"Cycle {next_iteration} finished with status={cycle_status}",
                )

            return {
                "objective_id": objective_id,
                "objective_status": next_obj_status,
                "cycle": self._cycle_by_id(objective_id, cycle_id),
                "kpi_results": kpi_entries,
                "evidence": recorded_evidence,
                "resolved_findings": newly_resolved_findings,
            }
        finally:
            if not leave_lock_for_interrupt_test:
                lock.release()

    def _cycle_by_id(self, objective_id: str, cycle_id: str) -> dict[str, Any]:
        for c in self.store.get_cycles(objective_id):
            if c["id"] == cycle_id:
                return c
        raise GovernanceWorkflowError(f"Cycle '{cycle_id}' not found.")

    # ------------------------------------------------------------------
    # Recovery & State Accessors
    # ------------------------------------------------------------------

    def recover_interrupted(self, objective_id: str) -> dict[str, Any]:
        """Recover interrupted PDCA cycles and clear stale execution locks safely."""
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")

        recovered_ids: list[str] = []
        for cycle in self.store.get_cycles(objective_id):
            if cycle["status"] in UNFINISHED_CYCLE_STATUSES:
                self.store.update_cycle(
                    cycle["id"],
                    {
                        "status": "RECOVERED",
                        "ended_at": utc_now_iso(),
                        "execution_summary": (
                            f"Recovered from interrupted state '{cycle['status']}' during operator recovery."
                        ),
                    },
                )
                recovered_ids.append(cycle["id"])

        lock_file = self.locks_dir / f"{objective_id}.lock"
        lock_cleared = False
        if lock_file.exists():
            lock_file.unlink(missing_ok=True)
            lock_cleared = True

        plan = self.store.get_plan_by_version(objective_id, obj["active_plan_version"])
        restored_status = obj["status"]
        if plan and plan["status"] == "APPROVED" and obj["status"] not in {"PAUSED", "STOPPED", "EMERGENCY_STOPPED", "CANCELLED"}:
            restored_status = "APPROVED"
            if restored_status != obj["status"]:
                self.store.update_objective_status(
                    objective_id,
                    restored_status,
                    actor="RECOVERY_MANAGER",
                    reason=f"Restored after recovering cycles {recovered_ids}",
                )

        self.store.append_audit_event(
            objective_id=objective_id,
            event_type="INTERRUPTION_RECOVERED",
            actor="RECOVERY_MANAGER",
            detail={"recovered_cycles": recovered_ids, "lock_cleared": lock_cleared},
        )
        return {
            "objective_id": objective_id,
            "recovered_cycles": recovered_ids,
            "lock_cleared": lock_cleared,
            "restored_status": restored_status,
        }

    def get_full_state(self, objective_id: str) -> dict[str, Any]:
        """Return complete persisted state and full historical lineage for an objective."""
        obj = self.store.get_objective(objective_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{objective_id}' not found.")

        all_assessments = self.store.get_all_assessments(objective_id)
        all_meetings = self.store.get_all_board_meetings(objective_id)
        all_plans = self.store.get_all_action_plans(objective_id)

        latest_cycle_version = max(
            (a["cycle_version"] for a in all_assessments),
            default=max(1, obj["active_plan_version"]),
        )
        latest_assessments = [a for a in all_assessments if a["cycle_version"] == latest_cycle_version]

        return {
            "objective": obj,
            "assessments": latest_assessments,
            "all_assessments": all_assessments,
            "latest_board_meeting": all_meetings[-1] if all_meetings else None,
            "all_board_meetings": all_meetings,
            "latest_action_plan": all_plans[-1] if all_plans else None,
            "all_action_plans": all_plans,
            "approvals": self.store.get_approvals(objective_id),
            "cycles": self.store.get_cycles(objective_id),
            "kpi_history": self.store.get_kpi_history(objective_id),
            "risk_register": self.store.get_risks(objective_id),
            "quality_findings": self.store.get_findings(objective_id),
            "evidence": self.store.get_evidence(objective_id),
            "audit_log": self.store.get_audit_log(objective_id),
        }


def en_or_default(items: list[str], fallback: str) -> list[str]:
    clean = [i.strip() for i in items if i and i.strip()]
    return clean if clean else [fallback]
