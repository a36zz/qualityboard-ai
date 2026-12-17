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
        assert "qualityboard-ai-v1.0.0/LICENSE" in names
        assert not any("__pycache__" in n or n.endswith(".db") for n in names)
