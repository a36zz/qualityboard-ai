"""Recurrence calculation and operator-applied scheduler configuration generator.

NOTE: SKILL.md alone does not register or run persistent background schedules.
Automatic recurrence requires an authorized external scheduler (Windows Task
Scheduler, cron, systemd timer) or an agent runtime with scheduling support.
This module NEVER registers background tasks automatically and NEVER silently
alters an approved recurrence interval.
"""

from __future__ import annotations

import shlex
import subprocess
from xml.sax.saxutils import escape

from datetime import datetime, timedelta, timezone
from pathlib import Path, PureWindowsPath
from typing import Any

from .security import InputValidationError, validate_slug

VALID_FREQUENCIES = {"single", "manual", "daily", "weekly", "custom"}


def next_run_timestamp(frequency: str, from_time: datetime | None = None, custom_hours: int = 24) -> str:
    """Calculate next recommended run timestamp in ISO-8601 UTC."""
    base = from_time or datetime.now(timezone.utc).replace(microsecond=0)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    else:
        base = base.astimezone(timezone.utc)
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


def _script_path(path: str | Path) -> str:
    windows_path = PureWindowsPath(path)
    if windows_path.is_absolute():
        return str(windows_path)
    return str(Path(path).resolve())


def _windows_task(
    objective_id: str, start: datetime, hours: int, workspace: str, arguments: list[str],
) -> str:
    if hours > 31 * 24:
        return "# Windows Task Scheduler limits repetition intervals to 31 days. Use the systemd interval."
    xml_arguments = escape(subprocess.list2cmdline(arguments))
    boundary = start.isoformat(timespec="seconds").replace("+00:00", "Z")
    return (
        "# Run in PowerShell after Owner approval. Python must be on the task account PATH.\n"
        "$taskXml = @'\n"
        '<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
        "  <Triggers><TimeTrigger>"
        f"<Repetition><Interval>PT{hours}H</Interval></Repetition>"
        f"<StartBoundary>{boundary}</StartBoundary><Enabled>true</Enabled>"
        "</TimeTrigger></Triggers>\n"
        "  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy></Settings>\n"
        f"  <Actions><Exec><Command>python.exe</Command><Arguments>{xml_arguments}</Arguments>"
        f"<WorkingDirectory>{escape(workspace)}</WorkingDirectory></Exec></Actions>\n"
        "</Task>\n"
        "'@\n"
        f"Register-ScheduledTask -TaskName 'QualityBoardAI_{objective_id}' -Xml $taskXml "
        "-User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)"
    )


def _build_systemd_timer(*, clean_id: str, hours: int, command: list[str]) -> str:
    command_line = " ".join(
        '"' + arg.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"'
        for arg in command
    )
    return (
        f"# Save as qualityboard-{clean_id}.service\n"
        f"[Unit]\nDescription=QualityBoard AI PDCA Cycle ({clean_id})\n\n"
        f"[Service]\nType=oneshot\nExecStart={command_line}\n\n"
        f"# Save separately as qualityboard-{clean_id}.timer\n"
        f"[Timer]\nOnBootSec=5min\nOnUnitActiveSec={hours}h\nAccuracySec=1s\n\n"
        "[Install]\nWantedBy=timers.target"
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
    ws = _script_path(workspace_root)
    cli = _script_path(cli_script_path)
    arguments = [
        cli, "--workspace", ws, "run-cycle", "--objective-id", clean_id,
        "--enforce-frequency", freq, "--enforce-custom-hours", str(eff_hours),
    ]
    if metrics_file is not None:
        arguments.extend(("--live", "--metrics-file", str(metrics_file)))
    else:
        arguments.append("--dry-run")
    command = ["python3", *arguments]
    cmd = shlex.join(command)
    if any("\n" in arg or "\r" in arg for arg in arguments):
        raise InputValidationError("Scheduler paths must fit on a single line.")
    now = datetime.now(timezone.utc)
    utc_morning = now.replace(hour=8, minute=0, second=0, microsecond=0)
    start = utc_morning if utc_morning > now else utc_morning + timedelta(days=1)
    if freq == "weekly":
        start += timedelta(days=(7 - start.weekday()) % 7)
    elif freq == "custom" and eff_hours < 24 and 24 % eff_hours == 0:
        start = now.replace(minute=0, second=0, microsecond=0)
        start += timedelta(hours=eff_hours - now.hour % eff_hours)

    systemd = ""
    cron_supported = False
    if freq in {"single", "manual"}:
        windows_snippet = (
            "# Manual invocation in Command Prompt after Owner approval.\n"
            + subprocess.list2cmdline(["python.exe", *arguments])
        )
        cron_snippet = f"# Manual or single execution only:\n# {cmd}"
        cadence_note = "Single or manual trigger only."
    else:
        windows_snippet = _windows_task(clean_id, start, eff_hours, ws, arguments)
        systemd = _build_systemd_timer(clean_id=clean_id, hours=eff_hours, command=command)
        if freq == "weekly":
            cron = "0 8 * * 1"
        elif eff_hours == 24:
            cron = "0 8 * * *"
        elif eff_hours < 24 and 24 % eff_hours == 0:
            cron = f"0 */{eff_hours} * * *"
        else:
            cron = ""
        cron_supported = bool(cron)
        if cron:
            cron_command = (cmd + " >> " + shlex.quote(f"{ws}/.qualityboard/scheduler.log") + " 2>&1").replace("%", "\\%")
            cron_snippet = f"# Use a cron daemon scheduled in UTC for fixed elapsed intervals.\n{cron} {cron_command}"
        else:
            cron_snippet = (
                f"# Calendar cron cannot express a fixed {eff_hours}h interval across month boundaries.\n"
                f"# Use the systemd timer with OnUnitActiveSec={eff_hours}h."
            )
        cadence_note = f"Recurring interval is {eff_hours} elapsed hours, subject to host uptime and task availability."

    return {
        "objective_id": clean_id,
        "frequency": freq,
        "custom_interval_hours": eff_hours,
        "next_recommended_utc": start.isoformat() if systemd else "manual-or-single-execution",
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
        "systemd_timer": systemd,
    }
