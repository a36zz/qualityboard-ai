#!/usr/bin/env python3
"""Cross-platform installer for the canonical QualityBoard AI Agent Skill."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

SKILL_NAME = "qualityboard-ai"
REPO_ROOT = Path(__file__).resolve().parent.parent
CANONICAL_SKILL_DIR = REPO_ROOT / "skills" / SKILL_NAME

sys.path.insert(0, str(CANONICAL_SKILL_DIR))
from scripts.validate_skill import validate_skill_directory  # noqa: E402


def resolve_targets(platform: str, scope: str, target_dir: Path) -> list[tuple[str, Path]]:
    """Return deduplicated (label, destination_path) pairs for installation."""
    home = Path.home()
    candidates: list[tuple[str, Path]] = []

    platforms = ["antigravity", "codex", "claude"] if platform == "all" else [platform]
    for plat in platforms:
        if scope == "project":
            if plat in {"antigravity", "codex"}:
                candidates.append((f"{plat} (project)", target_dir / ".agents" / "skills" / SKILL_NAME))
            elif plat == "claude":
                candidates.append(("claude (project)", target_dir / ".claude" / "skills" / SKILL_NAME))
        else:
            if plat == "antigravity":
                candidates.append(("antigravity (user)", home / ".gemini" / "config" / "skills" / SKILL_NAME))
            elif plat == "codex":
                candidates.append(("codex (user)", home / ".agents" / "skills" / SKILL_NAME))
            elif plat == "claude":
                candidates.append(("claude (user)", home / ".claude" / "skills" / SKILL_NAME))

    # Deduplicate destinations (e.g., Antigravity & Codex project paths both map to .agents/skills).
    merged: dict[Path, list[str]] = {}
    for label, path in candidates:
        resolved = path.resolve(strict=False)
        merged.setdefault(resolved, []).append(label)

    return [(", ".join(labels), path) for path, labels in merged.items()]


def _ignore_runtime(_dir: str, names: list[str]) -> set[str]:
    ignored = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
    return {n for n in names if n in ignored or n.endswith(".pyc")}


def install_skill(
    *,
    platform: str,
    scope: str,
    target_dir: Path,
    mode: str,
    verify: bool,
) -> list[dict[str, object]]:
    """Install canonical skill to selected platform target locations."""
    if not CANONICAL_SKILL_DIR.exists():
        raise FileNotFoundError(f"Canonical skill directory missing: {CANONICAL_SKILL_DIR}")

    targets = resolve_targets(platform, scope, target_dir)
    results: list[dict[str, object]] = []

    for label, dest in targets:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
        elif dest.exists():
            shutil.rmtree(dest)

        if mode == "symlink":
            os.symlink(CANONICAL_SKILL_DIR, dest, target_is_directory=True)
        else:
            shutil.copytree(CANONICAL_SKILL_DIR, dest, ignore=_ignore_runtime)

        errors = validate_skill_directory(dest) if verify else []
        results.append(
            {
                "platform": label,
                "destination": str(dest),
                "mode": mode,
                "verified": len(errors) == 0 if verify else None,
                "errors": errors,
            }
        )
    return results


def uninstall_skill(*, platform: str, scope: str, target_dir: Path) -> list[dict[str, object]]:
    """Remove installed skill copies or symlinks from target locations."""
    targets = resolve_targets(platform, scope, target_dir)
    removed: list[dict[str, object]] = []
    for label, dest in targets:
        existed = dest.exists() or dest.is_symlink()
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
        elif dest.exists():
            shutil.rmtree(dest)
        removed.append({"platform": label, "destination": str(dest), "removed": existed})
    return removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Install or uninstall QualityBoard AI for Antigravity, Codex, and Claude Code."
    )
    parser.add_argument(
        "--platform",
        default="all",
        choices=["antigravity", "codex", "claude", "all"],
        help="Target agent platform (default: all)",
    )
    parser.add_argument(
        "--scope",
        default="project",
        choices=["project", "user"],
        help="Install into target project directory or user home configuration (default: project)",
    )
    parser.add_argument(
        "--target",
        default=".",
        help="Target project workspace directory when --scope=project (default: current directory)",
    )
    parser.add_argument(
        "--mode",
        default="copy",
        choices=["copy", "symlink"],
        help="Installation mode: copy (recommended cross-platform) or symlink (default: copy)",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        default=True,
        help="Validate installed skill structure after installation (default: enabled)",
    )
    parser.add_argument("--no-verify", action="store_true", help="Skip post-install validation")
    parser.add_argument("--uninstall", action="store_true", help="Uninstall from selected targets")
    parser.add_argument("--json", action="store_true", help="Output JSON summary")
    args = parser.parse_args(argv)

    target_dir = Path(args.target).resolve(strict=False)

    if args.uninstall:
        res = uninstall_skill(platform=args.platform, scope=args.scope, target_dir=target_dir)
        payload = {"action": "uninstall", "results": res}
        print(json.dumps(payload, indent=2) if args.json else f"Uninstalled from {len(res)} target(s).")
        return 0

    verify = args.verify and not args.no_verify
    res = install_skill(
        platform=args.platform,
        scope=args.scope,
        target_dir=target_dir,
        mode=args.mode,
        verify=verify,
    )
    has_errors = any(item["errors"] for item in res)
    payload = {"action": "install", "canonical_source": str(CANONICAL_SKILL_DIR), "results": res}
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for item in res:
            status = "VERIFIED" if item["verified"] else ("INSTALLED" if item["verified"] is None else "FAILED")
            print(f"[{status}] {item['platform']} -> {item['destination']} ({item['mode']})")
            for err in item["errors"]:
                print(f"  ERROR: {err}", file=sys.stderr)
    return 1 if has_errors else 0


if __name__ == "__main__":
    sys.exit(main())
