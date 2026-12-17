#!/usr/bin/env python3
"""Demonstration 02: Data Quality Monitoring (Synthetic Batches)."""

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
    """Execute complete Data Quality Monitoring governance & PDCA workflow."""
    ws = workspace_dir or (DEMO_DIR / ".demo_output")
    if ws.exists() and ws.name == ".demo_output":
        shutil.rmtree(ws)
    ws.mkdir(parents=True, exist_ok=True)

    src_dataset = DEMO_DIR / "sample_dataset.json"
    dataset_file = ws / "sample_dataset.json"
    shutil.copy2(src_dataset, dataset_file)
    dataset = json.loads(dataset_file.read_text(encoding="utf-8"))
    dataset_sha = sha256_file(dataset_file)

    engine = QualityBoardEngine(ws)
    obj_id = "demo-data-quality-02"

    engine.intake_objective(
        objective_id=obj_id,
        title="Data Quality Monitoring for Synthetic Event Batches",
        objective_text=(
            "Monitor synthetic event batches for missing required fields, duplicate event IDs, "
            "and domain constraint violations using weekly PDCA audits."
        ),
        expected_outcomes=[
            "Zero null required fields",
            "100% event ID uniqueness",
            "Zero out-of-range quantities",
        ],
        scope="Synthetic batch JSON audit; read-only inspection without external writes.",
        constraints=["Never store personally identifiable records", "Max 2 PDCA cycles"],
        resources=["Python JSON validator", "Synthetic event batches"],
        priority="high",
        execution_frequency="weekly",
        success_criteria=[
            "null_field_rate_pct == 0.0",
            "duplicate_id_count == 0",
            "domain_validity_pct == 100.0",
        ],
        dry_run=False,
    )

    engine.run_simulated_executive_panel(obj_id, cycle_version=1, execution_mode="simulated_independent")
    engine.convene_board_meeting(obj_id, cycle_version=1)

    engine.draft_action_plan(
        objective_id=obj_id,
        deliverables=["Daily Data Quality Report", "Quality Audit Report", "Risk Register"],
        kpis=[
            {"name": "Null Required Field Rate", "target": "0.0", "unit": "%"},
            {"name": "Duplicate Event IDs", "target": "0", "unit": "count"},
            {"name": "Domain Constraint Validity", "target": "100.0", "unit": "%"},
        ],
        quality_standards=["ISO-style completeness, uniqueness, and validity checks"],
        acceptance_criteria=[
            "Null Required Field Rate == 0.0%",
            "Duplicate Event IDs == 0",
            "Domain Constraint Validity == 100.0%",
        ],
        max_iterations=2,
        time_limit_seconds=300,
        budget_limit_usd=2.0,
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
        rationale="Approved synthetic batch monitoring audit.",
    )

    def evaluator(iteration: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        records = dataset["batches"][str(iteration)]
        req = dataset["required_fields"]
        total = len(records)
        null_records = sum(1 for r in records if any(r.get(f) is None for f in req))
        ids = [r.get("event_id") for r in records]
        dup_count = len(ids) - len(set(ids))
        valid_domain = sum(1 for r in records if isinstance(r.get("quantity"), int) and r["quantity"] > 0 and r.get("status") == "VALID")

        null_pct = round((null_records / total) * 100.0, 2)
        validity_pct = round((valid_domain / total) * 100.0, 2)
        return {
            "actions_executed": [f"Audited {total} synthetic records in batch {iteration}."],
            "evidence": [
                {
                    "evidence_type": "batch_audit",
                    "description": f"Synthetic batch {iteration} schema & integrity audit",
                    "artifact_path": "sample_dataset.json",
                    "checksum_sha256": dataset_sha,
                    "verified": True,
                }
            ],
            "kpi_results": [
                {
                    "name": "Null Required Field Rate",
                    "target": "0.0",
                    "actual": f"{null_pct:.1f}",
                    "unit": "%",
                    "status": "PASS" if null_pct == 0.0 else "FAIL",
                },
                {
                    "name": "Duplicate Event IDs",
                    "target": "0",
                    "actual": str(dup_count),
                    "unit": "count",
                    "status": "PASS" if dup_count == 0 else "FAIL",
                },
                {
                    "name": "Domain Constraint Validity",
                    "target": "100.0",
                    "actual": f"{validity_pct:.1f}",
                    "unit": "%",
                    "status": "PASS" if validity_pct >= 100.0 else "FAIL",
                },
            ],
            "recommendations": (
                ["Deduplicate upstream ingestion keys and reject negative quantities or null SKUs."]
                if iteration == 1
                else ["Batch 2 passed all completeness, uniqueness, and validity thresholds."]
            ),
        }

    c1 = engine.execute_pdca_cycle(obj_id, kpi_evaluator=evaluator)
    c2 = engine.execute_pdca_cycle(obj_id, kpi_evaluator=evaluator)

    reports_dir = ws / "reports"
    r_daily = generate_report(engine, obj_id, "daily-quality-report", output_path=reports_dir / "daily-quality-report.md")
    r_audit = generate_report(engine, obj_id, "quality-audit-report", output_path=reports_dir / "quality-audit-report.md")
    r_risk = generate_report(engine, obj_id, "risk-register", output_path=reports_dir / "risk-register.md")
    r_weekly = generate_report(engine, obj_id, "weekly-executive-report", output_path=reports_dir / "weekly-executive-report.md")

    state = engine.get_full_state(obj_id)
    audit_ok, _ = engine.store.verify_audit_chain()
    return {
        "objective_id": obj_id,
        "final_status": state["objective"]["status"],
        "cycles_completed": len(state["cycles"]),
        "findings_logged": len(state["quality_findings"]),
        "batch1_pass_rate": c1["cycle"]["performance_results"]["pass_rate"],
        "batch2_pass_rate": c2["cycle"]["performance_results"]["pass_rate"],
        "audit_chain_verified": audit_ok,
        "reports": [r_daily["output_path"], r_audit["output_path"], r_risk["output_path"], r_weekly["output_path"]],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Data Quality Monitoring Demo.")
    parser.add_argument("--workspace", default=None, help="Optional workspace directory")
    args = parser.parse_args()
    summary = run_demo(Path(args.workspace) if args.workspace else None)
    print(json.dumps(summary, indent=2))
