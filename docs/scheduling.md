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
3. Optional runtime drift enforcement (`--enforce-frequency` and `--enforce-custom-hours`), which blocks `run-cycle` if invoked with a mismatched cadence unless a revised plan is approved.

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

How `scheduler.py` handles custom intervals cleanly:

- **Exact Hour Divisors (`1..23h` dividing 24, e.g. `6h`, `12h`):** Emits `0 */N * * *` cron, Windows `/SC HOURLY /MO N`, and systemd `OnUnitActiveSec=Nh`.
- **Exact Multi-Day Multiples (`24h`, `48h`, `72h`, ...):** Emits `0 8 */D * *` cron (where `D = hours // 24`), Windows `/SC DAILY /MO D`, and systemd `OnUnitActiveSec=Nh` — **never** clamping `48h` down to `*/23`.
- **Non-Standard Multi-Hour Intervals (e.g. `36h`):** Clearly reports that POSIX cron lacks fixed multi-hour intervals across day rollovers without helper scripts, while providing exact Windows `/SC HOURLY /MO N` and `systemd` `OnUnitActiveSec=Nh` timer configurations.

Every generated command pins `--enforce-frequency` and `--enforce-custom-hours` so accidental schedule edits cannot silently alter the Owner-approved recurrence.
