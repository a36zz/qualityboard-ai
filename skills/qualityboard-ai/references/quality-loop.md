# PDCA Continuous Quality Loop and Execution Controls

QualityBoard AI executes authorized work through bounded Plan-Do-Check-Act (PDCA) iterations backed by SQLite persistent state.

## 1. Pre-Execution Authorization Gates (Fail-Closed)

Before every PDCA cycle starts, `QualityBoardEngine.execute_pdca_cycle()` deterministically verifies:

1. Objective status is `APPROVED` or active authorized `EXECUTING`-successor (`APPROVED` between cycles), never `PAUSED`, `STOPPED`, `EMERGENCY_STOPPED`, `CANCELLED`, `COMPLETED`, `AWAITING_OWNER_APPROVAL`, or `BOARD_REVISION_REQUIRED`.
2. Latest `action_plan` has status `APPROVED` and matches an explicit Owner `APPROVE` record for that exact plan ID and version.
3. Read-only mode (`read_only=True`) is **not** active (read-only permits assessment and reporting only).
4. Current iteration does not exceed `max_iterations`, cumulative spend stays within `budget_limit_usd`, and resource metrics stay within `resource_limit`.
5. No interrupted cycle remains unresolved and no active atomic lock exists in `.qualityboard/locks/`.

## 2. The Four PDCA Phases

- **PLAN:** Inspect objective targets, prior KPI history, open quality findings, and active risks. Record cycle plan metadata in `pdca_cycles`.
- **DO:** Execute bounded authorized checks or controlled operations within `approved_scope_proposal`. In `--dry-run` mode, simulate actions without modifying workspace targets. Record SHA-256 checksummed evidence entries in `execution_evidence`.
- **CHECK:** Evaluate all measured KPIs against `acceptance_criteria` and target thresholds (`PASS`, `WARN`, `FAIL`). Open `quality_findings` for any failing KPIs and verify runtime stays within `time_limit_seconds`.
- **ACT:** Record concrete improvement recommendations and prepare the next iteration plan. If a material change (scope expansion, budget increase, architecture shift, or risk threshold change) is needed, set `requires_renewed_approval=True` and transition the objective back to `AWAITING_OWNER_APPROVAL`.

## 3. Mandatory Per-Cycle Outputs

Every completed cycle persists and exposes in reporting:

1. Execution summary (`execution_summary`)
2. Quality assessment (`quality_assessment`)
3. Performance results (`performance_results` & `kpi_history`)
4. Identified risks (`risk_register`)
5. Improvement recommendations (`improvement_recommendations`)
6. Verified evidence (`execution_evidence` with SHA-256 checksums)
7. Next-cycle action plan (`next_cycle_plan`)

## 4. Recurrence, Controls, and Interruption Recovery

- **Supported Modes:** `single`, `manual`, `daily`, `weekly`, `custom`.
- **Scheduling Honesty:** `SKILL.md` does not run background daemons by itself. Use `schedule-guide` to obtain opt-in commands for Windows Task Scheduler or POSIX `cron`. Never auto-register scheduled tasks.
- **Lifecycle Controls:** `pause`, `resume`, `stop`, and `emergency-stop` take effect immediately and write hash-chained audit records.
- **Interruption Recovery:** If a process terminates mid-cycle (`PLANNING`, `DOING`, `CHECKING`, `ACTING`), run `recover --objective-id <id>` to safely clear stale locks, mark the incomplete cycle `RECOVERED`, preserve prior completed KPI history, and prevent duplicate execution.
