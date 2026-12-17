#!/usr/bin/env python3
"""Host-level PreToolUse governance guard for Antigravity and Claude Code hooks.

Reads a PreToolUse JSON event from stdin and deterministically blocks:
1. Autonomous AI self-approval via qualityboard_cli.py owner-decision.
2. Live run-cycle execution when the target objective is not APPROVED in SQLite.
3. Live run-cycle without --dry-run and without --metrics-file.
4. Direct shell/sqlite3 tampering against .qualityboard/qualityboard.db.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sqlite3
import sys
from pathlib import Path
from typing import Any

SHELL_TOOL_NAMES = frozenset(
    {
        "run_command",
        "execute_command",
        "bash",
        "shell",
        "terminal",
    }
)

AI_ACTOR_NAMES = frozenset(
    {
        "CEO",
        "CQO",
        "CTO",
        "CRO",
        "AI",
        "AGENT",
        "ASSISTANT",
        "BOT",
        "SYSTEM",
        "QUALITYBOARD",
        "CLAUDE",
        "CODEX",
        "ANTIGRAVITY",
        "SUBAGENT",
    }
)


def _extract_flag_value(tokens: list[str], flag: str) -> str | None:
    for idx, tok in enumerate(tokens):
        if tok == flag and idx + 1 < len(tokens):
            return tokens[idx + 1]
        if tok.startswith(f"{flag}="):
            return tok.split("=", 1)[1]
    return None


def _emit(decision: str, reason: str, *, is_claude: bool) -> dict[str, Any]:
    if is_claude:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": reason,
            }
        }
    return {"decision": decision, "reason": reason}


def evaluate_hook_event(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a PreToolUse JSON payload and return host hook response dict."""
    is_claude = "tool_name" in payload or "tool_input" in payload
    if is_claude:
        tool_name = str(payload.get("tool_name", ""))
        args = payload.get("tool_input") or {}
        cwd = str(payload.get("cwd") or ".")
    else:
        tool_call = payload.get("toolCall") or {}
        tool_name = str(tool_call.get("name", ""))
        args = tool_call.get("args") or {}
        cwd = str(payload.get("cwd") or args.get("Cwd") or ".")

    if tool_name.lower() not in SHELL_TOOL_NAMES:
        return _emit("allow", "Non-shell tool call permitted by QualityBoard guard.", is_claude=is_claude)

    command = str(
        args.get("CommandLine")
        or args.get("command")
        or args.get("cmd")
        or ""
    ).strip()
    if not command:
        return _emit("allow", "Empty command ignored.", is_claude=is_claude)

    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = command.split()

    cmd_head = Path(tokens[0]).name.lower() if tokens else ""
    is_pytest_runner = cmd_head == "pytest" or (
        cmd_head.startswith("python") and len(tokens) >= 3 and tokens[1] == "-m" and tokens[2] == "pytest"
    )

    # Protect .qualityboard/qualityboard.db from direct raw sqlite3/rm/shell manipulation
    if "qualityboard.db" in command and "qualityboard_cli.py" not in command and not is_pytest_runner:
        if re.search(r"\b(sqlite3|rm|mv|cp|truncate|dd|chmod|chown|python3?\s+-c)\b", command):
            return _emit(
                "deny",
                "Blocked direct manipulation of .qualityboard/qualityboard.db outside qualityboard_cli.py.",
                is_claude=is_claude,
            )

    if "qualityboard_cli" not in command:
        return _emit("allow", "Command does not invoke QualityBoard CLI.", is_claude=is_claude)

    # Enforce human-only owner-decision confirmation at host boundary
    if "owner-decision" in tokens:
        owner_val = (_extract_flag_value(tokens, "--owner") or "Owner").strip().upper()
        channel_val = (_extract_flag_value(tokens, "--approval-channel") or "").strip().lower()
        if owner_val in AI_ACTOR_NAMES or owner_val.startswith(("AI_", "AGENT_", "SUBAGENT", "BOARD_")):
            return _emit(
                "deny",
                f"Blocked AI impersonation on owner-decision (--owner '{owner_val}').",
                is_claude=is_claude,
            )
        if channel_val in {"ai", "ai_agent", "agent", "autonomous", "subagent", "simulated_panel"}:
            return _emit(
                "deny",
                f"Blocked non-human approval channel '{channel_val}' on owner-decision.",
                is_claude=is_claude,
            )
        # If unattended tool attempts APPROVE without host human-approval gate, ask user explicitly
        decision_val = (_extract_flag_value(tokens, "--decision") or "").upper()
        env_secret = os.environ.get("QUALITYBOARD_OWNER_SECRET", "").strip()
        cli_secret = _extract_flag_value(tokens, "--owner-secret")
        secret_verified_capable = bool(env_secret and cli_secret and cli_secret.strip())
        if decision_val in {"APPROVE", "APPROVED", "YES", "LGTM"} and not secret_verified_capable:
            return _emit(
                "ask",
                "Human Owner confirmation required before recording APPROVE via qualityboard_cli.py.",
                is_claude=is_claude,
            )
        return _emit("allow", "Owner decision invocation verified.", is_claude=is_claude)

    # Enforce Owner approval gate & empirical measurement gate prior to run-cycle
    if "run-cycle" in tokens:
        ws_arg = _extract_flag_value(tokens, "--workspace") or str(args.get("Cwd") or cwd)
        obj_id = _extract_flag_value(tokens, "--objective-id")
        if obj_id:
            db_path = Path(ws_arg).expanduser().resolve(strict=False) / ".qualityboard" / "qualityboard.db"
            if db_path.is_file():
                try:
                    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
                    row = conn.execute(
                        "SELECT status, dry_run, active_plan_version FROM objectives WHERE id = ?",
                        (obj_id,),
                    ).fetchone()
                    conn.close()
                except sqlite3.Error as exc:
                    return _emit(
                        "deny",
                        f"Unable to verify objective approval state safely in SQLite: {exc}",
                        is_claude=is_claude,
                    )
                if row is not None:
                    status, db_dry_run, active_ver = row
                    if status != "APPROVED":
                        return _emit(
                            "deny",
                            f"QualityBoard hook blocked run-cycle: objective '{obj_id}' status is '{status}' (expected 'APPROVED').",
                            is_claude=is_claude,
                        )
                    plan_ok = int(active_ver or 0) >= 1
                    if not plan_ok:
                        return _emit(
                            "deny",
                            f"QualityBoard hook blocked run-cycle: objective '{obj_id}' has no active approved plan.",
                            is_claude=is_claude,
                        )
                    has_dry_run = "--dry-run" in tokens or bool(db_dry_run)
                    has_metrics = _extract_flag_value(tokens, "--metrics-file") is not None
                    if not has_dry_run and not has_metrics:
                        return _emit(
                            "deny",
                            "QualityBoard hook blocked live run-cycle without --metrics-file or --dry-run.",
                            is_claude=is_claude,
                        )

    return _emit("allow", "QualityBoard guard check passed.", is_claude=is_claude)


def main() -> int:
    raw = sys.stdin.read()
    if not raw.strip():
        print(json.dumps({"decision": "allow", "reason": "Empty hook payload"}))
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(json.dumps({"decision": "deny", "reason": f"Malformed PreToolUse JSON payload: {exc}"}))
        return 0
    result = evaluate_hook_event(payload)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
