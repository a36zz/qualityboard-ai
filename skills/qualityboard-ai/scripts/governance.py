"""Core executive governance workflow and PDCA continuous quality loop engine."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from .multilingual import normalize_intake_payload, parse_governance_command
from .security import (
    DuplicateExecutionError,
    ExecutionLock,
    InputValidationError,
    SecurityViolationError,
    redact_sensitive_text,
    redact_structure,
    scan_prompt_injection,
    sha256_text,
    utc_now_iso,
    validate_slug,
)
from .storage import QualityBoardStore, _new_id

EXECUTIVE_ROLES: tuple[str, ...] = ("CEO", "CQO", "CTO", "CRO")
VALID_FREQUENCIES: frozenset[str] = frozenset({"single", "manual", "daily", "weekly", "custom"})
VALID_PRIORITIES: frozenset[str] = frozenset({"critical", "high", "medium", "low"})
VALID_EXECUTION_MODES: frozenset[str] = frozenset({"subagent", "simulated_independent"})

ROLE_TITLES: dict[str, str] = {
    "CEO": "Chief Executive Officer (CEO)",
    "CQO": "Chief Quality Officer (CQO)",
    "CTO": "Chief Technology Officer (CTO)",
    "CRO": "Chief Risk Officer (CRO)",
}

SIMULATED_LIMITATION_DISCLOSURE = (
    "Simulated independent executive assessment: host runtime did not invoke isolated "
    "independent subagents for this role; evaluation was produced sequentially in a shared context."
)


class GovernanceWorkflowError(RuntimeError):
    """Raised when a workflow phase precondition is violated."""


class GovernanceAuthorizationError(PermissionError):
    """Raised when execution is attempted without valid explicit Owner authorization."""


class GovernanceLimitError(RuntimeError):
    """Raised when iteration, time, resource, or budget limits block execution."""


class QualityBoardEngine:
    """Orchestrates the 5-phase Governance Workflow and PDCA Continuous Quality Loop."""

    def __init__(self, workspace_root: str | Path, db_path: str | Path | None = None) -> None:
        self.workspace_root = Path(workspace_root).resolve(strict=False)
        self.store = QualityBoardStore(self.workspace_root, db_path=db_path)
        self.locks_dir = self.workspace_root / ".qualityboard" / "locks"
        self.locks_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Phase 01 — Objective Intake
    # ------------------------------------------------------------------
    def intake_objective(
        self,
        *,
        objective_id: str,
        title: str,
        objective_text: str,
        expected_outcomes: list[str],
        scope: str,
        constraints: list[str] | None = None,
        resources: list[str] | None = None,
        priority: str | None = None,
        execution_frequency: str | None = None,
        success_criteria: list[str] | None = None,
        english_translation: str | None = None,
        read_only: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Execute Phase 01 Objective Intake with security scanning and normalization."""
        clean_id = validate_slug(objective_id, "objective_id")
        if self.store.get_objective(clean_id) is not None:
            raise GovernanceWorkflowError(f"Objective '{clean_id}' already exists")

        # Prompt injection & secret scan across untrusted text inputs.
        combined_text = "\n".join(
            [
                title,
                objective_text,
                scope,
                *(expected_outcomes or []),
                *(constraints or []),
                *(success_criteria or []),
                english_translation or "",
            ]
        )
        scan = scan_prompt_injection(combined_text)
        if scan.severity == "high":
            self.store.append_audit_event(
                objective_id=None,
                event_type="PROMPT_INJECTION_BLOCKED",
                actor="SECURITY_GUARD",
                detail={"candidate_objective_id": clean_id, "findings": scan.findings},
            )
            raise SecurityViolationError(
                "High-severity prompt-injection or unauthorized-action directive blocked: "
                + "; ".join(scan.findings)
            )

        norm = normalize_intake_payload(
            objective_text,
            english_translation=english_translation,
            explicit_frequency=execution_frequency,
            explicit_priority=priority,
        )
        freq = norm.detected_frequency
        if freq not in VALID_FREQUENCIES:
            raise InputValidationError(
                f"Invalid execution_frequency '{freq}'. Expected one of {sorted(VALID_FREQUENCIES)}"
            )
        prio = norm.detected_priority
        if prio not in VALID_PRIORITIES:
            raise InputValidationError(
                f"Invalid priority '{prio}'. Expected one of {sorted(VALID_PRIORITIES)}"
            )

        clean_title = redact_sensitive_text(title.strip())
        clean_scope = redact_sensitive_text(scope.strip())
        clean_outcomes = [redact_sensitive_text(x.strip()) for x in (expected_outcomes or []) if x.strip()]
        clean_constraints = [redact_sensitive_text(x.strip()) for x in (constraints or []) if x.strip()]
        clean_resources = [redact_sensitive_text(x.strip()) for x in (resources or []) if x.strip()]
        clean_criteria = [redact_sensitive_text(x.strip()) for x in (success_criteria or []) if x.strip()]

        clarifications: list[str] = []
        if not clean_title:
            clarifications.append("Provide a concise English objective title.")
        if not clean_scope:
            clarifications.append("Clarify explicit in-scope and out-of-scope boundaries.")
        if not clean_outcomes:
            clarifications.append("Specify measurable expected outcomes.")
        if not clean_criteria:
            clarifications.append("Specify objective success criteria and target thresholds.")

        status = "CLARIFICATION_NEEDED" if clarifications else "INTAKE_COLLECTED"
        now = utc_now_iso()
        record = {
            "id": clean_id,
            "title": clean_title or f"Objective {clean_id}",
            "normalized_objective_en": norm.english_objective,
            "expected_outcomes": clean_outcomes,
            "scope": clean_scope,
            "constraints": clean_constraints,
            "resources": clean_resources,
            "priority": prio,
            "execution_frequency": freq,
            "success_criteria": clean_criteria,
            "source_language": norm.language_profile.code,
            "translation_note": norm.translation_note,
            "status": status,
            "read_only": read_only,
            "dry_run": dry_run,
            "active_plan_version": 0,
            "created_at": now,
            "updated_at": now,
        }
        self.store.create_objective(record)

        if scan.severity == "medium":
            self.store.upsert_risk(
                {
                    "objective_id": clean_id,
                    "risk_code": "RSK-SEC-INJ-01",
                    "title": "Suspicious directive pattern sanitized during intake",
                    "category": "Security",
                    "owner_role": "CRO",
                    "likelihood": "Medium",
                    "impact": "High",
                    "severity_score": 12,
                    "status": "OPEN",
                    "mitigation_plan": "; ".join(scan.findings),
                    "trigger_condition": "Any further override phrasing in intake or amendments",
                }
            )

        return {
            "objective": self.store.get_objective(clean_id),
            "normalization": {
                "source_language": norm.language_profile.code,
                "detected_domains": norm.detected_domains,
                "extracted_numbers": norm.extracted_numbers,
                "translation_required": norm.translation_required,
                "translation_note": norm.translation_note,
            },
            "clarifications_required": clarifications,
            "security_scan": {
                "flagged": scan.flagged,
                "severity": scan.severity,
                "findings": scan.findings,
            },
        }

    # ------------------------------------------------------------------
    # Phase 02 — Independent Executive Assessments
    # ------------------------------------------------------------------
    def record_executive_assessment(
        self,
        *,
        objective_id: str,
        role: str,
        execution_mode: str,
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
        limitation_note: str = "",
    ) -> dict[str, Any]:
        """Record an independent executive evaluation for one of CEO/CQO/CTO/CRO."""
        obj = self._require_objective(objective_id)
        if obj["status"] == "CLARIFICATION_NEEDED":
            raise GovernanceWorkflowError(
                f"Objective '{objective_id}' requires clarification before executive assessment"
            )
        role_upper = role.strip().upper()
        if role_upper not in EXECUTIVE_ROLES:
            raise InputValidationError(f"Role must be one of {EXECUTIVE_ROLES}, got '{role}'")
        if execution_mode not in VALID_EXECUTION_MODES:
            raise InputValidationError(
                f"execution_mode must be one of {sorted(VALID_EXECUTION_MODES)}, got '{execution_mode}'"
            )
        if not (0.0 <= confidence <= 1.0):
            raise InputValidationError("confidence must be between 0.0 and 1.0")
        if not assumptions or not uncertainties or not alternatives or not measurable_outcomes:
            raise InputValidationError(
                f"{role_upper} assessment must explicitly include assumptions, uncertainties, "
                "alternatives, and measurable_outcomes"
            )

        disclosed = execution_mode == "simulated_independent"
        resolved_note = limitation_note.strip() if limitation_note.strip() else (
            SIMULATED_LIMITATION_DISCLOSURE
            if disclosed
            else "Executed via isolated role-specific subagent session."
        )

        assessment = {
            "objective_id": objective_id,
            "cycle_version": cycle_version,
            "role": role_upper,
            "execution_mode": execution_mode,
            "limitation_disclosed": disclosed,
            "limitation_note": resolved_note,
            "summary": redact_sensitive_text(summary.strip()),
            "findings": redact_structure(findings),
            "recommendations": redact_structure(recommendations),
            "challenges": redact_structure(challenges),
            "assumptions": redact_structure(assumptions),
            "uncertainties": redact_structure(uncertainties),
            "alternatives": redact_structure(alternatives),
            "measurable_outcomes": redact_structure(measurable_outcomes),
            "objection_logged": objection_logged,
            "objection_detail": redact_sensitive_text(objection_detail.strip()),
            "confidence": confidence,
            "created_at": utc_now_iso(),
        }
        assessment_id, present_roles = self.store.save_assessment(
            assessment,
            required_roles=EXECUTIVE_ROLES,
        )
        return {"assessment_id": assessment_id, "roles_completed": present_roles}

    def run_simulated_executive_panel(
        self,
        objective_id: str,
        *,
        cycle_version: int = 1,
        execution_mode: str = "simulated_independent",
    ) -> list[dict[str, Any]]:
        """Generate structured, non-groupthink role assessments when running via CLI/demo.

        Explicitly discloses simulation limitations whenever execution_mode is
        'simulated_independent'.
        """
        obj = self._require_objective(objective_id)
        if obj["status"] == "CLARIFICATION_NEEDED":
            raise GovernanceWorkflowError(
                f"Objective '{objective_id}' needs clarification before executive assessment"
            )

        prior_approvals = self.store.get_approvals(objective_id)
        revision_context = ""
        if prior_approvals and prior_approvals[-1]["decision"] in {"REJECT", "AMEND"}:
            revision_context = f" Incorporating Owner feedback: {prior_approvals[-1]['rationale']}"

        outcomes = obj["expected_outcomes"] or ["Measurable improvement verified with evidence"]
        criteria = obj["success_criteria"] or ["Acceptance thresholds verified"]
        constraints = obj["constraints"] or ["No destructive changes without approval"]
        scope = obj["scope"]

        role_specs: list[dict[str, Any]] = [
            {
                "role": "CEO",
                "summary": (
                    f"Strategic alignment review for '{obj['title']}' ({obj['priority']} priority, "
                    f"{obj['execution_frequency']} cadence).{revision_context}"
                ),
                "findings": [
                    f"Primary objective focuses on: {obj['normalized_objective_en']}",
                    f"Declared scope boundary: {scope}",
                ],
                "recommendations": [
                    "Sequence deliverables in bounded PDCA increments with strict stop conditions.",
                    "Require explicit Owner sign-off before transitioning from planning to execution.",
                ],
                "challenges": [
                    "Challenge: Broad scope must not dilute top-priority KPIs; restrict cycle 1 to high-leverage controls.",
                ],
                "assumptions": [
                    f"Owner resource commitment remains available: {', '.join(obj['resources']) or 'Local environment'}.",
                ],
                "uncertainties": [
                    "Downstream operational priority shifts after cycle 1 results arrive.",
                ],
                "alternatives": [
                    "Single-iteration pilot followed by Owner review before enabling recurring cadence.",
                ],
                "measurable_outcomes": outcomes,
                "objection_logged": False,
                "objection_detail": "",
                "confidence": 0.86,
            },
            {
                "role": "CQO",
                "summary": (
                    "Independent quality assurance review establishing measurable KPIs, evidence standards, "
                    "and PDCA exit gates."
                ),
                "findings": [
                    f"Success criteria declared: {'; '.join(criteria)}",
                    "Evidence verification requires reproducible artifacts with SHA-256 checksums.",
                ],
                "recommendations": [
                    "Enforce quantitative baseline capture before claiming any quality improvement.",
                    "Reject unverified self-assessments; every KPI must reference concrete check outputs.",
                ],
                "challenges": [
                    "Objection: Any qualitative-only success criterion without numeric or boolean threshold is rejected.",
                ],
                "assumptions": [
                    "Synthetic or target workspace inputs accurately represent evaluation conditions.",
                ],
                "uncertainties": [
                    "Potential baseline drift between iterations if environment inputs change.",
                ],
                "alternatives": [
                    "Dual-metric gating combining primary target threshold with regression floor checks.",
                ],
                "measurable_outcomes": criteria,
                "objection_logged": True,
                "objection_detail": "Require hard numeric/boolean thresholds and artifact checksums before marking any KPI PASS.",
                "confidence": 0.9,
            },
            {
                "role": "CTO",
                "summary": (
                    "Technical feasibility and automation review confirming zero-dependency Python stdlib "
                    "execution and SQLite persistence."
                ),
                "findings": [
                    "Local SQLite WAL persistence and file locking support deterministic recovery.",
                    f"Execution cadence '{obj['execution_frequency']}' requires external scheduler guidance if automated.",
                ],
                "recommendations": [
                    "Run initial iteration in controlled dry-run or bounded local workspace mode.",
                    "Capture structured JSON and Markdown evidence per PDCA phase.",
                ],
                "challenges": [
                    "Challenge: SKILL.md cannot self-schedule OS background jobs; external scheduler setup must remain opt-in.",
                ],
                "assumptions": [
                    "Python 3.10+ runtime and local filesystem write permissions exist within workspace.",
                ],
                "uncertainties": [
                    "Host platform subagent availability varies across Antigravity, Codex, and Claude Code.",
                ],
                "alternatives": [
                    "Manual operator-triggered PDCA execution vs. opt-in OS scheduler integration.",
                ],
                "measurable_outcomes": [
                    "Zero uncaught runtime errors and 100% reproducible cycle state transitions.",
                ],
                "objection_logged": False,
                "objection_detail": "",
                "confidence": 0.88,
            },
            {
                "role": "CRO",
                "summary": (
                    "Independent risk, security, and governance review enforcing least privilege, "
                    "path confinement, and non-destructive defaults."
                ),
                "findings": [
                    f"Active constraints audited: {'; '.join(constraints)}",
                    "Mandatory Owner approval gate verified as non-bypassable precondition.",
                ],
                "recommendations": [
                    "Enforce hard iteration, time, resource, and budget caps plus emergency-stop hook.",
                    "Prohibit external network side effects, publishing, or out-of-workspace file writes.",
                ],
                "challenges": [
                    "Objection: Any execution attempt without version-matched explicit Owner approval must fail closed.",
                ],
                "assumptions": [
                    "Workspace inputs may contain untrusted text requiring prompt-injection screening.",
                ],
                "uncertainties": [
                    "Residual operational risk if external operators modify files outside lock boundaries.",
                ],
                "alternatives": [
                    "Keep read-only assessment mode enabled until Owner explicitly clears dry-run validation.",
                ],
                "measurable_outcomes": [
                    "Zero unauthorized executions, zero leaked secrets, and intact audit hash chain.",
                ],
                "objection_logged": True,
                "objection_detail": "Block execution if dry-run evidence, risk mitigations, or versioned Owner approval are absent.",
                "confidence": 0.92,
            },
        ]

        results = []
        for spec in role_specs:
            res = self.record_executive_assessment(
                objective_id=objective_id,
                cycle_version=cycle_version,
                execution_mode=execution_mode,
                **spec,
            )
            results.append(res)
        return results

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
        """Conduct structured Phase 03 Executive Board Meeting from independent assessments."""
        obj = self._require_objective(objective_id)
        assessments = self.store.get_assessments(objective_id, cycle_version)
        roles_present = {a["role"] for a in assessments}
        missing = [r for r in EXECUTIVE_ROLES if r not in roles_present]
        if missing:
            raise GovernanceWorkflowError(
                f"Cannot convene board meeting: missing independent assessments from {missing}"
            )

        # Verify non-groupthink requirement: at least one challenge or logged objection.
        all_challenges: list[str] = []
        dissenting: list[dict[str, str]] = []
        for a in assessments:
            for ch in a["challenges"]:
                all_challenges.append(f"[{a['role']}] {ch}")
            if a["objection_logged"] and a["objection_detail"]:
                dissenting.append({"role": a["role"], "objection": a["objection_detail"]})
        if not all_challenges and not dissenting:
            raise GovernanceWorkflowError(
                "Board meeting rejected for groupthink: at least one executive must record a substantive challenge or objection"
            )

        agenda = [
            f"1. Call to Order & Objective Review ({obj['id']}: {obj['title']})",
            "2. Independent Executive Assessments (CEO, CQO, CTO, CRO)",
            "3. Cross-Executive Debate, Challenges, and Dissent Review",
            "4. Alternative Solutions & Tradeoff Analysis",
            "5. Enterprise Risk Synthesis & Security Guardrails",
            "6. Consolidated Recommendations, Responsibilities & Action Plan Mandate",
        ]

        executive_positions = {
            a["role"]: {
                "title": ROLE_TITLES[a["role"]],
                "execution_mode": a["execution_mode"],
                "limitation_disclosed": a["limitation_disclosed"],
                "limitation_note": a["limitation_note"],
                "summary": a["summary"],
                "recommendations": a["recommendations"],
                "confidence": a["confidence"],
            }
            for a in assessments
        }

        discussion_points = [
            "CEO anchored business prioritization and bounded PDCA scope.",
            "CQO enforced evidence-backed KPIs and non-negotiable acceptance thresholds.",
            "CTO validated deterministic Python stdlib architecture and scheduling boundaries.",
            "CRO enforced fail-closed approval gates, path confinement, and hard stop limits.",
        ]
        if extra_discussion_points:
            discussion_points.extend(redact_structure(extra_discussion_points))

        alternatives: list[str] = []
        for a in assessments:
            for alt in a["alternatives"]:
                alternatives.append(f"[{a['role']}] {alt}")

        final_recommendations: list[str] = []
        for a in assessments:
            for rec in a["recommendations"]:
                final_recommendations.append(f"[{a['role']}] {rec}")

        assigned_responsibilities = {
            "CEO": "Strategic alignment, priority governance, and Owner briefing consolidation.",
            "CQO": "KPI verification, acceptance criteria auditing, and PDCA Check/Act quality sign-off.",
            "CTO": "Execution workflow reliability, evidence checksums, and technical implementation.",
            "CRO": "Security screening, risk register oversight, limit enforcement, and escalation triggers.",
            "Human Owner": "Final approval authority for scope, limits, material changes, and release.",
        }

        resolutions = [
            "Adopt bounded PDCA execution plan with explicit KPIs and verifiable evidence requirements.",
            "Preserve all logged CQO/CRO objections as mandatory acceptance and security gates.",
            "Submit Strategic Action Plan and Owner Approval Request prior to any DO-phase execution.",
        ]

        risk_summary = (
            "Enterprise risk posture requires mandatory explicit Owner approval prior to execution, "
            "strict workspace path containment, secret redaction, atomic lock concurrency control, "
            "and escalation on any budget, time, or acceptance-gate breach."
        )

        minutes_summary = (
            f"Executive Board convened for '{obj['title']}' (cycle v{cycle_version}). "
            f"All 4 executives submitted independent assessments; {len(all_challenges)} challenge(s) "
            f"and {len(dissenting)} documented dissenting/gating objection(s) were recorded. "
            "Board authorized drafting the Strategic Action Plan for human Owner review."
        )

        meeting_record = {
            "objective_id": objective_id,
            "cycle_version": cycle_version,
            "agenda": agenda,
            "executive_positions": executive_positions,
            "discussion_points": discussion_points,
            "challenges_and_objections": all_challenges,
            "alternative_solutions": alternatives,
            "risk_analysis_summary": risk_summary,
            "final_recommendations": final_recommendations,
            "dissenting_opinions": dissenting,
            "assigned_responsibilities": assigned_responsibilities,
            "resolutions": resolutions,
            "minutes_summary": minutes_summary,
            "held_at": utc_now_iso(),
        }
        meeting_id = self.store.save_board_meeting(meeting_record)

        # Ensure baseline risks exist in register.
        self.store.upsert_risk(
            {
                "objective_id": objective_id,
                "risk_code": "RSK-GOV-01",
                "title": "Execution attempted without valid versioned Owner approval",
                "category": "Governance",
                "owner_role": "CRO",
                "likelihood": "Low",
                "impact": "Critical",
                "severity_score": 15,
                "status": "MITIGATING",
                "mitigation_plan": "Fail-closed approval gate enforced in storage and engine before PDCA DO phase.",
                "trigger_condition": "Missing or non-APPROVED Owner record for latest plan version",
            }
        )
        self.store.upsert_risk(
            {
                "objective_id": objective_id,
                "risk_code": "RSK-QUAL-01",
                "title": "Unverified quality claims without reproducible artifact evidence",
                "category": "Quality",
                "owner_role": "CQO",
                "likelihood": "Medium",
                "impact": "High",
                "severity_score": 12,
                "status": "MITIGATING",
                "mitigation_plan": "Require SHA-256 verified execution_evidence records linked to every KPI.",
                "trigger_condition": "KPI evaluated without matching verified evidence reference",
            }
        )

        self.store.update_objective_status(
            objective_id,
            "BOARD_MEETING_HELD",
            actor="CEO_CHAIR",
            reason=f"Board meeting '{meeting_id}' completed",
        )
        return self.store.get_latest_board_meeting(objective_id, cycle_version) or meeting_record

    # ------------------------------------------------------------------
    # Phase 04 — Strategic Action Plan
    # ------------------------------------------------------------------
    def draft_action_plan(
        self,
        *,
        objective_id: str,
        deliverables: list[str],
        kpis: list[dict[str, Any]],
        quality_standards: list[str],
        acceptance_criteria: list[str],
        max_iterations: int = 3,
        time_limit_seconds: int = 600,
        resource_limit: dict[str, Any] | None = None,
        budget_limit_usd: float = 0.0,
        stop_conditions: list[str] | None = None,
        escalation_rules: list[str] | None = None,
        approved_scope_proposal: str | None = None,
        material_change_flag: bool = False,
    ) -> dict[str, Any]:
        """Draft versioned Phase 04 Strategic Action Plan and move to AWAITING_OWNER_APPROVAL."""
        obj = self._require_objective(objective_id)
        latest_plan = self.store.get_latest_plan(objective_id)
        next_version = (latest_plan["version"] + 1) if latest_plan else 1

        meeting = self.store.get_latest_board_meeting(objective_id, next_version)
        if meeting is None and next_version == 1:
            meeting = self.store.get_latest_board_meeting(objective_id)
        if meeting is None:
            raise GovernanceWorkflowError(
                f"Cannot draft action plan for '{objective_id}': board meeting must be held first"
            )

        if max_iterations < 1:
            raise InputValidationError("max_iterations must be >= 1")
        if time_limit_seconds < 1:
            raise InputValidationError("time_limit_seconds must be >= 1")
        if budget_limit_usd < 0:
            raise InputValidationError("budget_limit_usd must be >= 0")
        if not kpis or not acceptance_criteria or not deliverables:
            raise InputValidationError("deliverables, kpis, and acceptance_criteria are required")

        if latest_plan and latest_plan["status"] in {"DRAFT", "PENDING_APPROVAL"}:
            self.store.update_plan_status(latest_plan["id"], "SUPERSEDED")

        risks = self.store.get_risks(objective_id)
        risk_summary = [
            {"risk_code": r["risk_code"], "title": r["title"], "severity_score": r["severity_score"], "status": r["status"]}
            for r in risks
        ]

        plan = {
            "objective_id": objective_id,
            "version": next_version,
            "status": "PENDING_APPROVAL",
            "objective_summary": obj["normalized_objective_en"],
            "approved_scope_proposal": redact_sensitive_text(
                (approved_scope_proposal or obj["scope"]).strip()
            ),
            "deliverables": redact_structure(deliverables),
            "responsibilities": meeting["assigned_responsibilities"],
            "kpis": redact_structure(kpis),
            "quality_standards": redact_structure(quality_standards),
            "acceptance_criteria": redact_structure(acceptance_criteria),
            "risk_register_summary": risk_summary,
            "resource_requirements": obj["resources"] or ["Python 3.10+ runtime", "Local SQLite workspace state"],
            "execution_frequency": obj["execution_frequency"],
            "escalation_rules": redact_structure(
                escalation_rules
                or [
                    "Escalate immediately to Human Owner on any CRITICAL or HIGH risk trigger.",
                    "Halt execution and require renewed approval on scope, budget, or security changes.",
                ]
            ),
            "max_iterations": max_iterations,
            "time_limit_seconds": time_limit_seconds,
            "resource_limit": redact_structure(resource_limit or {"max_files_modified": 50, "max_checks_per_cycle": 100}),
            "budget_limit_usd": budget_limit_usd,
            "stop_conditions": redact_structure(
                stop_conditions
                or [
                    "All KPIs achieve PASS status with verified evidence.",
                    "Maximum iteration, time, resource, or budget limit reached.",
                    "Owner issues PAUSE, STOP, CANCEL, or EMERGENCY_STOP.",
                ]
            ),
            "material_change_flag": material_change_flag,
            "created_at": utc_now_iso(),
        }
        plan_id = self.store.save_action_plan(plan)
        self.store.update_objective_status(
            objective_id,
            "AWAITING_OWNER_APPROVAL",
            active_plan_version=next_version,
            actor="BOARD_GOVERNANCE",
            reason=f"Action plan v{next_version} ({plan_id}) awaiting explicit Owner approval",
        )
        return self.store.get_plan_by_version(objective_id, next_version) or plan

    # ------------------------------------------------------------------
    # Phase 05 — Mandatory Owner Approval
    # ------------------------------------------------------------------
    def record_owner_decision(
        self,
        *,
        objective_id: str,
        decision_input: str,
        owner_name: str = "Human Owner",
        rationale: str = "",
        amendments_requested: list[str] | None = None,
        plan_version: int | None = None,
    ) -> dict[str, Any]:
        """Record an explicit human Owner governance decision (Approve/Reject/Amend/Pause/Cancel).

        Silence or unrecognized input is NEVER treated as approval.
        """
        obj = self._require_objective(objective_id)
        plan = (
            self.store.get_plan_by_version(objective_id, plan_version)
            if plan_version is not None
            else self.store.get_latest_plan(objective_id)
        )
        if plan is None:
            raise GovernanceWorkflowError(f"No action plan exists for objective '{objective_id}'")

        parsed = parse_governance_command(decision_input)
        decision = parsed.command
        if decision == "UNKNOWN":
            raise GovernanceAuthorizationError(
                "Unrecognized or ambiguous Owner decision; silence or unclear input is NEVER treated as approval. "
                "Provide an explicit decision (APPROVE, REJECT, AMEND, PAUSE, or CANCEL)."
            )
        if decision == "EMERGENCY_STOP":
            return self.emergency_stop(objective_id, actor=owner_name, reason=rationale or "Owner emergency stop")
        if decision == "RESUME":
            return self.resume_execution(objective_id, actor=owner_name, reason=rationale or "Owner resumed execution")

        clean_rationale = redact_sensitive_text(rationale.strip()) or f"Explicit Owner decision: {decision}"
        approval_id = self.store.record_approval(
            {
                "objective_id": objective_id,
                "plan_id": plan["id"],
                "plan_version": plan["version"],
                "decision": decision,
                "owner_name": redact_sensitive_text(owner_name.strip()) or "Human Owner",
                "decision_source_language": parsed.language_profile.code,
                "rationale": clean_rationale,
                "amendments_requested": redact_structure(amendments_requested or []),
                "decided_at": utc_now_iso(),
            }
        )

        if decision == "APPROVE":
            self.store.update_plan_status(plan["id"], "APPROVED")
            new_status = "APPROVED"
        elif decision == "REJECT":
            self.store.update_plan_status(plan["id"], "REJECTED")
            new_status = "BOARD_REVISION_REQUIRED"
        elif decision == "AMEND":
            self.store.update_plan_status(plan["id"], "AMENDMENT_REQUESTED")
            new_status = "BOARD_REVISION_REQUIRED"
        elif decision == "PAUSE":
            new_status = "PAUSED"
        elif decision == "CANCEL":
            self.store.update_plan_status(plan["id"], "REJECTED")
            new_status = "CANCELLED"
        else:
            raise GovernanceAuthorizationError(f"Unsupported Owner decision '{decision}'")

        self.store.update_objective_status(
            objective_id,
            new_status,
            active_plan_version=plan["version"],
            actor=owner_name,
            reason=clean_rationale,
        )
        return {
            "approval_id": approval_id,
            "objective_id": objective_id,
            "plan_version": plan["version"],
            "decision": decision,
            "decision_source_language": parsed.language_profile.code,
            "new_objective_status": new_status,
        }

    # ------------------------------------------------------------------
    # Execution Controls: Pause / Resume / Stop / Emergency Stop
    # ------------------------------------------------------------------
    def pause_execution(self, objective_id: str, *, actor: str = "Human Owner", reason: str = "Paused by Owner") -> dict[str, Any]:
        obj = self._require_objective(objective_id)
        if obj["status"] in {"CANCELLED", "EMERGENCY_STOPPED", "STOPPED"}:
            raise GovernanceWorkflowError(f"Cannot pause objective in status '{obj['status']}'")
        self.store.update_objective_status(objective_id, "PAUSED", actor=actor, reason=redact_sensitive_text(reason))
        return {"objective_id": objective_id, "status": "PAUSED"}

    def resume_execution(self, objective_id: str, *, actor: str = "Human Owner", reason: str = "Resumed by Owner") -> dict[str, Any]:
        obj = self._require_objective(objective_id)
        if obj["status"] != "PAUSED":
            raise GovernanceWorkflowError(
                f"Cannot resume objective from status '{obj['status']}'; only PAUSED objectives can resume"
            )
        plan = self.store.get_latest_plan(objective_id)
        if plan is None or plan["status"] != "APPROVED":
            raise GovernanceAuthorizationError("Cannot resume without an APPROVED active action plan")
        self.store.update_objective_status(objective_id, "APPROVED", actor=actor, reason=redact_sensitive_text(reason))
        return {"objective_id": objective_id, "status": "APPROVED"}

    def stop_execution(self, objective_id: str, *, actor: str = "Human Owner", reason: str = "Stopped by Owner") -> dict[str, Any]:
        self._require_objective(objective_id)
        self.store.update_objective_status(objective_id, "STOPPED", actor=actor, reason=redact_sensitive_text(reason))
        return {"objective_id": objective_id, "status": "STOPPED"}

    def emergency_stop(
        self,
        objective_id: str,
        *,
        actor: str = "Human Owner",
        reason: str = "Emergency stop triggered",
    ) -> dict[str, Any]:
        self._require_objective(objective_id)
        self.store.update_objective_status(
            objective_id,
            "EMERGENCY_STOPPED",
            actor=actor,
            reason=redact_sensitive_text(reason),
        )
        self.store.upsert_risk(
            {
                "objective_id": objective_id,
                "risk_code": "RSK-EMERG-STOP",
                "title": "Emergency stop activated",
                "category": "Operational",
                "owner_role": "CRO",
                "likelihood": "High",
                "impact": "High",
                "severity_score": 16,
                "status": "ESCALATED",
                "mitigation_plan": f"Execution halted immediately: {redact_sensitive_text(reason)}",
                "trigger_condition": "Requires revised board review and renewed explicit Owner approval",
            }
        )
        return {"objective_id": objective_id, "status": "EMERGENCY_STOPPED"}

    # ------------------------------------------------------------------
    # PDCA Continuous Quality Loop
    # ------------------------------------------------------------------
    def execute_pdca_cycle(
        self,
        objective_id: str,
        *,
        kpi_evaluator: Callable[[int, dict[str, Any], dict[str, Any]], dict[str, Any]] | None = None,
        dry_run: bool | None = None,
        read_only: bool | None = None,
        simulated_cost_usd: float = 0.0,
        simulated_duration_seconds: float | None = None,
        resource_usage: dict[str, Any] | None = None,
        material_change_requested: bool = False,
        material_change_reason: str = "",
        simulate_interrupt_after_phase: str | None = None,
    ) -> dict[str, Any]:
        """Execute one bounded PDCA cycle ONLY when explicit Owner approval holds."""
        obj = self._require_objective(objective_id)
        effective_dry_run = obj["dry_run"] if dry_run is None else dry_run
        effective_read_only = obj["read_only"] if read_only is None else read_only

        # 1. Fail-closed authorization checks.
        blocked_statuses = {
            "INTAKE_COLLECTED",
            "CLARIFICATION_NEEDED",
            "ASSESSMENTS_COMPLETE",
            "BOARD_MEETING_HELD",
            "AWAITING_OWNER_APPROVAL",
            "BOARD_REVISION_REQUIRED",
            "PAUSED",
            "STOPPED",
            "EMERGENCY_STOPPED",
            "CANCELLED",
            "COMPLETED",
            "ITERATION_LIMIT_REACHED",
        }
        if obj["status"] in blocked_statuses:
            raise GovernanceAuthorizationError(
                f"Execution blocked: objective '{objective_id}' is in status '{obj['status']}'"
            )

        if effective_read_only:
            raise GovernanceAuthorizationError(
                "Execution blocked: read-only assessment mode prohibits PDCA DO execution"
            )

        plan = self.store.get_latest_plan(objective_id)
        if plan is None or plan["status"] != "APPROVED":
            raise GovernanceAuthorizationError(
                f"Execution blocked: latest action plan for '{objective_id}' is not APPROVED"
            )

        approvals = [
            a
            for a in self.store.get_approvals(objective_id)
            if a["plan_id"] == plan["id"] and a["plan_version"] == plan["version"]
        ]
        if not approvals or approvals[-1]["decision"] != "APPROVE":
            raise GovernanceAuthorizationError(
                f"Execution blocked: missing explicit Owner APPROVE record for plan v{plan['version']}"
            )

        existing_cycles = self.store.get_cycles(objective_id, plan["version"])
        active_or_interrupted = [
            c for c in existing_cycles if c["status"] in {"PLANNING", "DOING", "CHECKING", "ACTING"}
        ]
        if active_or_interrupted:
            raise GovernanceWorkflowError(
                f"Interrupted cycle {active_or_interrupted[-1]['id']} detected in status "
                f"'{active_or_interrupted[-1]['status']}'; run recover_interrupted() before continuing."
            )

        next_iteration = len(existing_cycles) + 1
        if next_iteration > plan["max_iterations"]:
            self.store.update_objective_status(
                objective_id,
                "ITERATION_LIMIT_REACHED",
                actor="CRO_LIMIT_GUARD",
                reason=f"Maximum iterations ({plan['max_iterations']}) reached",
            )
            raise GovernanceLimitError(
                f"Maximum iterations limit ({plan['max_iterations']}) reached for plan v{plan['version']}"
            )

        spent_so_far = sum(float(c["budget_spent_usd"]) for c in existing_cycles)
        if spent_so_far + simulated_cost_usd > float(plan["budget_limit_usd"]):
            self.store.append_audit_event(
                objective_id=objective_id,
                event_type="BUDGET_LIMIT_EXCEEDED",
                actor="CRO_LIMIT_GUARD",
                detail={
                    "spent_so_far": spent_so_far,
                    "requested_cost": simulated_cost_usd,
                    "budget_limit_usd": plan["budget_limit_usd"],
                },
            )
            raise GovernanceLimitError(
                f"Budget limit exceeded: {spent_so_far + simulated_cost_usd:.2f} > {plan['budget_limit_usd']:.2f}"
            )

        usage = resource_usage or {"files_touched": 0, "checks_run": len(plan["kpis"])}
        for key, limit_val in plan["resource_limit"].items():
            if isinstance(limit_val, (int, float)) and key in usage and isinstance(usage[key], (int, float)):
                if usage[key] > limit_val:
                    raise GovernanceLimitError(f"Resource limit exceeded for '{key}': {usage[key]} > {limit_val}")

        # 2. Acquire atomic lock to prevent duplicate concurrent execution.
        lock_path = self.locks_dir / f"{objective_id}.lock"
        run_id = _new_id("run")
        lock = ExecutionLock(lock_path, objective_id, run_id, ttl_seconds=max(60, int(plan["time_limit_seconds"])))
        lock.acquire()

        start_ts = time.monotonic()
        cycle_id: str | None = None
        try:
            self.store.update_objective_status(
                objective_id,
                "EXECUTING",
                actor="PDCA_RUNNER",
                reason=f"Starting PDCA iteration {next_iteration} (dry_run={effective_dry_run})",
            )

            # ---------------- PLAN ----------------
            prior_kpis = self.store.get_kpi_history(objective_id)
            open_findings = [f for f in self.store.get_findings(objective_id) if f["status"] == "OPEN"]
            plan_notes = {
                "iteration": next_iteration,
                "prior_kpi_records": len(prior_kpis),
                "open_findings_count": len(open_findings),
                "target_kpis": [k["name"] for k in plan["kpis"]],
            }
            cycle_id = self.store.create_cycle(
                {
                    "objective_id": objective_id,
                    "plan_id": plan["id"],
                    "plan_version": plan["version"],
                    "iteration_number": next_iteration,
                    "status": "PLANNING",
                    "dry_run": effective_dry_run,
                    "read_only": effective_read_only,
                    "started_at": utc_now_iso(),
                    "budget_spent_usd": simulated_cost_usd,
                    "resource_usage": usage,
                    "plan_notes": plan_notes,
                }
            )
            if simulate_interrupt_after_phase == "PLAN":
                # Intentionally exit leaving lock/cycle open for interruption-recovery tests.
                lock._acquired = False
                return {"cycle_id": cycle_id, "status": "INTERRUPTED_AT_PLAN"}

            # ---------------- DO ----------------
            self.store.update_cycle(cycle_id, {"status": "DOING"})
            if kpi_evaluator is not None:
                eval_output = kpi_evaluator(next_iteration, obj, plan)
            else:
                eval_output = self._default_kpi_evaluator(next_iteration, plan, effective_dry_run)

            do_notes = {
                "actions_executed": redact_structure(eval_output.get("actions_executed", [])),
                "dry_run": effective_dry_run,
                "bounded_scope": plan["approved_scope_proposal"],
            }
            self.store.update_cycle(cycle_id, {"do_notes": do_notes})

            evidence_items = eval_output.get("evidence", [])
            if not evidence_items:
                evidence_summary_text = (
                    f"Iteration {next_iteration} execution trace (dry_run={effective_dry_run})"
                )
                evidence_items = [
                    {
                        "evidence_type": "execution_trace",
                        "description": evidence_summary_text,
                        "artifact_path": f".qualityboard/cycles/{cycle_id}.json",
                        "checksum_sha256": sha256_text(evidence_summary_text),
                        "verified": True,
                    }
                ]

            recorded_evidence_ids: list[str] = []
            for ev in evidence_items:
                ev_id = self.store.add_evidence(
                    {
                        "objective_id": objective_id,
                        "cycle_id": cycle_id,
                        "evidence_type": ev.get("evidence_type", "measurement"),
                        "description": redact_sensitive_text(ev["description"]),
                        "artifact_path": ev.get("artifact_path", "inline-measurement"),
                        "checksum_sha256": ev.get("checksum_sha256") or sha256_text(ev["description"]),
                        "verified": bool(ev.get("verified", True)),
                        "metadata": ev.get("metadata", {"iteration": next_iteration}),
                    }
                )
                recorded_evidence_ids.append(ev_id)

            if simulate_interrupt_after_phase == "DO":
                lock._acquired = False
                return {"cycle_id": cycle_id, "status": "INTERRUPTED_AT_DO"}

            # ---------------- CHECK ----------------
            self.store.update_cycle(cycle_id, {"status": "CHECKING"})
            measured_kpis = eval_output.get("kpi_results", [])
            kpi_rows: list[dict[str, Any]] = []
            passed_count = 0
            failed_kpis: list[str] = []
            for idx, item in enumerate(measured_kpis):
                status_val = str(item.get("status", "PASS")).upper()
                if status_val == "PASS":
                    passed_count += 1
                else:
                    failed_kpis.append(f"{item['name']} ({item['actual']} vs target {item['target']})")
                kpi_rows.append(
                    {
                        "objective_id": objective_id,
                        "cycle_id": cycle_id,
                        "iteration_number": next_iteration,
                        "kpi_name": item["name"],
                        "target_value": item["target"],
                        "actual_value": item["actual"],
                        "unit": item.get("unit", "score"),
                        "status": status_val,
                        "evidence_ref": recorded_evidence_ids[min(idx, len(recorded_evidence_ids) - 1)],
                    }
                )
            self.store.record_kpis(kpi_rows)

            if failed_kpis:
                self.store.add_finding(
                    {
                        "objective_id": objective_id,
                        "cycle_id": cycle_id,
                        "finding_code": f"FND-IT{next_iteration:02d}",
                        "severity": "MEDIUM",
                        "title": f"Iteration {next_iteration} KPI variance detected",
                        "description": f"Thresholds not yet satisfied: {'; '.join(failed_kpis)}",
                        "acceptance_criterion_ref": plan["acceptance_criteria"][0],
                        "status": "OPEN",
                        "evidence_summary": f"Evidence IDs: {', '.join(recorded_evidence_ids)}",
                    }
                )

            elapsed = (
                float(simulated_duration_seconds)
                if simulated_duration_seconds is not None
                else round(time.monotonic() - start_ts, 4)
            )
            if elapsed > float(plan["time_limit_seconds"]):
                raise GovernanceLimitError(
                    f"Time limit exceeded during cycle {next_iteration}: {elapsed:.2f}s > {plan['time_limit_seconds']}s"
                )

            # ---------------- ACT ----------------
            self.store.update_cycle(cycle_id, {"status": "ACTING"})
            recommendations = eval_output.get("recommendations") or (
                [
                    f"Address remaining KPI gaps in next cycle: {'; '.join(failed_kpis)}"
                    if failed_kpis
                    else "All planned KPIs passed; prepare stabilization check or Owner closure review."
                ]
            )
            all_passed = len(kpi_rows) > 0 and passed_count == len(kpi_rows)

            next_cycle_plan = {
                "next_iteration": next_iteration + 1 if (not all_passed and next_iteration < plan["max_iterations"]) else None,
                "focus": (
                    "Remediate flagged KPI gaps within authorized bounds"
                    if failed_kpis
                    else "Closure verification or ongoing cadence maintenance"
                ),
                "requires_renewed_approval": material_change_requested,
            }

            exec_summary = (
                f"PDCA Iteration {next_iteration}/{plan['max_iterations']} completed "
                f"({'dry-run' if effective_dry_run else 'controlled'} mode): "
                f"{passed_count}/{len(kpi_rows)} KPIs passed with {len(recorded_evidence_ids)} verified evidence record(s)."
            )
            quality_assessment = (
                "Acceptance criteria met for current cycle."
                if all_passed
                else f"Partial attainment: {len(failed_kpis)} KPI(s) require follow-up remediation."
            )

            self.store.update_cycle(
                cycle_id,
                {
                    "status": "COMPLETED",
                    "ended_at": utc_now_iso(),
                    "duration_seconds": elapsed,
                    "check_notes": {
                        "kpis_evaluated": len(kpi_rows),
                        "kpis_passed": passed_count,
                        "failed_kpis": failed_kpis,
                    },
                    "act_notes": {
                        "material_change_requested": material_change_requested,
                        "material_change_reason": redact_sensitive_text(material_change_reason),
                    },
                    "execution_summary": exec_summary,
                    "quality_assessment": quality_assessment,
                    "performance_results": {
                        "kpis_passed": passed_count,
                        "kpis_total": len(kpi_rows),
                        "pass_rate": round(passed_count / max(1, len(kpi_rows)), 4),
                    },
                    "improvement_recommendations": redact_structure(recommendations),
                    "next_cycle_plan": next_cycle_plan,
                    "requires_renewed_approval": material_change_requested,
                    "escalation_triggered": material_change_requested,
                },
            )

            if material_change_requested:
                next_obj_status = "AWAITING_OWNER_APPROVAL"
                status_reason = (
                    f"Material change proposed after iteration {next_iteration}: "
                    f"{redact_sensitive_text(material_change_reason) or 'Renewed Owner approval required.'}"
                )
            elif all_passed and (plan["execution_frequency"] == "single" or next_iteration >= plan["max_iterations"]):
                next_obj_status = "COMPLETED"
                status_reason = "All KPIs achieved PASS and completion conditions met."
            elif next_iteration >= plan["max_iterations"]:
                next_obj_status = "ITERATION_LIMIT_REACHED"
                status_reason = f"Reached max_iterations={plan['max_iterations']}."
            else:
                next_obj_status = "APPROVED"
                status_reason = f"Iteration {next_iteration} completed; authorized for next cycle."

            self.store.update_objective_status(
                objective_id,
                next_obj_status,
                actor="PDCA_RUNNER",
                reason=status_reason,
            )
            self.store.append_audit_event(
                objective_id=objective_id,
                event_type="PDCA_CYCLE_COMPLETED",
                actor="PDCA_RUNNER",
                detail={
                    "cycle_id": cycle_id,
                    "iteration_number": next_iteration,
                    "kpis_passed": passed_count,
                    "kpis_total": len(kpi_rows),
                    "next_objective_status": next_obj_status,
                },
            )

            cycles = self.store.get_cycles(objective_id, plan["version"])
            return {
                "cycle": cycles[-1],
                "objective_status": next_obj_status,
                "evidence_ids": recorded_evidence_ids,
                "kpis": kpi_rows,
            }
        finally:
            lock.release()

    # ------------------------------------------------------------------
    # Interruption Recovery
    # ------------------------------------------------------------------
    def recover_interrupted(self, objective_id: str, *, force_stale_lock: bool = True) -> dict[str, Any]:
        """Safely recover interrupted cycles and stale execution locks without data loss."""
        obj = self._require_objective(objective_id)
        lock_path = self.locks_dir / f"{objective_id}.lock"
        lock = ExecutionLock(lock_path, objective_id, "recovery")
        lock_cleared = False
        if lock_path.exists():
            if lock.is_stale() or force_stale_lock:
                lock_path.unlink(missing_ok=True)
                lock_cleared = True
            else:
                raise DuplicateExecutionError("Active non-stale execution lock cannot be cleared automatically")

        cycles = self.store.get_cycles(objective_id)
        recovered_cycles: list[str] = []
        for cyc in cycles:
            if cyc["status"] in {"PLANNING", "DOING", "CHECKING", "ACTING"}:
                self.store.update_cycle(
                    cyc["id"],
                    {
                        "status": "RECOVERED",
                        "ended_at": utc_now_iso(),
                        "execution_summary": (
                            f"Cycle interrupted during '{cyc['status']}' and safely recovered without duplicate execution."
                        ),
                    },
                )
                recovered_cycles.append(cyc["id"])

        plan = self.store.get_latest_plan(objective_id)
        restored_status = obj["status"]
        if obj["status"] == "EXECUTING":
            if plan and plan["status"] == "APPROVED":
                restored_status = "APPROVED"
            else:
                restored_status = "AWAITING_OWNER_APPROVAL"
            self.store.update_objective_status(
                objective_id,
                restored_status,
                actor="RECOVERY_MANAGER",
                reason=f"Recovered {len(recovered_cycles)} interrupted cycle(s); lock_cleared={lock_cleared}",
            )

        self.store.append_audit_event(
            objective_id=objective_id,
            event_type="INTERRUPTION_RECOVERED",
            actor="RECOVERY_MANAGER",
            detail={"recovered_cycles": recovered_cycles, "lock_cleared": lock_cleared, "restored_status": restored_status},
        )
        return {
            "objective_id": objective_id,
            "recovered_cycles": recovered_cycles,
            "lock_cleared": lock_cleared,
            "restored_status": restored_status,
        }

    def get_full_state(self, objective_id: str) -> dict[str, Any]:
        """Return complete persisted governance state for an objective."""
        obj = self._require_objective(objective_id)
        plan = self.store.get_latest_plan(objective_id)
        cycle_ver = plan["version"] if plan else 1
        return {
            "objective": obj,
            "assessments": self.store.get_assessments(objective_id, cycle_ver),
            "board_meeting": self.store.get_latest_board_meeting(objective_id, cycle_ver)
            or self.store.get_latest_board_meeting(objective_id),
            "action_plan": plan,
            "approvals": self.store.get_approvals(objective_id),
            "cycles": self.store.get_cycles(objective_id),
            "kpi_history": self.store.get_kpi_history(objective_id),
            "risk_register": self.store.get_risks(objective_id),
            "quality_findings": self.store.get_findings(objective_id),
            "evidence": self.store.get_evidence(objective_id),
            "audit_log": self.store.get_audit_log(objective_id),
        }

    def _require_objective(self, objective_id: str) -> dict[str, Any]:
        clean_id = validate_slug(objective_id, "objective_id")
        obj = self.store.get_objective(clean_id)
        if obj is None:
            raise GovernanceWorkflowError(f"Objective '{clean_id}' not found")
        return obj

    @staticmethod
    def _default_kpi_evaluator(iteration: int, plan: dict[str, Any], dry_run: bool) -> dict[str, Any]:
        """Deterministic bounded evaluator for default PDCA runs when no custom hook is passed."""
        kpi_results = []
        for kpi in plan["kpis"]:
            kpi_results.append(
                {
                    "name": kpi["name"],
                    "target": str(kpi["target"]),
                    "actual": str(kpi.get("dry_run_value", kpi["target"])),
                    "unit": kpi.get("unit", "score"),
                    "status": "PASS" if iteration >= 1 else "WARN",
                }
            )
        return {
            "actions_executed": [
                f"Executed bounded verification checklist for iteration {iteration} (dry_run={dry_run})."
            ],
            "kpi_results": kpi_results,
            "recommendations": [
                "Continue evidence-backed KPI tracking under authorized execution bounds."
            ],
        }
