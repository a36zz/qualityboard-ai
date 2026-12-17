#!/usr/bin/env python3
"""Command-line interface for QualityBoard AI governance and PDCA quality loop."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Support direct script invocation (`python3 scripts/qualityboard_cli.py ...`)
# as well as module invocation (`python3 -m scripts.qualityboard_cli ...`).
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.governance import (
        GovernanceAuthorizationError,
        GovernanceLimitError,
        GovernanceWorkflowError,
        QualityBoardEngine,
    )
    from scripts.reports import REPORT_TYPES, generate_report
    from scripts.scheduler import generate_scheduler_guidance
    from scripts.security import DuplicateExecutionError, InputValidationError, SecurityViolationError
else:
    from .governance import (
        GovernanceAuthorizationError,
        GovernanceLimitError,
        GovernanceWorkflowError,
        QualityBoardEngine,
    )
    from .reports import REPORT_TYPES, generate_report
    from .scheduler import generate_scheduler_guidance
    from .security import DuplicateExecutionError, InputValidationError, SecurityViolationError


def _emit(payload: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=True))
    else:
        if isinstance(payload, dict) and "content" in payload and len(payload) <= 4:
            print(payload["content"])
        else:
            print(json.dumps(payload, indent=2, ensure_ascii=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qualityboard",
        description="QualityBoard AI — Executive Governance & PDCA Quality Loop CLI",
    )
    parser.add_argument("--workspace", default=".", help="Authorized workspace root directory")
    parser.add_argument("--db-path", default=None, help="Optional SQLite DB path inside workspace")
    parser.add_argument("--json", action="store_true", help="Format output as JSON")

    sub = parser.add_subparsers(dest="command", required=True)

    # intake
    p_in = sub.add_parser("intake", help="Phase 01: Intake and normalize a new objective")
    p_in.add_argument("--objective-id", required=True)
    p_in.add_argument("--title", required=True)
    p_in.add_argument("--objective", required=True)
    p_in.add_argument("--scope", required=True)
    p_in.add_argument("--outcome", action="append", default=[], help="Expected outcome (repeatable)")
    p_in.add_argument("--constraint", action="append", default=[], help="Constraint (repeatable)")
    p_in.add_argument("--resource", action="append", default=[], help="Available resource (repeatable)")
    p_in.add_argument("--criterion", action="append", default=[], help="Success criterion (repeatable)")
    p_in.add_argument("--priority", default=None)
    p_in.add_argument("--frequency", default=None)
    p_in.add_argument("--english-translation", default=None)
    p_in.add_argument("--read-only", action="store_true")
    p_in.add_argument("--dry-run", action="store_true")

    # assess-panel (simulated fallback)
    p_panel = sub.add_parser("assess-panel", help="Phase 02: Run simulated independent 4-executive panel")
    p_panel.add_argument("--objective-id", required=True)
    p_panel.add_argument("--cycle-version", type=int, default=1)

    # assess-role (subagent or single executive)
    p_role = sub.add_parser("assess-role", help="Phase 02: Record an individual executive assessment")
    p_role.add_argument("--objective-id", required=True)
    p_role.add_argument("--role", required=True, choices=["CEO", "CQO", "CTO", "CRO"])
    p_role.add_argument("--execution-mode", default="subagent", choices=["subagent", "simulated_independent"])
    p_role.add_argument("--summary", required=True)
    p_role.add_argument("--finding", action="append", default=[])
    p_role.add_argument("--recommendation", action="append", default=[])
    p_role.add_argument("--challenge", action="append", default=[])
    p_role.add_argument("--assumption", action="append", required=True)
    p_role.add_argument("--uncertainty", action="append", required=True)
    p_role.add_argument("--alternative", action="append", required=True)
    p_role.add_argument("--outcome", action="append", required=True)
    p_role.add_argument("--objection", default="")
    p_role.add_argument("--confidence", type=float, default=0.85)
    p_role.add_argument("--cycle-version", type=int, default=1)

    # board-meeting
    p_mtg = sub.add_parser("board-meeting", help="Phase 03: Convene executive board meeting")
    p_mtg.add_argument("--objective-id", required=True)
    p_mtg.add_argument("--cycle-version", type=int, default=1)

    # draft-plan
    p_plan = sub.add_parser("draft-plan", help="Phase 04: Draft Strategic Action Plan")
    p_plan.add_argument("--objective-id", required=True)
    p_plan.add_argument("--deliverable", action="append", required=True)
    p_plan.add_argument("--kpi", action="append", required=True, help="JSON object {name, target, unit}")
    p_plan.add_argument("--standard", action="append", default=["Evidence-based verification", "Least privilege"])
    p_plan.add_argument("--criterion", action="append", required=True)
    p_plan.add_argument("--max-iterations", type=int, default=3)
    p_plan.add_argument("--time-limit", type=int, default=600)
    p_plan.add_argument("--budget-limit", type=float, default=0.0)
    p_plan.add_argument("--scope-proposal", default=None)

    # owner-decision
    p_dec = sub.add_parser("owner-decision", help="Phase 05: Record explicit human Owner decision")
    p_dec.add_argument("--objective-id", required=True)
    p_dec.add_argument("--decision", required=True, help="Explicit decision text (English or Arabic/Gulf)")
    p_dec.add_argument("--owner-name", default="Human Owner")
    p_dec.add_argument("--rationale", default="")
    p_dec.add_argument("--amendment", action="append", default=[])

    # run-cycle
    p_run = sub.add_parser("run-cycle", help="Execute one gated PDCA cycle")
    p_run.add_argument("--objective-id", required=True)
    p_run.add_argument("--dry-run", action="store_true")
    p_run.add_argument("--read-only", action="store_true")
    p_run.add_argument("--cost-usd", type=float, default=0.0)

    # pause / resume / stop / emergency-stop / recover
    for cmd_name, help_text in (
        ("pause", "Pause authorized execution"),
        ("resume", "Resume paused authorized execution"),
        ("stop", "Stop execution cleanly"),
        ("emergency-stop", "Trigger immediate emergency stop"),
        ("recover", "Safely recover interrupted PDCA cycle or stale lock"),
        ("status", "Show full persisted state for an objective"),
    ):
        p_ctl = sub.add_parser(cmd_name, help=help_text)
        p_ctl.add_argument("--objective-id", required=True)
        if cmd_name in {"pause", "resume", "stop", "emergency-stop"}:
            p_ctl.add_argument("--reason", default=f"Operator requested {cmd_name}")

    # report
    p_rep = sub.add_parser("report", help="Generate one of the 10 professional English reports")
    p_rep.add_argument("--objective-id", required=True)
    p_rep.add_argument("--type", required=True, choices=list(REPORT_TYPES))
    p_rep.add_argument("--output", default=None, help="Optional output file path inside workspace")

    # schedule-guide
    p_sch = sub.add_parser("schedule-guide", help="Generate opt-in scheduling guidance (no auto-registration)")
    p_sch.add_argument("--objective-id", required=True)
    p_sch.add_argument("--frequency", default="daily", choices=["single", "manual", "daily", "weekly", "custom"])
    p_sch.add_argument("--custom-hours", type=int, default=24)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engine = QualityBoardEngine(args.workspace, db_path=args.db_path)

    try:
        if args.command == "intake":
            res = engine.intake_objective(
                objective_id=args.objective_id,
                title=args.title,
                objective_text=args.objective,
                expected_outcomes=args.outcome,
                scope=args.scope,
                constraints=args.constraint,
                resources=args.resource,
                priority=args.priority,
                execution_frequency=args.frequency,
                success_criteria=args.criterion,
                english_translation=args.english_translation,
                read_only=args.read_only,
                dry_run=args.dry_run,
            )
            _emit(res, args.json)
        elif args.command == "assess-panel":
            res = engine.run_simulated_executive_panel(
                args.objective_id,
                cycle_version=args.cycle_version,
            )
            _emit({"assessments": res}, args.json)
        elif args.command == "assess-role":
            res = engine.record_executive_assessment(
                objective_id=args.objective_id,
                role=args.role,
                execution_mode=args.execution_mode,
                summary=args.summary,
                findings=args.finding or [args.summary],
                recommendations=args.recommendation or [f"Follow {args.role} guidance"],
                challenges=args.challenge,
                assumptions=args.assumption,
                uncertainties=args.uncertainty,
                alternatives=args.alternative,
                measurable_outcomes=args.outcome,
                objection_logged=bool(args.objection),
                objection_detail=args.objection,
                confidence=args.confidence,
                cycle_version=args.cycle_version,
            )
            _emit(res, args.json)
        elif args.command == "board-meeting":
            res = engine.convene_board_meeting(args.objective_id, cycle_version=args.cycle_version)
            _emit(res, args.json)
        elif args.command == "draft-plan":
            parsed_kpis = [json.loads(k) for k in args.kpi]
            res = engine.draft_action_plan(
                objective_id=args.objective_id,
                deliverables=args.deliverable,
                kpis=parsed_kpis,
                quality_standards=args.standard,
                acceptance_criteria=args.criterion,
                max_iterations=args.max_iterations,
                time_limit_seconds=args.time_limit,
                budget_limit_usd=args.budget_limit,
                approved_scope_proposal=args.scope_proposal,
            )
            _emit(res, args.json)
        elif args.command == "owner-decision":
            res = engine.record_owner_decision(
                objective_id=args.objective_id,
                decision_input=args.decision,
                owner_name=args.owner_name,
                rationale=args.rationale,
                amendments_requested=args.amendment,
            )
            _emit(res, args.json)
        elif args.command == "run-cycle":
            res = engine.execute_pdca_cycle(
                args.objective_id,
                dry_run=args.dry_run if args.dry_run else None,
                read_only=args.read_only if args.read_only else None,
                simulated_cost_usd=args.cost_usd,
            )
            _emit(res, args.json)
        elif args.command == "pause":
            _emit(engine.pause_execution(args.objective_id, reason=args.reason), args.json)
        elif args.command == "resume":
            _emit(engine.resume_execution(args.objective_id, reason=args.reason), args.json)
        elif args.command == "stop":
            _emit(engine.stop_execution(args.objective_id, reason=args.reason), args.json)
        elif args.command == "emergency-stop":
            _emit(engine.emergency_stop(args.objective_id, reason=args.reason), args.json)
        elif args.command == "recover":
            _emit(engine.recover_interrupted(args.objective_id), args.json)
        elif args.command == "status":
            _emit(engine.get_full_state(args.objective_id), args.json)
        elif args.command == "report":
            res = generate_report(engine, args.objective_id, args.type, output_path=args.output)
            _emit(res, args.json)
        elif args.command == "schedule-guide":
            res = generate_scheduler_guidance(
                objective_id=args.objective_id,
                frequency=args.frequency,
                workspace_root=args.workspace,
                cli_script_path=Path(__file__).resolve(),
                custom_interval_hours=args.custom_hours,
            )
            _emit(res, args.json)
    except (
        GovernanceWorkflowError,
        GovernanceAuthorizationError,
        GovernanceLimitError,
        DuplicateExecutionError,
        SecurityViolationError,
        InputValidationError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        err_payload = {"error": type(exc).__name__, "message": str(exc)}
        if args.json:
            print(json.dumps(err_payload, indent=2), file=sys.stderr)
        else:
            print(f"[{err_payload['error']}] {err_payload['message']}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
