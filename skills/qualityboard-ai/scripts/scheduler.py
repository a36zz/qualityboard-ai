"""Recurrence calculation and operator-applied scheduler configuration generator.

NOTE: SKILL.md alone does not register or run persistent background schedules.
Automatic recurrence requires an authorized external scheduler (Windows Task
Scheduler, cron, systemd timer) or an agent runtime with scheduling support.
This module NEVER registers background tasks automatically and NEVER silently
alters an approved recurrence interval.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .security import InputValidationError, validate_slug

VALID_FREQUENCIES = {"single", "manual", "daily", "weekly", "custom"}


def next_run_timestamp(frequency: str, from_time: datetime | None = None, custom_hours: int = 24) -> str:
    """Calculate next recommended run timestamp in ISO-8601 UTC."""
    base = from_time or datetime.now(timezone.utc).replace(microsecond=0)
    freq = frequency.strip().lower()
    if freq not in VALID_FREQUENCIES:
        raise InputValidationError(f"Unsupported frequency '{frequency}'")
    if custom_hours < 1:
        raise InputValidationError("custom_hours must be >= 1")
    if freq == "daily":
        nxt = base + timedelta(days=1)
    elif freq == "weekly":
        nxt = base + timedelta(weeks=1)
    elif freq == "custom":
        nxt = base + timedelta(hours=custom_hours)
    else:
        return "manual-or-single-execution"
    return nxt.isoformat()


def _build_custom_schedules(
    *,
    clean_id: str,
    hours: int,
    cmd: str,
    ws: str,
    cli: str,
) -> tuple[str, str, str]:
    """Build exact OS scheduler entries without silent interval truncation."""
    if hours < 24 and 24 % hours == 0:
        cron_expr = f"0 */{hours} * * *"
        cron_snippet = (
            f"# Opt-in POSIX cron entry (exact every {hours} hour(s)):\n"
            f"{cron_expr} {cmd} >> \"{ws}/.qualityboard/scheduler.log\" 2>&1"
        )
        windows_snippet = (
            f"# Opt-in Windows Task Scheduler (exact every {hours} hour(s)):\n"
            f'schtasks /Create /TN "QualityBoardAI_{clean_id}" '
            f'/TR "python \\"{cli}\\" run-cycle --workspace \\"{ws}\\" --objective-id {clean_id}" '
            f"/SC HOURLY /MO {hours} /ST 08:00"
        )
        note = f"Exact {hours}-hour recurrence supported natively in cron and Windows Task Scheduler."
        return cron_snippet, windows_snippet, note

    if hours % 24 == 0:
        days = hours // 24
        if days == 1:
            cron_expr = "0 8 * * *"
            win_args = "/SC DAILY /ST 08:00"
        elif days <= 31:
            cron_expr = f"0 8 */{days} * *"
            win_args = f"/SC DAILY /MO {days} /ST 08:00"
        else:
            # Multi-month exact interval via systemd timer or daily state guard.
            cron_expr = None
            win_args = f"/SC DAILY /MO {days} /ST 08:00"

        if cron_expr is not None:
            cron_snippet = (
                f"# Opt-in POSIX cron entry (exact every {days} day(s) / {hours}h):\n"
                f"{cron_expr} {cmd} >> \"{ws}/.qualityboard/scheduler.log\" 2>&1"
            )
        else:
            cron_snippet = (
                f"# POSIX 5-field cron cannot express >31-day exact intervals without drift.\n"
                f"# Use a systemd user timer instead (OnUnitActiveSec={hours}h):\n"
                f"# ExecStart={cmd}"
            )
        windows_snippet = (
            f"# Opt-in Windows Task Scheduler (exact every {days} day(s) / {hours}h):\n"
            f'schtasks /Create /TN "QualityBoardAI_{clean_id}" '
            f'/TR "python \\"{cli}\\" run-cycle --workspace \\"{ws}\\" --objective-id {clean_id}" '
            f"{win_args}"
        )
        note = f"Exact {days}-day ({hours}h) multi-day recurrence preserved without truncation."
        return cron_snippet, windows_snippet, note

    # Non-divisor sub-24h or non-24h-multiple > 23h (e.g., 5h, 36h):
    # Standard 5-field cron cannot express non-day-aligned intervals cleanly; use systemd OnUnitActiveSec.
    cron_snippet = (
        f"# Standard 5-field cron resets at midnight and cannot represent an exact {hours}h cadence without drift.\n"
        f"# Use an interval-native scheduler such as systemd timer (OnUnitActiveSec={hours}h):\n"
        f"# ExecStart={cmd}"
    )
    windows_snippet = (
        f"# Opt-in Windows Task Scheduler (exact every {hours} hour(s) via /SC HOURLY):\n"
        f'schtasks /Create /TN "QualityBoardAI_{clean_id}" '
        f'/TR "python \\"{cli}\\" run-cycle --workspace \\"{ws}\\" --objective-id {clean_id}" '
        f"/SC HOURLY /MO {hours} /ST 08:00"
    )
    note = (
        f"Custom {hours}h cadence preserved exactly; POSIX snippet recommends systemd OnUnitActiveSec={hours}h "
        "because 5-field cron cannot represent arbitrary multi-hour cadences without silently altering frequency."
    )
    return cron_snippet, windows_snippet, note


def _build_systemd_timer(*, clean_id: str, hours: int, cmd: str) -> str:
    return (
        f"# Opt-in systemd user unit + timer (exact {hours}h interval; apply manually ONLY after Owner approval):\n"
        f"[Unit]\nDescription=QualityBoard AI PDCA Cycle ({clean_id})\n\n"
        f"[Service]\nType=oneshot\nExecStart={cmd}\n\n"
        f"[Timer]\nOnBootSec=5min\nOnUnitActiveSec={hours}h\nPersistent=true\n\n"
        f"[Install]\nWantedBy=timers.target"
    )


def generate_scheduler_guidance(
    *,
    objective_id: str,
    frequency: str,
    workspace_root: str | Path,
    cli_script_path: str | Path,
    custom_interval_hours: int = 24,
    metrics_file: str | Path | None = None,
) -> dict[str, Any]:
    """Generate copy-pasteable opt-in scheduler snippets without registering any job."""
    clean_id = validate_slug(objective_id, "objective_id")
    freq = frequency.strip().lower()
    if freq not in VALID_FREQUENCIES:
        raise InputValidationError(f"Invalid frequency '{frequency}'. Expected one of {sorted(VALID_FREQUENCIES)}")
    if custom_interval_hours < 1:
        raise InputValidationError("custom_interval_hours must be >= 1")

    eff_hours = custom_interval_hours if freq == "custom" else (168 if freq == "weekly" else 24)
    ws = str(Path(workspace_root).resolve(strict=False))
    cli = str(Path(cli_script_path).resolve(strict=False))
    metrics_arg = f' --live --metrics-file "{metrics_file}"' if metrics_file else ""
    enforce_arg = f" --enforce-frequency {freq} --enforce-custom-hours {eff_hours}"
    cmd = f'python3 "{cli}" run-cycle --workspace "{ws}" --objective-id {clean_id}{enforce_arg}{metrics_arg}'

    cron_supported = True
    if freq in {"single", "manual"}:
        cron_supported = False
        windows_snippet = (
            "# No background scheduler needed for 'single' or 'manual' recurrence.\n"
            f"# Run explicitly when ready (requires prior Owner approval):\n{cmd}"
        )
        cron_snippet = f"# Manual / single execution only:\n# {cmd}"
        cadence_note = "Single or manual trigger only; no recurring timer required."
    elif freq == "daily":
        windows_snippet = (
            "# Opt-in Windows Task Scheduler registration (run manually ONLY after Owner approval):\n"
            f'schtasks /Create /TN "QualityBoardAI_{clean_id}" '
            f'/TR "python \\"{cli}\\" run-cycle --workspace \\"{ws}\\" --objective-id {clean_id}{enforce_arg}{metrics_arg}" '
            "/SC DAILY /ST 08:00"
        )
        cron_snippet = (
            "# Opt-in POSIX cron entry (edit via 'crontab -e' manually ONLY after Owner approval):\n"
            f"0 8 * * * {cmd} >> \"{ws}/.qualityboard/scheduler.log\" 2>&1"
        )
        cadence_note = "Daily recurrence (every 24 hours at 08:00)."
    elif freq == "weekly":
        windows_snippet = (
            "# Opt-in Windows Task Scheduler registration (run manually ONLY after Owner approval):\n"
            f'schtasks /Create /TN "QualityBoardAI_{clean_id}" '
            f'/TR "python \\"{cli}\\" run-cycle --workspace \\"{ws}\\" --objective-id {clean_id}{enforce_arg}{metrics_arg}" '
            "/SC WEEKLY /D MON /ST 08:00"
        )
        cron_snippet = (
            "# Opt-in POSIX cron entry (edit via 'crontab -e' manually ONLY after Owner approval):\n"
            f"0 8 * * 1 {cmd} >> \"{ws}/.qualityboard/scheduler.log\" 2>&1"
        )
        cadence_note = "Weekly recurrence (Mondays at 08:00)."
    else:
        cron_snippet, windows_snippet, cadence_note = _build_custom_schedules(
            clean_id=clean_id,
            hours=eff_hours,
            cmd=cmd,
            ws=ws,
            cli=cli,
        )
        cron_supported = (eff_hours < 24 and 24 % eff_hours == 0) or (
            eff_hours % 24 == 0 and (eff_hours // 24) <= 31
        )

    return {
        "objective_id": clean_id,
        "frequency": freq,
        "custom_interval_hours": eff_hours,
        "next_recommended_utc": next_run_timestamp(freq, custom_hours=eff_hours),
        "auto_registered": False,
        "cron_supported": cron_supported,
        "execution_command": cmd,
        "cadence_preservation_note": cadence_note,
        "limitation_notice": (
            "SKILL.md does not execute persistent background schedules autonomously. "
            "Operators must explicitly configure an OS scheduler or supported agent runtime after Owner approval."
        ),
        "windows_task_scheduler": windows_snippet,
        "posix_cron": cron_snippet,
        "systemd_timer": _build_systemd_timer(clean_id=clean_id, hours=eff_hours, cmd=cmd),
    }
