"""End-to-end verification tests for all three synthetic demonstration scenarios."""

from __future__ import annotations

import sys
from pathlib import Path

from conftest import REPO_ROOT, TEST_OWNER_SECRET

sys.path.insert(0, str(REPO_ROOT / "examples" / "01_software_quality_improvement"))
sys.path.insert(0, str(REPO_ROOT / "examples" / "02_data_quality_monitoring"))
sys.path.insert(0, str(REPO_ROOT / "examples" / "03_ai_output_evaluation"))

import importlib.util  # noqa: E402


def _load_demo(path: Path, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_demo_01_software_quality_improvement(tmp_path: Path) -> None:
    mod = _load_demo(
        REPO_ROOT / "examples" / "01_software_quality_improvement" / "run_demo.py",
        "demo01",
    )
    res = mod.run_demo(tmp_path / "demo01", owner_secret=TEST_OWNER_SECRET)
    assert res["cycles_completed"] == 2
    assert res["cycle1_pass_rate"] == 0.0
    assert res["cycle2_pass_rate"] == 1.0
    assert res["final_status"] == "COMPLETED"
    assert res["audit_chain_verified"] is True
    assert all(Path(p).exists() for p in res["reports"])


def test_demo_02_data_quality_monitoring(tmp_path: Path) -> None:
    mod = _load_demo(
        REPO_ROOT / "examples" / "02_data_quality_monitoring" / "run_demo.py",
        "demo02",
    )
    res = mod.run_demo(tmp_path / "demo02", owner_secret=TEST_OWNER_SECRET)
    assert res["cycles_completed"] == 2
    assert res["batch1_pass_rate"] == 0.0
    assert res["batch2_pass_rate"] == 1.0
    assert res["findings_logged"] >= 1
    assert res["final_status"] == "COMPLETED"
    assert res["audit_chain_verified"] is True
    assert all(Path(p).exists() for p in res["reports"])


def test_demo_03_ai_output_evaluation_with_rejection_and_revision(tmp_path: Path) -> None:
    mod = _load_demo(
        REPO_ROOT / "examples" / "03_ai_output_evaluation" / "run_demo.py",
        "demo03",
    )
    res = mod.run_demo(tmp_path / "demo03", owner_secret=TEST_OWNER_SECRET)
    assert res["v1_decision"] == "REJECT"
    assert res["approved_plan_version"] == 2
    assert res["cycles_completed"] == 2
    assert res["cycle1_pass_rate"] == 0.0
    assert res["cycle2_pass_rate"] == 1.0
    assert res["final_status"] == "COMPLETED"
    assert res["audit_chain_verified"] is True
    assert all(Path(p).exists() for p in res["reports"])
