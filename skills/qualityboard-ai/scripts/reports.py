"""English-only Markdown report renderer backed by persisted SQLite governance state."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .governance import QualityBoardEngine
from .security import (
    InputValidationError,
    find_arabic_script_issues,
    redact_sensitive_text,
    is_protected_workspace_path,
    resolve_safe_path,
    utc_now_iso,
)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "assets" / "templates"

REPORT_TYPES: tuple[str, ...] = (
    "board-meeting-minutes",
    "strategic-action-plan",
    "owner-approval-request",
    "daily-quality-report",
    "weekly-executive-report",
    "quality-audit-report",
    "risk-register",
    "kpi-scorecard",
    "continuous-improvement-report",
    "final-completion-report",
)


def _fmt_bullets(items: list[str], empty_msg: str = "None recorded.") -> str:
    clean = [f"- {redact_sensitive_text(str(item))}" for item in items if str(item).strip()]
    return "\n".join(clean) if clean else f"- {empty_msg}"


def _fmt_dict_bullets(mapping: dict[str, Any], empty_msg: str = "None assigned.") -> str:
    if not mapping:
        return f"- {empty_msg}"
    lines = []
    for k, v in mapping.items():
        if isinstance(v, dict):
            summary = v.get("summary") or str(v)
            lines.append(
                f"- **{k}** ({v.get('execution_mode', 'role')} | conf={v.get('confidence', 'n/a')}): "
                f"{redact_sensitive_text(str(summary))}"
            )
        else:
            lines.append(f"- **{k}:** {redact_sensitive_text(str(v))}")
    return "\n".join(lines)


def _fmt_all_assessments_history(all_assessments: list[dict[str, Any]]) -> str:
    if not all_assessments:
        return "- No executive assessments recorded."
    grouped: dict[int, list[dict[str, Any]]] = {}
    for item in all_assessments:
        grouped.setdefault(int(item["cycle_version"]), []).append(item)

    sections: list[str] = []
    for ver in sorted(grouped):
        sections.append(f"### Cycle Version v{ver}")
        for a in grouped[ver]:
            mode_tag = f"{a['execution_mode']} (limitation_disclosed={a['limitation_disclosed']})"
            objection_txt = (
                f" | OBJECTION: {a['objection_detail']}" if a.get("objection_logged") else ""
            )
            challenges_txt = "; ".join(a.get("challenges") or []) or "None"
            sections.append(
                f"- **{a['role']}** [{mode_tag}, conf={a['confidence']:.2f}]: "
                f"{a['summary']} | Challenges: {challenges_txt}{objection_txt}"
            )
    return "\n".join(sections)


def _fmt_board_meetings_history(all_meetings: list[dict[str, Any]]) -> str:
    if not all_meetings:
        return "- No executive board meetings recorded."
    lines: list[str] = []
    for m in all_meetings:
        dissent = "; ".join(m.get("dissenting_opinions") or [])
        lines.append(
            f"- **Board Meeting v{m['cycle_version']}** (`{m['held_at']}`): "
            f"{m['minutes_summary']} Dissent/Conditions: {dissent}"
        )
    return "\n".join(lines)


def _fmt_plan_versions_table(all_plans: list[dict[str, Any]]) -> str:
    if not all_plans:
        return "| - | No plans drafted | - | - | - | - |"
    rows: list[str] = []
    for p in all_plans:
        freq_lbl = f"{p['execution_frequency']} ({p.get('custom_interval_hours', 24)}h)"
        limits_lbl = (
            f"max_iter={p['max_iterations']}, time={p['time_limit_seconds']}s, "
            f"budget=${p['budget_limit_usd']:.2f}"
        )
        mat = "Yes" if p.get("material_change_flag") else "No"
        rows.append(
            f"| v{p['version']} | {p['status']} | {freq_lbl} | {len(p['deliverables'])} deliverable(s) | "
            f"{limits_lbl} | {mat} | {p['created_at']} |"
        )
    return "\n".join(rows)


def _evidence_notice(evidence: list[dict[str, Any]], cycle_id: str) -> str:
    matching = [e for e in evidence if e.get("cycle_id") == cycle_id]
    if not matching:
        return "unverified"
    verified = [e for e in matching if e.get("verified")]
    if verified:
        e = verified[0]
        return f"VERIFIED ({e['artifact_path']} sha256={e['checksum_sha256'][:12]}...)"
    return f"UNVERIFIED/SIMULATED ({matching[0]['artifact_path']})"


def generate_report(
    engine: QualityBoardEngine,
    objective_id: str,
    report_type: str,
    *,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Render an English-only Markdown report directly from verified SQLite state."""
    if report_type not in REPORT_TYPES:
        raise InputValidationError(
            f"Unknown report type '{report_type}'. Expected one of {REPORT_TYPES}."
        )

    state = engine.get_full_state(objective_id)
    obj = state["objective"]
    plan = state["latest_action_plan"] or {}
    meeting = state["latest_board_meeting"] or {}
    all_assessments = state.get("all_assessments") or state.get("assessments") or []
    all_meetings = state.get("all_board_meetings") or ([] if not meeting else [meeting])
    all_plans = state.get("all_action_plans") or ([] if not plan else [plan])
    cycles = state["cycles"]
    kpis = state["kpi_history"]
    risks = state["risk_register"]
    findings = state["quality_findings"]
    approvals = state["approvals"]
    evidence = state["evidence"]
    audit_ok, audit_errors = engine.store.verify_audit_chain()

    latest_cycle = cycles[-1] if cycles else {}
    latest_approval = approvals[-1] if approvals else {}

    plan_kpi_rows = (
        "\n".join(
            f"| {k['name']} | {k.get('operator', '==')} {k['target']} | {k['unit']} |"
            for k in (plan.get("kpis") or [])
        )
        or "| - | No KPIs defined | - |"
    )

    risk_rows = (
        "\n".join(
            f"| {r['risk_code']} | {r['title']} | {r['owner_role']} | {r['likelihood']} | "
            f"{r['impact']} | {r['severity_score']} | {r['status']} | {r['mitigation_plan']} |"
            for r in risks
        )
        or "| - | No risks recorded | - | - | - | - | - | - |"
    )

    finding_rows = (
        "\n".join(
            f"| {f['finding_code']} | {f['severity']} | {f['title']} | {f['status']} | "
            f"{f['evidence_summary']}"
            + (
                f" (resolved_cycle={f['resolved_cycle_id']}, ref={f['resolution_evidence_ref']})"
                if f.get("resolved_cycle_id")
                else ""
            )
            + " |"
            for f in findings
        )
        or "| - | - | No open quality findings | NONE | Verified clean |"
    )

    kpi_rows = (
        "\n".join(
            f"| {k['iteration_number']} | {k['kpi_name']} | {k['target_value']} | "
            f"{k['actual_value']} | {k['unit']} | {k['status']} | {k['evidence_ref']} |"
            for k in kpis
        )
        or "| - | No KPI measurements recorded yet | - | - | - | - | - |"
    )

    cycle_rows = (
        "\n".join(
            f"| v{c['plan_version']}.i{c['iteration_number']} | {c['status']} | "
            f"{'SIMULATED DRY-RUN' if c['dry_run'] else 'LIVE_MEASURED'} | "
            f"{c['duration_seconds']:.2f}s | ${c['budget_spent_usd']:.2f} | "
            f"{c['execution_summary']} ({_evidence_notice(evidence, c['id'])}) |"
            for c in cycles
        )
        or "| - | NOT_EXECUTED | - | 0.00s | $0.00 | No PDCA iterations executed yet |"
    )

    approval_lines = [
        f"- **Plan v{a['plan_version']}** — `{a['decision']}` by **{a['owner_name']}** "
        f"[channel=`{a.get('approval_channel', 'owner_verified')}`, lang=`{a['decision_source_language']}`] "
        f"at `{a['decided_at']}` — {a['rationale']}"
        + (f" (Amendments: {'; '.join(a['amendments_requested'])})" if a["amendments_requested"] else "")
        for a in approvals
    ]

    evidence_rows = (
        "\n".join(
            f"- `{e['id']}` (cycle=`{e.get('cycle_id') or '-'}`) [{e['evidence_type']} | "
            f"**{'VERIFIED' if e['verified'] else 'UNVERIFIED_SIMULATED'}**]: "
            f"{e['description']} (`{e['artifact_path']}`, sha256=`{e['checksum_sha256'][:16]}...`)"
            for e in evidence
        )
        or "- No execution evidence recorded yet."
    )

    eff_freq = plan.get("execution_frequency") or obj["execution_frequency"]
    eff_hours = plan.get("custom_interval_hours") or obj.get("custom_interval_hours", 24)
    freq_display = f"{eff_freq} (every {eff_hours}h)"

    ctx = {
        "GENERATED_AT": utc_now_iso(),
        "OBJECTIVE_ID": obj["id"],
        "OBJECTIVE_TITLE": obj["title"],
        "OBJECTIVE_STATUS": obj["status"],
        "OBJECTIVE_SUMMARY": obj["normalized_objective_en"],
        "SCOPE": plan.get("approved_scope_proposal") or obj["scope"],
        "PRIORITY": obj["priority"],
        "FREQUENCY": freq_display,
        "CUSTOM_INTERVAL_HOURS": str(eff_hours),
        "SOURCE_LANGUAGE": obj["source_language"],
        "TRANSLATION_NOTE": obj["translation_note"],
        "PLAN_VERSION": f"v{plan.get('version', 0)}" if plan else "N/A",
        "PLAN_STATUS": plan.get("status", "NOT_DRAFTED"),
        "MAX_ITERATIONS": str(plan.get("max_iterations", "N/A")),
        "TIME_LIMIT_SECONDS": str(plan.get("time_limit_seconds", "N/A")),
        "BUDGET_LIMIT_USD": f"{plan.get('budget_limit_usd', 0.0):.2f}",
        "DELIVERABLES": _fmt_bullets(plan.get("deliverables", obj["expected_outcomes"])),
        "ACCEPTANCE_CRITERIA": _fmt_bullets(plan.get("acceptance_criteria", obj["success_criteria"])),
        "QUALITY_STANDARDS": _fmt_bullets(plan.get("quality_standards", ["Evidence-based quality verification"])),
        "RESOURCE_REQUIREMENTS": _fmt_bullets(plan.get("resource_requirements", obj["resources"])),
        "ESCALATION_RULES": _fmt_bullets(plan.get("escalation_rules", [])),
        "STOP_CONDITIONS": _fmt_bullets(plan.get("stop_conditions", [])),
        "RESPONSIBILITIES": _fmt_dict_bullets(plan.get("responsibilities") or meeting.get("assigned_responsibilities", {})),
        "PLAN_KPI_ROWS": plan_kpi_rows,
        "AGENDA": _fmt_bullets(meeting.get("agenda", [])),
        "EXECUTIVE_POSITIONS": _fmt_dict_bullets(meeting.get("executive_positions", {})),
        "DISCUSSION_POINTS": _fmt_bullets(meeting.get("discussion_points", [])),
        "CHALLENGES_AND_OBJECTIONS": _fmt_bullets(meeting.get("challenges_and_objections", [])),
        "ALTERNATIVE_SOLUTIONS": _fmt_bullets(meeting.get("alternative_solutions", [])),
        "RISK_ANALYSIS_SUMMARY": meeting.get("risk_analysis_summary", "Risk assessment pending board meeting."),
        "FINAL_RECOMMENDATIONS": _fmt_bullets(meeting.get("final_recommendations", [])),
        "DISSENTING_OPINIONS": _fmt_bullets(meeting.get("dissenting_opinions", []), "No dissent recorded."),
        "RESOLUTIONS": _fmt_bullets(meeting.get("resolutions", [])),
        "MINUTES_SUMMARY": meeting.get("minutes_summary", "Board meeting has not yet been convened."),
        "ALL_ASSESSMENTS_HISTORY": _fmt_all_assessments_history(all_assessments),
        "BOARD_MEETINGS_HISTORY": _fmt_board_meetings_history(all_meetings),
        "PLAN_VERSION_HISTORY": _fmt_plan_versions_table(all_plans),
        "APPROVAL_HISTORY": "\n".join(approval_lines) if approval_lines else "- Awaiting explicit Owner approval decision.",
        "LATEST_APPROVAL_STATUS": latest_approval.get("decision", "PENDING_OWNER_APPROVAL"),
        "RISK_ROWS": risk_rows,
        "FINDING_ROWS": finding_rows,
        "KPI_HISTORY_ROWS": kpi_rows,
        "CYCLE_ROWS": cycle_rows,
        "CYCLE_COUNT": str(len(cycles)),
        "LATEST_CYCLE_STATUS": latest_cycle.get("status", "NOT_EXECUTED"),
        "LATEST_CYCLE_SUMMARY": latest_cycle.get("execution_summary", "No execution recorded."),
        "LATEST_QUALITY_ASSESSMENT": latest_cycle.get("quality_assessment", "Quality evaluation pending execution."),
        "IMPROVEMENT_RECOMMENDATIONS": _fmt_bullets(
            latest_cycle.get("improvement_recommendations", [])
        ),
        "EVIDENCE_TABLE": evidence_rows,
        "AUDIT_INTEGRITY": "VERIFIED (hash chain intact)" if audit_ok else f"FAILED: {audit_errors}",
    }

    template_path = TEMPLATES_DIR / f"{report_type}.md"
    rendered = template_path.read_text(encoding="utf-8")
    for key, val in ctx.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", redact_sensitive_text(str(val)))

    arabic_issues = find_arabic_script_issues(rendered)
    if arabic_issues:
        raise ValueError(f"English-only report policy violated in {report_type}: {arabic_issues[0]}")

    written_path: str | None = None
    if output_path is not None:
        safe_out = resolve_safe_path(engine.workspace_root, output_path, allow_missing=True)
        if is_protected_workspace_path(safe_out) or safe_out == engine.store.db_path:
            raise InputValidationError("Report output cannot overwrite QualityBoard state or installed code.")
        safe_out.parent.mkdir(parents=True, exist_ok=True)
        safe_out.write_text(rendered, encoding="utf-8")
        written_path = str(safe_out)

    return {
        "report_type": report_type,
        "objective_id": objective_id,
        "output_path": written_path,
        "audit_chain_verified": audit_ok,
        "content": rendered,
    }
