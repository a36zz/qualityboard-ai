# PDCA Continuous Quality Loop and Execution Controls

QualityBoard AI executes authorized work through bounded Plan-Do-Check-Act (PDCA) iterations backed by SQLite persistent state.

## 1. Pre-Execution Authorization Gates (Fail-Closed)

Before every PDCA cycle starts, `QualityBoardEngine.execute_pdca_cycle()` deterministically verifies:

1. Objective status is `APPROVED`, never `PAUSED`, `STOPPED`, `EMERGENCY_STOPPED`, `CANCELLED`, `COMPLETED`, `AWAITING_OWNER_APPROVAL`, or `BOARD_REVISION_REQUIRED`.
2. Latest `action_plan` has status `APPROVED` and matches an explicit human Owner `APPROVE` record for that exact plan ID and version.
3. Read-only mode (`read_only=True`) is **not** active (read-only permits assessment and reporting only).
4. Approved recurrence cadence (`execution_frequency` and `custom_interval_hours`) has not drifted (`enforce_frequency` / `enforce_custom_hours`).
5. Current iteration does not exceed `max_iterations`, cumulative spend stays within `budget_limit_usd`, and runtime stays within `time_limit_seconds`.
6. No interrupted cycle remains unresolved and no active atomic lock exists in `.qualityboard/locks/`.

## 2. Measurement Integrity & Dry-Run Discipline

- **Live Execution (`--live` / `dry_run=False`):** Requires empirical measurements supplied via `--metrics-file <workspace-relative.json>` or a Python `kpi_evaluator` callable. Executing live without measurements raises `GovernanceWorkflowError`. Artifact paths referenced in evidence must exist inside `workspace_root` and verify via SHA-256 checksums before `PASS` is recorded; unverified claims are downgraded to `UNVERIFIED`.
- **Dry-Run Mode (`--dry-run` / `dry_run=True`):** Explicitly marked `SIMULATED_DRY_RUN` with `verified=False`. Dry-run iterations never mark KPIs `PASS`, never auto-resolve `OPEN` quality findings, and never advance an objective to `COMPLETED`.

## 3. Verified Finding Closure & Material Changes

- **PLAN:** Inspect objective targets, prior KPI history, open quality findings, and active risks.
- **DO:** Load verified measurement inputs or execute controlled workspace inspection; record raw SHA-256 evidence.
- **CHECK:** Compare measured KPIs against thresholds. Create `OPEN` findings for any `FAIL` or `UNVERIFIED` metric. Automatically transition an `OPEN` finding to `VERIFIED_RESOLVED` **only** when a subsequent non-dry-run cycle passes the corresponding KPI (`kpi_name`) backed by verified (`verified=True`) SHA-256 evidence.
- **ACT:** Escalate material changes (`requires_renewed_approval=True`) back to `AWAITING_OWNER_APPROVAL`; otherwise transition to `COMPLETED` only when all KPIs pass with verified evidence and zero `OPEN` findings remain.

## 4. Recurrence Scheduling, Controls, and Recovery

- **Supported Modes:** `single`, `manual`, `daily`, `weekly`, `custom` (supporting any `custom_interval_hours >= 1`, including multi-day intervals like `48h` / `72h` via `0 8 */days * *`, Windows `/SC DAILY /MO days`, or `systemd` `OnUnitActiveSec` without silent clamping).
- **Scheduling Honesty:** `SKILL.md` does not run background daemons by itself. Use `schedule-guide --frequency ... --custom-hours ... --metrics-file ...` to inspect host scheduler commands. Never auto-register background tasks.
- **Controls & Recovery:** Supports `pause`, `resume`, `stop`, `emergency-stop`, and `recover` for interrupted cycles while preserving full multi-version history.
