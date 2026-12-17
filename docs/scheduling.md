# Scheduling and Recurrence Guide

## Critical Technical Reality

**`SKILL.md` files alone do NOT provide persistent background scheduling.**

Agent Skills are loaded on demand during an active agent session. QualityBoard AI supports five recurrence classifications (`single`, `manual`, `daily`, `weekly`, `custom`), tracks recurrence intent in SQLite, and provides opt-in configuration generators—but **never registers OS background tasks automatically**.

## Supported Recurrence Modes

| Mode | Behavior | Scheduler Required? |
| :--- | :--- | :--- |
| `single` | Runs once after Owner approval and closes upon target attainment | No |
| `manual` | Runs only when explicitly invoked by the Owner or agent operator | No |
| `daily` | Intended for 24-hour PDCA quality checks | Yes (External OS scheduler or runtime cron) |
| `weekly` | Intended for 7-day executive reviews and trend reports | Yes (External OS scheduler or runtime cron) |
| `custom` | User-specified interval (e.g., every N hours) | Yes (External OS scheduler or runtime cron) |

## Generating Opt-In Scheduler Configuration

Use `schedule-guide` to inspect exact operator-applied commands without modifying OS scheduling tables:

```bash
python3 skills/qualityboard-ai/scripts/qualityboard_cli.py \
  --workspace /path/to/workspace \
  schedule-guide \
  --objective-id my-obj-01 \
  --frequency daily
```

## Windows Task Scheduler Integration (Manual Opt-In)

After explicit Owner approval of the Strategic Action Plan, an authorized Windows operator may register a scheduled task manually:

```powershell
schtasks /Create /TN "QualityBoardAI_my-obj-01" `
  /TR "python \"C:\path\to\skills\qualityboard-ai\scripts\qualityboard_cli.py\" run-cycle --workspace \"C:\path\to\workspace\" --objective-id my-obj-01" `
  /SC DAILY /ST 08:00
```

## Linux / macOS Cron Integration (Manual Opt-In)

```cron
0 8 * * * python3 "/path/to/skills/qualityboard-ai/scripts/qualityboard_cli.py" run-cycle --workspace "/path/to/workspace" --objective-id my-obj-01 >> "/path/to/workspace/.qualityboard/scheduler.log" 2>&1
```

## Operational Guardrails for Automated Recurrence

- **Pre-Approved Plan Required:** Scheduled invocations still verify an active `APPROVED` plan version; if the plan is `PAUSED`, `STOPPED`, `EMERGENCY_STOPPED`, or awaiting renewed approval for a material change, the scheduled invocation exits safely without running `DO`.
- **Duplicate Prevention:** Atomic locks in `.qualityboard/locks/` reject overlapping executions.
- **Hard Caps:** `max_iterations`, `time_limit_seconds`, `budget_limit_usd`, and `resource_limit` bound every automated iteration.
