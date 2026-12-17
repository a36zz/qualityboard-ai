"""Tests for multilingual intake normalization, Arabic-free repo enforcement, and license consistency."""

from __future__ import annotations

from pathlib import Path

from conftest import TEST_OWNER_SECRET, REPO_ROOT
from scripts.governance import QualityBoardEngine
from scripts.multilingual import (
    detect_language_profile,
    normalize_arabic_text,
    normalize_intake_payload,
    parse_governance_command,
)
from scripts.reports import generate_report
from scripts.security import find_arabic_script_issues

TEXT_FILE_EXTENSIONS = {
    ".py",
    ".md",
    ".yml",
    ".yaml",
    ".json",
    ".sh",
    ".ps1",
    ".svg",
    ".txt",
}

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".demo_output", "dist", ".qualityboard"}


def test_entire_repository_contains_zero_arabic_script_characters() -> None:
    """Enforce mandatory English-only repository file policy."""
    violations: list[str] = []
    for item in REPO_ROOT.rglob("*"):
        if not item.is_file():
            continue
        if any(part in SKIP_DIRS for part in item.relative_to(REPO_ROOT).parts):
            continue
        if item.suffix.lower() not in TEXT_FILE_EXTENSIONS and item.name not in {"LICENSE", ".gitignore"}:
            continue
        content = item.read_text(encoding="utf-8", errors="ignore")
        issues = find_arabic_script_issues(content)
        if issues:
            violations.append(f"{item.relative_to(REPO_ROOT)}: {issues[0]}")
    assert violations == [], f"Arabic script found in repository files: {violations}"


def test_multilingual_input_msa_gulf_mixed_and_informal_via_unicode_escapes(tmp_path: Path) -> None:
    """Validate MSA, Gulf Arabic, mixed Arabic-English, informal requests, and Arabic numerals at runtime."""
    # Constructed exclusively via pure ASCII \u06xx escapes so source file stays English-only.
    msa_request = (
        "\u0646\u0631\u064a\u062f \u062a\u062d\u0633\u064a\u0646 "
        "\u062c\u0648\u062f\u0629 \u0627\u0644\u0628\u0631\u0645\u062c\u064a\u0627\u062a "
        "\u064a\u0648\u0645\u064a\u0627 \u0628\u062d\u062f \u0627\u0642\u0635\u0649 \u0663 \u062f\u0648\u0631\u0627\u062a"
    )
    gulf_request = (
        "\u0627\u0628\u064a \u0627\u0634\u064a\u0643 \u0639\u0644\u0649 "
        "\u062c\u0648\u062f\u0629 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a "
        "\u0643\u0644 \u0627\u0633\u0628\u0648\u0639 \u0648\u0627\u0644\u0627\u0648\u0644\u0648\u064a\u0629 "
        "\u0639\u0627\u0644\u064a\u0629 \u0665"
    )
    mixed_request = (
        "\u0646\u0628\u064a daily AI evaluation for RAG pipeline "
        "\u0636\u0631\u0648\u0631\u064a \u062c\u062f\u0627"
    )

    p_msa = detect_language_profile(msa_request)
    assert p_msa.code == "arabic_msa"
    n_msa = normalize_intake_payload(msa_request)
    assert n_msa.detected_frequency == "daily"
    assert 3 in n_msa.extracted_numbers
    assert "software_quality" in n_msa.detected_domains
    assert not find_arabic_script_issues(n_msa.english_objective)

    p_gulf = detect_language_profile(gulf_request)
    assert p_gulf.code == "arabic_gulf_or_informal"
    n_gulf = normalize_intake_payload(gulf_request)
    assert n_gulf.detected_frequency == "weekly"
    assert n_gulf.detected_priority == "high"
    assert 5 in n_gulf.extracted_numbers
    assert not find_arabic_script_issues(n_gulf.english_objective)

    p_mixed = detect_language_profile(mixed_request)
    assert p_mixed.code == "mixed_arabic_english"
    n_mixed = normalize_intake_payload(mixed_request)
    assert n_mixed.detected_frequency == "daily"
    assert n_mixed.detected_priority == "critical"
    assert "ai_evaluation" in n_mixed.detected_domains
    assert not find_arabic_script_issues(n_mixed.english_objective)

    # Verify Arabic-Indic digit normalization helper directly
    assert normalize_arabic_text("\u0661\u0662\u0663\u060c \u0664\u0665\u061f") == "123, 45?"

    # Verify multilingual governance commands
    assert parse_governance_command("\u0645\u0648\u0627\u0641\u0642").command == "APPROVE"
    assert parse_governance_command("\u062a\u0645\u0627\u0645 \u0627\u0628\u062f\u0627").command == "APPROVE"
    assert parse_governance_command("\u063a\u064a\u0631 \u0645\u0648\u0627\u0641\u0642").command == "REJECT"
    assert parse_governance_command("\u0644\u0627 \u062a\u0628\u062f\u0627").command == "REJECT"
    assert parse_governance_command("\u0639\u062f\u0644\u0648\u0627").command == "AMEND"
    assert parse_governance_command("\u0648\u0642\u0641 \u0634\u0648\u064a").command == "PAUSE"
    assert parse_governance_command("\u0643\u0645\u0644\u0648\u0627").command == "RESUME"
    assert parse_governance_command("\u0648\u0642\u0641 \u0641\u0648\u0631\u0627").command == "EMERGENCY_STOP"

    # End-to-end multilingual objective producing strictly English persisted reports
    engine = QualityBoardEngine(tmp_path)
    engine.intake_objective(
        objective_id="ml-gulf-01",
        title="Multilingual Gulf Arabic Intake Verification",
        objective_text=gulf_request,
        english_translation="Check dataset completeness weekly with high priority.",
        expected_outcomes=["Weekly English data quality report"],
        scope="Synthetic validation workspace",
        success_criteria=["100% English reports"],
    )
    engine.run_simulated_executive_panel("ml-gulf-01")
    engine.convene_board_meeting("ml-gulf-01")
    engine.draft_action_plan(
        objective_id="ml-gulf-01",
        deliverables=["English Weekly Report"],
        kpis=[{"name": "Completeness", "target": "100", "unit": "%"}],
        quality_standards=["English-only artifact persistence"],
        acceptance_criteria=["0 Arabic characters in generated reports"],
    )
    dec = engine.record_owner_decision(
        objective_id="ml-gulf-01",
        decision_input="\u062a\u0645\u0627\u0645 \u0639\u062a\u0645\u062f\u0648\u0627",
        owner_name="Ahmed Alansari",
        owner_secret=TEST_OWNER_SECRET,
        rationale="Approved via Gulf Arabic confirmation.",
    )
    assert dec["decision"] == "APPROVE"
    assert dec["decision_source_language"] == "arabic_gulf_or_informal"
    rep = generate_report(engine, "ml-gulf-01", "final-completion-report")
    assert find_arabic_script_issues(rep["content"]) == []


