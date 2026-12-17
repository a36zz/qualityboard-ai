#!/usr/bin/env python3
"""Conservative policy for tool events delivered by supported hosts."""

from __future__ import annotations

import argparse
import json
import re
import shlex
from contextlib import closing
import sqlite3
import sys
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[1]
if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))

from scripts.governance import VERIFIED_OWNER_CHANNEL
from scripts.qualityboard_cli import build_parser
from scripts.security import is_protected_workspace_path

SHELL_TOOLS = {"run_command", "execute_command", "exec_command", "bash", "shell", "terminal", "powershell"}
READ_TOOLS = {"read", "glob", "grep", "read_file", "list_files", "view_file", "list_dir", "search_files"}
READ_COMMANDS = {"cat", "ls", "head", "tail", "rg", "grep", "pwd", "stat", "wc", "sha256sum"}
PYTHON = re.compile(r"python(?:3(?:\.\d+)?)?(?:\.exe)?$", re.IGNORECASE)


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


def _evaluate_shell(args: dict[str, Any], cwd: Path) -> tuple[str, str]:
    command = args.get("CommandLine") or args.get("command") or args.get("cmd")
    if not isinstance(command, str) or not command.strip():
        return "deny", "Shell invocation has no inspectable command."
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:
        return "deny", "Shell invocation cannot be parsed safely."
    if re.search(r"[\x00\r\n$(\x60]", command) or any(
        token and all(char in "();<>|&" for char in token) for token in tokens
    ):
        return "deny", "Compound commands, substitutions, and redirections require a separate operator session."

    program, *arguments = tokens
    if PYTHON.fullmatch(Path(program).name) and arguments:
        script = (cwd / arguments[0]).resolve()
        if script != SKILL_ROOT / "scripts" / "qualityboard_cli.py":
            return "deny", "Only the installed QualityBoard CLI is allowed as a Python tool invocation."
        return _evaluate_cli(arguments[1:], cwd)

    if any(is_protected_workspace_path(cwd / token) for token in tokens):
        return "deny", "Direct shell access to QualityBoard state, policy, or installed code is blocked."
    if Path(program).name in READ_COMMANDS:
        # rg --pre launches another program. Recursive or alternate interpreters
        # are intentionally excluded from the read-only list.
        if any(token.startswith("--pre") for token in arguments):
            return "deny", "External preprocessors are blocked."
        return "allow", "Direct read-only command."
    if Path(program).name in {"bash", "sh", "zsh", "dash", "fish", "pwsh", "powershell", "cmd",
                              "env", "sudo", "eval", "exec", "source", ".", "xargs", "find",
                              "node", "ruby", "perl", "sqlite3", "py"}:
        return "deny", "Opaque shell wrappers, interpreters, and direct database commands are blocked."
    return "ask", "An operator must authorize this shell command through the host."


def _evaluate_cli(arguments: list[str], cwd: Path) -> tuple[str, str]:
    if any(flag in {"-h", "--help"} for flag in arguments):
        return "deny", "Use the installed skill documentation for CLI usage."
    try:
        opts = build_parser().parse_args(arguments)
    except (SystemExit, argparse.ArgumentError):
        return "deny", "QualityBoard CLI arguments are invalid or ambiguous."
    if opts.command in {"owner-decision", "resume"}:
        return "deny", "Owner decisions and resume must run in the separate trusted Owner environment."
    workspace = (cwd / opts.workspace).resolve()
    if opts.command == "report" and opts.output and is_protected_workspace_path(workspace / opts.output):
        return "deny", "QualityBoard reports cannot overwrite protected files."
    if opts.command != "run-cycle":
        return "allow", "Direct QualityBoard CLI invocation."

    db_path = workspace / ".qualityboard" / "qualityboard.db"
    try:
        with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as conn:
            row = conn.execute(
                """
                SELECT o.dry_run, o.read_only
                FROM objectives AS o JOIN action_plans AS p
                  ON p.objective_id = o.id AND p.version = o.active_plan_version
                WHERE o.id = ? AND o.status = 'APPROVED' AND p.status = 'APPROVED'
                  AND EXISTS (SELECT 1 FROM approval_records AS a
                              WHERE a.plan_id = p.id AND a.objective_id = o.id
                                AND a.plan_version = p.version AND a.decision = 'APPROVE'
                                AND a.approval_channel = ?)
                """,
                (opts.objective_id, VERIFIED_OWNER_CHANNEL),
            ).fetchone()
    except sqlite3.Error:
        return "deny", "QualityBoard approval state could not be read."
    if row is None or row[1]:
        return "deny", "The objective has no executable, credential-verified plan."
    dry_run = bool(row[0]) if opts.dry_run is None else opts.dry_run
    if not dry_run and not opts.metrics_file:
        return "deny", "Live QualityBoard execution requires a metrics file."
    return "allow", "Approved QualityBoard cycle with an explicit execution mode."


def _protected_tool_target(args: dict[str, Any], cwd: Path) -> bool:
    path_keys = {"path", "file_path", "filepath", "targetfile", "target_file", "filename",
                 "destination", "old_path", "new_path"}
    for key, value in args.items():
        if not isinstance(value, str):
            continue
        if key.lower() in path_keys and is_protected_workspace_path(cwd / value):
            return True
        if key.lower() in {"patch", "input", "patch_text"}:
            for path in re.findall(r"^\*\*\* (?:Add File:|Update File:|Delete File:|Move to:) (.+)$", value, re.MULTILINE):
                if is_protected_workspace_path(cwd / path.strip()):
                    return True
    return False


def evaluate_hook_event(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate Antigravity or Claude Code PreToolUse events."""
    is_claude = "tool_name" in payload or "tool_input" in payload
    call = payload if is_claude else payload.get("toolCall")
    call = call if isinstance(call, dict) else {}
    args = call.get("tool_input" if is_claude else "args")
    tool = str(call.get("tool_name" if is_claude else "name", "")).lower()
    if not tool or not isinstance(args, dict):
        return _emit("deny", "Malformed QualityBoard tool event.", is_claude=is_claude)

    cwd = Path(str(args.get("Cwd") or args.get("workdir") or payload.get("cwd") or ".")).resolve()
    try:
        if tool in SHELL_TOOLS:
            decision, reason = _evaluate_shell(args, cwd)
        elif _protected_tool_target(args, cwd):
            decision, reason = "deny", "Direct tool access to protected QualityBoard files is blocked."
        elif tool in READ_TOOLS:
            decision, reason = "allow", "Read-only tool invocation."
        else:
            decision, reason = "ask", "The host must obtain operator authorization for this tool."
    except (OSError, RuntimeError, ValueError):
        decision, reason = "deny", "The tool target could not be resolved safely."
    return _emit(decision, reason, is_claude=is_claude)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("Expected an event object.")
    except ValueError:
        print(json.dumps({"decision": "deny", "reason": "Malformed QualityBoard tool event."}))
        return 2
    print(json.dumps(evaluate_hook_event(payload)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
