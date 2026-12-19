"""Tests for Agent Skills specification compliance, discovery layout, installers, and packaging."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

from conftest import REPO_ROOT, SKILL_ROOT
from scripts.validate_skill import validate_skill_directory

sys.path.insert(0, str(REPO_ROOT / "installers"))
import install as installer  # noqa: E402
import package_release  # noqa: E402


def test_canonical_skill_spec_compliant() -> None:
    errors = validate_skill_directory(SKILL_ROOT)
    assert errors == [], f"Canonical skill validation errors: {errors}"


def test_skill_validator_rejects_invalid_structures(tmp_path: Path) -> None:
    bad_dir = tmp_path / "wrong-folder-name"
    bad_dir.mkdir()
    (bad_dir / "SKILL.md").write_text(
        "---\nname: qualityboard-ai\ndescription: Valid description\nextra-field: disallowed\n---\nBody\n",
        encoding="utf-8",
    )
    errors = validate_skill_directory(bad_dir)
    assert any("Unexpected frontmatter fields" in e for e in errors)
    assert any("must match frontmatter name" in e for e in errors)


def test_skill_validator_rejects_broken_relative_links(tmp_path: Path) -> None:
    skill = tmp_path / "sample-skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text(
        "---\nname: sample-skill\ndescription: Sample skill description\n---\nSee [Missing](references/missing.md)\n",
        encoding="utf-8",
    )
    errors = validate_skill_directory(skill)
    assert any("Broken relative reference" in e for e in errors)


def test_installer_project_discovery_locations_and_uninstall(tmp_path: Path) -> None:
    target = tmp_path / "sample_workspace"
    target.mkdir()

    installed = installer.install_skill(
        platform="all",
        scope="project",
        target_dir=target,
        mode="copy",
        verify=True,
    )
    assert len(installed) == 2
    assert all(item["verified"] is True for item in installed)

    ag_codex_skill = target / ".agents" / "skills" / "qualityboard-ai" / "SKILL.md"
    claude_skill = target / ".claude" / "skills" / "qualityboard-ai" / "SKILL.md"
    assert ag_codex_skill.exists()
    assert claude_skill.exists()
    assert (target / ".agents" / "skills" / "qualityboard-ai" / "agents" / "openai.yaml").exists()

    removed = installer.uninstall_skill(platform="all", scope="project", target_dir=target)
    assert all(item["removed"] is True for item in removed)
    assert not ag_codex_skill.exists()
    assert not claude_skill.exists()


def test_installer_symlink_mode_and_cli_wrapper(tmp_path: Path) -> None:
    target = tmp_path / "symlink_ws"
    target.mkdir()
    proc = subprocess.run(
        [
            "bash",
            str(REPO_ROOT / "installers" / "install.sh"),
            "--platform",
            "antigravity",
            "--scope",
            "project",
            "--target",
            str(target),
            "--mode",
            "symlink",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    dest = Path(payload["results"][0]["destination"])
    assert dest.is_symlink()
    assert payload["results"][0]["verified"] is True


def test_release_zip_packager_builds_clean_archive(tmp_path: Path) -> None:
    zip_out = tmp_path / "qualityboard-ai-v1.0.0.zip"
    res = package_release.build_release_zip(zip_out, version="1.0.0")
    assert zip_out.exists()
    assert Path(res["sha256_path"]).exists()
    assert res["file_count"] > 20

    with zipfile.ZipFile(zip_out, "r") as zf:
        names = zf.namelist()
        assert "qualityboard-ai-v1.0.0/skills/qualityboard-ai/SKILL.md" in names
        assert "qualityboard-ai-v1.0.0/skills/qualityboard-ai/scripts/pretool_guard.py" in names
        assert "qualityboard-ai-v1.0.0/LICENSE" in names
        assert not any("__pycache__" in n or n.endswith(".db") for n in names)


def test_openai_yaml_structural_validation_and_install_checksum_parity(tmp_path: Path) -> None:
    """Verify openai.yaml validation rules, SHA-256 installation parity, and opt-in hook installation."""
    from scripts.validate_skill import validate_openai_yaml

    bad_skill = tmp_path / "demo-skill"
    (bad_skill / "agents").mkdir(parents=True)
    (bad_skill / "agents" / "openai.yaml").write_text(
        (
            "interface:\n"
            '  display_name: "Demo"\n'
            '  short_description: "Too short"\n'
            '  brand_color: "NOT_HEX"\n'
            '  default_prompt: "Run without dollar skill mention"\n'
            "policy:\n"
            "  allow_implicit_invocation: maybe\n"
        ),
        encoding="utf-8",
    )
    errs = validate_openai_yaml(bad_skill, "demo-skill")
    assert any("short_description" in e for e in errs)
    assert any("brand_color" in e for e in errs)
    assert any("$demo-skill" in e for e in errs)
    assert any("allow_implicit_invocation" in e for e in errs)

    # Install cleanly with pre-existing hook file, confirm SHA-256 parity and non-destructive merge
    target = tmp_path / "hook_ws"
    (target / ".agents").mkdir(parents=True)
    (target / ".agents" / "hooks.json").write_text(
        json.dumps({"hooks": {"PreToolUse": [{"matcher": "custom", "hooks": []}]}}),
        encoding="utf-8",
    )

    installed = installer.install_skill(
        platform="all", scope="project", target_dir=target, mode="copy", verify=True, install_hooks=True
    )
    assert all(item["verified"] and item["file_count"] >= 25 for item in installed)
    hooks_data = json.loads((target / ".agents" / "hooks.json").read_text(encoding="utf-8"))
    assert len(hooks_data["hooks"]["PreToolUse"]) == 2
    assert (target / ".claude" / "settings.json").is_file()

    # Mutate one copied file and confirm --verify-only detects checksum mismatch
    copied_script = target / ".agents" / "skills" / "qualityboard-ai" / "scripts" / "pretool_guard.py"
    copied_script.write_text("# tampered\n", encoding="utf-8")
    verify_res = installer.verify_existing_installations(platform="antigravity", scope="project", target_dir=target)
    assert verify_res[0]["verified"] is False
    assert "scripts/pretool_guard.py" in verify_res[0]["mismatched_files"]


def test_installer_cli_verify_and_hooks_flags_subprocess(tmp_path: Path) -> None:
    """Ensure CLI --verify installs normally and does not abbreviate to --verify-only."""
    target = tmp_path / "cli_ci_ws"
    target.mkdir()
    inst = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "installers" / "install.py"),
            "--platform",
            "all",
            "--scope",
            "project",
            "--target",
            str(target),
            "--mode",
            "copy",
            "--install-hooks",
            "--verify",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    inst_json = json.loads(inst.stdout)
    assert inst_json["action"] == "install"
    assert all(r["verified"] is True for r in inst_json["results"])

    ver = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "installers" / "install.py"),
            "--platform",
            "all",
            "--scope",
            "project",
            "--target",
            str(target),
            "--verify-only",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    ver_json = json.loads(ver.stdout)
    assert ver_json["action"] == "verify"
    assert all(r["verified"] is True for r in ver_json["results"])



def test_hook_reinstall_replaces_stale_command_and_runs_from_path_with_spaces(tmp_path: Path) -> None:
    target = tmp_path / "workspace with spaces"
    settings = target / ".claude" / "settings.json"
    settings.parent.mkdir(parents=True)
    other_hook = {"type": "command", "command": "echo external-hook"}
    stale_hook = {"type": "command", "command": 'python3 "/stale location/pretool_guard.py"'}
    settings.write_text(json.dumps({
        "hooks": {"PreToolUse": [
            {"matcher": ".*", "hooks": [stale_hook]},
            {"matcher": "Edit", "hooks": [other_hook, stale_hook]},
        ]},
    }), encoding="utf-8")

    for _ in range(2):
        installer.install_skill(platform="claude", scope="project", target_dir=target, install_hooks=True)

    entries = json.loads(settings.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
    assert entries[0] == {"matcher": "Edit", "hooks": [other_hook]}
    assert len(entries) == 2
    assert entries[1]["matcher"] == ".*"
    hook, = entries[1]["hooks"]
    result = subprocess.run(
        hook["command"], shell=True, cwd=target, text=True, capture_output=True, check=True,
        input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": "test_calculator.py"}}),
    )
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "allow"