def test_license_and_copyright_consistency() -> None:
    license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert license_text.startswith("# PolyForm Noncommercial License 1.0.0")
    assert "https://polyformproject.org/licenses/noncommercial/1.0.0" in license_text
    assert "MIT License" not in license_text
    assert "Permission is hereby granted, free of charge" not in license_text

    copyright_text = (REPO_ROOT / "COPYRIGHT.md").read_text(encoding="utf-8")
    assert "Copyright © 2026 Ahmed Alansari" in copyright_text
    assert "Required Notice:" in copyright_text
    assert "Source-Available" in copyright_text
    assert "3f7c3c7" in copyright_text
    assert "retroactively revoke" in copyright_text.lower()

    comm_text = (REPO_ROOT / "COMMERCIAL-LICENSING.md").read_text(encoding="utf-8")
    assert "Source-Available" in comm_text
    assert "separate written commercial license" in comm_text.lower()
    assert "not" in comm_text.lower() and "osi-approved open-source" in comm_text.lower()


def test_ambiguous_hedged_phrases_require_clarification_and_multifield_normalization(tmp_path: Path) -> None:
    """Verify Correction 4: ambiguous approval tokens fail closed and Arabic CLI fields normalize cleanly."""
    import pytest
    from scripts.governance import GovernanceAuthorizationError

    # 1. Ambiguous / acknowledged / hedged responses NEVER approve execution
    ambiguous_inputs = (
        "ok",
        "seen",
        "noted",
        "maybe",
        "looks interesting",
        "approve?",
        "approve and reject",
        "\u0645\u0645\u0643\u0646 \u0645\u0648\u0627\u0641\u0642",  # maybe approved
        "\u0628\u0634\u0648\u0641 \u0628\u0639\u062f\u064a\u0646",  # I will see later
    )
    for phrase in ambiguous_inputs:
        res = parse_governance_command(phrase)
        assert res.requires_clarification is True, f"Expected clarification flag for {phrase!r}"
        assert res.command in {"AMBIGUOUS", "UNKNOWN"}

    # 2. Negated and idiomatic Gulf/MSA phrases classify cleanly
    assert parse_governance_command("\u062a\u0648\u0643\u0644\u0646\u0627 \u0639\u0644\u0649 \u0627\u0644\u0644\u0647").command == "APPROVE"
    assert parse_governance_command("\u0644\u0627 \u062a\u0639\u062a\u0645\u062f").command == "REJECT"
    assert parse_governance_command("\u0645\u0648 \u0645\u0648\u0627\u0641\u0642").command == "REJECT"

    # 3. Multi-day Arabic interval ("every two days") sets custom 48h instead of daily
    every_two_days = normalize_intake_payload(
        "\u0646\u0628\u064a \u062a\u062f\u0642\u064a\u0642 \u062c\u0648\u062f\u0629 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a \u0643\u0644 \u064a\u0648\u0645\u064a\u0646"
    )
    assert every_two_days.detected_frequency == "custom"
    assert every_two_days.detected_custom_interval_hours == 48

    # 4. Arabic passed into ALL fields (title, scope, outcomes, constraints, resources, criteria, rationale, amendments)
    engine = QualityBoardEngine(tmp_path)
    intake = engine.intake_objective(
        objective_id="ml-allfields-01",
        title="\u062a\u062d\u0633\u064a\u0646 \u0627\u0644\u062c\u0648\u062f\u0629",
        objective_text="\u0646\u0628\u064a \u062a\u062f\u0642\u064a\u0642 \u0627\u0644\u0643\u0648\u062f \u0643\u0644 \u064a\u0648\u0645\u064a\u0646",
        expected_outcomes=["\u0635\u0641\u0631 \u0627\u062e\u0637\u0627\u0621"],
        scope="\u0646\u0637\u0627\u0642 \u0627\u0644\u0645\u0634\u0631\u0648\u0639",
        constraints=["\u0628\u062d\u062f \u0627\u0642\u0635\u0649 \u0662 \u062f\u0648\u0631\u0627\u062a"],
        resources=["\u0627\u062e\u062a\u0628\u0627\u0631\u0627\u062a \u0627\u0644\u0646\u0638\u0627\u0645"],
        success_criteria=["\u0661\u0660\u0660% \u0646\u062c\u0627\u062d"],
    )
    obj = intake["objective"]
    assert obj["execution_frequency"] == "custom"
    assert obj["custom_interval_hours"] == 48
    assert find_arabic_script_issues(obj["title"]) == []
    assert find_arabic_script_issues(obj["scope"]) == []

    engine.run_simulated_executive_panel("ml-allfields-01")
    engine.convene_board_meeting("ml-allfields-01")
    engine.draft_action_plan(
        objective_id="ml-allfields-01",
        deliverables=["\u0627\u0644\u062a\u0642\u0631\u064a\u0631 \u0627\u0644\u0646\u0647\u0627\u0626\u064a"],
        kpis=[{"name": "Code Quality Score", "target": "100", "unit": "%"}],
        quality_standards=["Verified metrics"],
        acceptance_criteria=["\u0635\u0641\u0631 \u0627\u062e\u0637\u0627\u0621"],
    )
    for bad_dec in ("ok", "\u0645\u0645\u0643\u0646 \u0645\u0648\u0627\u0641\u0642"):
        with pytest.raises(GovernanceAuthorizationError, match="unambiguous explicit command"):
            engine.record_owner_decision(
                objective_id="ml-allfields-01",
                decision_input=bad_dec,
                owner_name="Ahmed Alansari",
            )
    dec = engine.record_owner_decision(
        objective_id="ml-allfields-01",
        decision_input="\u062a\u0648\u0643\u0644\u0646\u0627 \u0639\u0644\u0649 \u0627\u0644\u0644\u0647",
        owner_name="Ahmed Alansari",
        owner_secret=TEST_OWNER_SECRET,
        rationale="\u0645\u0648\u0627\u0641\u0642 \u0644\u0644\u062a\u0646\u0641\u064a\u0630",
        amendments_requested=["\u0635\u0641\u0631 \u0627\u062e\u0637\u0627\u0621"],
    )
    assert dec["decision"] == "APPROVE"
    rep = generate_report(engine, "ml-allfields-01", "final-completion-report")
    assert find_arabic_script_issues(rep["content"]) == []

