"""Shared test helpers for QualityBoard AI test suite."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_ROOT = REPO_ROOT / "skills" / "qualityboard-ai"

if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))


import pytest

from scripts import governance
from scripts.security import sha256_text

TEST_OWNER_SECRET = "synthetic-owner-test-credential"


@pytest.fixture(autouse=True)
def test_owner_policy(tmp_path, monkeypatch):
    """Install an isolated policy for test code only."""
    policy = tmp_path / "test-owner.sha256"
    policy.write_text(sha256_text(TEST_OWNER_SECRET), encoding="ascii")
    monkeypatch.setattr(governance, "OWNER_POLICY_PATH", policy)
    return policy
