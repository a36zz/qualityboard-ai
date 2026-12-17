"""Tests for the 5-phase executive governance workflow, approval gates, PDCA loop, limits, and recovery."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from conftest import TEST_OWNER_SECRET, SKILL_ROOT
from scripts.governance import (
    GovernanceAuthorizationError,
    GovernanceLimitError,
    GovernanceWorkflowError,
    QualityBoardEngine,
)
from scripts.reports import REPORT_TYPES, generate_report
from scripts.scheduler import generate_scheduler_guidance
from scripts.security import (
    DuplicateExecutionError,
    ExecutionLock,
    SecurityViolationError,
)


def _create_approved_objective(
    ws: Path,
    obj_id: str = "gov-test-01",
    *,
    max_iterations: int = 3,
    time_limit: int = 300,
    budget_limit: float = 5.0,
    frequency: str = "daily",
    read_only: bool = False,
    dry_run: bool = True,
) -> QualityBoardEngine:
    engine = QualityBoardEngine(ws)
    engine.intake_objective(
        objective_id=obj_id,
        title="Governance Verification Objective",
        objective_text="Improve service test reliability and verify governance enforcement.",
        expected_outcomes=["100% test pass rate"],
        scope="Workspace synthetic verification only.",
        constraints=["No external network access"],
        resources=["Python 3 stdlib"],
        priority="high",
        execution_frequency=frequency,
        success_criteria=["pass_rate == 100%"],
        read_only=read_only,
        dry_run=dry_run,
    )
    engine.run_simulated_executive_panel(obj_id, cycle_version=1, execution_mode="simulated_independent")
    engine.convene_board_meeting(obj_id, cycle_version=1)
    engine.draft_action_plan(
        objective_id=obj_id,
        deliverables=["Verified Scorecard"],
        kpis=[{"name": "Test Pass Rate", "target": "100", "unit": "%"}],
        quality_standards=["Evidence-based verification"],
        acceptance_criteria=["Test Pass Rate == 100%"],
        max_iterations=max_iterations,
        time_limit_seconds=time_limit,
        budget_limit_usd=budget_limit,
    )
    engine.record_owner_decision(
        objective_id=obj_id,
        decision_input="APPROVE",
        owner_name="Ahmed Alansari",
        rationale="Approved for automated verification.",
        owner_secret=TEST_OWNER_SECRET,
    )
    return engine


def test_intake_clarification_required_when_incomplete(tmp_path: Path) -> None:
    engine = QualityBoardEngine(tmp_path)
    res = engine.intake_objective(
        objective_id="incomplete-01",
        title="Incomplete Objective",
        objective_text="Evaluate system performance.",
        expected_outcomes=[],
        scope="",
        success_criteria=[],
    )
    assert res["objective"]["status"] == "CLARIFICATION_NEEDED"
    assert len(res["clarifications_required"]) >= 3
    with pytest.raises(GovernanceWorkflowError):
        engine.run_simulated_executive_panel("incomplete-01")


def test_executive_role_separation_and_groupthink_prevention(tmp_path: Path) -> None:
    engine = QualityBoardEngine(tmp_path)
    engine.intake_objective(
        objective_id="roles-01",
        title="Executive Independence Test",
        objective_text="Assess API observability gaps.",
        expected_outcomes=["Observability gap report"],
        scope="Local config",
        success_criteria=["Coverage >= 95%"],
    )
    for role in ("CEO", "CQO", "CTO", "CRO"):
        engine.record_executive_assessment(
            objective_id="roles-01",
            role=role,
            execution_mode="simulated_independent",
            summary=f"{role} independent summary",
            findings=[f"{role} finding"],
            recommendations=[f"{role} recommendation"],
            challenges=[],  # Intentionally empty across all roles to test groupthink check
            assumptions=[f"{role} assumption"],
            uncertainties=[f"{role} uncertainty"],
            alternatives=[f"{role} alternative"],
            measurable_outcomes=[f"{role} measurable outcome"],
            objection_logged=False,
        )
    assessments = engine.store.get_assessments("roles-01", 1)
    assert len(assessments) == 4
    assert all(a["limitation_disclosed"] is True for a in assessments)
    with pytest.raises(GovernanceWorkflowError, match="groupthink"):
        engine.convene_board_meeting("roles-01", cycle_version=1)


def test_subagent_mode_disclosure_flag(tmp_path: Path) -> None:
    engine = QualityBoardEngine(tmp_path)
    engine.intake_objective(
        objective_id="subagent-01",
        title="Subagent Mode Test",
        objective_text="Validate subagent metadata persistence.",
        expected_outcomes=["Verified subagent record"],
        scope="Local unit test",
        success_criteria=["All 4 roles recorded"],
    )
    for idx, role in enumerate(("CEO", "CQO", "CTO", "CRO")):
        engine.record_executive_assessment(
            objective_id="subagent-01",
            role=role,
            execution_mode="subagent",
            summary=f"{role} subagent summary",
            findings=[f"{role} finding"],
            recommendations=[f"{role} rec"],
            challenges=[f"{role} challenge"] if idx == 3 else [],
            assumptions=[f"{role} assumption"],
            uncertainties=[f"{role} uncertainty"],
            alternatives=[f"{role} alternative"],
            measurable_outcomes=[f"{role} outcome"],
            objection_logged=(idx == 3),
            objection_detail="CRO gate" if idx == 3 else "",
        )
    assessments = engine.store.get_assessments("subagent-01", 1)
    assert all(a["execution_mode"] == "subagent" for a in assessments)
    assert all(a["limitation_disclosed"] is False for a in assessments)


def test_concurrent_subagent_assessments_atomic_transition(tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    engine = QualityBoardEngine(tmp_path)
    engine.intake_objective(
        objective_id="concurrent-01",
        title="Concurrent Subagent Persistence Test",
        objective_text="Submit 4 parallel assessments concurrently without duplicate completion events.",
        expected_outcomes=["Exactly one ASSESSMENTS_COMPLETE transition"],
        scope="Local test",
        success_criteria=["Audit chain intact"],
    )

    def submit(role: str) -> dict[str, Any]:
        local_engine = QualityBoardEngine(tmp_path)
        return local_engine.record_executive_assessment(
            objective_id="concurrent-01",
            role=role,
            execution_mode="subagent",
            summary=f"{role} concurrent summary",
            findings=[f"{role} finding"],
            recommendations=[f"{role} rec"],
            challenges=[f"{role} challenge"],
            assumptions=[f"{role} assumption"],
            uncertainties=[f"{role} uncertainty"],
            alternatives=[f"{role} alternative"],
            measurable_outcomes=[f"{role} outcome"],
            objection_logged=(role in {"CQO", "CRO"}),
            objection_detail=f"{role} gate" if role in {"CQO", "CRO"} else "",
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(submit, ("CEO", "CQO", "CTO", "CRO")))

    audit_ok, errors = engine.store.verify_audit_chain()
    assert audit_ok and not errors
    events = engine.store.get_audit_log("concurrent-01")
    transitions = [
        e for e in events if e["event_type"] == "OBJECTIVE_STATUS_CHANGED" and e["detail"].get("status") == "ASSESSMENTS_COMPLETE"
    ]
    assert len(transitions) == 1


def test_owner_approval_enforcement_and_silence_rejected(tmp_path: Path) -> None:
    engine = QualityBoardEngine(tmp_path)
    engine.intake_objective(
        objective_id="gate-01",
        title="Approval Gate Test",
        objective_text="Ensure PDCA cannot run without explicit Owner approval.",
        expected_outcomes=["Gate blocks unauthorized execution"],
        scope="Local",
        success_criteria=["Blocked before APPROVE"],
    )
    engine.run_simulated_executive_panel("gate-01")
    engine.convene_board_meeting("gate-01")
    engine.draft_action_plan(
        objective_id="gate-01",
        deliverables=["Plan v1"],
        kpis=[{"name": "Gate Check", "target": "100", "unit": "%"}],
        quality_standards=["Fail closed"],
        acceptance_criteria=["100% gate compliance"],
    )

    # Cannot execute while awaiting approval
    with pytest.raises(GovernanceAuthorizationError):
        engine.execute_pdca_cycle("gate-01")

    # Silence or vague acknowledgement is NEVER approval
    with pytest.raises(GovernanceAuthorizationError):
        engine.record_owner_decision(objective_id="gate-01", decision_input="")
    with pytest.raises(GovernanceAuthorizationError):
        engine.record_owner_decision(objective_id="gate-01", decision_input="maybe later")

    # Still blocked
    with pytest.raises(GovernanceAuthorizationError):
        engine.execute_pdca_cycle("gate-01")


def test_rejected_plan_handling_and_revision_workflow(tmp_path: Path) -> None:
    engine = QualityBoardEngine(tmp_path)
    engine.intake_objective(
        objective_id="reject-01",
        title="Rejection Flow Test",
        objective_text="Test plan rejection and v2 revision.",
        expected_outcomes=["v2 approved after v1 rejection"],
        scope="Local",
        success_criteria=["v2 runs cleanly"],
    )
    engine.run_simulated_executive_panel("reject-01", cycle_version=1)
    engine.convene_board_meeting("reject-01", cycle_version=1)
    engine.draft_action_plan(
        objective_id="reject-01",
        deliverables=["Initial Deliverable"],
        kpis=[{"name": "Coverage", "target": "80", "unit": "%"}],
        quality_standards=["Baseline"],
        acceptance_criteria=["Coverage >= 80%"],
    )
    rej = engine.record_owner_decision(
        objective_id="reject-01",
        decision_input="REJECT",
        rationale="Increase Coverage target to 95%",
        amendments_requested=["Target 95%"],
    )
    assert rej["new_objective_status"] == "BOARD_REVISION_REQUIRED"

    with pytest.raises(GovernanceAuthorizationError):
        engine.execute_pdca_cycle("reject-01")

    # Revise in cycle v2
    engine.run_simulated_executive_panel("reject-01", cycle_version=2)
    engine.convene_board_meeting("reject-01", cycle_version=2)
    plan_v2 = engine.draft_action_plan(
        objective_id="reject-01",
        deliverables=["Revised Deliverable"],
        kpis=[{"name": "Coverage", "target": "95", "unit": "%"}],
        quality_standards=["Stricter baseline"],
        acceptance_criteria=["Coverage >= 95%"],
    )
    assert plan_v2["version"] == 2
    engine.record_owner_decision(objective_id="reject-01", decision_input="APPROVE", rationale="v2 accepted", owner_secret=TEST_OWNER_SECRET)
    # Real execution without measurement input raises GovernanceWorkflowError
    with pytest.raises(GovernanceWorkflowError, match="empirical measurements"):
        engine.execute_pdca_cycle("reject-01")

    evidence_file = tmp_path / "coverage_report.txt"
    evidence_file.write_text("Coverage verified: 97%\n", encoding="utf-8")
    from scripts.security import sha256_file
    ev_sha = sha256_file(evidence_file)

    def v2_evaluator(_it: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        return {
            "actions_executed": ["Measured pytest coverage on v2"],
            "evidence": [
                {
                    "evidence_type": "coverage_report",
                    "description": "Measured coverage report",
                    "artifact_path": "coverage_report.txt",
                    "checksum_sha256": ev_sha,
                    "verified": True,
                }
            ],
            "kpi_results": [{"name": "Coverage", "target": "95", "actual": "97", "unit": "%", "status": "PASS"}],
        }

    res = engine.execute_pdca_cycle("reject-01", kpi_evaluator=v2_evaluator)
    assert res["cycle"]["plan_version"] == 2
    assert res["objective_status"] == "COMPLETED"


def test_read_only_mode_blocks_execution(tmp_path: Path) -> None:
    engine = _create_approved_objective(tmp_path, "ro-01", read_only=True)
    with pytest.raises(GovernanceAuthorizationError, match="read-only"):
        engine.execute_pdca_cycle("ro-01")


def test_pdca_loop_material_change_requires_renewed_approval(tmp_path: Path) -> None:
    engine = _create_approved_objective(tmp_path, "mat-01", max_iterations=4)
    res = engine.execute_pdca_cycle(
        "mat-01",
        material_change_requested=True,
        material_change_reason="Scope expansion requires Owner sign-off",
    )
    assert res["objective_status"] == "AWAITING_OWNER_APPROVAL"
    assert res["cycle"]["requires_renewed_approval"] is True
    with pytest.raises(GovernanceAuthorizationError):
        engine.execute_pdca_cycle("mat-01")


def test_maximum_iteration_budget_and_time_limits(tmp_path: Path) -> None:
    engine = _create_approved_objective(
        tmp_path, "lim-01", max_iterations=2, time_limit=10, budget_limit=1.0, frequency="daily"
    )
    # Iteration 1 uses $0.60
    def partial_eval(_it: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        return {
            "kpi_results": [{"name": "Test Pass Rate", "target": "100", "actual": "90", "unit": "%", "status": "FAIL"}]
        }

    engine.execute_pdca_cycle("lim-01", kpi_evaluator=partial_eval, simulated_cost_usd=0.60)
    # Iteration 2 attempting $0.60 exceeds $1.00 budget limit
    with pytest.raises(GovernanceLimitError, match="Budget limit"):
        engine.execute_pdca_cycle("lim-01", kpi_evaluator=partial_eval, simulated_cost_usd=0.60)

    # Valid cost within budget completes iteration 2
    engine.execute_pdca_cycle("lim-01", kpi_evaluator=partial_eval, simulated_cost_usd=0.30)
    # Iteration 3 exceeds max_iterations=2
    with pytest.raises(GovernanceAuthorizationError):
        engine.execute_pdca_cycle("lim-01", kpi_evaluator=partial_eval, simulated_cost_usd=0.05)

    # Time limit check
    engine_t = _create_approved_objective(tmp_path / "t", "time-01", max_iterations=2, time_limit=5)
    with pytest.raises(GovernanceLimitError, match="Time limit"):
        engine_t.execute_pdca_cycle("time-01", simulated_duration_seconds=12.0)


def test_pause_resume_stop_and_emergency_stop(tmp_path: Path) -> None:
    engine = _create_approved_objective(tmp_path, "ctl-01", max_iterations=4)
    engine.pause_execution("ctl-01", reason="Maintenance window")
    with pytest.raises(GovernanceAuthorizationError, match="PAUSED"):
        engine.execute_pdca_cycle("ctl-01")

    engine.resume_execution("ctl-01", reason="Maintenance complete", owner_secret=TEST_OWNER_SECRET)
    engine.execute_pdca_cycle("ctl-01")

    engine.emergency_stop("ctl-01", reason="Anomalous output")
    with pytest.raises(GovernanceAuthorizationError, match="EMERGENCY_STOPPED"):
        engine.execute_pdca_cycle("ctl-01")
    with pytest.raises(GovernanceWorkflowError):
        engine.resume_execution("ctl-01")

    engine_s = _create_approved_objective(tmp_path / "stop_ws", "stop-01", max_iterations=4)
    stop_res = engine_s.stop_execution("stop-01", reason="Owner stopped cycle")
    assert stop_res["status"] == "STOPPED"
    with pytest.raises(GovernanceAuthorizationError, match="STOPPED"):
        engine_s.execute_pdca_cycle("stop-01")
    with pytest.raises(GovernanceWorkflowError):
        engine_s.resume_execution("stop-01")


def test_full_cli_workflow_subprocess(tmp_path: Path) -> None:
    from scripts.governance import OWNER_POLICY_PATH

    launcher = tmp_path / "qb_cli_test.py"
    launcher.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(SKILL_ROOT)!r})\n"
        "from pathlib import Path\n"
        "from scripts import governance\n"
        f"governance.OWNER_POLICY_PATH = Path({str(OWNER_POLICY_PATH)!r})\n"
        "from scripts.qualityboard_cli import main\n"
        "raise SystemExit(main())\n",
        encoding="utf-8",
    )
    cli = str(launcher)
    ws = str(tmp_path / "cli_ws")

    def run_cli(*args: str) -> dict[str, Any]:
        proc = subprocess.run(
            [sys.executable, cli, "--workspace", ws, "--json", *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)

    intake = run_cli(
        "intake",
        "--objective-id",
        "cli-obj-01",
        "--title",
        "CLI Subprocess Verification",
        "--objective",
        "Validate CLI end-to-end governance execution.",
        "--scope",
        "Local workspace",
        "--outcome",
        "All CLI commands succeed",
        "--criterion",
        "pass_rate == 100%",
        "--frequency",
        "single",
        "--dry-run",
    )
    assert intake["objective"]["status"] == "INTAKE_COLLECTED"

    panel = run_cli("assess-panel", "--objective-id", "cli-obj-01")
    assert len(panel["assessments"]) == 4

    mtg = run_cli("board-meeting", "--objective-id", "cli-obj-01")
    assert mtg["objective_id"] == "cli-obj-01"

    plan = run_cli(
        "draft-plan",
        "--objective-id",
        "cli-obj-01",
        "--deliverable",
        "CLI Report",
        "--kpi",
        '{"name": "CLI Pass Rate", "target": "100", "unit": "%"}',
        "--criterion",
        "CLI Pass Rate == 100%",
        "--max-iterations",
        "2",
    )
    assert plan["version"] == 1

    # Verify CLI blocks run-cycle prior to Owner approval
    pre_gate = subprocess.run(
        [sys.executable, cli, "--workspace", ws, "--json", "run-cycle", "--objective-id", "cli-obj-01"],
        capture_output=True,
        text=True,
    )
    assert pre_gate.returncode == 1
    assert "GovernanceAuthorizationError" in pre_gate.stderr

    dec = run_cli(
        "owner-decision",
        "--objective-id",
        "cli-obj-01",
        "--decision",
        "APPROVE",
        "--rationale",
        "CLI approved",
        "--owner-secret",
        TEST_OWNER_SECRET,
    )
    assert dec["decision"] == "APPROVE"

    cyc = run_cli("run-cycle", "--objective-id", "cli-obj-01", "--dry-run")
    assert cyc["cycle"]["status"] == "SIMULATED_DRY_RUN"
    assert cyc["objective_status"] == "APPROVED"
    assert all(k["status"] == "SIMULATED_DRY_RUN" for k in cyc["kpi_results"])

    # Live CLI execution without --metrics-file MUST be rejected cleanly
    live_no_metrics = subprocess.run(
        [sys.executable, cli, "--workspace", ws, "--json", "run-cycle", "--objective-id", "cli-obj-01", "--live"],
        capture_output=True,
        text=True,
    )
    assert live_no_metrics.returncode == 1
    assert "GovernanceWorkflowError" in live_no_metrics.stderr

    # Provide real workspace evidence & measured KPIs via --metrics-file
    from scripts.security import sha256_file
    ws_path = Path(ws)
    ev_log = ws_path / "cli_verification.log"
    ev_log.write_text("All CLI verification checks passed cleanly.\n", encoding="utf-8")
    metrics_json = ws_path / "cli_metrics.json"
    metrics_json.write_text(
        json.dumps(
            {
                "actions_executed": ["Executed full CLI check suite."],
                "evidence": [
                    {
                        "evidence_type": "verification_log",
                        "description": "Verified CLI execution log",
                        "artifact_path": "cli_verification.log",
                        "checksum_sha256": sha256_file(ev_log),
                        "verified": True,
                    }
                ],
                "kpi_results": [
                    {"name": "CLI Pass Rate", "target": "100", "actual": "100", "unit": "%", "status": "PASS"}
                ],
            }
        ),
        encoding="utf-8",
    )
    live_cyc = run_cli("run-cycle", "--objective-id", "cli-obj-01", "--live", "--metrics-file", "cli_metrics.json")
    assert live_cyc["cycle"]["status"] == "COMPLETED"
    assert live_cyc["objective_status"] == "COMPLETED"


def test_duplicate_execution_prevention_and_interrupted_recovery(tmp_path: Path) -> None:
    engine = _create_approved_objective(tmp_path, "rec-01", max_iterations=4)

    # Simulate an active lock preventing duplicate concurrent run
    lock_file = engine.locks_dir / "rec-01.lock"
    active_lock = ExecutionLock(lock_file, "rec-01", "concurrent-run")
    active_lock.acquire()
    try:
        with pytest.raises(DuplicateExecutionError):
            engine.execute_pdca_cycle("rec-01")
    finally:
        active_lock.release()

    # Simulate crash mid-DO phase leaving cycle open and lock dangling
    interrupted = engine.execute_pdca_cycle("rec-01", simulate_interrupt_after_phase="DO")
    assert interrupted["status"] == "INTERRUPTED_AT_DO"
    assert lock_file.exists()

    # Subsequent execution refuses until explicit recovery runs
    with pytest.raises(GovernanceWorkflowError, match="Interrupted cycle"):
        engine.execute_pdca_cycle("rec-01")

    rec_res = engine.recover_interrupted("rec-01")
    assert rec_res["lock_cleared"] is True
    assert len(rec_res["recovered_cycles"]) == 1
    assert rec_res["restored_status"] == "APPROVED"

    # Re-instantiate fresh engine to verify persistent SQLite recovery & hash-chained audit log
    fresh_engine = QualityBoardEngine(tmp_path)
    cycles = fresh_engine.store.get_cycles("rec-01")
    assert cycles[0]["status"] == "RECOVERED"
    audit_ok, audit_errors = fresh_engine.store.verify_audit_chain()
    assert audit_ok and not audit_errors


def test_all_ten_reports_generate_cleanly_with_cli_and_scheduler_guidance(tmp_path: Path) -> None:
    engine = _create_approved_objective(tmp_path, "rep-01", max_iterations=2)
    engine.execute_pdca_cycle("rep-01")

    for rtype in REPORT_TYPES:
        out_file = tmp_path / "reports" / f"{rtype}.md"
        res = generate_report(engine, "rep-01", rtype, output_path=out_file)
        assert out_file.exists()
        content = res["content"]
        assert "{{" not in content and "}}" not in content
        assert "rep-01" in content

    sched = generate_scheduler_guidance(
        objective_id="rep-01",
        frequency="daily",
        workspace_root=tmp_path,
        cli_script_path=SKILL_ROOT / "scripts" / "qualityboard_cli.py",
    )
    assert sched["auto_registered"] is False
    assert "Register-ScheduledTask" in sched["windows_task_scheduler"]
    assert "0 8 * * *" in sched["posix_cron"]

    # Smoke-test CLI status command
    proc = subprocess.run(
        [
            sys.executable,
            str(SKILL_ROOT / "scripts" / "qualityboard_cli.py"),
            "--workspace",
            str(tmp_path),
            "--json",
            "status",
            "--objective-id",
            "rep-01",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    parsed = json.loads(proc.stdout)
    assert parsed["objective"]["id"] == "rep-01"


def test_finding_auto_resolution_requires_verified_remediation_evidence(tmp_path: Path) -> None:
    """Verify Correction 5: OPEN findings resolve ONLY when a non-dry-run cycle verifies matching passing KPI evidence."""
    from scripts.security import sha256_file

    engine = _create_approved_objective(tmp_path, "fnd-01", max_iterations=4, dry_run=False)

    log1 = tmp_path / "run1.log"
    log1.write_text("Failure run 1\n", encoding="utf-8")
    sha1 = sha256_file(log1)

    def fail_eval(_it: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        return {
            "evidence": [{"description": "Run 1 log", "artifact_path": "run1.log", "checksum_sha256": sha1, "verified": True}],
            "kpi_results": [{"name": "Test Pass Rate", "target": "100", "actual": "60", "unit": "%", "status": "FAIL"}],
        }

    engine.execute_pdca_cycle("fnd-01", kpi_evaluator=fail_eval)
    open_findings = [f for f in engine.store.get_findings("fnd-01") if f["status"] == "OPEN"]
    assert len(open_findings) == 1
    assert open_findings[0]["kpi_name"] == "Test Pass Rate"

    # Dry-run MUST NOT resolve OPEN findings even if evaluator reports PASS
    def fake_pass_eval(_it: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        return {
            "evidence": [{"description": "Dry run trace", "artifact_path": "run1.log", "checksum_sha256": sha1, "verified": True}],
            "kpi_results": [{"name": "Test Pass Rate", "target": "100", "actual": "100", "unit": "%", "status": "PASS"}],
        }

    dry_res = engine.execute_pdca_cycle("fnd-01", dry_run=True, kpi_evaluator=fake_pass_eval)
    assert dry_res["cycle"]["status"] == "SIMULATED_DRY_RUN"
    assert [f for f in engine.store.get_findings("fnd-01") if f["status"] == "OPEN"]

    # Live cycle with mismatched checksum MUST downgrade PASS to UNVERIFIED and keep finding OPEN
    def bad_sha_eval(_it: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        return {
            "evidence": [{"description": "Tampered sha", "artifact_path": "run1.log", "checksum_sha256": "0" * 64, "verified": True}],
            "kpi_results": [{"name": "Test Pass Rate", "target": "100", "actual": "100", "unit": "%", "status": "PASS"}],
        }

    bad_res = engine.execute_pdca_cycle("fnd-01", dry_run=False, kpi_evaluator=bad_sha_eval)
    assert bad_res["kpi_results"][0]["status"] == "UNVERIFIED"
    assert len([f for f in engine.store.get_findings("fnd-01") if f["status"] == "OPEN"]) == 1

    # Live cycle with genuine verified remediation evidence resolves the OPEN finding to VERIFIED_RESOLVED
    log2 = tmp_path / "run2.log"
    log2.write_text("Clean pass run 2\n", encoding="utf-8")
    sha2 = sha256_file(log2)

    def pass_eval(_it: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        return {
            "evidence": [{"description": "Run 2 verified pass", "artifact_path": "run2.log", "checksum_sha256": sha2, "verified": True}],
            "kpi_results": [{"name": "Test Pass Rate", "target": "100", "actual": "100", "unit": "%", "status": "PASS"}],
        }

    pass_res = engine.execute_pdca_cycle("fnd-01", dry_run=False, kpi_evaluator=pass_eval)
    assert pass_res["objective_status"] == "COMPLETED"
    assert len(pass_res["resolved_findings"]) == 1
    findings = engine.store.get_findings("fnd-01")
    assert findings[0]["status"] == "VERIFIED_RESOLVED"
    assert findings[0]["resolved_cycle_id"] == pass_res["cycle"]["id"]
    assert findings[0]["resolution_evidence_ref"] == "run2.log"


def test_ai_self_approval_blocked_and_owner_secret_hmac_enforced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify Correction 2: AI actors/channels cannot self-approve, and QUALITYBOARD_OWNER_SECRET enforces HMAC/secret."""
    from scripts.security import compute_hmac_tag

    engine = QualityBoardEngine(tmp_path)
    engine.intake_objective(
        objective_id="auth-01",
        title="Approval Authentication Check",
        objective_text="Ensure AI roles cannot self-approve.",
        expected_outcomes=["Human-only sign-off"],
        scope="Local gate",
        success_criteria=["AI approval rejected"],
    )
    engine.run_simulated_executive_panel("auth-01")
    engine.convene_board_meeting("auth-01")
    engine.draft_action_plan(
        objective_id="auth-01",
        deliverables=["Plan"],
        kpis=[{"name": "Gate", "target": "100", "unit": "%"}],
        quality_standards=["Fail closed"],
        acceptance_criteria=["Gate == 100%"],
    )

    for bad_actor in ("CEO", "CQO", "CTO", "CRO", "AI", "Subagent", "AGENT_1"):
        with pytest.raises(GovernanceAuthorizationError, match="Autonomous AI self-approval blocked"):
            engine.record_owner_decision(
                objective_id="auth-01",
                decision_input="APPROVE",
                owner_name=bad_actor,
            )

    with pytest.raises(GovernanceAuthorizationError, match="Autonomous approval channel"):
        engine.record_owner_decision(
            objective_id="auth-01",
            decision_input="APPROVE",
            owner_name="Ahmed Alansari",
            approval_channel="ai_agent",
        )

    monkeypatch.setenv("QUALITYBOARD_OWNER_SECRET", TEST_OWNER_SECRET)
    with pytest.raises(GovernanceAuthorizationError, match="Owner secret verification failed"):
        engine.record_owner_decision(
            objective_id="auth-01",
            decision_input="APPROVE",
            owner_name="Ahmed Alansari",
            owner_secret="wrong-secret",
        )

    challenge_hash = engine.store.get_latest_plan("auth-01")["approval_challenge_hash"]
    valid_hmac = compute_hmac_tag(TEST_OWNER_SECRET, f"auth-01:1:APPROVE:{challenge_hash}")
    dec = engine.record_owner_decision(
        objective_id="auth-01",
        decision_input="APPROVE",
        owner_name="Ahmed Alansari",
        owner_secret=valid_hmac,
    )
    assert dec["decision"] == "APPROVE"
    assert engine.store.get_objective("auth-01")["status"] == "APPROVED"


