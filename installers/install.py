#!/usr/bin/env python3
"""Cross-platform canonical installer for QualityBoard AI (Antigravity, Codex, Claude Code)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CANONICAL_SKILL_DIR = REPO_ROOT / "skills" / "qualityboard-ai"

if str(CANONICAL_SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(CANONICAL_SKILL_DIR))

from scripts.validate_skill import validate_skill_directory  # noqa: E402

SKILL_NAME = "qualityboard-ai"

EXCLUDE_COPY_DIRS = {
    "__pycache__",
    ".pytest_cache",
    "runtime_state",
    ".qualityboard",
    ".demo_output",
}

EXECUTABLE_REL_PATHS = {
    "scripts/qualityboard_cli.py",
    "scripts/pretool_guard.py",
    "scripts/validate_skill.py",
}


def _sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_canonical_manifest(source_dir: Path = CANONICAL_SKILL_DIR) -> dict[str, str]:
    """Compute relative-path -> SHA-256 manifest of all canonical package files."""
    manifest: dict[str, str] = {}
    for item in sorted(source_dir.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(source_dir)
        if any(part in EXCLUDE_COPY_DIRS for part in rel.parts) or item.suffix == ".pyc":
            continue
        manifest[rel.as_posix()] = _sha256_bytes(item)
    return manifest


def verify_installed_skill(dest_dir: Path, source_dir: Path = CANONICAL_SKILL_DIR) -> dict[str, Any]:
    """Verify spec compliance and byte-for-byte SHA-256 manifest parity of an installation."""
    if not dest_dir.exists():
        return {
            "exists": False,
            "verified": False,
            "errors": [f"Target skill path does not exist: {dest_dir}"],
            "missing_files": [],
            "mismatched_files": [],
            "file_count": 0,
        }

    spec_errors = validate_skill_directory(dest_dir)
    manifest = build_canonical_manifest(source_dir)
    missing: list[str] = []
    mismatched: list[str] = []

    for rel_posix, expected_hash in manifest.items():
        candidate = dest_dir / rel_posix
        if not candidate.is_file():
            missing.append(rel_posix)
            continue
        actual_hash = _sha256_bytes(candidate)
        if actual_hash != expected_hash:
            mismatched.append(rel_posix)

    all_errors = list(spec_errors)
    if missing:
        all_errors.append(f"Missing installed file(s): {missing}")
    if mismatched:
        all_errors.append(f"SHA-256 checksum mismatch for installed file(s): {mismatched}")

    return {
        "exists": True,
        "verified": not all_errors,
        "file_count": len(manifest),
        "missing_files": missing,
        "mismatched_files": mismatched,
        "errors": all_errors,
    }


def resolve_targets(
    *,
    platform: str,
    scope: str,
    target_dir: str | Path,
) -> list[dict[str, str]]:
    """Resolve discovery paths for Antigravity, Codex, and Claude Code without duplicate writes."""
    if scope == "project":
        root = Path(target_dir).resolve()
        ag_codex_base = root / ".agents" / "skills"
        claude_base = root / ".claude" / "skills"
    else:
        home = Path.home().resolve()
        ag_codex_base = home / ".agents" / "skills"
        claude_base = home / ".claude" / "skills"

    targets: list[dict[str, str]] = []
    if platform in {"antigravity", "codex", "all"}:
        lbl = (
            "antigravity+codex"
            if platform == "all"
            else ("antigravity" if platform == "antigravity" else "codex")
        )
        targets.append(
            {
                "platform": lbl,
                "root": str(ag_codex_base.parent.parent),
                "skills_base": str(ag_codex_base),
                "dest": str(ag_codex_base / SKILL_NAME),
                "hook_system": "antigravity" if platform in {"antigravity", "all"} else "unsupported_by_codex",
            }
        )
    if platform in {"claude", "all"}:
        targets.append(
            {
                "platform": "claude",
                "root": str(claude_base.parent.parent),
                "skills_base": str(claude_base),
                "dest": str(claude_base / SKILL_NAME),
                "hook_system": "claude",
            }
        )
    return targets


def _copy_clean(src: Path, dst: Path) -> None:
    if dst.is_symlink() or dst.is_file():
        dst.unlink()
    elif dst.exists():
        shutil.rmtree(dst)

    def _ignore(directory: str, names: list[str]) -> set[str]:
        return {
            n
            for n in names
            if n in EXCLUDE_COPY_DIRS or n.endswith(".pyc")
        }

    shutil.copytree(src, dst, ignore=_ignore)
    for rel_exec in EXECUTABLE_REL_PATHS:
        target = dst / rel_exec
        if target.is_file():
            current = target.stat().st_mode
            target.chmod(current | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _merge_hook_entry(hook_file: Path, *, matcher: str, command: str) -> dict[str, Any]:
    """Non-destructively merge a PreToolUse hook entry into hooks.json or .claude/settings.json."""
    existing: dict[str, Any] = {}
    if hook_file.is_file():
        raw = hook_file.read_text(encoding="utf-8").strip()
        if raw:
            existing = json.loads(raw)

    hooks_root = existing.setdefault("hooks", {})
    pre_tool_list = hooks_root.setdefault("PreToolUse", [])
    already_present = False
    retained_entries = []
    for entry in pre_tool_list:
        if isinstance(entry, dict):
            hooks = entry.get("hooks") or []
            guard_hooks = [
                hook for hook in hooks
                if isinstance(hook, dict) and "pretool_guard.py" in str(hook.get("command", ""))
            ]
            if guard_hooks:
                already_present = True
                if entry.get("matcher") != matcher or len(hooks) != len(guard_hooks):
                    entry["hooks"] = [hook for hook in hooks if hook not in guard_hooks]
                    if not entry["hooks"]:
                        continue
        retained_entries.append(entry)
    pre_tool_list[:] = retained_entries
    if not any(
        isinstance(entry, dict) and entry.get("matcher") == matcher
        and any(isinstance(hook, dict) and hook.get("command") == command for hook in entry.get("hooks", []))
        for entry in pre_tool_list
    ):
        pre_tool_list.append({
            "matcher": matcher,
            "hooks": [{"type": "command", "command": command, "timeout": 5}],
        })
    hook_file.parent.mkdir(parents=True, exist_ok=True)
    hook_file.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    return {
        "hook_file": str(hook_file),
        "installed": True,
        "already_present": already_present,
        "command": command,
    }


def _deploy_hooks_for_target(target_item: dict[str, str]) -> dict[str, Any]:
    hook_sys = target_item["hook_system"]
    base_root = Path(target_item["root"])
    guard_script = Path(target_item["dest"]) / "scripts" / "pretool_guard.py"
    if hook_sys == "antigravity":
        hook_file = base_root / ".agents" / "hooks.json"
        return _merge_hook_entry(
            hook_file,
            matcher=".*",
            command=f"python3 {guard_script}",
        )
    if hook_sys == "claude":
        hook_file = base_root / ".claude" / "settings.json"
        return _merge_hook_entry(
            hook_file,
            matcher=".*",
            command=f"python3 {guard_script}",
        )
    return {
        "hook_file": None,
        "installed": False,
        "reason": "OpenAI Codex does not support the configured PreToolUse guards. Use the host Owner policy and OS isolation.",
    }


def install_skill(
    *,
    platform: str = "all",
    scope: str = "project",
    target_dir: str | Path = ".",
    mode: str = "copy",
    verify: bool = True,
    install_hooks: bool = False,
) -> list[dict[str, Any]]:
    """Install canonical QualityBoard AI skill package cleanly and optionally deploy host hooks."""
    src_errors = validate_skill_directory(CANONICAL_SKILL_DIR)
    if src_errors:
        raise RuntimeError(f"Canonical skill package failed validation: {src_errors}")

    results: list[dict[str, Any]] = []
    targets = resolve_targets(platform=platform, scope=scope, target_dir=target_dir)
    for item in targets:
        dest = Path(item["dest"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        if mode == "symlink":
            if dest.is_symlink() or dest.is_file():
                dest.unlink()
            elif dest.exists():
                shutil.rmtree(dest)
            rel_src = os.path.relpath(CANONICAL_SKILL_DIR, start=dest.parent)
            dest.symlink_to(rel_src, target_is_directory=True)
        else:
            _copy_clean(CANONICAL_SKILL_DIR, dest)

        verification = (
            verify_installed_skill(dest, CANONICAL_SKILL_DIR)
            if verify
            else {"verified": True, "errors": [], "file_count": 0, "missing_files": [], "mismatched_files": []}
        )

        hook_result = _deploy_hooks_for_target(item) if install_hooks else None

        results.append(
            {
                "platform": item["platform"],
                "destination": str(dest),
                "mode": mode,
                "is_symlink": dest.is_symlink(),
                "verified": verification["verified"],
                "verification_errors": verification["errors"],
                "file_count": verification["file_count"],
                "missing_files": verification["missing_files"],
                "mismatched_files": verification["mismatched_files"],
                "hook_result": hook_result,
            }
        )
    return results


def verify_existing_installations(
    *,
    platform: str = "all",
    scope: str = "project",
    target_dir: str | Path = ".",
) -> list[dict[str, Any]]:
    """Verify existing installed target directories without modifying files."""
    results: list[dict[str, Any]] = []
    for item in resolve_targets(platform=platform, scope=scope, target_dir=target_dir):
        dest = Path(item["dest"])
        verification = verify_installed_skill(dest, CANONICAL_SKILL_DIR)
        results.append(
            {
                "platform": item["platform"],
                "destination": str(dest),
                **verification,
            }
        )
    return results


def uninstall_skill(
    *,
    platform: str = "all",
    scope: str = "project",
    target_dir: str | Path = ".",
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for item in resolve_targets(platform=platform, scope=scope, target_dir=target_dir):
        dest = Path(item["dest"])
        removed = False
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
            removed = True
        elif dest.exists():
            shutil.rmtree(dest)
            removed = True
        results.append(
            {"platform": item["platform"], "destination": str(dest), "removed": removed}
        )
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Install or verify QualityBoard AI skill for Antigravity, Codex, and Claude Code.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--platform",
        default="all",
        choices=["antigravity", "codex", "claude", "all"],
        help="Target agent platform(s).",
    )
    parser.add_argument(
        "--scope",
        default="project",
        choices=["project", "user"],
        help="Install into current project/target workspace or global user directory.",
    )
    parser.add_argument("--target", default=".", help="Target workspace directory for project scope.")
    parser.add_argument(
        "--mode",
        default="copy",
        choices=["copy", "symlink"],
        help="Copy canonical package or create a relative directory symlink.",
    )
    parser.add_argument("--uninstall", action="store_true", help="Remove installed skill links/copies.")
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify post-install SHA-256 parity and spec compliance (enabled by default).",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Verify SHA-256 parity and spec compliance of existing installations without reinstalling.",
    )
    parser.add_argument(
        "--install-hooks",
        action="store_true",
        help="Opt-in: safely merge QualityBoard PreToolUse hook into .agents/hooks.json or .claude/settings.json.",
    )
    parser.add_argument("--no-verify", action="store_true", help="Skip post-install verification.")
    parser.add_argument("--json", action="store_true", help="Output JSON result.")
    args = parser.parse_args(argv)

    if args.uninstall:
        res = uninstall_skill(platform=args.platform, scope=args.scope, target_dir=args.target)
        payload = {"action": "uninstall", "results": res}
        exit_code = 0
    elif args.verify_only:
        res = verify_existing_installations(
            platform=args.platform, scope=args.scope, target_dir=args.target
        )
        payload = {"action": "verify", "results": res}
        exit_code = 0 if all(item["verified"] for item in res) else 1
    else:
        res = install_skill(
            platform=args.platform,
            scope=args.scope,
            target_dir=args.target,
            mode=args.mode,
            verify=args.verify or (not args.no_verify),
            install_hooks=args.install_hooks,
        )
        payload = {"action": "install", "results": res}
        exit_code = 0 if all(item["verified"] for item in res) else 1

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for item in res:
            if args.uninstall:
                status = "REMOVED" if item["removed"] else "NOT_FOUND"
                print(f"[{status}] {item['platform']} -> {item['destination']}")
            elif item["verified"]:
                print(
                    f"[VERIFIED] {item['platform']} -> {item['destination']} "
                    f"({item['file_count']} files SHA-256 matched)"
                )
                if item.get("hook_result"):
                    hr = item["hook_result"]
                    print(f"  [HOOK] installed={hr.get('installed')} target={hr.get('hook_file') or hr.get('reason')}")
            else:
                print(f"[FAILED] {item['platform']}: {item.get('errors') or item.get('verification_errors')}", file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
