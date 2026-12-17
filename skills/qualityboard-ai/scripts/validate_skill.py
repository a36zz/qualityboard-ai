#!/usr/bin/env python3
"""Validator for Agent Skills specification compliance, openai.yaml metadata, and canonical manifest."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# Support running either as module or directly as script
SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_PACKAGE_DIR = SCRIPT_DIR.parent
if str(SKILL_PACKAGE_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_PACKAGE_DIR))

from scripts.security import find_arabic_script_issues  # noqa: E402

ALLOWED_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}

SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

CANONICAL_EXPECTED_SCRIPTS = (
    "governance.py",
    "multilingual.py",
    "pretool_guard.py",
    "qualityboard_cli.py",
    "reports.py",
    "scheduler.py",
    "security.py",
    "storage.py",
    "validate_skill.py",
)

CANONICAL_EXPECTED_REFERENCES = (
    "board-governance.md",
    "ceo.md",
    "cqo.md",
    "cro.md",
    "cto.md",
    "multilingual-intake.md",
    "quality-loop.md",
    "security-controls.md",
)

CANONICAL_EXPECTED_TEMPLATES = (
    "board-meeting-minutes.md",
    "continuous-improvement-report.md",
    "daily-quality-report.md",
    "final-completion-report.md",
    "kpi-scorecard.md",
    "owner-approval-request.md",
    "quality-audit-report.md",
    "risk-register.md",
    "strategic-action-plan.md",
    "weekly-executive-report.md",
)


def _strip_yaml_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and ((value[0] == '"' and value[-1] == '"') or (value[0] == "'" and value[-1] == "'")):
        return value[1:-1]
    return value


def _parse_frontmatter(skill_md: str) -> tuple[dict[str, Any], str, list[str]]:
    errors: list[str] = []
    if not skill_md.startswith("---"):
        return {}, skill_md, ["SKILL.md must begin with YAML frontmatter delimiter '---'."]

    lines = skill_md.splitlines()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, skill_md, ["SKILL.md frontmatter closing delimiter '---' is missing."]

    raw_fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])

    frontmatter: dict[str, Any] = {}
    current_map_key: str | None = None
    multiline_key: str | None = None
    multiline_buf: list[str] = []

    def _flush_multiline() -> None:
        nonlocal multiline_key, multiline_buf
        if multiline_key is not None:
            frontmatter[multiline_key] = " ".join(part.strip() for part in multiline_buf if part.strip())
            multiline_key = None
            multiline_buf = []

    for raw_line in raw_fm_lines:
        if raw_line.startswith((" ", "\t")):
            if multiline_key is not None:
                multiline_buf.append(raw_line)
                continue
            if not raw_line.strip() or raw_line.strip().startswith("#"):
                continue
            if current_map_key is None or ":" not in raw_line:
                errors.append(f"Malformed indented frontmatter line: {raw_line}")
                continue
            sub_k, sub_v = raw_line.strip().split(":", 1)
            if isinstance(frontmatter.get(current_map_key), dict):
                frontmatter[current_map_key][sub_k.strip()] = _strip_yaml_quotes(sub_v)
            continue

        if not raw_line.strip() or raw_line.strip().startswith("#"):
            if multiline_key is not None:
                multiline_buf.append("")
            continue

        _flush_multiline()
        if ":" not in raw_line:
            errors.append(f"Malformed frontmatter line (missing ':'): {raw_line}")
            continue
        key, val = raw_line.split(":", 1)
        key = key.strip()
        val_clean = val.strip()
        if val_clean in {">", ">-", "|", "|-"}:
            frontmatter[key] = ""
            current_map_key = None
            multiline_key = key
            multiline_buf = []
        elif not val_clean:
            frontmatter[key] = {}
            current_map_key = key
        else:
            frontmatter[key] = _strip_yaml_quotes(val_clean)
            current_map_key = None

    _flush_multiline()
    return frontmatter, body, errors


def _parse_openai_yaml(raw_yaml: str) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Parse structured top-level + nested YAML mappings cleanly using Python stdlib."""
    errors: list[str] = []
    parsed: dict[str, dict[str, Any]] = {}
    current_section: str | None = None

    for lineno, line in enumerate(raw_yaml.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line.startswith((" ", "\t")):
            if ":" not in line:
                errors.append(f"agents/openai.yaml line {lineno}: missing ':' in '{stripped}'")
                continue
            key, val = line.split(":", 1)
            sec = key.strip()
            if val.strip():
                errors.append(
                    f"agents/openai.yaml line {lineno}: top-level section '{sec}' must define nested mapping keys."
                )
            parsed.setdefault(sec, {})
            current_section = sec
        else:
            if current_section is None:
                errors.append(f"agents/openai.yaml line {lineno}: unexpected indentation before top-level section.")
                continue
            if ":" not in stripped:
                errors.append(f"agents/openai.yaml line {lineno}: malformed nested key '{stripped}'.")
                continue
            sub_k, sub_v = stripped.split(":", 1)
            sub_k_clean = sub_k.strip()
            sub_v_clean = sub_v.strip()
            if sub_v_clean in {"true", "True"}:
                parsed[current_section][sub_k_clean] = True
            elif sub_v_clean in {"false", "False"}:
                parsed[current_section][sub_k_clean] = False
            else:
                parsed[current_section][sub_k_clean] = _strip_yaml_quotes(sub_v_clean)

    return parsed, errors


def validate_openai_yaml(skill_dir: Path, expected_skill_name: str) -> list[str]:
    """Validate structural compliance of agents/openai.yaml when present."""
    errors: list[str] = []
    openai_yaml = skill_dir / "agents" / "openai.yaml"
    if not openai_yaml.exists():
        if expected_skill_name == "qualityboard-ai":
            return ["Missing canonical agents/openai.yaml metadata manifest."]
        return []

    raw_text = openai_yaml.read_text(encoding="utf-8")
    arabic_issues = find_arabic_script_issues(raw_text)
    if arabic_issues:
        errors.append(f"Arabic script prohibited in agents/openai.yaml: {arabic_issues[0]}")

    parsed, parse_errs = _parse_openai_yaml(raw_text)
    errors.extend(parse_errs)

    allowed_sections = {"interface", "policy", "dependencies"}
    extra_sections = set(parsed.keys()) - allowed_sections
    if extra_sections:
        errors.append(f"Unexpected sections in agents/openai.yaml: {sorted(extra_sections)}")

    iface = parsed.get("interface")
    if not isinstance(iface, dict) or not iface:
        errors.append("agents/openai.yaml must define a non-empty 'interface:' mapping.")
    else:
        allowed_iface_keys = {
            "display_name",
            "short_description",
            "icon_small",
            "icon_large",
            "brand_color",
            "default_prompt",
        }
        extra_iface = set(iface.keys()) - allowed_iface_keys
        if extra_iface:
            errors.append(f"Unexpected keys under agents/openai.yaml interface: {sorted(extra_iface)}")

        display_name = str(iface.get("display_name", "")).strip()
        short_desc = str(iface.get("short_description", "")).strip()
        default_prompt = str(iface.get("default_prompt", "")).strip()
        if not display_name or len(display_name) > 80:
            errors.append("agents/openai.yaml interface.display_name must be 1..80 characters.")
        if not (25 <= len(short_desc) <= 120):
            errors.append("agents/openai.yaml interface.short_description must be 25..120 characters.")
        if f"${expected_skill_name}" not in default_prompt:
            errors.append(
                f"agents/openai.yaml interface.default_prompt must reference '${expected_skill_name}'."
            )

        brand_color = iface.get("brand_color")
        if brand_color is not None and not HEX_COLOR_RE.match(str(brand_color)):
            errors.append(f"agents/openai.yaml interface.brand_color '{brand_color}' must be hex #RRGGBB.")

        for icon_key in ("icon_small", "icon_large"):
            if icon_key in iface and str(iface[icon_key]).strip():
                icon_path = (skill_dir / str(iface[icon_key]).strip()).resolve()
                if not str(icon_path).startswith(str(skill_dir.resolve())) or not icon_path.is_file():
                    errors.append(f"agents/openai.yaml {icon_key} references missing asset: {iface[icon_key]}")

    policy = parsed.get("policy")
    if policy is not None:
        if "allow_implicit_invocation" in policy and not isinstance(
            policy["allow_implicit_invocation"], bool
        ):
            errors.append(
                "agents/openai.yaml policy.allow_implicit_invocation must be boolean true or false."
            )

    return errors


def validate_skill_directory(skill_dir: str | Path) -> list[str]:
    """Return a list of validation errors for a skill directory (empty if fully compliant)."""
    root = Path(skill_dir).resolve()
    errors: list[str] = []

    skill_md_path = root / "SKILL.md"
    if not skill_md_path.is_file():
        return [f"Missing required file: {skill_md_path}"]

    raw_skill_md = skill_md_path.read_text(encoding="utf-8")
    fm, body, fm_errors = _parse_frontmatter(raw_skill_md)
    errors.extend(fm_errors)

    extra_keys = set(fm.keys()) - ALLOWED_FRONTMATTER_KEYS
    if extra_keys:
        errors.append(f"Unexpected frontmatter fields: {sorted(extra_keys)}")

    name = str(fm.get("name", "")).strip()
    description = str(fm.get("description", "")).strip()

    if not name:
        errors.append("Frontmatter field 'name' is required.")
    else:
        if len(name) > 64 or not SKILL_NAME_RE.match(name):
            errors.append(
                f"Skill name '{name}' must match lowercase alphanumeric/hyphen rules (1..64 chars)."
            )
        if name != root.name:
            errors.append(
                f"Skill directory name '{root.name}' must match frontmatter name '{name}'."
            )

    if not description:
        errors.append("Frontmatter field 'description' is required.")
    elif len(description) > 1024:
        errors.append("Frontmatter field 'description' exceeds 1024 characters.")

    compat = fm.get("compatibility")
    if compat is not None and len(str(compat)) > 500:
        errors.append("Frontmatter field 'compatibility' exceeds 500 characters.")

    # Verify relative links inside SKILL.md resolve within root
    for target in MD_LINK_RE.findall(body):
        target_clean = target.split("#", 1)[0].strip()
        if not target_clean or target_clean.startswith(("http://", "https://", "mailto:", "#")):
            continue
        candidate = (root / target_clean).resolve()
        if not str(candidate).startswith(str(root)):
            errors.append(f"Markdown link escapes skill directory: {target}")
        elif not candidate.exists():
            errors.append(f"Broken relative reference in SKILL.md: {target}")

    # Validate agents/openai.yaml structure if present or canonical
    expected_name = name or root.name
    errors.extend(validate_openai_yaml(root, expected_name))

    # Validate canonical manifest completeness when validating qualityboard-ai
    if expected_name == "qualityboard-ai":
        for fname in CANONICAL_EXPECTED_SCRIPTS:
            if not (root / "scripts" / fname).is_file():
                errors.append(f"Missing required canonical script: scripts/{fname}")
        for rname in CANONICAL_EXPECTED_REFERENCES:
            if not (root / "references" / rname).is_file():
                errors.append(f"Missing required reference document: references/{rname}")
        for tname in CANONICAL_EXPECTED_TEMPLATES:
            if not (root / "assets" / "templates" / tname).is_file():
                errors.append(f"Missing required report template: assets/templates/{tname}")
        for hook_tpl in ("antigravity-hooks.json", "claude-settings-hooks.json"):
            if not (root / "assets" / "hooks" / hook_tpl).is_file():
                errors.append(f"Missing required hook template: assets/hooks/{hook_tpl}")

    # Enforce English-only literal content inside skill package files
    text_exts = {".md", ".py", ".yaml", ".yml", ".json", ".txt"}
    for item in root.rglob("*"):
        if not item.is_file():
            continue
        if any(p in {"__pycache__", ".pytest_cache", ".qualityboard", "runtime_state"} for p in item.parts):
            continue
        if item.suffix.lower() not in text_exts:
            continue
        issues = find_arabic_script_issues(item.read_text(encoding="utf-8", errors="ignore"))
        if issues:
            errors.append(f"Arabic script prohibited in {item.relative_to(root)}: {issues[0]}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a canonical Agent Skills directory.")
    parser.add_argument(
        "skill_path",
        nargs="?",
        default=str(SKILL_PACKAGE_DIR),
        help="Path to the skill directory (defaults to skills/qualityboard-ai).",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)

    errors = validate_skill_directory(args.skill_path)
    payload = {"skill_path": str(Path(args.skill_path).resolve()), "valid": not errors, "errors": errors}
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        if errors:
            for err in errors:
                print(f"[FAIL] {err}", file=sys.stderr)
        else:
            print(f"[PASS] Skill package '{payload['skill_path']}' passed strict specification & manifest checks.")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