def test_multiday_custom_scheduling_and_recurrence_drift_prevention(tmp_path: Path) -> None:
    """Verify Correction 7: multi-day intervals (48h, 72h, 36h, 12h) never clamp silently and drift is blocked."""
    sched_48 = generate_scheduler_guidance(
        objective_id="sched-01",
        frequency="custom",
        workspace_root=tmp_path,
        cli_script_path=SKILL_ROOT / "scripts" / "qualityboard_cli.py",
        custom_interval_hours=48,
        metrics_file="metrics/latest.json",
    )
    assert sched_48["cron_supported"] is False
    assert "*/2 " not in sched_48["posix_cron"]
    assert "*/23" not in sched_48["posix_cron"]
    assert "<Interval>PT48H</Interval>" in sched_48["windows_task_scheduler"]
    assert "OnUnitActiveSec=48h" in sched_48["systemd_timer"]
    assert "--enforce-custom-hours 48" in sched_48["execution_command"]

    sched_12 = generate_scheduler_guidance(
        objective_id="sched-01",
        frequency="custom",
        workspace_root=tmp_path,
        cli_script_path=SKILL_ROOT / "scripts" / "qualityboard_cli.py",
        custom_interval_hours=12,
    )
    assert "0 */12 * * *" in sched_12["posix_cron"]

    sched_36 = generate_scheduler_guidance(
        objective_id="sched-01",
        frequency="custom",
        workspace_root=tmp_path,
        cli_script_path=SKILL_ROOT / "scripts" / "qualityboard_cli.py",
        custom_interval_hours=36,
    )
    assert sched_36["cron_supported"] is False
    assert "OnUnitActiveSec=36h" in sched_36["systemd_timer"]

    # Enforce recurrence drift guard at runtime
    engine = _create_approved_objective(tmp_path, "drift-01", frequency="daily")
    with pytest.raises(GovernanceAuthorizationError, match="Recurrence drift blocked"):
        engine.execute_pdca_cycle("drift-01", enforce_frequency="weekly")
    with pytest.raises(GovernanceAuthorizationError, match="Recurrence drift blocked"):
        engine.execute_pdca_cycle("drift-01", enforce_custom_hours=48)


