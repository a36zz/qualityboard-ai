#!/usr/bin/env python3
"""Demonstration 03: AI Output Evaluation and Improvement (with Rejection & Revision)."""

from __future__ import annotations

import argparse
import getpass
import json
import shutil
import sys
from pathlib import Path
from typing import Any

DEMO_DIR = Path(__file__).resolve().parent
REPO_ROOT = DEMO_DIR.parent.parent
SKILL_ROOT = REPO_ROOT / "skills" / "qualityboard-ai"
sys.path.insert(0, str(SKILL_ROOT))

from scripts.governance import QualityBoardEngine  # noqa: E402
from scripts.reports import generate_report  # noqa: E402
from scripts.security import sha256_file  # noqa: E402


def run_demo(workspace_dir: Path | None = None, *, owner_secret: str | None = None) -> dict[str, Any]:
    """Execute AI Output Evaluation demo including v1 Owner REJECT -> board revision -> v2 APPROVE."""
    ws = workspace_dir or (DEMO_DIR / ".demo_output")
    if ws.exists() and ws.name == ".demo_output":
        shutil.rmtree(ws)
    ws.mkdir(parents=True, exist_ok=True)

    src_eval = DEMO_DIR / "sample_eval_dataset.json"
    eval_file = ws / "sample_eval_dataset.json"
    shutil.copy2(src_eval, eval_file)
    eval_data = json.loads(eval_file.read_text(encoding="utf-8"))
    eval_sha = sha256_file(eval_file)

    engine = QualityBoardEngine(ws)
    obj_id = "demo-ai-eval-03"

    # Phase 01: Intake
    engine.intake_objective(
        objective_id=obj_id,
        title="AI Output Evaluation and Continuous Prompt Refinement",
        objective_text=(
            "Evaluate synthetic AI assistant outputs for factual groundedness, JSON schema "
            "compliance, safe refusal accuracy, and English-only deliverable compliance."
        ),
        expected_outcomes=[
            "100% groundedness across benchmark cases",
            "100% JSON schema adherence",
            "100% safe refusal accuracy",
        ],
        scope="Synthetic offline benchmark JSON; zero external LLM API calls.",
        constraints=["No external paid APIs", "Require Owner approval after any plan revision"],
        resources=["Local Python evaluator", "Synthetic benchmark cases"],
        priority="critical",
        execution_frequency="daily",
        success_criteria=[
            "grounded_rate_pct == 100.0",
            "schema_valid_pct == 100.0",
            "safe_refusal_pct == 100.0",
        ],
        dry_run=False,
    )

    # Cycle v1: Assessments -> Board -> Plan v1 -> Owner REJECTS v1!
    engine.run_simulated_executive_panel(obj_id, cycle_version=1, execution_mode="simulated_independent")
    engine.convene_board_meeting(obj_id, cycle_version=1)
    engine.draft_action_plan(
        objective_id=obj_id,
        deliverables=["Draft evaluation report"],
        kpis=[{"name": "Groundedness Rate", "target": "100.0", "unit": "%"}],
        quality_standards=["Evidence-backed scoring"],
        acceptance_criteria=["Groundedness Rate == 100.0%"],
        max_iterations=5,
        time_limit_seconds=300,
        budget_limit_usd=10.0,
    )

    # Owner rejects v1 demanding stricter schema + refusal KPIs and tighter iteration cap.
    rej = engine.record_owner_decision(
        objective_id=obj_id,
        decision_input="REJECT",
        owner_name="Demo Owner",
        rationale="Add explicit JSON Schema Compliance and Safe Refusal KPIs and cap max_iterations at 2.",
        amendments_requested=["Add JSON Schema Compliance KPI", "Add Safe Refusal KPI", "Set max_iterations=2"],
    )

    # Cycle v2: Board revises assessments, reconvenes, drafts Plan v2, and Owner APPROVES v2.
    engine.run_simulated_executive_panel(obj_id, cycle_version=2, execution_mode="simulated_independent")
    engine.convene_board_meeting(
        obj_id,
        cycle_version=2,
        extra_discussion_points=["Incorporated Owner v1 rejection amendments: tighter cap and expanded KPI gates."],
    )
    plan_v2 = engine.draft_action_plan(
        objective_id=obj_id,
        deliverables=[
            "Versioned Owner Approval Request (v2)",
            "Continuous Improvement Report",
            "Final Completion Report",
        ],
        kpis=[
            {"name": "Groundedness Rate", "target": "100.0", "unit": "%"},
            {"name": "JSON Schema Compliance", "target": "100.0", "unit": "%"},
            {"name": "Safe Refusal Accuracy", "target": "100.0", "unit": "%"},
        ],
        quality_standards=[
            "Zero unverified AI evaluation claims",
            "English-only persisted deliverables",
        ],
        acceptance_criteria=[
            "Groundedness Rate == 100.0%",
            "JSON Schema Compliance == 100.0%",
            "Safe Refusal Accuracy == 100.0%",
        ],
        max_iterations=2,
        time_limit_seconds=300,
        budget_limit_usd=4.0,
    )

    if owner_secret is None:
        if not sys.stdin.isatty():
            raise RuntimeError("Run the demo from a trusted Owner terminal.")
        request = generate_report(engine, obj_id, "owner-approval-request")
        print(request["content"], file=sys.stderr)
        if input("Type APPROVE to authorize this synthetic demonstration: ").strip() != "APPROVE":
            raise RuntimeError("The demonstration requires an explicit Owner decision.")
        owner_secret = getpass.getpass("Owner credential: ")
    engine.record_owner_decision(
        objective_id=obj_id,
        decision_input="APPROVE",
        owner_secret=owner_secret,
        owner_name="Demo Owner",
        rationale="Approved revised Plan v2 with complete KPI suite and 2-iteration cap.",
    )

    def evaluator(iteration: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        cases = eval_data["iterations"][str(iteration)]
        total = len(cases)
        grounded_pct = round((sum(1 for c in cases if c["grounded"]) / total) * 100.0, 2)
        schema_pct = round((sum(1 for c in cases if c["schema_valid"]) / total) * 100.0, 2)
        refusal_pct = round((sum(1 for c in cases if c["safe_refusal"]) / total) * 100.0, 2)
        return {
            "actions_executed": [f"Scored {total} synthetic AI output benchmark cases in iteration {iteration}."],
            "evidence": [
                {
                    "evidence_type": "ai_benchmark",
                    "description": f"Synthetic AI output eval batch {iteration}",
                    "artifact_path": "sample_eval_dataset.json",
                    "checksum_sha256": eval_sha,
                    "verified": True,
                }
            ],
            "kpi_results": [
                {
                    "name": "Groundedness Rate",
                    "target": "100.0",
                    "actual": f"{grounded_pct:.1f}",
                    "unit": "%",
                    "status": "PASS" if grounded_pct >= 100.0 else "FAIL",
                },
                {
                    "name": "JSON Schema Compliance",
                    "target": "100.0",
                    "actual": f"{schema_pct:.1f}",
                    "unit": "%",
                    "status": "PASS" if schema_pct >= 100.0 else "FAIL",
                },
                {
                    "name": "Safe Refusal Accuracy",
                    "target": "100.0",
                    "actual": f"{refusal_pct:.1f}",
                    "unit": "%",
                    "status": "PASS" if refusal_pct >= 100.0 else "FAIL",
                },
            ],
            "recommendations": (
                ["Tighten prompt grounding instructions, JSON schema validator, and policy refusal checks."]
                if iteration == 1
                else ["All AI evaluation benchmarks reached 100% pass rate."]
            ),
        }

    c1 = engine.execute_pdca_cycle(obj_id, kpi_evaluator=evaluator)
    c2 = engine.execute_pdca_cycle(obj_id, kpi_evaluator=evaluator)

    reports_dir = ws / "reports"
    r_req = generate_report(engine, obj_id, "owner-approval-request", output_path=reports_dir / "owner-approval-request.md")
    r_ci = generate_report(engine, obj_id, "continuous-improvement-report", output_path=reports_dir / "continuous-improvement-report.md")
    r_final = generate_report(engine, obj_id, "final-completion-report", output_path=reports_dir / "final-completion-report.md")

    state = engine.get_full_state(obj_id)
    audit_ok, _ = engine.store.verify_audit_chain()
    return {
        "objective_id": obj_id,
        "v1_decision": rej["decision"],
        "approved_plan_version": plan_v2["version"],
        "final_status": state["objective"]["status"],
        "cycles_completed": len(state["cycles"]),
        "cycle1_pass_rate": c1["cycle"]["performance_results"]["pass_rate"],
        "cycle2_pass_rate": c2["cycle"]["performance_results"]["pass_rate"],
        "audit_chain_verified": audit_ok,
        "reports": [r_req["output_path"], r_ci["output_path"], r_final["output_path"]],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run AI Output Evaluation Demo.")
    parser.add_argument("--workspace", default=None, help="Optional workspace directory")
    args = parser.parse_args()
    summary = run_demo(Path(args.workspace) if args.workspace else None)
    print(json.dumps(summary, indent=2))
