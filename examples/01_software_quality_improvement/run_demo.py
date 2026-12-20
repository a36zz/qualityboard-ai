#!/usr/bin/env python3
"""Demonstration 01: Software Quality Improvement (Synthetic Telemetry)."""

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
    """Execute complete Software Quality Improvement governance & PDCA workflow."""
    ws = workspace_dir or (DEMO_DIR / ".demo_output")
    if ws.exists() and ws.name == ".demo_output":
        shutil.rmtree(ws)
    ws.mkdir(parents=True, exist_ok=True)

    src_metrics = DEMO_DIR / "sample_metrics.json"
    metrics_file = ws / "sample_metrics.json"
    shutil.copy2(src_metrics, metrics_file)
    metrics_data = json.loads(metrics_file.read_text(encoding="utf-8"))
    metrics_sha = sha256_file(metrics_file)

    engine = QualityBoardEngine(ws)
    obj_id = "demo-sw-quality-01"

    # Phase 01: Objective Intake
    engine.intake_objective(
        objective_id=obj_id,
        title="Software Quality Improvement for Synthetic Service",
        objective_text=(
            "Eliminate unit test failures, resolve static lint violations, and reduce cyclomatic "
            "complexity across the synthetic service using bounded PDCA quality iterations."
        ),
        expected_outcomes=[
            "100% unit test pass rate",
            "0 static lint violations",
            "Line coverage >= 90%",
        ],
        scope="Synthetic Python service quality metrics only; non-destructive local evaluation.",
        constraints=[
            "Read-only analysis of synthetic metrics; no external network calls",
            "Maximum 3 PDCA iterations",
        ],
        resources=["Python 3 standard library", "Synthetic telemetry JSON"],
        priority="high",
        execution_frequency="daily",
        success_criteria=[
            "test_pass_rate_pct >= 100.0",
            "lint_violations == 0",
            "line_coverage_pct >= 90.0",
        ],
        dry_run=False,
    )

    # Phase 02: Independent Executive Assessments (Simulated fallback explicitly disclosed)
    engine.run_simulated_executive_panel(obj_id, cycle_version=1, execution_mode="simulated_independent")

    # Phase 03: Executive Board Meeting
    engine.convene_board_meeting(obj_id, cycle_version=1)

    # Phase 04: Strategic Action Plan
    engine.draft_action_plan(
        objective_id=obj_id,
        deliverables=[
            "Baseline and remediated quality scorecard",
            "Verified PDCA iteration reports",
        ],
        kpis=[
            {"name": "Unit Test Pass Rate", "target": "100.0", "unit": "%"},
            {"name": "Static Lint Violations", "target": "0", "unit": "count"},
            {"name": "Line Coverage", "target": "90.0", "unit": "%"},
        ],
        quality_standards=[
            "Deterministic metric calculation from checksummed telemetry",
            "Evidence-backed acceptance gates",
        ],
        acceptance_criteria=[
            "Unit Test Pass Rate == 100.0%",
            "Static Lint Violations == 0",
            "Line Coverage >= 90.0%",
        ],
        max_iterations=2,
        time_limit_seconds=300,
        budget_limit_usd=5.0,
    )

    # Phase 05: Mandatory Owner Approval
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
        rationale="Approved bounded 3-iteration dry-run quality remediation loop.",
    )

    def evaluator(iteration: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        snap = metrics_data["iterations"][str(iteration)]
        pass_rate = round((snap["tests_passed"] / snap["tests_total"]) * 100.0, 2)
        return {
            "actions_executed": [
                f"Evaluated synthetic telemetry snapshot for iteration {iteration} ({snap['tests_passed']}/{snap['tests_total']} passing)."
            ],
            "evidence": [
                {
                    "evidence_type": "telemetry_snapshot",
                    "description": f"Synthetic service metrics iteration {iteration}",
                    "artifact_path": "sample_metrics.json",
                    "checksum_sha256": metrics_sha,
                    "verified": True,
                }
            ],
            "kpi_results": [
                {
                    "name": "Unit Test Pass Rate",
                    "target": "100.0",
                    "actual": f"{pass_rate:.1f}",
                    "unit": "%",
                    "status": "PASS" if pass_rate >= 100.0 else "FAIL",
                },
                {
                    "name": "Static Lint Violations",
                    "target": "0",
                    "actual": str(snap["lint_violations"]),
                    "unit": "count",
                    "status": "PASS" if snap["lint_violations"] == 0 else "FAIL",
                },
                {
                    "name": "Line Coverage",
                    "target": "90.0",
                    "actual": f"{snap['line_coverage_pct']:.1f}",
                    "unit": "%",
                    "status": "PASS" if snap["line_coverage_pct"] >= 90.0 else "FAIL",
                },
            ],
            "recommendations": (
                ["Fix remaining failing unit tests, remove 6 lint violations, and add coverage tests."]
                if iteration == 1
                else ["All software quality gates met; ready for Owner closure."]
            ),
        }

    # Execute PDCA Cycles 1 and 2
    c1 = engine.execute_pdca_cycle(obj_id, kpi_evaluator=evaluator, simulated_cost_usd=0.25)
    c2 = engine.execute_pdca_cycle(obj_id, kpi_evaluator=evaluator, simulated_cost_usd=0.25)

    reports_dir = ws / "reports"
    r_minutes = generate_report(engine, obj_id, "board-meeting-minutes", output_path=reports_dir / "board-meeting-minutes.md")
    r_plan = generate_report(engine, obj_id, "strategic-action-plan", output_path=reports_dir / "strategic-action-plan.md")
    r_kpi = generate_report(engine, obj_id, "kpi-scorecard", output_path=reports_dir / "kpi-scorecard.md")
    r_final = generate_report(engine, obj_id, "final-completion-report", output_path=reports_dir / "final-completion-report.md")

    state = engine.get_full_state(obj_id)
    audit_ok, _ = engine.store.verify_audit_chain()
    return {
        "objective_id": obj_id,
        "final_status": state["objective"]["status"],
        "cycles_completed": len(state["cycles"]),
        "cycle1_pass_rate": c1["cycle"]["performance_results"]["pass_rate"],
        "cycle2_pass_rate": c2["cycle"]["performance_results"]["pass_rate"],
        "audit_chain_verified": audit_ok,
        "reports": [r_minutes["output_path"], r_plan["output_path"], r_kpi["output_path"], r_final["output_path"]],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Software Quality Improvement Demo.")
    parser.add_argument("--workspace", default=None, help="Optional workspace directory")
    args = parser.parse_args()
    summary = run_demo(Path(args.workspace) if args.workspace else None)
    print(json.dumps(summary, indent=2))