def test_dynamic_executive_deliberation_and_full_history_in_final_report(tmp_path: Path) -> None:
    """Verify Corrections 8 & 9: distinct grounded panels and full multi-version history in final report."""
    from scripts.security import sha256_file

    ws_a = tmp_path / "ws_alpha"
    (ws_a / "src").mkdir(parents=True)
    (ws_a / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")
    (ws_a / "metrics.json").write_text("{}", encoding="utf-8")

    eng_a = QualityBoardEngine(ws_a)
    eng_a.intake_objective(
        objective_id="hist-alpha",
        title="Production Database Migration Audit",
        objective_text="Validate zero data loss across schema migration.",
        expected_outcomes=["Zero missing rows"],
        scope="Local migration script dry check",
        constraints=[],  # Intentionally empty on high-risk keywords to elicit distinct CRO objection
        priority="critical",
        execution_frequency="single",
        success_criteria=["qualitative improvement without numbers"],
        dry_run=False,
    )
    panel_v1 = eng_a.run_simulated_executive_panel("hist-alpha", cycle_version=1)
    by_role_v1 = {a["role"]: a for a in panel_v1["assessments"]}
    assert by_role_v1["CEO"]["objection_logged"] is True
    assert by_role_v1["CQO"]["objection_logged"] is True
    assert by_role_v1["CRO"]["objection_logged"] is True
    assert "Non-quantitative success criterion" in " ".join(by_role_v1["CQO"]["challenges"])
    assert "metrics.json" in " ".join(by_role_v1["CTO"]["findings"])

    eng_a.convene_board_meeting("hist-alpha", cycle_version=1)
    eng_a.draft_action_plan(
        objective_id="hist-alpha",
        deliverables=["Migration Audit v1"],
        kpis=[{"name": "Row Parity", "target": "100", "unit": "%"}],
        quality_standards=["Row hash audit"],
        acceptance_criteria=["Row Parity == 100%"],
        max_iterations=3,
    )
    eng_a.record_owner_decision(
        objective_id="hist-alpha",
        decision_input="REJECT",
        owner_name="Ahmed Alansari",
        rationale="Require 24h post-check cadence and explicit rollback proof.",
        amendments_requested=["Add rollback check", "Set daily cadence"],
    )

    # Revision v2 incorporates Owner rejection rationale
    panel_v2 = eng_a.run_simulated_executive_panel("hist-alpha", cycle_version=2)
    by_role_v2 = {a["role"]: a for a in panel_v2["assessments"]}
    assert any("prior Owner REJECT" in f for f in by_role_v2["CEO"]["findings"])

    mtg_v2 = eng_a.convene_board_meeting("hist-alpha", cycle_version=2)
    assert any("Revision mandate from Owner REJECT" in p for p in mtg_v2["discussion_points"])

    eng_a.draft_action_plan(
        objective_id="hist-alpha",
        deliverables=["Migration Audit v2", "Rollback Verification"],
        kpis=[{"name": "Row Parity", "target": "100", "unit": "%"}],
        quality_standards=["Row hash audit", "Rollback verified"],
        acceptance_criteria=["Row Parity == 100%"],
        execution_frequency="daily",
        max_iterations=3,
    )
    eng_a.record_owner_decision(
        objective_id="hist-alpha",
        decision_input="APPROVE",
        owner_secret=TEST_OWNER_SECRET,
        owner_name="Ahmed Alansari",
        rationale="v2 addresses rollback requirements.",
    )

    proof = ws_a / "parity_proof.log"
    proof.write_text("100% row parity and rollback verified.\n", encoding="utf-8")
    proof_sha = sha256_file(proof)

    def eval_v2(_it: int, _obj: dict[str, Any], _plan: dict[str, Any]) -> dict[str, Any]:
        return {
            "evidence": [{"description": "Parity & rollback proof", "artifact_path": "parity_proof.log", "checksum_sha256": proof_sha, "verified": True}],
            "kpi_results": [{"name": "Row Parity", "target": "100", "actual": "100", "unit": "%", "status": "PASS"}],
        }

    eng_a.execute_pdca_cycle("hist-alpha", dry_run=False, kpi_evaluator=eval_v2)

    state = eng_a.get_full_state("hist-alpha")
    assert len(state["all_assessments"]) == 8  # 4 from v1 + 4 from v2
    assert len(state["all_board_meetings"]) == 2
    assert len(state["all_action_plans"]) == 2
    assert len(state["approvals"]) == 2

    final_rep = generate_report(eng_a, "hist-alpha", "final-completion-report")
    content = final_rep["content"]
    assert "Cycle Version v1" in content
    assert "Cycle Version v2" in content
    assert "Board Meeting v1" in content
    assert "Board Meeting v2" in content
    assert "| v1 |" in content and "| v2 |" in content
    assert "Require 24h post-check cadence" in content
    assert "v2 addresses rollback requirements." in content
    assert "VERIFIED" in content

