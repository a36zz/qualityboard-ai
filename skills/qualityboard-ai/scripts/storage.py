"""SQLite persistent memory and tamper-evident audit storage for QualityBoard AI."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .security import (
    find_arabic_script_issues,
    redact_structure,
    resolve_safe_path,
    sha256_text,
    utc_now_iso,
)

SCHEMA_VERSION = 2

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS objectives (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    normalized_objective_en TEXT NOT NULL,
    expected_outcomes_json TEXT NOT NULL,
    scope TEXT NOT NULL,
    constraints_json TEXT NOT NULL,
    resources_json TEXT NOT NULL,
    priority TEXT NOT NULL,
    execution_frequency TEXT NOT NULL,
    custom_interval_hours INTEGER NOT NULL DEFAULT 24,
    success_criteria_json TEXT NOT NULL,
    source_language TEXT NOT NULL,
    translation_note TEXT NOT NULL,
    status TEXT NOT NULL,
    read_only INTEGER NOT NULL DEFAULT 0,
    dry_run INTEGER NOT NULL DEFAULT 0,
    active_plan_version INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS executive_assessments (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    cycle_version INTEGER NOT NULL,
    role TEXT NOT NULL,
    execution_mode TEXT NOT NULL,
    limitation_disclosed INTEGER NOT NULL,
    limitation_note TEXT NOT NULL,
    summary TEXT NOT NULL,
    findings_json TEXT NOT NULL,
    recommendations_json TEXT NOT NULL,
    challenges_json TEXT NOT NULL,
    assumptions_json TEXT NOT NULL,
    uncertainties_json TEXT NOT NULL,
    alternatives_json TEXT NOT NULL,
    measurable_outcomes_json TEXT NOT NULL,
    objection_logged INTEGER NOT NULL DEFAULT 0,
    objection_detail TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(objective_id, cycle_version, role)
);

CREATE TABLE IF NOT EXISTS board_meetings (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    cycle_version INTEGER NOT NULL,
    agenda_json TEXT NOT NULL,
    executive_positions_json TEXT NOT NULL,
    discussion_points_json TEXT NOT NULL,
    challenges_and_objections_json TEXT NOT NULL,
    alternative_solutions_json TEXT NOT NULL,
    risk_analysis_summary TEXT NOT NULL,
    final_recommendations_json TEXT NOT NULL,
    dissenting_opinions_json TEXT NOT NULL,
    assigned_responsibilities_json TEXT NOT NULL,
    resolutions_json TEXT NOT NULL,
    minutes_summary TEXT NOT NULL,
    held_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS action_plans (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    status TEXT NOT NULL,
    objective_summary TEXT NOT NULL,
    approved_scope_proposal TEXT NOT NULL,
    deliverables_json TEXT NOT NULL,
    responsibilities_json TEXT NOT NULL,
    kpis_json TEXT NOT NULL,
    quality_standards_json TEXT NOT NULL,
    acceptance_criteria_json TEXT NOT NULL,
    risk_register_summary_json TEXT NOT NULL,
    resource_requirements_json TEXT NOT NULL,
    execution_frequency TEXT NOT NULL,
    custom_interval_hours INTEGER NOT NULL DEFAULT 24,
    escalation_rules_json TEXT NOT NULL,
    max_iterations INTEGER NOT NULL,
    time_limit_seconds INTEGER NOT NULL,
    resource_limit_json TEXT NOT NULL,
    budget_limit_usd REAL NOT NULL,
    stop_conditions_json TEXT NOT NULL,
    material_change_flag INTEGER NOT NULL DEFAULT 0,
    approval_challenge_hash TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(objective_id, version)
);

CREATE TABLE IF NOT EXISTS approval_records (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    plan_id TEXT NOT NULL REFERENCES action_plans(id) ON DELETE CASCADE,
    plan_version INTEGER NOT NULL,
    decision TEXT NOT NULL,
    owner_name TEXT NOT NULL,
    approval_channel TEXT NOT NULL DEFAULT 'owner_verified',
    decision_source_language TEXT NOT NULL,
    rationale TEXT NOT NULL,
    amendments_requested_json TEXT NOT NULL,
    decided_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pdca_cycles (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    plan_id TEXT NOT NULL REFERENCES action_plans(id) ON DELETE CASCADE,
    plan_version INTEGER NOT NULL,
    iteration_number INTEGER NOT NULL,
    status TEXT NOT NULL,
    dry_run INTEGER NOT NULL,
    read_only INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    duration_seconds REAL NOT NULL DEFAULT 0.0,
    budget_spent_usd REAL NOT NULL DEFAULT 0.0,
    resource_usage_json TEXT NOT NULL,
    plan_notes_json TEXT NOT NULL,
    do_notes_json TEXT NOT NULL,
    check_notes_json TEXT NOT NULL,
    act_notes_json TEXT NOT NULL,
    execution_summary TEXT NOT NULL DEFAULT '',
    quality_assessment TEXT NOT NULL DEFAULT '',
    performance_results_json TEXT NOT NULL,
    improvement_recommendations_json TEXT NOT NULL,
    next_cycle_plan_json TEXT NOT NULL,
    requires_renewed_approval INTEGER NOT NULL DEFAULT 0,
    escalation_triggered INTEGER NOT NULL DEFAULT 0,
    UNIQUE(objective_id, plan_version, iteration_number)
);

CREATE TABLE IF NOT EXISTS kpi_history (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    cycle_id TEXT NOT NULL REFERENCES pdca_cycles(id) ON DELETE CASCADE,
    iteration_number INTEGER NOT NULL,
    kpi_name TEXT NOT NULL,
    target_value TEXT NOT NULL,
    actual_value TEXT NOT NULL,
    unit TEXT NOT NULL,
    status TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_register (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    risk_code TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    owner_role TEXT NOT NULL,
    likelihood TEXT NOT NULL,
    impact TEXT NOT NULL,
    severity_score INTEGER NOT NULL,
    status TEXT NOT NULL,
    mitigation_plan TEXT NOT NULL,
    trigger_condition TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(objective_id, risk_code)
);

CREATE TABLE IF NOT EXISTS quality_findings (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    cycle_id TEXT,
    finding_code TEXT NOT NULL,
    kpi_name TEXT NOT NULL DEFAULT '',
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    acceptance_criterion_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    evidence_summary TEXT NOT NULL,
    resolved_cycle_id TEXT NOT NULL DEFAULT '',
    resolution_evidence_ref TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_evidence (
    id TEXT PRIMARY KEY,
    objective_id TEXT NOT NULL REFERENCES objectives(id) ON DELETE CASCADE,
    cycle_id TEXT REFERENCES pdca_cycles(id) ON DELETE CASCADE,
    evidence_type TEXT NOT NULL,
    description TEXT NOT NULL,
    artifact_path TEXT NOT NULL,
    checksum_sha256 TEXT NOT NULL,
    verified INTEGER NOT NULL,
    metadata_json TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    objective_id TEXT,
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    detail_json TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def _to_json(data: Any) -> str:
    safe = redact_structure(data)
    serialized = json.dumps(safe, ensure_ascii=True, sort_keys=True)
    issues = find_arabic_script_issues(serialized)
    if issues:
        raise ValueError(f"English-only persistence violation: {issues[0]}")
    return serialized


def _assert_english_text(value: str, field_name: str) -> str:
    issues = find_arabic_script_issues(value)
    if issues:
        raise ValueError(f"English-only violation in '{field_name}': {issues[0]}")
    return value


class QualityBoardStore:
    """Transactional SQLite store with hash-chained audit trail."""

    def __init__(self, workspace_root: str | Path, db_path: str | Path | None = None) -> None:
        self.workspace_root = Path(workspace_root).resolve(strict=False)
        if db_path is None:
            candidate = self.workspace_root / ".qualityboard" / "qualityboard.db"
        else:
            candidate = db_path
        self.db_path = resolve_safe_path(self.workspace_root, candidate, allow_missing=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self, *, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None if immediate else "")
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if immediate:
            conn.execute("BEGIN IMMEDIATE;")
        try:
            yield conn
            if conn.in_transaction:
                conn.commit()
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create schema tables if missing and apply additive v2 column migrations cleanly."""
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            self._ensure_column(conn, "objectives", "custom_interval_hours", "INTEGER NOT NULL DEFAULT 24")
            self._ensure_column(conn, "action_plans", "custom_interval_hours", "INTEGER NOT NULL DEFAULT 24")
            self._ensure_column(conn, "action_plans", "approval_challenge_hash", "TEXT NOT NULL DEFAULT ''")
            self._ensure_column(conn, "approval_records", "approval_channel", "TEXT NOT NULL DEFAULT 'owner_verified'")
            self._ensure_column(conn, "quality_findings", "kpi_name", "TEXT NOT NULL DEFAULT ''")
            self._ensure_column(conn, "quality_findings", "resolved_cycle_id", "TEXT NOT NULL DEFAULT ''")
            self._ensure_column(conn, "quality_findings", "resolution_evidence_ref", "TEXT NOT NULL DEFAULT ''")

            existing = conn.execute(
                "SELECT version FROM schema_migrations WHERE version = ?", (SCHEMA_VERSION,)
            ).fetchone()
            if existing is None:
                conn.execute(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                    (SCHEMA_VERSION, utc_now_iso()),
                )

    @staticmethod
    def _ensure_column(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
        cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")

    def append_audit_event(
        self,
        *,
        objective_id: str | None,
        event_type: str,
        actor: str,
        detail: dict[str, Any],
        conn: sqlite3.Connection | None = None,
    ) -> str:
        """Append a hash-chained entry to the immutable audit log."""
        event_id = _new_id("aud")
        created_at = utc_now_iso()
        detail_json = _to_json(detail)

        def _insert(c: sqlite3.Connection) -> None:
            last = c.execute("SELECT entry_hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
            prev_hash = last["entry_hash"] if last else "GENESIS"
            payload = f"{prev_hash}|{event_id}|{objective_id or ''}|{event_type}|{actor}|{detail_json}|{created_at}"
            entry_hash = sha256_text(payload)
            c.execute(
                """
                INSERT INTO audit_log (id, objective_id, event_type, actor, detail_json, prev_hash, entry_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (event_id, objective_id, event_type, actor, detail_json, prev_hash, entry_hash, created_at),
            )

        if conn is not None:
            _insert(conn)
        else:
            with self.connect(immediate=True) as c:
                _insert(c)
        return event_id

    def verify_audit_chain(self) -> tuple[bool, list[str]]:
        """Verify cryptographic hash chain integrity across all audit log entries."""
        errors: list[str] = []
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM audit_log ORDER BY seq ASC").fetchall()
        expected_prev = "GENESIS"
        for row in rows:
            if row["prev_hash"] != expected_prev:
                errors.append(
                    f"Audit seq {row['seq']} prev_hash mismatch: expected {expected_prev}, got {row['prev_hash']}"
                )
            payload = (
                f"{row['prev_hash']}|{row['id']}|{row['objective_id'] or ''}|"
                f"{row['event_type']}|{row['actor']}|{row['detail_json']}|{row['created_at']}"
            )
            calc_hash = sha256_text(payload)
            if calc_hash != row["entry_hash"]:
                errors.append(f"Audit seq {row['seq']} entry_hash mismatch")
            expected_prev = row["entry_hash"]
        return len(errors) == 0, errors

    def create_objective(self, record: dict[str, Any]) -> None:
        _assert_english_text(record["title"], "title")
        _assert_english_text(record["normalized_objective_en"], "normalized_objective_en")
        _assert_english_text(record["scope"], "scope")
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO objectives (
                    id, title, normalized_objective_en, expected_outcomes_json, scope,
                    constraints_json, resources_json, priority, execution_frequency,
                    custom_interval_hours, success_criteria_json, source_language, translation_note,
                    status, read_only, dry_run, active_plan_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["id"],
                    record["title"],
                    record["normalized_objective_en"],
                    _to_json(record["expected_outcomes"]),
                    record["scope"],
                    _to_json(record["constraints"]),
                    _to_json(record["resources"]),
                    record["priority"],
                    record["execution_frequency"],
                    int(record.get("custom_interval_hours", 24)),
                    _to_json(record["success_criteria"]),
                    record["source_language"],
                    record["translation_note"],
                    record["status"],
                    1 if record.get("read_only") else 0,
                    1 if record.get("dry_run") else 0,
                    record.get("active_plan_version", 0),
                    record["created_at"],
                    record["updated_at"],
                ),
            )
            self.append_audit_event(
                objective_id=record["id"],
                event_type="OBJECTIVE_CREATED",
                actor="OWNER_INTAKE",
                detail={"title": record["title"], "status": record["status"]},
                conn=conn,
            )

    def get_objective(self, objective_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM objectives WHERE id = ?", (objective_id,)).fetchone()
        if row is None:
            return None
        return self._decode_objective(row)

    def list_objectives(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM objectives ORDER BY created_at DESC").fetchall()
        return [self._decode_objective(r) for r in rows]

    def update_objective_status(
        self,
        objective_id: str,
        status: str,
        *,
        active_plan_version: int | None = None,
        actor: str = "GOVERNANCE_ENGINE",
        reason: str = "",
        expected_state: tuple[str, int] | None = None,
    ) -> bool:
        now = utc_now_iso()
        with self.connect(immediate=True) as conn:
            if expected_state is not None and conn.execute(
                "SELECT 1 FROM objectives WHERE id = ? AND status = ? AND active_plan_version = ?",
                (objective_id, *expected_state),
            ).fetchone() is None:
                return False
            if active_plan_version is not None:
                conn.execute(
                    "UPDATE objectives SET status = ?, active_plan_version = ?, updated_at = ? WHERE id = ?",
                    (status, active_plan_version, now, objective_id),
                )
            else:
                conn.execute(
                    "UPDATE objectives SET status = ?, updated_at = ? WHERE id = ?",
                    (status, now, objective_id),
                )
            self.append_audit_event(
                objective_id=objective_id,
                event_type="OBJECTIVE_STATUS_CHANGED",
                actor=actor,
                detail={"status": status, "active_plan_version": active_plan_version, "reason": reason},
                conn=conn,
            )
        return True

    def save_assessment(
        self,
        assessment: dict[str, Any],
        *,
        required_roles: tuple[str, ...] | None = None,
    ) -> tuple[str, list[str]]:
        assessment_id = assessment.get("id") or _new_id("asm")
        _assert_english_text(assessment["summary"], "summary")
        _assert_english_text(assessment.get("limitation_note", ""), "limitation_note")
        _assert_english_text(assessment.get("objection_detail", ""), "objection_detail")
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO executive_assessments (
                    id, objective_id, cycle_version, role, execution_mode,
                    limitation_disclosed, limitation_note, summary, findings_json,
                    recommendations_json, challenges_json, assumptions_json,
                    uncertainties_json, alternatives_json, measurable_outcomes_json,
                    objection_logged, objection_detail, confidence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(objective_id, cycle_version, role) DO UPDATE SET
                    execution_mode = excluded.execution_mode,
                    limitation_disclosed = excluded.limitation_disclosed,
                    limitation_note = excluded.limitation_note,
                    summary = excluded.summary,
                    findings_json = excluded.findings_json,
                    recommendations_json = excluded.recommendations_json,
                    challenges_json = excluded.challenges_json,
                    assumptions_json = excluded.assumptions_json,
                    uncertainties_json = excluded.uncertainties_json,
                    alternatives_json = excluded.alternatives_json,
                    measurable_outcomes_json = excluded.measurable_outcomes_json,
                    objection_logged = excluded.objection_logged,
                    objection_detail = excluded.objection_detail,
                    confidence = excluded.confidence,
                    created_at = excluded.created_at
                """,
                (
                    assessment_id,
                    assessment["objective_id"],
                    assessment["cycle_version"],
                    assessment["role"],
                    assessment["execution_mode"],
                    1 if assessment["limitation_disclosed"] else 0,
                    assessment.get("limitation_note", ""),
                    assessment["summary"],
                    _to_json(assessment["findings"]),
                    _to_json(assessment["recommendations"]),
                    _to_json(assessment["challenges"]),
                    _to_json(assessment["assumptions"]),
                    _to_json(assessment["uncertainties"]),
                    _to_json(assessment["alternatives"]),
                    _to_json(assessment["measurable_outcomes"]),
                    1 if assessment.get("objection_logged") else 0,
                    assessment.get("objection_detail", ""),
                    float(assessment["confidence"]),
                    assessment["created_at"],
                ),
            )
            self.append_audit_event(
                objective_id=assessment["objective_id"],
                event_type="EXECUTIVE_ASSESSMENT_RECORDED",
                actor=assessment["role"],
                detail={
                    "cycle_version": assessment["cycle_version"],
                    "execution_mode": assessment["execution_mode"],
                    "objection_logged": bool(assessment.get("objection_logged")),
                },
                conn=conn,
            )
            role_rows = conn.execute(
                "SELECT role FROM executive_assessments WHERE objective_id = ? AND cycle_version = ?",
                (assessment["objective_id"], assessment["cycle_version"]),
            ).fetchall()
            present_roles = sorted({r["role"] for r in role_rows})
            if required_roles and set(present_roles) == set(required_roles):
                obj_row = conn.execute(
                    "SELECT status FROM objectives WHERE id = ?",
                    (assessment["objective_id"],),
                ).fetchone()
                if obj_row and obj_row["status"] != "ASSESSMENTS_COMPLETE":
                    now = utc_now_iso()
                    conn.execute(
                        "UPDATE objectives SET status = ?, updated_at = ? WHERE id = ?",
                        ("ASSESSMENTS_COMPLETE", now, assessment["objective_id"]),
                    )
                    self.append_audit_event(
                        objective_id=assessment["objective_id"],
                        event_type="OBJECTIVE_STATUS_CHANGED",
                        actor="EXECUTIVE_PANEL",
                        detail={
                            "status": "ASSESSMENTS_COMPLETE",
                            "active_plan_version": None,
                            "reason": f"All 4 independent assessments recorded for cycle v{assessment['cycle_version']}",
                        },
                        conn=conn,
                    )
        return assessment_id, present_roles

    def get_assessments(self, objective_id: str, cycle_version: int) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM executive_assessments WHERE objective_id = ? AND cycle_version = ? ORDER BY role ASC",
                (objective_id, cycle_version),
            ).fetchall()
        return [self._decode_assessment(r) for r in rows]

    def get_all_assessments(self, objective_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM executive_assessments WHERE objective_id = ? ORDER BY cycle_version ASC, role ASC",
                (objective_id,),
            ).fetchall()
        return [self._decode_assessment(r) for r in rows]

    def save_board_meeting(self, meeting: dict[str, Any]) -> str:
        meeting_id = meeting.get("id") or _new_id("mtg")
        _assert_english_text(meeting["risk_analysis_summary"], "risk_analysis_summary")
        _assert_english_text(meeting["minutes_summary"], "minutes_summary")
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO board_meetings (
                    id, objective_id, cycle_version, agenda_json, executive_positions_json,
                    discussion_points_json, challenges_and_objections_json,
                    alternative_solutions_json, risk_analysis_summary,
                    final_recommendations_json, dissenting_opinions_json,
                    assigned_responsibilities_json, resolutions_json, minutes_summary, held_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    meeting_id,
                    meeting["objective_id"],
                    meeting["cycle_version"],
                    _to_json(meeting["agenda"]),
                    _to_json(meeting["executive_positions"]),
                    _to_json(meeting["discussion_points"]),
                    _to_json(meeting["challenges_and_objections"]),
                    _to_json(meeting["alternative_solutions"]),
                    meeting["risk_analysis_summary"],
                    _to_json(meeting["final_recommendations"]),
                    _to_json(meeting["dissenting_opinions"]),
                    _to_json(meeting["assigned_responsibilities"]),
                    _to_json(meeting["resolutions"]),
                    meeting["minutes_summary"],
                    meeting["held_at"],
                ),
            )
            self.append_audit_event(
                objective_id=meeting["objective_id"],
                event_type="BOARD_MEETING_HELD",
                actor="CEO_CHAIR",
                detail={"meeting_id": meeting_id, "cycle_version": meeting["cycle_version"]},
                conn=conn,
            )
        return meeting_id

    def get_latest_board_meeting(self, objective_id: str, cycle_version: int | None = None) -> dict[str, Any] | None:
        with self.connect() as conn:
            if cycle_version is not None:
                row = conn.execute(
                    "SELECT * FROM board_meetings WHERE objective_id = ? AND cycle_version = ? ORDER BY held_at DESC LIMIT 1",
                    (objective_id, cycle_version),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM board_meetings WHERE objective_id = ? ORDER BY cycle_version DESC, held_at DESC LIMIT 1",
                    (objective_id,),
                ).fetchone()
        if row is None:
            return None
        return self._decode_meeting(row)

    def get_all_board_meetings(self, objective_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM board_meetings WHERE objective_id = ? ORDER BY cycle_version ASC, held_at ASC",
                (objective_id,),
            ).fetchall()
        return [self._decode_meeting(r) for r in rows]

    def save_action_plan(self, plan: dict[str, Any]) -> str:
        plan_id = plan.get("id") or _new_id("pln")
        _assert_english_text(plan["objective_summary"], "objective_summary")
        _assert_english_text(plan["approved_scope_proposal"], "approved_scope_proposal")
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO action_plans (
                    id, objective_id, version, status, objective_summary,
                    approved_scope_proposal, deliverables_json, responsibilities_json,
                    kpis_json, quality_standards_json, acceptance_criteria_json,
                    risk_register_summary_json, resource_requirements_json,
                    execution_frequency, custom_interval_hours, escalation_rules_json, max_iterations,
                    time_limit_seconds, resource_limit_json, budget_limit_usd,
                    stop_conditions_json, material_change_flag, approval_challenge_hash, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plan_id,
                    plan["objective_id"],
                    plan["version"],
                    plan["status"],
                    plan["objective_summary"],
                    plan["approved_scope_proposal"],
                    _to_json(plan["deliverables"]),
                    _to_json(plan["responsibilities"]),
                    _to_json(plan["kpis"]),
                    _to_json(plan["quality_standards"]),
                    _to_json(plan["acceptance_criteria"]),
                    _to_json(plan["risk_register_summary"]),
                    _to_json(plan["resource_requirements"]),
                    plan["execution_frequency"],
                    int(plan.get("custom_interval_hours", 24)),
                    _to_json(plan["escalation_rules"]),
                    int(plan["max_iterations"]),
                    int(plan["time_limit_seconds"]),
                    _to_json(plan["resource_limit"]),
                    float(plan["budget_limit_usd"]),
                    _to_json(plan["stop_conditions"]),
                    1 if plan.get("material_change_flag") else 0,
                    plan.get("approval_challenge_hash", ""),
                    plan["created_at"],
                ),
            )
            self.append_audit_event(
                objective_id=plan["objective_id"],
                event_type="ACTION_PLAN_DRAFTED",
                actor="BOARD_GOVERNANCE",
                detail={"plan_id": plan_id, "version": plan["version"], "status": plan["status"]},
                conn=conn,
            )
        return plan_id

    def get_latest_plan(self, objective_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM action_plans WHERE objective_id = ? ORDER BY version DESC LIMIT 1",
                (objective_id,),
            ).fetchone()
        if row is None:
            return None
        return self._decode_plan(row)

    def get_all_action_plans(self, objective_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM action_plans WHERE objective_id = ? ORDER BY version ASC",
                (objective_id,),
            ).fetchall()
        return [self._decode_plan(r) for r in rows]

    def get_plan_by_version(self, objective_id: str, version: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM action_plans WHERE objective_id = ? AND version = ?",
                (objective_id, version),
            ).fetchone()
        if row is None:
            return None
        return self._decode_plan(row)

    def update_plan_status(self, plan_id: str, status: str) -> None:
        with self.connect(immediate=True) as conn:
            conn.execute("UPDATE action_plans SET status = ? WHERE id = ?", (status, plan_id))

    def record_approval(self, approval: dict[str, Any]) -> str:
        approval_id = approval.get("id") or _new_id("apr")
        _assert_english_text(approval["rationale"], "rationale")
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO approval_records (
                    id, objective_id, plan_id, plan_version, decision, owner_name,
                    approval_channel, decision_source_language, rationale, amendments_requested_json, decided_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    approval_id,
                    approval["objective_id"],
                    approval["plan_id"],
                    approval["plan_version"],
                    approval["decision"],
                    approval["owner_name"],
                    approval.get("approval_channel", "owner_verified"),
                    approval["decision_source_language"],
                    approval["rationale"],
                    _to_json(approval["amendments_requested"]),
                    approval["decided_at"],
                ),
            )
            self.append_audit_event(
                objective_id=approval["objective_id"],
                event_type=f"OWNER_DECISION_{approval['decision']}",
                actor=approval["owner_name"],
                detail={
                    "plan_id": approval["plan_id"],
                    "plan_version": approval["plan_version"],
                    "decision": approval["decision"],
                    "approval_channel": approval.get("approval_channel", "owner_verified"),
                    "rationale": approval["rationale"],
                },
                conn=conn,
            )
        return approval_id

    def get_approvals(self, objective_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM approval_records WHERE objective_id = ? ORDER BY decided_at ASC",
                (objective_id,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "objective_id": r["objective_id"],
                "plan_id": r["plan_id"],
                "plan_version": r["plan_version"],
                "decision": r["decision"],
                "owner_name": r["owner_name"],
                "approval_channel": r["approval_channel"],
                "decision_source_language": r["decision_source_language"],
                "rationale": r["rationale"],
                "amendments_requested": json.loads(r["amendments_requested_json"]),
                "decided_at": r["decided_at"],
            }
            for r in rows
        ]

    def create_cycle(self, cycle: dict[str, Any]) -> str:
        cycle_id = cycle.get("id") or _new_id("cyc")
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO pdca_cycles (
                    id, objective_id, plan_id, plan_version, iteration_number, status,
                    dry_run, read_only, started_at, ended_at, duration_seconds,
                    budget_spent_usd, resource_usage_json, plan_notes_json, do_notes_json,
                    check_notes_json, act_notes_json, execution_summary, quality_assessment,
                    performance_results_json, improvement_recommendations_json,
                    next_cycle_plan_json, requires_renewed_approval, escalation_triggered
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cycle_id,
                    cycle["objective_id"],
                    cycle["plan_id"],
                    cycle["plan_version"],
                    cycle["iteration_number"],
                    cycle["status"],
                    1 if cycle.get("dry_run") else 0,
                    1 if cycle.get("read_only") else 0,
                    cycle["started_at"],
                    cycle.get("ended_at"),
                    float(cycle.get("duration_seconds", 0.0)),
                    float(cycle.get("budget_spent_usd", 0.0)),
                    _to_json(cycle.get("resource_usage", {})),
                    _to_json(cycle.get("plan_notes", {})),
                    _to_json(cycle.get("do_notes", {})),
                    _to_json(cycle.get("check_notes", {})),
                    _to_json(cycle.get("act_notes", {})),
                    cycle.get("execution_summary", ""),
                    cycle.get("quality_assessment", ""),
                    _to_json(cycle.get("performance_results", {})),
                    _to_json(cycle.get("improvement_recommendations", [])),
                    _to_json(cycle.get("next_cycle_plan", {})),
                    1 if cycle.get("requires_renewed_approval") else 0,
                    1 if cycle.get("escalation_triggered") else 0,
                ),
            )
            self.append_audit_event(
                objective_id=cycle["objective_id"],
                event_type="PDCA_CYCLE_STARTED",
                actor="PDCA_RUNNER",
                detail={
                    "cycle_id": cycle_id,
                    "plan_version": cycle["plan_version"],
                    "iteration_number": cycle["iteration_number"],
                    "dry_run": bool(cycle.get("dry_run")),
                },
                conn=conn,
            )
        return cycle_id

    def update_cycle(self, cycle_id: str, updates: dict[str, Any]) -> None:
        json_fields = {
            "resource_usage": "resource_usage_json",
            "plan_notes": "plan_notes_json",
            "do_notes": "do_notes_json",
            "check_notes": "check_notes_json",
            "act_notes": "act_notes_json",
            "performance_results": "performance_results_json",
            "improvement_recommendations": "improvement_recommendations_json",
            "next_cycle_plan": "next_cycle_plan_json",
        }
        assignments: list[str] = []
        values: list[Any] = []
        for key, val in updates.items():
            if key in json_fields:
                assignments.append(f"{json_fields[key]} = ?")
                values.append(_to_json(val))
            elif key in {"requires_renewed_approval", "escalation_triggered", "dry_run", "read_only"}:
                assignments.append(f"{key} = ?")
                values.append(1 if val else 0)
            else:
                if isinstance(val, str):
                    _assert_english_text(val, key)
                assignments.append(f"{key} = ?")
                values.append(val)
        if not assignments:
            return
        values.append(cycle_id)
        sql = f"UPDATE pdca_cycles SET {', '.join(assignments)} WHERE id = ?"
        with self.connect(immediate=True) as conn:
            conn.execute(sql, values)

    def get_cycles(self, objective_id: str, plan_version: int | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if plan_version is not None:
                rows = conn.execute(
                    "SELECT * FROM pdca_cycles WHERE objective_id = ? AND plan_version = ? ORDER BY iteration_number ASC",
                    (objective_id, plan_version),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM pdca_cycles WHERE objective_id = ? ORDER BY plan_version ASC, iteration_number ASC",
                    (objective_id,),
                ).fetchall()
        return [self._decode_cycle(r) for r in rows]

    def record_kpis(self, entries: list[dict[str, Any]]) -> None:
        with self.connect(immediate=True) as conn:
            for item in entries:
                _assert_english_text(item["kpi_name"], "kpi_name")
                conn.execute(
                    """
                    INSERT INTO kpi_history (
                        id, objective_id, cycle_id, iteration_number, kpi_name,
                        target_value, actual_value, unit, status, evidence_ref, recorded_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.get("id") or _new_id("kpi"),
                        item["objective_id"],
                        item["cycle_id"],
                        item["iteration_number"],
                        item["kpi_name"],
                        str(item["target_value"]),
                        str(item["actual_value"]),
                        item["unit"],
                        item["status"],
                        item["evidence_ref"],
                        item.get("recorded_at") or utc_now_iso(),
                    ),
                )

    def get_kpi_history(self, objective_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM kpi_history WHERE objective_id = ? ORDER BY iteration_number ASC, kpi_name ASC",
                (objective_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def upsert_risk(self, risk: dict[str, Any]) -> str:
        risk_id = risk.get("id") or _new_id("rsk")
        _assert_english_text(risk["title"], "risk_title")
        _assert_english_text(risk["mitigation_plan"], "mitigation_plan")
        now = utc_now_iso()
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO risk_register (
                    id, objective_id, risk_code, title, category, owner_role,
                    likelihood, impact, severity_score, status, mitigation_plan,
                    trigger_condition, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(objective_id, risk_code) DO UPDATE SET
                    title = excluded.title,
                    category = excluded.category,
                    owner_role = excluded.owner_role,
                    likelihood = excluded.likelihood,
                    impact = excluded.impact,
                    severity_score = excluded.severity_score,
                    status = excluded.status,
                    mitigation_plan = excluded.mitigation_plan,
                    trigger_condition = excluded.trigger_condition,
                    updated_at = excluded.updated_at
                """,
                (
                    risk_id,
                    risk["objective_id"],
                    risk["risk_code"],
                    risk["title"],
                    risk["category"],
                    risk["owner_role"],
                    risk["likelihood"],
                    risk["impact"],
                    int(risk["severity_score"]),
                    risk["status"],
                    risk["mitigation_plan"],
                    risk["trigger_condition"],
                    risk.get("created_at") or now,
                    now,
                ),
            )
        return risk_id

    def get_risks(self, objective_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM risk_register WHERE objective_id = ? ORDER BY severity_score DESC, risk_code ASC",
                (objective_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_finding(self, finding: dict[str, Any]) -> str:
        finding_id = finding.get("id") or _new_id("fnd")
        _assert_english_text(finding["title"], "finding_title")
        _assert_english_text(finding["description"], "finding_description")
        now = utc_now_iso()
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO quality_findings (
                    id, objective_id, cycle_id, finding_code, kpi_name, severity, title,
                    description, acceptance_criterion_ref, status, evidence_summary,
                    resolved_cycle_id, resolution_evidence_ref, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    finding_id,
                    finding["objective_id"],
                    finding.get("cycle_id"),
                    finding["finding_code"],
                    finding.get("kpi_name", ""),
                    finding["severity"],
                    finding["title"],
                    finding["description"],
                    finding["acceptance_criterion_ref"],
                    finding["status"],
                    finding["evidence_summary"],
                    finding.get("resolved_cycle_id", ""),
                    finding.get("resolution_evidence_ref", ""),
                    now,
                    now,
                ),
            )
        return finding_id

    def resolve_open_findings_for_kpi(
        self,
        *,
        objective_id: str,
        kpi_name: str,
        resolved_cycle_id: str,
        evidence_ref: str,
        evidence_checksum: str,
    ) -> list[str]:
        """Mark OPEN quality findings for kpi_name as VERIFIED_RESOLVED only with verified evidence."""
        now = utc_now_iso()
        resolved_codes: list[str] = []
        with self.connect(immediate=True) as conn:
            rows = conn.execute(
                """
                SELECT id, finding_code, kpi_name, description
                FROM quality_findings
                WHERE objective_id = ? AND status = 'OPEN'
                """,
                (objective_id,),
            ).fetchall()
            for r in rows:
                matches_kpi = (
                    (r["kpi_name"] and r["kpi_name"] == kpi_name)
                    or (not r["kpi_name"] and kpi_name in r["description"])
                )
                if not matches_kpi:
                    continue
                summary = (
                    f"Verified resolved in cycle {resolved_cycle_id} by evidence {evidence_ref} "
                    f"(sha256={evidence_checksum[:16]}...)"
                )
                conn.execute(
                    """
                    UPDATE quality_findings
                    SET status = 'VERIFIED_RESOLVED',
                        resolved_cycle_id = ?,
                        resolution_evidence_ref = ?,
                        evidence_summary = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (resolved_cycle_id, evidence_ref, summary, now, r["id"]),
                )
                resolved_codes.append(r["finding_code"])
                self.append_audit_event(
                    objective_id=objective_id,
                    event_type="QUALITY_FINDING_RESOLVED",
                    actor="CQO_VERIFIER",
                    detail={
                        "finding_id": r["id"],
                        "finding_code": r["finding_code"],
                        "kpi_name": kpi_name,
                        "resolved_cycle_id": resolved_cycle_id,
                        "evidence_ref": evidence_ref,
                    },
                    conn=conn,
                )
        return resolved_codes

    def get_findings(self, objective_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM quality_findings WHERE objective_id = ? ORDER BY created_at ASC",
                (objective_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_evidence(self, evidence: dict[str, Any]) -> str:
        evidence_id = evidence.get("id") or _new_id("evd")
        _assert_english_text(evidence["description"], "evidence_description")
        with self.connect(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO execution_evidence (
                    id, objective_id, cycle_id, evidence_type, description,
                    artifact_path, checksum_sha256, verified, metadata_json, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    evidence_id,
                    evidence["objective_id"],
                    evidence.get("cycle_id"),
                    evidence["evidence_type"],
                    evidence["description"],
                    evidence["artifact_path"],
                    evidence["checksum_sha256"],
                    1 if evidence.get("verified") else 0,
                    _to_json(evidence.get("metadata", {})),
                    evidence.get("recorded_at") or utc_now_iso(),
                ),
            )
        return evidence_id

    def get_evidence(self, objective_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM execution_evidence WHERE objective_id = ? ORDER BY recorded_at ASC",
                (objective_id,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "objective_id": r["objective_id"],
                "cycle_id": r["cycle_id"],
                "evidence_type": r["evidence_type"],
                "description": r["description"],
                "artifact_path": r["artifact_path"],
                "checksum_sha256": r["checksum_sha256"],
                "verified": bool(r["verified"]),
                "metadata": json.loads(r["metadata_json"]),
                "recorded_at": r["recorded_at"],
            }
            for r in rows
        ]

    def get_audit_log(self, objective_id: str | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if objective_id is not None:
                rows = conn.execute(
                    "SELECT * FROM audit_log WHERE objective_id = ? ORDER BY seq ASC",
                    (objective_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM audit_log ORDER BY seq ASC").fetchall()
        return [
            {
                "seq": r["seq"],
                "id": r["id"],
                "objective_id": r["objective_id"],
                "event_type": r["event_type"],
                "actor": r["actor"],
                "detail": json.loads(r["detail_json"]),
                "prev_hash": r["prev_hash"],
                "entry_hash": r["entry_hash"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    @staticmethod
    def _decode_objective(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "normalized_objective_en": row["normalized_objective_en"],
            "expected_outcomes": json.loads(row["expected_outcomes_json"]),
            "scope": row["scope"],
            "constraints": json.loads(row["constraints_json"]),
            "resources": json.loads(row["resources_json"]),
            "priority": row["priority"],
            "execution_frequency": row["execution_frequency"],
            "custom_interval_hours": row["custom_interval_hours"],
            "success_criteria": json.loads(row["success_criteria_json"]),
            "source_language": row["source_language"],
            "translation_note": row["translation_note"],
            "status": row["status"],
            "read_only": bool(row["read_only"]),
            "dry_run": bool(row["dry_run"]),
            "active_plan_version": row["active_plan_version"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @staticmethod
    def _decode_assessment(r: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": r["id"],
            "objective_id": r["objective_id"],
            "cycle_version": r["cycle_version"],
            "role": r["role"],
            "execution_mode": r["execution_mode"],
            "limitation_disclosed": bool(r["limitation_disclosed"]),
            "limitation_note": r["limitation_note"],
            "summary": r["summary"],
            "findings": json.loads(r["findings_json"]),
            "recommendations": json.loads(r["recommendations_json"]),
            "challenges": json.loads(r["challenges_json"]),
            "assumptions": json.loads(r["assumptions_json"]),
            "uncertainties": json.loads(r["uncertainties_json"]),
            "alternatives": json.loads(r["alternatives_json"]),
            "measurable_outcomes": json.loads(r["measurable_outcomes_json"]),
            "objection_logged": bool(r["objection_logged"]),
            "objection_detail": r["objection_detail"],
            "confidence": r["confidence"],
            "created_at": r["created_at"],
        }

    @staticmethod
    def _decode_meeting(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "objective_id": row["objective_id"],
            "cycle_version": row["cycle_version"],
            "agenda": json.loads(row["agenda_json"]),
            "executive_positions": json.loads(row["executive_positions_json"]),
            "discussion_points": json.loads(row["discussion_points_json"]),
            "challenges_and_objections": json.loads(row["challenges_and_objections_json"]),
            "alternative_solutions": json.loads(row["alternative_solutions_json"]),
            "risk_analysis_summary": row["risk_analysis_summary"],
            "final_recommendations": json.loads(row["final_recommendations_json"]),
            "dissenting_opinions": json.loads(row["dissenting_opinions_json"]),
            "assigned_responsibilities": json.loads(row["assigned_responsibilities_json"]),
            "resolutions": json.loads(row["resolutions_json"]),
            "minutes_summary": row["minutes_summary"],
            "held_at": row["held_at"],
        }

    @staticmethod
    def _decode_plan(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "objective_id": row["objective_id"],
            "version": row["version"],
            "status": row["status"],
            "objective_summary": row["objective_summary"],
            "approved_scope_proposal": row["approved_scope_proposal"],
            "deliverables": json.loads(row["deliverables_json"]),
            "responsibilities": json.loads(row["responsibilities_json"]),
            "kpis": json.loads(row["kpis_json"]),
            "quality_standards": json.loads(row["quality_standards_json"]),
            "acceptance_criteria": json.loads(row["acceptance_criteria_json"]),
            "risk_register_summary": json.loads(row["risk_register_summary_json"]),
            "resource_requirements": json.loads(row["resource_requirements_json"]),
            "execution_frequency": row["execution_frequency"],
            "custom_interval_hours": row["custom_interval_hours"],
            "escalation_rules": json.loads(row["escalation_rules_json"]),
            "max_iterations": row["max_iterations"],
            "time_limit_seconds": row["time_limit_seconds"],
            "resource_limit": json.loads(row["resource_limit_json"]),
            "budget_limit_usd": row["budget_limit_usd"],
            "stop_conditions": json.loads(row["stop_conditions_json"]),
            "material_change_flag": bool(row["material_change_flag"]),
            "approval_challenge_hash": row["approval_challenge_hash"],
            "created_at": row["created_at"],
        }

    @staticmethod
    def _decode_cycle(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "objective_id": row["objective_id"],
            "plan_id": row["plan_id"],
            "plan_version": row["plan_version"],
            "iteration_number": row["iteration_number"],
            "status": row["status"],
            "dry_run": bool(row["dry_run"]),
            "read_only": bool(row["read_only"]),
            "started_at": row["started_at"],
            "ended_at": row["ended_at"],
            "duration_seconds": row["duration_seconds"],
            "budget_spent_usd": row["budget_spent_usd"],
            "resource_usage": json.loads(row["resource_usage_json"]),
            "plan_notes": json.loads(row["plan_notes_json"]),
            "do_notes": json.loads(row["do_notes_json"]),
            "check_notes": json.loads(row["check_notes_json"]),
            "act_notes": json.loads(row["act_notes_json"]),
            "execution_summary": row["execution_summary"],
            "quality_assessment": row["quality_assessment"],
            "performance_results": json.loads(row["performance_results_json"]),
            "improvement_recommendations": json.loads(row["improvement_recommendations_json"]),
            "next_cycle_plan": json.loads(row["next_cycle_plan_json"]),
            "requires_renewed_approval": bool(row["requires_renewed_approval"]),
            "escalation_triggered": bool(row["escalation_triggered"]),
        }
