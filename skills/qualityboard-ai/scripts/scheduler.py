"""Recurrence calculation and operator-applied scheduler configuration generator.

NOTE: SKILL.md alone does not register or run persistent background schedules.
Automatic recurrence requires an authorized external scheduler (Windows Task
Scheduler, cron, systemd timer) or an agent runtime with scheduling support.
This module NEVER registers background tasks automatically.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .security import validate_slug


def next_run_timestamp(frequency: str, from_time: datetime | None = None, custom_hours: int = 24) -> str:
    """Calculate next recommended run timestamp in ISO-8601 UTC."""
    base = from_time or datetime.now(timezone.utc).replace(microsecond=0)
    freq = frequency.strip().lower()
    if freq == "daily":
        nxt = base + timedelta(days=1)
    elif freq == "weekly":
        nxt = base + timedelta(weeks=1)
    elif freq == "custom":
        nxt = base + timedelta(hours=max(1, custom_hours))
    else:
        return "manual-or-single-execution"
    return nxt.isoformat()


def generate_scheduler_guidance(
    *,
    objective_id: str,
    frequency: str,
    workspace_root: str | Path,
    cli_script_path: str | Path,
    custom_interval_hours: int = 24,
) -> dict[str, Any]:
    """Generate copy-pasteable opt-in scheduler snippets without registering any job."""
    clean_id = validate_slug(objective_id, "objective_id")
    freq = frequency.strip().lower()
    ws = str(Path(workspace_root).resolve(strict=False))
    cli = str(Path(cli_script_path).resolve(strict=False))

    cmd = f'python3 "{cli}" run-cycle --workspace "{ws}" --objective-id {clean_id}'
    cron_expr = {
        "daily": "0 8 * * *",
        "weekly": "0 8 * * 1",
        "custom": f"0 */{max(1, min(23, custom_interval_hours))} * * *",
    }.get(freq, "MANUAL_TRIGGER_ONLY")

    if freq in {"single", "manual"}:
        windows_snippet = (
            "# No background scheduler needed for 'single' or 'manual' recurrence.\n"
            f"# Run explicitly when ready (requires prior Owner approval):\n{cmd}"
        )
        cron_snippet = f"# Manual / single execution only:\n# {cmd}"
    else:
        schtasks_sc = "DAILY" if freq == "daily" else ("WEEKLY" if freq == "weekly" else "HOURLY")
        modifier = f" /MO {max(1, custom_interval_hours)}" if freq == "custom" else ""
        windows_snippet = (
            "# Opt-in Windows Task Scheduler registration (run manually in elevated/user PowerShell ONLY after Owner approval):\n"
            f'schtasks /Create /TN "QualityBoardAI_{clean_id}" '
            f'/TR "python \\"{cli}\\" run-cycle --workspace \\"{ws}\\" --objective-id {clean_id}" '
            f"/SC {schtasks_sc}{modifier} /ST 08:00"
        )
        cron_snippet = (
            f"# Opt-in POSIX cron entry (edit via 'crontab -e' manually ONLY after Owner approval):\n"
            f"{cron_expr} {cmd} >> \"{ws}/.qualityboard/scheduler.log\" 2>&1"
        )

    return {
        "objective_id": clean_id,
        "frequency": freq,
        "next_recommended_utc": next_run_timestamp(freq, custom_hours=custom_interval_hours),
        "auto_registered": False,
        "limitation_notice": (
            "SKILL.md does not execute persistent background schedules autonomously. "
            "Operators must explicitly configure an OS scheduler or supported agent runtime after Owner approval."
        ),
        "windows_task_scheduler": windows_snippet,
        "posix_cron": cron_snippet,
    }
