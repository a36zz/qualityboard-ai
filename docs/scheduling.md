# Scheduling & Recurrence Integration Guide

QualityBoard AI supports five recurrence profiles at intake and Action Plan drafting:

- `single` — One controlled execution cycle after explicit Owner approval.
- `manual` — Operator/Owner-triggered iterations on demand.
- `daily` — One cycle every 24 hours (`custom_interval_hours = 24`).
- `weekly` — One cycle every 168 hours (`custom_interval_hours = 168`).
- `custom` — Explicit interval defined via `--custom-hours <N>` (`N >= 1`), supporting sub-24h intervals (e.g. `6h`, `12h`), exact multi-day intervals (e.g. `48h` / every 2 days, `72h` / every 3 days), or non-divisor custom hours (e.g. `36h`).

---

## 1. Critical Scheduling Architecture Disclosure

> [!IMPORTANT]
> `SKILL.md` files are static prompt-triggered instructions and do **not** provide persistent OS background scheduling by themselves. QualityBoard AI **never** silently alters approved recurrence intervals and **never** auto-registers Windows Task Scheduler jobs, `cron` entries, or `systemd` timers.

True automated recurrence requires:

1. An approved Action Plan (`status = APPROVED`) with `--metrics-file` telemetry generation configured for live cycles (`--live --metrics-file <path>`).
2. Explicit human Owner registration of a supported OS scheduler or orchestrator using the non-destructive `schedule-guide` generator.
3. Runtime drift enforcement in generated commands (`--enforce-frequency` and `--enforce-custom-hours`), which blocks `run-cycle` if invoked with a mismatched cadence unless a revised plan is approved.

---

## 2. Generating Safe Scheduler Commands

```bash
# Daily recurrence (live mode referencing workspace telemetry JSON)
python3 skills/qualityboard-ai/scripts/qualityboard_cli.py schedule-guide \
  --objective-id my-obj \
  --frequency daily \
  --metrics-file metrics/latest.json

# Custom 48-hour (every 2 days) recurrence without silent truncation
python3 skills/qualityboard-ai/scripts/qualityboard_cli.py schedule-guide \
  --objective-id my-obj \
  --frequency custom \
  --custom-hours 48 \
  --metrics-file metrics/latest.json
```

### Scheduler behavior

- **Windows Task Scheduler** uses PowerShell to register task XML with a UTC start boundary and an elapsed-time repetition interval. Arguments place `--workspace` before `run-cycle` and include cadence and telemetry paths. Use the intended task account with `python.exe` on its PATH. Intervals beyond the 31-day Windows repetition limit use the generated systemd timer.
- **POSIX cron** is available for daily, weekly, and hour divisors of 24. Configure cron to schedule in UTC for elapsed-time behavior across daylight-saving changes. Use an interval timer for 36h, 48h, 72h, and other intervals that calendar cron cannot express. Day-of-month steps reset each month.
- **Systemd** uses `OnUnitActiveSec=Nh` across date boundaries while the host is up. Save the service and timer snippets as separate files. A reboot starts a fresh schedule. Host downtime, timer accuracy, and a running service can affect actual starts.

Generated commands pin `--enforce-frequency` and `--enforce-custom-hours`. Supplying a metrics file selects live mode. Otherwise the command selects dry-run mode, which still requires Owner approval. Supply fresh telemetry for each live run.
