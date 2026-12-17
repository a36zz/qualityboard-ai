#!/usr/bin/env python3
"""Strict validator for Agent Skills specification compliance and language policy."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

MAX_SKILL_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
MAX_COMPATIBILITY_LENGTH = 500
MAX_SKILL_MD_LINES = 500

ALLOWED_FRONTMATTER_FIELDS = {
    "name",
    "description",
    "license",
    "allowed-tools",
    "metadata",
    "compatibility",
}

ARABIC_SCRIPT_RE = re.compile(
    r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
)
REL_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)\)")


def parse_simple_yaml_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse minimal YAML frontmatter (matching agentskills.io strict subset) using stdlib."""
    if not content.startswith("---"):
        raise ValueError("SKILL.md must start with YAML frontmatter delimiter '---'")
    parts = content.split("---", 2)
    if len(parts) < 3:
        raise ValueError("SKILL.md frontmatter is not closed with '---'")
    raw_fm = parts[1].strip("\r\n")
    body = parts[2].strip()

    data: dict[str, Any] = {}
    lines = raw_fm.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.strip().startswith("#"):
            i += 1
            continue
        if ":" not in line or line.startswith(" "):
            raise ValueError(f"Invalid top-level YAML line in frontmatter: '{line}'")
        key, raw_val = line.split(":", 1)
        key = key.strip()
        val = raw_val.strip()

        if val in {">-", ">", "|", "|-"}:
            block_lines: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                block_lines.append(lines[i].strip())
                i += 1
            data[key] = " ".join(x for x in block_lines if x)
            continue

        if val == "":
            # Nested mapping (e.g., metadata:)
            nested: dict[str, str] = {}
            i += 1
            while i < len(lines) and lines[i].startswith("  "):
                sub = lines[i].strip()
                if sub and not sub.startswith("#"):
                    if ":" not in sub:
                        raise ValueError(f"Invalid nested YAML line: '{lines[i]}'")
                    sk, sv = sub.split(":", 1)
                    nested[sk.strip()] = sv.strip().strip('"').strip("'")
                i += 1
            data[key] = nested
            continue

        data[key] = val.strip('"').strip("'")
        i += 1

    return data, body


def validate_skill_directory(skill_dir: str | Path) -> list[str]:
    """Validate a skill package directory against agentskills.io and QualityBoard policies."""
    root = Path(skill_dir)
    errors: list[str] = []

    if not root.exists():
        return [f"Path does not exist: {root}"]
    if not root.is_dir():
        return [f"Not a directory: {root}"]

    skill_md = root / "SKILL.md"
    if not skill_md.exists():
        return ["Missing required file: SKILL.md"]

    content = skill_md.read_text(encoding="utf-8")
    if ARABIC_SCRIPT_RE.search(content):
        errors.append("SKILL.md contains Arabic-script characters (violates English-only repo policy)")

    try:
        meta, body = parse_simple_yaml_frontmatter(content)
    except ValueError as exc:
        return [str(exc)]

    extra_fields = set(meta.keys()) - ALLOWED_FRONTMATTER_FIELDS
    if extra_fields:
        errors.append(
            f"Unexpected frontmatter fields: {sorted(extra_fields)}. Allowed: {sorted(ALLOWED_FRONTMATTER_FIELDS)}"
        )

    name = meta.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append("Missing required frontmatter field: name")
    else:
        norm_name = unicodedata.normalize("NFKC", name.strip())
        if len(norm_name) > MAX_SKILL_NAME_LENGTH:
            errors.append(f"Skill name exceeds {MAX_SKILL_NAME_LENGTH} chars")
        if norm_name != norm_name.lower():
            errors.append(f"Skill name '{norm_name}' must be lowercase")
        if norm_name.startswith("-") or norm_name.endswith("-") or "--" in norm_name:
            errors.append(f"Skill name '{norm_name}' has invalid hyphen placement")
        if not all(c.isalnum() or c == "-" for c in norm_name):
            errors.append(f"Skill name '{norm_name}' contains invalid characters")
        if unicodedata.normalize("NFKC", root.name) != norm_name:
            errors.append(f"Directory name '{root.name}' must match frontmatter name '{norm_name}'")

    desc = meta.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append("Missing required frontmatter field: description")
    elif len(desc.strip()) > MAX_DESCRIPTION_LENGTH:
        errors.append(f"Description exceeds {MAX_DESCRIPTION_LENGTH} chars ({len(desc.strip())})")

    compat = meta.get("compatibility")
    if compat is not None:
        if not isinstance(compat, str) or not compat.strip():
            errors.append("Field 'compatibility' must be a non-empty string if present")
        elif len(compat) > MAX_COMPATIBILITY_LENGTH:
            errors.append(f"Compatibility exceeds {MAX_COMPATIBILITY_LENGTH} chars")

    if "metadata" in meta and not isinstance(meta["metadata"], dict):
        errors.append("Field 'metadata' must be a key-value mapping")

    if not body:
        errors.append("SKILL.md Markdown body must not be empty")
    else:
        line_count = len(content.splitlines())
        if line_count > MAX_SKILL_MD_LINES:
            errors.append(f"SKILL.md has {line_count} lines (recommended <= {MAX_SKILL_MD_LINES})")

        for match in REL_LINK_RE.finditer(body):
            target = match.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (root / target).resolve()
            if not resolved.exists():
                errors.append(f"Broken relative reference in SKILL.md: '{target}'")

    # Validate Codex optional agents/openai.yaml if present.
    openai_yaml = root / "agents" / "openai.yaml"
    if openai_yaml.exists():
        yaml_text = openai_yaml.read_text(encoding="utf-8")
        if ARABIC_SCRIPT_RE.search(yaml_text):
            errors.append("agents/openai.yaml contains Arabic-script characters")
        if "interface:" not in yaml_text or "display_name:" not in yaml_text:
            errors.append("agents/openai.yaml must define interface.display_name")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an Agent Skill directory against agentskills.io spec.")
    parser.add_argument("skill_dir", help="Path to the skill directory (e.g., skills/qualityboard-ai)")
    parser.add_argument("--json", action="store_true", help="Emit JSON result")
    args = parser.parse_args(argv)

    errors = validate_skill_directory(args.skill_dir)
    result = {"valid": len(errors) == 0, "skill_dir": str(Path(args.skill_dir).resolve()), "errors": errors}
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if errors:
            print(f"INVALID skill '{args.skill_dir}':")
            for err in errors:
                print(f"  - {err}")
        else:
            print(f"VALID Agent Skill: {args.skill_dir}")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
