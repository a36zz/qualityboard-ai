#!/usr/bin/env python3
"""Command-line interface for QualityBoard AI executive governance and PDCA orchestration."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path
from typing import Any

# Support direct execution without package installation
SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))

from scripts.governance import (  # noqa: E402
    GovernanceAuthorizationError,
    GovernanceError,
    GovernanceLimitError,
    QualityBoardEngine,
)
from scripts.reports import REPORT_TYPES, generate_report  # noqa: E402
from scripts.scheduler import generate_scheduler_guidance  # noqa: E402
from scripts.security import (  # noqa: E402
    DuplicateExecutionError,
    InputValidationError,
    SecurityViolationError,
    redact_structure,
)


def _emit(payload: dict[str, Any], *, as_json: bool) -> None:
    safe = redact_structure(payload)
    if as_json:
        print(json.dumps(safe, indent=2, ensure_ascii=True))
    else:
        print(json.dumps(safe, indent=2, ensure_ascii=True))


class StrictArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qualityboard",
        allow_abbrev=False,
        description="QualityBoard AI executive governance, approval gate, and PDCA quality loop CLI.",
    )
    parser.add_argument(
        "--workspace",
        default=".",
        help="Target workspace directory (defaults to current working directory).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )

    sub = parser.add_subparsers(dest="command", required=True, parser_class=StrictArgumentParser)

    # intake
    p_intake = sub.add_parser("intake", help="Phase 01: Register a new governed objective.")
    p_intake.add_argument("--objective-id", required=True)
    p_intake.add_argument("--title", required=True)
    p_intake.add_argument("--objective", required=True, help="Objective description (EN or AR/mixed).")
    p_intake.add_argument("--english-translation", default=None)
    p_intake.add_argument("--scope", default="")
    p_intake.add_argument("--outcome", action="append", default=[])
    p_intake.add_argument("--constraint", action="append", default=[])
    p_intake.add_argument("--resource", action="append", default=[])
    p_intake.add_argument("--criterion", action="append", default=[])
    p_intake.add_argument("--priority", default=None, choices=["low", "medium", "high", "critical"])
    p_intake.add_argument(
        "--frequency",
        default=None,
        choices=["single", "manual", "daily", "weekly", "custom"],
    )
    p_intake.add_argument("--custom-hours", type=int, default=None)
    p_intake.add_argument("--read-only", action="store_true")
    p_intake.add_argument("--dry-run", action="store_true")

    # assess-panel
    p_panel = sub.add_parser("assess-panel", help="Phase 02: Run grounded executive panel.")
    p_panel.add_argument("--objective-id", required=True)
    p_panel.add_argument("--cycle-version", type=int, default=1)
    p_panel.add_argument(
        "--mode",
        default="simulated_independent",
        choices=["subagent", "simulated_independent"],
    )

    # assess-role
    p_role = sub.add_parser("assess-role", help="Phase 02: Record an individual executive assessment.")
    p_role.add_argument("--objective-id", required=True)
    p_role.add_argument("--role", required=True, choices=["CEO", "CQO", "CTO", "CRO"])
    p_role.add_argument("--cycle-version", type=int, default=1)
    p_role.add_argument("--mode", default="subagent", choices=["subagent", "simulated_independent"])
    p_role.add_argument("--summary", required=True)
    p_role.add_argument("--finding", action="append", default=[])
    p_role.add_argument("--recommendation", action="append", default=[])
    p_role.add_argument("--challenge", action="append", default=[])
    p_role.add_argument("--assumption", action="append", default=[])
    p_role.add_argument("--uncertainty", action="append", default=[])
    p_role.add_argument("--alternative", action="append", default=[])
    p_role.add_argument("--measurable-outcome", action="append", default=[])
    p_role.add_argument("--objection", action="store_true")
    p_role.add_argument("--objection-detail", default="")
    p_role.add_argument("--confidence", type=float, default=0.85)

    # board-meeting
    p_mtg = sub.add_parser("board-meeting", help="Phase 03: Convene executive board meeting.")
    p_mtg.add_argument("--objective-id", required=True)
    p_mtg.add_argument("--cycle-version", type=int, default=1)

    # draft-plan
    p_plan = sub.add_parser("draft-plan", help="Phase 04: Draft Strategic Action Plan.")
    p_plan.add_argument("--objective-id", required=True)
    p_plan.add_argument("--deliverable", action="append", required=True)
    p_plan.add_argument(
        "--kpi",
        action="append",
        required=True,
        help='JSON string e.g. \'{"name":"Test Pass Rate","target":"100","unit":"%"}\'',
    )
    p_plan.add_argument("--standard", action="append", default=["Evidence-based QA"])
    p_plan.add_argument("--criterion", action="append", required=True)
    p_plan.add_argument("--frequency", default=None, choices=["single", "manual", "daily", "weekly", "custom"])
    p_plan.add_argument("--custom-hours", type=int, default=None)
    p_plan.add_argument("--max-iterations", type=int, default=3)
    p_plan.add_argument("--time-limit-seconds", type=int, default=600)
    p_plan.add_argument("--budget-limit-usd", type=float, default=10.0)
    p_plan.add_argument("--material-change", action="store_true")

    # owner-decision
    p_dec = sub.add_parser("owner-decision", help="Phase 05: Record explicit human Owner decision.")
    p_dec.add_argument("--objective-id", required=True)
    p_dec.add_argument("--decision", default=None, help="Explicit decision (or omit with --interactive)")
    p_dec.add_argument("--owner", default="Owner")
    p_dec.add_argument("--rationale", default="")
    p_dec.add_argument("--amendment", action="append", default=[])
    p_dec.add_argument("--approval-channel", default="owner_interactive")
    p_dec.add_argument("--owner-secret", default=None)
    p_dec.add_argument("--approval-challenge", default=None)
    p_dec.add_argument("--require-tty", action="store_true")
    p_dec.add_argument(
        "--interactive",
        action="store_true",
        help="Prompt the human Owner interactively via terminal TTY (prompts for secret if configured).",
    )

    # run-cycle
    p_cyc = sub.add_parser("run-cycle", help="Phase 06: Execute a gated PDCA iteration.")
    p_cyc.add_argument("--objective-id", required=True)
    p_cyc.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_const",
        const=True,
        default=None,
        help="Explicitly run as unverified simulation (never marks KPIs PASS or COMPLETED).",
    )
    p_cyc.add_argument(
        "--live",
        dest="dry_run",
        action="store_const",
        const=False,
        help="Explicitly run in live measured mode (requires --metrics-file).",
    )
    p_cyc.add_argument(
        "--metrics-file",
        default=None,
        help="Workspace-relative JSON file containing empirical KPI measurements and artifact paths.",
    )
    p_cyc.add_argument("--cost-usd", type=float, default=0.05)
    p_cyc.add_argument("--duration-seconds", type=float, default=0.25)
    p_cyc.add_argument("--enforce-frequency", default=None, choices=["single", "manual", "daily", "weekly", "custom"])
    p_cyc.add_argument("--enforce-custom-hours", type=int, default=None)
    p_cyc.add_argument("--material-change-requested", action="store_true")
    p_cyc.add_argument("--material-change-reason", default="")

    # pause / resume / stop / emergency-stop / recover / status
    for name, help_text in (
        ("pause", "Pause an approved objective."),
        ("resume", "Resume a paused objective."),
        ("stop", "Stop an objective gracefully."),
        ("emergency-stop", "Immediately halt execution and release locks."),
        ("recover", "Recover interrupted cycles and stale execution locks."),
    ):
        p_ctl = sub.add_parser(name, help=help_text)
        p_ctl.add_argument("--objective-id", required=True)
        if name == "resume":
            p_ctl.add_argument("--owner-secret", default=None)
        if name != "recover":
            p_ctl.add_argument("--reason", default=f"{name} invoked via CLI")

    p_stat = sub.add_parser("status", help="Inspect persisted objective governance state.")
    p_stat.add_argument("--objective-id", required=True)

    # report
    p_rep = sub.add_parser("report", help="Render an English Markdown governance/quality report.")
    p_rep.add_argument("--objective-id", required=True)
    p_rep.add_argument("--type", required=True, choices=list(REPORT_TYPES))
    p_rep.add_argument("--output", default=None)

    # schedule-guide
    p_sched = sub.add_parser("schedule-guide", help="Generate OS scheduler commands without auto-registering.")
    p_sched.add_argument("--objective-id", required=True)
    p_sched.add_argument(
        "--frequency",
        default="daily",
        choices=["single", "manual", "daily", "weekly", "custom"],
    )
    p_sched.add_argument("--custom-hours", type=int, default=24)
    p_sched.add_argument("--metrics-file", default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "schedule-guide":
            guide = generate_scheduler_guidance(
                objective_id=args.objective_id,
                frequency=args.frequency,
                workspace_root=args.workspace,
                cli_script_path=Path(__file__).resolve(),
                custom_interval_hours=args.custom_hours,
                metrics_file=args.metrics_file,
            )
            _emit(guide, as_json=args.json)
            return 0

        engine = QualityBoardEngine(args.workspace)

        if args.command == "intake":
            res = engine.intake_objective(
                objective_id=args.objective_id,
                title=args.title,
                objective_text=args.objective,
                english_translation=args.english_translation,
                expected_outcomes=args.outcome,
                scope=args.scope,
                constraints=args.constraint,
                resources=args.resource,
                priority=args.priority,
                execution_frequency=args.frequency,
                custom_interval_hours=args.custom_hours,
                success_criteria=args.criterion,
                read_only=args.read_only,
                dry_run=args.dry_run,
            )
        elif args.command == "assess-panel":
            res = engine.run_simulated_executive_panel(
                args.objective_id,
                cycle_version=args.cycle_version,
                execution_mode=args.mode,
            )
        elif args.command == "assess-role":
            res = engine.record_executive_assessment(
                objective_id=args.objective_id,
                role=args.role,
                cycle_version=args.cycle_version,
                execution_mode=args.mode,
                summary=args.summary,
                findings=args.finding,
                recommendations=args.recommendation,
                challenges=args.challenge,
                assumptions=args.assumption,
                uncertainties=args.uncertainty,
                alternatives=args.alternative,
                measurable_outcomes=args.measurable_outcome,
                objection_logged=args.objection,
                objection_detail=args.objection_detail,
                confidence=args.confidence,
            )
        elif args.command == "board-meeting":
            res = engine.convene_board_meeting(
                args.objective_id, cycle_version=args.cycle_version
            )
        elif args.command == "draft-plan":
            kpis = [json.loads(item) for item in args.kpi]
            res = engine.draft_action_plan(
                objective_id=args.objective_id,
                deliverables=args.deliverable,
                kpis=kpis,
                quality_standards=args.standard,
                acceptance_criteria=args.criterion,
                execution_frequency=args.frequency,
                custom_interval_hours=args.custom_hours,
                max_iterations=args.max_iterations,
                time_limit_seconds=args.time_limit_seconds,
                budget_limit_usd=args.budget_limit_usd,
                material_change_flag=args.material_change,
            )
        elif args.command == "owner-decision":
            decision_text = args.decision
            owner_secret = args.owner_secret
            rationale = args.rationale
            channel = args.approval_channel
            require_tty = args.require_tty
            if args.interactive:
                require_tty = True
                if not sys.stdin.isatty():
                    raise GovernanceAuthorizationError(
                        "Cannot use --interactive outside an interactive terminal TTY."
                    )
                if decision_text is None:
                    decision_text = input("Enter Owner decision (APPROVE/REJECT/AMEND/PAUSE/CANCEL): ")
                if not rationale:
                    rationale = input("Enter Owner rationale: ")
                if owner_secret is None:
                    owner_secret = getpass.getpass("Owner credential (required for APPROVE and RESUME): ") or None
                channel = "owner_tty_interactive"
            elif decision_text is None:
                raise InputValidationError("--decision is required unless --interactive is supplied.")

            res = engine.record_owner_decision(
                objective_id=args.objective_id,
                decision_input=decision_text,
                owner_name=args.owner,
                rationale=rationale,
                amendments_requested=args.amendment,
                approval_channel=channel,
                owner_secret=owner_secret,
                approval_challenge=args.approval_challenge,
                require_human_tty=require_tty,
            )
        elif args.command == "run-cycle":
            res = engine.execute_pdca_cycle(
                args.objective_id,
                dry_run=args.dry_run,
                metrics_file=args.metrics_file,
                simulated_cost_usd=args.cost_usd,
                simulated_duration_seconds=args.duration_seconds,
                enforce_frequency=args.enforce_frequency,
                enforce_custom_hours=args.enforce_custom_hours,
                material_change_requested=args.material_change_requested,
                material_change_reason=args.material_change_reason,
            )
        elif args.command == "pause":
            res = engine.pause_execution(args.objective_id, reason=args.reason)
        elif args.command == "resume":
            secret = args.owner_secret
            if secret is None and sys.stdin.isatty():
                secret = getpass.getpass("Owner credential: ")
            res = engine.resume_execution(args.objective_id, reason=args.reason, owner_secret=secret)
        elif args.command == "stop":
            res = engine.stop_execution(args.objective_id, reason=args.reason)
        elif args.command == "emergency-stop":
            res = engine.emergency_stop(args.objective_id, reason=args.reason)
        elif args.command == "recover":
            res = engine.recover_interrupted(args.objective_id)
        elif args.command == "status":
            res = engine.get_full_state(args.objective_id)
        elif args.command == "report":
            res = generate_report(
                engine,
                args.objective_id,
                args.type,
                output_path=args.output,
            )
        else:
            parser.print_help()
            return 2

        _emit(res, as_json=args.json)
        return 0
    except (
        GovernanceAuthorizationError,
        GovernanceLimitError,
        GovernanceError,
        DuplicateExecutionError,
        InputValidationError,
        SecurityViolationError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        print(f"ERROR [{type(exc).__name__}]: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
