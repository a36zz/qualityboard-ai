"""Multilingual intake and command normalization module.

Supports English, Modern Standard Arabic, Gulf Arabic dialects, mixed
Arabic-English instructions, and informal Arabic requests while keeping all
repository source literals purely ASCII via Unicode codepoint escapes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .security import ARABIC_SCRIPT_PATTERN, normalize_visible_unicode, redact_sensitive_text

# Arabic-Indic (U+0660..U+0669) and Extended Arabic-Indic (U+06F0..U+06F9) digits.
_DIGIT_TRANSLATION = str.maketrans(
    {
        "\u0660": "0",
        "\u0661": "1",
        "\u0662": "2",
        "\u0663": "3",
        "\u0664": "4",
        "\u0665": "5",
        "\u0666": "6",
        "\u0667": "7",
        "\u0668": "8",
        "\u0669": "9",
        "\u06f0": "0",
        "\u06f1": "1",
        "\u06f2": "2",
        "\u06f3": "3",
        "\u06f4": "4",
        "\u06f5": "5",
        "\u06f6": "6",
        "\u06f7": "7",
        "\u06f8": "8",
        "\u06f9": "9",
        "\u060c": ",",
        "\u061b": ";",
        "\u061f": "?",
        "\u066b": ".",
        "\u066c": ",",
        "\u066a": "%",
        "\u06a9": "\u0643",
        "\u06cc": "\u064a",
        "\u2212": "-",
        "\u2264": "<=",
        "\u2265": ">=",
        "\u2260": "!=",

        "\u0640": "",  # tatweel
    }
)

_DIACRITICS_RE = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")

# Gulf Arabic / informal markers encoded as ASCII Unicode escapes.
_GULF_MARKERS: tuple[str, ...] = (
    "\u0627\u0628\u064a",  # want (Gulf informal)
    "\u0646\u0628\u064a",  # we want (Gulf informal)
    "\u0627\u0628\u063a\u0649",  # want (Gulf)
    "\u0634\u0648\u064a",  # a bit / hold on (Gulf)
    "\u0627\u0644\u062d\u064a\u0646",  # now (Gulf)
    "\u0643\u0644 \u064a\u0648\u0645",  # every day
    "\u0643\u0644 \u0627\u0633\u0628\u0648\u0639",  # every week
    "\u0632\u064a\u0646",  # good/ok (Gulf)
    "\u0645\u0627\u0634\u064a",  # agreed/ok (colloquial)
    "\u062e\u0644\u0627\u0635",  # stop/done
    "\u0643\u0646\u0633\u0644",  # cancel (loanword)
    "\u064a\u0644\u0627",  # let's go
    "\u0634\u064a\u0643",  # check (Gulf loanword)
    "\u0646\u0634\u064a\u0643",  # we check (Gulf loanword)
    "\u0633\u0648\u064a",  # do/make (Gulf)
    "\u0648\u062f\u064a",  # I want (Gulf)
    "\u0645\u0648 ",  # negation (Gulf)
    "\u062a\u0645\u0627\u0645",  # ok/approved (informal/Gulf)
    "\u0639\u062a\u0645\u062f\u0648\u0627",  # approve it (Gulf)
    "\u0627\u0628\u062f\u0648\u0627",  # start (Gulf)
    "\u062a\u0648\u0643\u0644 \u0639\u0644\u0649 \u0627\u0644\u0644\u0647",  # go ahead (Gulf)
    "\u062a\u0648\u0643\u0644\u0646\u0627 \u0639\u0644\u0649 \u0627\u0644\u0644\u0647",  # go ahead plural (Gulf)
    "\u0639\u062f\u0644\u0648\u0627",  # amend (Gulf)
    "\u0643\u0645\u0644\u0648\u0627",  # continue (Gulf)
    "\u0627\u0628\u0634\u0631",  # positive confirmation (Gulf)
    "\u0628\u0634\u0648\u0641",  # I will see (Gulf)
)

# Ambiguity / hedging markers: if present, any apparent approval MUST require human clarification.
_AMBIGUOUS_HEDGE_TOKENS: tuple[str, ...] = (
    "maybe",
    "perhaps",
    "possibly",
    "might",
    "not sure",
    "unsure",
    "let me think",
    "i'll think",
    "we'll see",
    "we will see",
    "later",
    "looks interesting",
    "noted",
    "seen",
    "tentative",
    "conditional",
    "if ",
    "?",
    "\u0645\u0645\u0643\u0646",  # maybe (Arabic)
    "\u0631\u0628\u0645\u0627",  # perhaps (MSA)
    "\u0627\u062d\u062a\u0645\u0627\u0644",  # probably/maybe
    "\u0627\u0646 \u0634\u0627\u0621 \u0627\u0644\u0644\u0647",  # colloquial non-committal / maybe
    "\u0628\u0634\u0648\u0641",  # I'll check/see (Gulf)
    "\u0628\u0641\u0643\u0631",  # I'll think (Gulf)
    "\u0633\u0627\u0641\u0643\u0631",  # I'll think (MSA)
    "\u0628\u0639\u062f\u064a\u0646",  # later (Gulf)
    "\u0644\u0627\u062d\u0642\u0627",  # later (MSA)
    "\u0645\u0648 \u0645\u062a\u0627\u0643\u062f",  # not sure (Gulf)
    "\u063a\u064a\u0631 \u0645\u062a\u0627\u0643\u062f",  # not sure (MSA)
    "\u0627\u0637\u0644\u0639\u062a",  # acknowledged reading
    "\u0634\u0643\u0631\u0627",  # thanks alone (not explicit approval)
)

# Governance command token tables (pure Unicode escapes for Arabic/Gulf tokens).
_APPROVE_TOKENS: tuple[str, ...] = (
    "approve",
    "approved",
    "accept",
    "accepted",
    "authorize",
    "authorized",
    "lgtm",
    "proceed",
    "\u0645\u0648\u0627\u0641\u0642",  # agree/approved (MSA)
    "\u0645\u0648\u0627\u0641\u0642\u064a\u0646",  # we agree (MSA/Gulf)
    "\u0627\u0648\u0627\u0641\u0642",  # I approve (MSA)
    "\u0646\u0648\u0627\u0641\u0642",  # we approve (MSA)
    "\u0627\u0639\u062a\u0645\u062f",  # authorize/approve (MSA)
    "\u0646\u0639\u062a\u0645\u062f",  # we approve (MSA)
    "\u0645\u0639\u062a\u0645\u062f",  # approved (MSA)
    "\u062a\u0645 \u0627\u0644\u0627\u0639\u062a\u0645\u0627\u062f",  # approved (MSA)
    "\u0646\u0639\u0645 \u0627\u0628\u062f\u0627",  # yes start
    "\u062a\u0645\u0627\u0645 \u0627\u0628\u062f\u0627",  # ok start (Gulf)
    "\u062a\u0645\u0627\u0645 \u0639\u062a\u0645\u062f\u0648\u0627",  # ok approve (Gulf)
    "\u062a\u0645\u0627\u0645 \u0627\u0639\u062a\u0645\u062f\u0648\u0627",  # ok approve (Gulf)
    "\u0627\u0628\u062f\u0627",  # start/go ahead
    "\u0627\u0628\u062f\u0648\u0627",  # start (plural Gulf)
    "\u064a\u0644\u0627 \u0627\u0628\u062f\u0648\u0627",  # go ahead start (Gulf)
    "\u0639\u062a\u0645\u062f\u0648\u0627",  # approve it (Gulf)
    "\u0627\u0639\u062a\u0645\u062f\u0648\u0627",  # approve it (Gulf)
    "\u062a\u0648\u0643\u0644 \u0639\u0644\u0649 \u0627\u0644\u0644\u0647",  # go ahead (Gulf)
    "\u062a\u0648\u0643\u0644\u0646\u0627 \u0639\u0644\u0649 \u0627\u0644\u0644\u0647",  # let us proceed (Gulf)
    "\u0645\u0627\u0634\u064a \u0645\u0648\u0627\u0641\u0642",  # ok approved (Gulf)
    "\u0627\u0628\u0634\u0631 \u0645\u0648\u0627\u0641\u0642",  # yes approved (Gulf)
)

_REJECT_TOKENS: tuple[str, ...] = (
    "reject",
    "rejected",
    "deny",
    "denied",
    "decline",
    "declined",
    "disapprove",
    "do not approve",
    "not approved",
    "\u0627\u0631\u0641\u0636",  # reject (MSA)
    "\u0646\u0631\u0641\u0636",  # we reject (MSA)
    "\u0645\u0631\u0641\u0648\u0636",  # rejected (MSA)
    "\u063a\u064a\u0631 \u0645\u0648\u0627\u0641\u0642",  # not approved (MSA)
    "\u063a\u064a\u0631 \u0645\u0639\u062a\u0645\u062f",  # not approved (MSA)
    "\u0644\u0627 \u0627\u0648\u0627\u0641\u0642",  # do not approve (MSA)
    "\u0644\u0627 \u062a\u0648\u0627\u0641\u0642",  # do not approve
    "\u0644\u0627 \u062a\u0639\u062a\u0645\u062f",  # do not authorize
    "\u0644\u0627 \u0646\u0639\u062a\u0645\u062f",  # we do not approve
    "\u0645\u0627 \u0627\u0648\u0627\u0641\u0642",  # I do not approve (Gulf)
    "\u0645\u0648 \u0645\u0648\u0627\u0641\u0642",  # not approved (Gulf)
    "\u0645\u0648 \u062a\u0645\u0627\u0645",  # not ok (Gulf)
    "\u0644\u0627 \u062a\u0628\u062f\u0627",  # do not start (Gulf)
    "\u0644\u0627 \u062a\u0628\u062f\u0648\u0627",  # do not start plural (Gulf)
    "\u0645\u0627 \u0627\u0628\u064a",  # I do not want (Gulf)
    "\u0627\u0631\u0641\u0636\u0647",  # reject it (Gulf)
)

_AMEND_TOKENS: tuple[str, ...] = (
    "amend",
    "revise",
    "modify",
    "change",
    "request changes",
    "update plan",
    "\u0639\u062f\u0644",  # amend (MSA/Gulf)
    "\u062a\u0639\u062f\u064a\u0644",  # amendment (MSA)
    "\u0639\u062f\u0644\u0648\u0627",  # amend (Gulf)
    "\u063a\u064a\u0631\u0648\u0627",  # change (Gulf)
    "\u0631\u0627\u062c\u0639",  # revise (MSA)
    "\u0631\u0627\u062c\u0639\u0648\u0627",  # revise plural
)

_PAUSE_TOKENS: tuple[str, ...] = (
    "pause",
    "hold",
    "suspend",
    "\u0627\u064a\u0642\u0627\u0641 \u0645\u0624\u0642\u062a",  # pause (MSA)
    "\u062a\u0639\u0644\u064a\u0642",  # suspend (MSA)
    "\u0648\u0642\u0641 \u0645\u0624\u0642\u062a",  # temporary stop (Gulf)
    "\u0648\u0642\u0641 \u0634\u0648\u064a",  # pause a bit (Gulf)
)

_RESUME_TOKENS: tuple[str, ...] = (
    "resume",
    "continue",
    "unpause",
    "\u0627\u0633\u062a\u0626\u0646\u0627\u0641",  # resume (MSA)
    "\u0627\u0633\u062a\u0645\u0631",  # continue (MSA)
    "\u0643\u0645\u0644",  # continue (Gulf)
    "\u0643\u0645\u0644\u0648\u0627",  # continue (Gulf)
)

_EMERGENCY_STOP_TOKENS: tuple[str, ...] = (
    "emergency stop",
    "emergency-stop",
    "halt immediately",
    "kill switch",
    "\u0627\u064a\u0642\u0627\u0641 \u0637\u0627\u0631\u0626",  # emergency stop (MSA)
    "\u0627\u064a\u0642\u0627\u0641 \u0641\u0648\u0631\u064a",  # immediate stop (MSA)
    "\u0648\u0642\u0641 \u0641\u0648\u0631\u0627",  # stop immediately (Gulf)
    "\u0627\u0648\u0642\u0641 \u0641\u0648\u0631\u0627",  # stop immediately (MSA/Gulf)
)

_CANCEL_TOKENS: tuple[str, ...] = (
    "cancel",
    "abort",
    "stop",
    "\u0627\u0644\u063a\u0627\u0621",  # cancel (MSA)
    "\u0627\u0644\u063a\u064a",  # cancel (informal)
    "\u0643\u0646\u0633\u0644",  # cancel (Gulf)
    "\u062e\u0644\u0627\u0635 \u0648\u0642\u0641",  # stop completely (Gulf)
    "\u0627\u064a\u0642\u0627\u0641",  # stop (MSA)
)

# Multi-day / custom cadence patterns checked BEFORE daily/weekly tokens.
_CUSTOM_MULTI_DAY_PATTERNS: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(r"\bevery\s+(\d+)\s+days?\b"), 24),
    (re.compile(r"\bevery\s+(\d+)\s+hours?\b"), 1),
    (re.compile("\u0643\u0644\\s+\u064a\u0648\u0645\u064a\u0646"), 48),  # every two days
    (re.compile("\u0643\u0644\\s+(\\d+)\\s+\u0627\u064a\u0627\u0645"), 24),  # every N days
    (re.compile("\u0643\u0644\\s+\u0633\u0627\u0639\u062a\u064a\u0646"), 2),  # every two hours
    (re.compile("\u0643\u0644\\s+(\\d+)\\s+\u0633\u0627\u0639\u0627\u062a"), 1),  # every N hours
)

_FREQ_MAP: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "weekly",
        (
            "weekly",
            "every week",
            "each week",
            "\u0627\u0633\u0628\u0648\u0639\u064a",
            "\u0627\u0633\u0628\u0648\u0639\u064a\u0627",
            "\u0643\u0644 \u0627\u0633\u0628\u0648\u0639",
        ),
    ),
    (
        "daily",
        (
            "daily",
            "every day",
            "each day",
            "\u064a\u0648\u0645\u064a",
            "\u064a\u0648\u0645\u064a\u0627",
            "\u0643\u0644 \u064a\u0648\u0645",
        ),
    ),
    (
        "manual",
        (
            "manual",
            "on demand",
            "\u064a\u062f\u0648\u064a",
            "\u064a\u062f\u0648\u064a\u0627",
            "\u0639\u0646\u062f \u0627\u0644\u0637\u0644\u0628",
        ),
    ),
    (
        "single",
        (
            "single",
            "once",
            "one-time",
            "one time",
            "\u0645\u0631\u0647 \u0648\u0627\u062d\u062f\u0647",
            "\u0645\u0631\u0647 \u0648\u062d\u062f\u0647",
            "\u0645\u0631\u0629 \u0648\u0627\u062d\u062f\u0629",
        ),
    ),
    (
        "custom",
        (
            "custom",
            "cron",
            "\u0645\u062e\u0635\u0635",
        ),
    ),
)

_PRIORITY_MAP: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "critical",
        (
            "critical",
            "p0",
            "urgent",
            "\u062d\u0631\u062c",
            "\u0637\u0627\u0631\u0626",
            "\u0636\u0631\u0648\u0631\u064a \u062c\u062f\u0627",
        ),
    ),
    (
        "high",
        (
            "high",
            "p1",
            "important",
            "\u0639\u0627\u0644\u064a",
            "\u0645\u0647\u0645",
            "\u0627\u0648\u0644\u0648\u064a\u0647 \u0639\u0627\u0644\u064a\u0647",
        ),
    ),
    ("low", ("low", "p3", "minor", "\u0645\u0646\u062e\u0641\u0636", "\u0628\u0633\u064a\u0637")),
    ("medium", ("medium", "normal", "p2", "\u0645\u062a\u0648\u0633\u0637", "\u0639\u0627\u062f\u064a")),
)

# Bilingual phrase-to-English gloss map (pure ASCII Unicode escapes) for deterministic CLI translation.
_LEXICON_TO_EN: tuple[tuple[str, str], ...] = (
    ("\u062c\u0648\u062f\u0647 \u0627\u0644\u0628\u0631\u0645\u062c\u064a\u0627\u062a", "software quality"),
    ("\u062c\u0648\u062f\u0647 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a", "data quality"),
    ("\u062c\u0648\u062f\u0647 \u0627\u0644\u0643\u0648\u062f", "code quality"),
    ("\u062a\u062d\u0633\u064a\u0646 \u0627\u0644\u062c\u0648\u062f\u0647", "quality improvement"),
    ("\u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064a", "AI evaluation"),
    ("\u0645\u062e\u0631\u062c\u0627\u062a", "outputs"),
    ("\u062a\u0642\u064a\u064a\u0645", "evaluation"),
    ("\u0645\u0631\u0627\u062c\u0639\u0647", "review"),
    ("\u0646\u0631\u0627\u062c\u0639", "review"),
    ("\u0641\u062d\u0635", "audit check"),
    ("\u062a\u062f\u0642\u064a\u0642", "audit"),
    ("\u0627\u062e\u062a\u0628\u0627\u0631\u0627\u062a", "tests"),
    ("\u0627\u062e\u062a\u0628\u0627\u0631", "test"),
    ("\u0627\u0644\u0627\u062e\u062a\u0628\u0627\u0631\u0627\u062a", "tests"),
    ("\u0627\u0645\u0646", "security"),
    ("\u0645\u062e\u0627\u0637\u0631", "risks"),
    ("\u0627\u0644\u0643\u0648\u062f", "code"),
    ("\u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a", "data"),
    ("\u0627\u0644\u0646\u0638\u0627\u0645", "system"),
    ("\u0627\u0644\u0645\u0634\u0631\u0648\u0639", "project"),
    ("\u0627\u0644\u062a\u0642\u0631\u064a\u0631", "report"),
    ("\u062a\u0642\u0627\u0631\u064a\u0631", "reports"),
    ("\u0627\u0644\u0646\u0637\u0627\u0642", "scope"),
    ("\u0646\u0637\u0627\u0642", "scope"),
    ("\u0628\u062f\u0648\u0646 \u0627\u062e\u0637\u0627\u0621", "zero errors"),
    ("\u0635\u0641\u0631 \u0627\u062e\u0637\u0627\u0621", "zero errors"),
    ("\u0646\u062c\u0627\u062d", "pass"),
    ("\u0645\u0648\u0627\u0641\u0642", "approved"),
    ("\u0644\u0644\u062a\u0646\u0641\u064a\u0630", "for execution"),
    ("\u0627\u0644\u062a\u062c\u0631\u064a\u0628\u064a", "dry-run"),
    ("\u062f\u0648\u0631\u0627\u062a", "iterations"),
    ("\u0628\u062d\u062f \u0627\u0642\u0635\u0649", "maximum limit"),
)

_CONCEPT_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("software_quality", ("code", "test", "bug", "ci", "software", "api", "\u062c\u0648\u062f\u0647 \u0627\u0644\u0628\u0631\u0645\u062c\u064a\u0627\u062a", "\u062c\u0648\u062f\u0647 \u0627\u0644\u0643\u0648\u062f", "\u0627\u0644\u0643\u0648\u062f", "\u0627\u062e\u062a\u0628\u0627\u0631", "\u0628\u0631\u0646\u0627\u0645\u062c")),
    ("data_quality", ("data", "dataset", "schema", "null", "pipeline", "\u062c\u0648\u062f\u0647 \u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a", "\u0627\u0644\u0628\u064a\u0627\u0646\u0627\u062a", "\u062c\u062f\u0648\u0644")),
    ("ai_evaluation", ("ai", "llm", "model", "prompt", "hallucination", "eval", "\u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064a", "\u0645\u062e\u0631\u062c\u0627\u062a", "\u062a\u0642\u064a\u064a\u0645")),
    ("security_compliance", ("security", "risk", "audit", "compliance", "\u0627\u0645\u0646", "\u0645\u062e\u0627\u0637\u0631", "\u062a\u062f\u0642\u064a\u0642")),
)


@dataclass(frozen=True)
class LanguageProfile:
    """Detected language classification for incoming user input."""

    code: str  # "english" | "arabic_msa" | "arabic_gulf_or_informal" | "mixed_arabic_english"
    has_arabic: bool
    has_latin: bool
    gulf_or_informal_markers: list[str]
    arabic_char_count: int
    latin_char_count: int


@dataclass(frozen=True)
class GovernanceCommandResult:
    """Normalized Owner governance command parsed from multilingual text."""

    command: str  # APPROVE | REJECT | AMEND | PAUSE | RESUME | EMERGENCY_STOP | CANCEL | AMBIGUOUS | UNKNOWN
    language_profile: LanguageProfile
    normalized_text: str
    matched_token: str | None
    requires_clarification: bool = False
    clarification_reason: str = ""


@dataclass(frozen=True)
class NormalizedIntake:
    """Normalized strictly-English intake metadata derived from multilingual user input."""

    language_profile: LanguageProfile
    english_objective: str
    detected_frequency: str
    detected_custom_interval_hours: int
    detected_priority: str
    detected_domains: list[str]
    extracted_numbers: list[int]
    translation_required: bool
    translation_note: str


def normalize_arabic_text(text: str) -> str:
    """Normalize Arabic variants, Arabic-Indic numerals, and punctuation for matching."""
    nfkc = normalize_visible_unicode(text)
    translated = nfkc.translate(_DIGIT_TRANSLATION)
    without_diacritics = _DIACRITICS_RE.sub("", translated)
    normalized = (
        without_diacritics.replace("\u0622", "\u0627")
        .replace("\u0623", "\u0627")
        .replace("\u0625", "\u0627")
        .replace("\u0671", "\u0627")
        .replace("\u0629", "\u0647")
        .replace("\u0649", "\u064a")
    )
    return re.sub(r"\s+", " ", normalized).strip().lower()


def normalize_text_to_english(
    raw_text: str,
    *,
    fallback_label: str = "Normalized governance input",
) -> str:
    """Convert Arabic or mixed text fields deterministically into strictly English strings.

    Prevents CLI crashes when users supply Arabic/Gulf text in title, scope,
    outcomes, criteria, or rationale fields while guaranteeing zero Arabic-script
    characters persist in SQLite or generated reports.
    """
    cleaned = redact_sensitive_text(raw_text.strip())
    if not cleaned:
        return ""
    if not ARABIC_SCRIPT_PATTERN.search(cleaned):
        return re.sub(r"\s+", " ", cleaned).strip()

    norm = normalize_arabic_text(cleaned)
    glossed: list[str] = []
    remaining = norm
    for ar_phrase, en_gloss in _LEXICON_TO_EN:
        if ar_phrase in remaining:
            glossed.append(en_gloss)
            remaining = remaining.replace(ar_phrase, " ")

    ascii_segments = re.findall(r"[A-Za-z0-9][A-Za-z0-9._:/+\-%=<>\[\] ]*", remaining)
    ascii_clean = " ".join(seg.strip() for seg in ascii_segments if seg.strip())

    parts: list[str] = []
    if glossed:
        parts.append(", ".join(dict.fromkeys(glossed)))
    if ascii_clean:
        parts.append(ascii_clean)
    if parts:
        return re.sub(r"\s+", " ", f"{fallback_label}: {'; '.join(parts)}").strip()
    return f"{fallback_label} (translated/normalized from non-English input)"


def detect_language_profile(text: str) -> LanguageProfile:
    """Classify input text across English, MSA, Gulf/informal Arabic, and mixed modes."""
    arabic_chars = len(ARABIC_SCRIPT_PATTERN.findall(text))
    latin_chars = len(re.findall(r"[A-Za-z]", text))
    has_arabic = arabic_chars > 0
    has_latin = latin_chars > 0
    norm = normalize_arabic_text(text)

    gulf_hits: list[str] = []
    for idx, marker in enumerate(_GULF_MARKERS):
        norm_marker = normalize_arabic_text(marker)
        if norm_marker in norm:
            gulf_hits.append(f"marker_{idx + 1:02d}")

    if has_arabic and has_latin:
        code = "mixed_arabic_english"
    elif has_arabic and gulf_hits:
        code = "arabic_gulf_or_informal"
    elif has_arabic:
        code = "arabic_msa"
    else:
        code = "english"

    return LanguageProfile(
        code=code,
        has_arabic=has_arabic,
        has_latin=has_latin,
        gulf_or_informal_markers=gulf_hits,
        arabic_char_count=arabic_chars,
        latin_char_count=latin_chars,
    )


def _match_token_group(norm: str, tokens: tuple[str, ...]) -> str | None:
    """Return matching token if norm contains a whole-phrase/word match."""
    for token in tokens:
        tok_norm = normalize_arabic_text(token) if not token.isascii() else token
        if tok_norm.isascii():
            if re.search(rf"(?<![a-z0-9]){re.escape(tok_norm)}(?![a-z0-9])", norm):
                return tok_norm
        else:
            if re.search(rf"(?<![\u0600-\u06FF]){re.escape(tok_norm)}(?![\u0600-\u06FF])", norm):
                return tok_norm
    return None


def parse_governance_command(text: str) -> GovernanceCommandResult:
    """Parse an Owner governance command; ambiguous or hedged phrases require clarification."""
    profile = detect_language_profile(text)
    norm = normalize_arabic_text(text)

    if not norm:
        return GovernanceCommandResult(
            command="UNKNOWN",
            language_profile=profile,
            normalized_text="",
            matched_token=None,
            requires_clarification=True,
            clarification_reason="Empty or silent Owner response cannot be interpreted as approval.",
        )

    # Check explicit non-approval / stop commands first.
    checks: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("EMERGENCY_STOP", _EMERGENCY_STOP_TOKENS),
        ("REJECT", _REJECT_TOKENS),
        ("AMEND", _AMEND_TOKENS),
        ("PAUSE", _PAUSE_TOKENS),
        ("CANCEL", _CANCEL_TOKENS),
        ("RESUME", _RESUME_TOKENS),
    )

    matched_non_approve: list[tuple[str, str]] = []
    for cmd, grp in checks:
        hit = _match_token_group(norm, grp)
        if hit is not None:
            matched_non_approve.append((cmd, hit))

    non_approve_hits = [cmd for cmd, _ in matched_non_approve]

    # Mask matched negative/control phrases before scanning _APPROVE_TOKENS so negated phrases
    # (e.g. "not approved", "do not approve", or Arabic negated approvals) are not misread as conflicting.
    residual_for_approve = norm
    for _cmd, matched_tok in matched_non_approve:
        if matched_tok.isascii():
            residual_for_approve = re.sub(
                rf"(?<![a-z0-9]){re.escape(matched_tok)}(?![a-z0-9])",
                " ",
                residual_for_approve,
            )
        else:
            residual_for_approve = re.sub(
                rf"(?<![\u0600-\u06FF]){re.escape(matched_tok)}(?![\u0600-\u06FF])",
                " ",
                residual_for_approve,
            )
    residual_for_approve = re.sub(r"\s+", " ", residual_for_approve).strip()
    approve_hit = _match_token_group(residual_for_approve, _APPROVE_TOKENS)

    # Conflicting signals (e.g., separate approve and reject/amend tokens in the same message) require clarification.
    if approve_hit is not None and non_approve_hits:
        return GovernanceCommandResult(
            command="AMBIGUOUS",
            language_profile=profile,
            normalized_text=norm if norm.isascii() else "[normalized:ambiguous_conflicting_tokens]",
            matched_token=None,
            requires_clarification=True,
            clarification_reason=(
                f"Conflicting decision signals detected (APPROVE alongside {non_approve_hits}); "
                "explicit human clarification required."
            ),
        )

    # Check hedging/ambiguity tokens before honoring any approval token!
    for hedge in _AMBIGUOUS_HEDGE_TOKENS:
        matched_hedge = (
            bool(re.search(rf"(?<![a-z0-9]){re.escape(hedge)}(?![a-z0-9])", norm))
            if hedge.isascii() and hedge.strip().isalpha()
            else hedge in norm
        )
        if matched_hedge and not non_approve_hits:
            return GovernanceCommandResult(
                command="AMBIGUOUS",
                language_profile=profile,
                normalized_text=norm if norm.isascii() else "[normalized:ambiguous_hedged_phrase]",
                matched_token=None,
                requires_clarification=True,
                clarification_reason=(
                    "Hedged or conditional Owner response detected; explicit unambiguous "
                    "confirmation is required before execution."
                ),
            )

    for command, token_group in checks:
        matched = _match_token_group(norm, token_group)
        if matched is not None and (
            command != "RESUME" or norm.rstrip(".!").strip() == matched
        ):
            return GovernanceCommandResult(
                command=command,
                language_profile=profile,
                normalized_text=norm if norm.isascii() else f"[normalized:{command.lower()}]",
                matched_token=matched if matched.isascii() else f"unicode_token_{command.lower()}",
                requires_clarification=False,
            )

    explicit_approval = norm.rstrip(".!").strip() in {
        normalize_arabic_text(token) for token in _APPROVE_TOKENS
    }
    if approve_hit is not None and explicit_approval:
        return GovernanceCommandResult(
            command="APPROVE",
            language_profile=profile,
            normalized_text=norm if norm.isascii() else "[normalized:approve]",
            matched_token=approve_hit if approve_hit.isascii() else "unicode_token_approve",
            requires_clarification=False,
        )

    return GovernanceCommandResult(
        command="UNKNOWN",
        language_profile=profile,
        normalized_text=norm if norm.isascii() else "[normalized:unrecognized_non_ascii_command]",
        matched_token=None,
        requires_clarification=True,
        clarification_reason="Unrecognized Owner response; explicit APPROVE/REJECT/AMEND/PAUSE/CANCEL required.",
    )


def normalize_intake_payload(
    raw_objective: str,
    *,
    english_translation: str | None = None,
    explicit_frequency: str | None = None,
    explicit_priority: str | None = None,
    explicit_custom_hours: int | None = None,
) -> NormalizedIntake:
    """Normalize multilingual intake input into strictly English governance metadata."""
    safe_raw = redact_sensitive_text(raw_objective.strip())
    profile = detect_language_profile(safe_raw)
    norm = normalize_arabic_text(safe_raw)

    extracted_numbers = [int(n) for n in re.findall(r"\b\d+\b", norm)]

    # Detect frequency & custom hours (checking multi-day/custom intervals BEFORE daily/weekly).
    detected_frequency = "single"
    detected_custom_hours = 24
    if explicit_frequency:
        detected_frequency = explicit_frequency.strip().lower()
        if explicit_custom_hours is not None:
            detected_custom_hours = explicit_custom_hours
        elif detected_frequency == "weekly":
            detected_custom_hours = 168
    else:
        matched_custom = False
        for pattern, multiplier in _CUSTOM_MULTI_DAY_PATTERNS:
            m = pattern.search(norm)
            if m:
                qty = int(m.group(1)) if m.groups() else 1
                detected_frequency = "custom"
                detected_custom_hours = max(1, qty * multiplier)
                matched_custom = True
                break
        if not matched_custom:
            for freq, tokens in _FREQ_MAP:
                if any(tok in norm for tok in tokens):
                    detected_frequency = freq
                    detected_custom_hours = 168 if freq == "weekly" else 24
                    break

    detected_priority = "medium"
    if explicit_priority:
        detected_priority = explicit_priority.strip().lower()
    else:
        for prio, tokens in _PRIORITY_MAP:
            if any(tok in norm for tok in tokens):
                detected_priority = prio
                break

    detected_domains: list[str] = []
    for domain, tokens in _CONCEPT_HINTS:
        if any(tok in norm for tok in tokens):
            detected_domains.append(domain)
    if not detected_domains:
        detected_domains.append("governance_general")

    if english_translation and english_translation.strip():
        clean_en = ARABIC_SCRIPT_PATTERN.sub("", redact_sensitive_text(english_translation.strip()))
        english_objective = re.sub(r"\s+", " ", clean_en).strip()
        translation_note = (
            f"Translated from {profile.code} source request into English deliverable."
        )
        translation_required = profile.has_arabic
    elif not profile.has_arabic:
        english_objective = re.sub(r"\s+", " ", safe_raw).strip()
        translation_note = "Original input provided in English."
        translation_required = False
    else:
        glossed = normalize_text_to_english(
            safe_raw,
            fallback_label=f"Multilingual objective ({', '.join(d.replace('_', ' ') for d in detected_domains)})",
        )
        english_objective = f"{glossed} [frequency={detected_frequency}, priority={detected_priority}]"
        translation_note = (
            f"Normalized {profile.code} input to strictly English internal representation; "
            "provide --english-translation for full semantic narrative preservation."
        )
        translation_required = True

    return NormalizedIntake(
        language_profile=profile,
        english_objective=english_objective,
        detected_frequency=detected_frequency,
        detected_custom_interval_hours=detected_custom_hours,
        detected_priority=detected_priority,
        detected_domains=detected_domains,
        extracted_numbers=extracted_numbers,
        translation_required=translation_required,
        translation_note=translation_note,
    )
