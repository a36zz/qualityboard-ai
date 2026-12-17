"""Professional English report generator for all 10 QualityBoard AI report formats."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .governance import QualityBoardEngine
from .security import find_arabic_script_issues, redact_sensitive_text, resolve_safe_path, utc_now_iso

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


def _templates_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "assets" / "templates"


def _bullets(items: list[str], empty_text: str = "- None recorded.") -> str:
    if not items:
        return empty_text
    return "\n".join(f"- {item}" for item in items)


def _evidence_notice(state: dict[str, Any]) -> str:
    ev = [e for e in state["evidence"] if e.get("verified")]
    if not ev:
        return "No verified execution evidence has been recorded yet."
    lines = [
        f"| `{e['id']}` | `{e['evidence_type']}` | {e['description']} | `{e['checksum_sha256'][:16]}...` | `{e['recorded_at']}` |"
        for e in ev
    ]
    header = "| Evidence ID | Type | Description | SHA-256 Prefix | Timestamp |\n| :--- | :--- | :--- | :--- | :--- |"
    return header + "\n" + "\n".join(lines)


def _render_template(template_name: str, context: dict[str, str]) -> str:
    tpl_path = _templates_dir() / f"{template_name}.md"
    if not tpl_path.exists():
        raise FileNotFoundError(f"Report template missing: {tpl_path}")
    text = tpl_path.read_text(encoding="utf-8")
    for key, val in context.items():
        text = text.replace("{{" + key + "}}", val)
    return text


def generate_report(
    engine: QualityBoardEngine,
    objective_id: str,
    report_type: str,
    *,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Render one of the 10 official English reports strictly from persisted state."""
    if report_type not in REPORT_TYPES:
        raise ValueError(f"Unknown report_type '{report_type}'. Expected one of {REPORT_TYPES}")

    state = engine.get_full_state(objective_id)
    obj = state["objective"]
    plan = state["action_plan"]
    meeting = state["board_meeting"]
    assessments = state["assessments"]
    approvals = state["approvals"]
    cycles = state["cycles"]
    kpis = state["kpi_history"]
    risks = state["risk_register"]
    findings = state["quality_findings"]
    audit_ok, audit_errors = engine.store.verify_audit_chain()

    latest_cycle = cycles[-1] if cycles else None
    latest_approval = approvals[-1] if approvals else None

    positions_md = "\n".join(
        f"- **{a['role']}** (`{a['execution_mode']}`, confidence `{a['confidence']:.2f}`): {a['summary']}"
        + (f"\n  - *Disclosure:* {a['limitation_note']}" if a["limitation_disclosed"] else "")
        for a in assessments
    ) or "- No independent assessments recorded."

    dissent_md = (
        "\n".join(f"- **{d['role']}**: {d['objection']}" for d in meeting["dissenting_opinions"])
        if meeting and meeting["dissenting_opinions"]
        else "- No formal dissenting opinions logged."
    )

    kpis_plan_md = (
        "\n".join(
            f"| {k['name']} | {k['target']} | {k.get('unit', 'score')} |"
            for k in plan["kpis"]
        )
        if plan
        else "| None | N/A | N/A |"
    )

    kpi_history_md = (
        "\n".join(
            f"| {k['iteration_number']} | {k['kpi_name']} | {k['target_value']} | {k['actual_value']} | {k['unit']} | **{k['status']}** | `{k['evidence_ref']}` |"
            for k in kpis
        )
        if kpis
        else "| - | No KPI measurements recorded yet | - | - | - | NOT TESTED | - |"
    )

    risks_md = (
        "\n".join(
            f"| `{r['risk_code']}` | {r['title']} | {r['owner_role']} | {r['likelihood']} | {r['impact']} | {r['severity_score']} | {r['status']} | {r['mitigation_plan']} |"
            for r in risks
        )
        if risks
        else "| - | No risks registered | - | - | - | 0 | - | - |"
    )

    findings_md = (
        "\n".join(
            f"| `{f['finding_code']}` | {f['severity']} | {f['title']} | {f['status']} | {f['evidence_summary']} |"
            for f in findings
        )
        if findings
        else "| - | NONE | No quality findings logged | CLEAN | Verified against current evidence |"
    )

    cycles_md = (
        "\n".join(
            f"| {c['iteration_number']} | {c['status']} | {'Dry-Run' if c['dry_run'] else 'Controlled'} | "
            f"{c['duration_seconds']:.2f}s | ${c['budget_spent_usd']:.2f} | {c['execution_summary']} |"
            for c in cycles
        )
        if cycles
        else "| - | NOT STARTED | - | 0.00s | $0.00 | No PDCA iterations executed yet. |"
    )

    approvals_md = (
        "\n".join(
            f"- `v{a['plan_version']}` — **{a['decision']}** by {a['owner_name']} at `{a['decided_at']}` ({a['rationale']})"
            for a in approvals
        )
        if approvals
        else "- No Owner approval records yet."
    )

    ctx: dict[str, str] = {
        "GENERATED_AT": utc_now_iso(),
        "OBJECTIVE_ID": obj["id"],
        "OBJECTIVE_TITLE": obj["title"],
        "OBJECTIVE_SUMMARY": obj["normalized_objective_en"],
        "OBJECTIVE_STATUS": obj["status"],
        "SOURCE_LANGUAGE": obj["source_language"],
        "TRANSLATION_NOTE": obj["translation_note"],
        "SCOPE": obj["scope"],
        "PRIORITY": obj["priority"],
        "FREQUENCY": obj["execution_frequency"],
        "PLAN_VERSION": f"v{plan['version']}" if plan else "N/A",
        "PLAN_STATUS": plan["status"] if plan else "N/A",
        "AGENDA": _bullets(meeting["agenda"]) if meeting else "- Meeting not yet held.",
        "EXECUTIVE_POSITIONS": positions_md,
        "DISCUSSION_POINTS": _bullets(meeting["discussion_points"]) if meeting else "- None.",
        "CHALLENGES_AND_OBJECTIONS": _bullets(meeting["challenges_and_objections"]) if meeting else "- None.",
        "ALTERNATIVE_SOLUTIONS": _bullets(meeting["alternative_solutions"]) if meeting else "- None.",
        "RISK_ANALYSIS_SUMMARY": meeting["risk_analysis_summary"] if meeting else "Pending board review.",
        "FINAL_RECOMMENDATIONS": _bullets(meeting["final_recommendations"]) if meeting else "- None.",
        "DISSENTING_OPINIONS": dissent_md,
        "RESPONSIBILITIES": (
            _bullets([f"**{k}**: {v}" for k, v in plan["responsibilities"].items()])
            if plan
            else "- Pending action plan."
        ),
        "RESOLUTIONS": _bullets(meeting["resolutions"]) if meeting else "- None.",
        "MINUTES_SUMMARY": meeting["minutes_summary"] if meeting else "Pending board meeting.",
        "DELIVERABLES": _bullets(plan["deliverables"]) if plan else "- None.",
        "PLAN_KPI_ROWS": kpis_plan_md,
        "QUALITY_STANDARDS": _bullets(plan["quality_standards"]) if plan else "- None.",
        "ACCEPTANCE_CRITERIA": _bullets(plan["acceptance_criteria"]) if plan else "- None.",
        "RESOURCE_REQUIREMENTS": _bullets(plan["resource_requirements"]) if plan else "- None.",
        "ESCALATION_RULES": _bullets(plan["escalation_rules"]) if plan else "- None.",
        "MAX_ITERATIONS": str(plan["max_iterations"]) if plan else "N/A",
        "TIME_LIMIT_SECONDS": str(plan["time_limit_seconds"]) if plan else "N/A",
        "BUDGET_LIMIT_USD": f"{plan['budget_limit_usd']:.2f}" if plan else "0.00",
        "STOP_CONDITIONS": _bullets(plan["stop_conditions"]) if plan else "- None.",
        "APPROVAL_HISTORY": approvals_md,
        "LATEST_APPROVAL_STATUS": (
            f"{latest_approval['decision']} (v{latest_approval['plan_version']} by {latest_approval['owner_name']})"
            if latest_approval
            else "PENDING_EXPLICIT_OWNER_DECISION"
        ),
        "CYCLE_ROWS": cycles_md,
        "LATEST_CYCLE_SUMMARY": (
            latest_cycle["execution_summary"] if latest_cycle else "No PDCA cycle has run yet."
        ),
        "LATEST_QUALITY_ASSESSMENT": (
            latest_cycle["quality_assessment"] if latest_cycle else "No PDCA quality check performed yet."
        ),
        "IMPROVEMENT_RECOMMENDATIONS": (
            _bullets(latest_cycle["improvement_recommendations"])
            if latest_cycle
            else "- Pending initial PDCA execution."
        ),
        "KPI_HISTORY_ROWS": kpi_history_md,
        "RISK_ROWS": risks_md,
        "FINDING_ROWS": findings_md,
        "EVIDENCE_TABLE": _evidence_notice(state),
        "AUDIT_INTEGRITY": (
            f"VERIFIED ({len(state['audit_log'])} hash-chained events)"
            if audit_ok
            else f"INTEGRITY ALERT: {'; '.join(audit_errors)}"
        ),
    }

    rendered = redact_sensitive_text(_render_template(report_type, ctx))
    arabic_issues = find_arabic_script_issues(rendered)
    if arabic_issues:
        raise ValueError(f"Generated report violated English-only policy: {arabic_issues[0]}")

    written_path: str | None = None
    if output_path is not None:
        safe_out = resolve_safe_path(engine.workspace_root, output_path, allow_missing=True)
        safe_out.parent.mkdir(parents=True, exist_ok=True)
        safe_out.write_text(rendered, encoding="utf-8")
        written_path = str(safe_out)

    return {
        "report_type": report_type,
        "objective_id": objective_id,
        "output_path": written_path,
        "content": rendered,
    }
