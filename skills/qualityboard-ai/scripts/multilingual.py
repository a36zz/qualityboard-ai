"""Multilingual intake and command normalization module.

Supports English, Modern Standard Arabic, Gulf Arabic dialects, mixed
Arabic-English instructions, and informal Arabic requests while keeping all
repository source literals purely ASCII via Unicode codepoint escapes.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .security import ARABIC_SCRIPT_PATTERN, redact_sensitive_text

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
        "\u0640": "",  # tatweel
    }
)

_DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670]")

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
    "\u0633\u0648\u064a",  # do/make (Gulf)
    "\u0648\u062f\u064a",  # I want (Gulf)
    "\u0645\u0648 ",  # negation (Gulf)
    "\u062a\u0645\u0627\u0645",  # ok/approved (informal/Gulf)
    "\u0639\u062a\u0645\u062f\u0648\u0627",  # approve it (Gulf)
    "\u0627\u0628\u062f\u0648\u0627",  # start (Gulf)
    "\u062a\u0648\u0643\u0644 \u0639\u0644\u0649 \u0627\u0644\u0644\u0647",  # go ahead (Gulf)
    "\u0639\u062f\u0644\u0648\u0627",  # amend (Gulf)
    "\u0643\u0645\u0644\u0648\u0627",  # continue (Gulf)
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
    "\u0627\u0648\u0627\u0641\u0642",  # I approve (MSA)
    "\u0627\u0639\u062a\u0645\u062f",  # authorize/approve (MSA)
    "\u0645\u0639\u062a\u0645\u062f",  # approved (MSA)
    "\u062a\u0645 \u0627\u0644\u0627\u0639\u062a\u0645\u0627\u062f",  # approved (MSA)
    "\u0646\u0639\u0645 \u0627\u0628\u062f\u0627",  # yes start
    "\u062a\u0645\u0627\u0645",  # ok/approved (informal/Gulf)
    "\u0627\u0628\u062f\u0627",  # start/go ahead
    "\u0627\u0628\u062f\u0648\u0627",  # start (plural Gulf)
    "\u0639\u062a\u0645\u062f\u0648\u0627",  # approve it (Gulf)
    "\u062a\u0648\u0643\u0644 \u0639\u0644\u0649 \u0627\u0644\u0644\u0647",  # go ahead (Gulf)
    "\u0645\u0627\u0634\u064a \u0645\u0648\u0627\u0641\u0642",  # ok approved (Gulf)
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
    "\u0645\u0631\u0641\u0648\u0636",  # rejected (MSA)
    "\u063a\u064a\u0631 \u0645\u0648\u0627\u0641\u0642",  # not approved (MSA)
    "\u0644\u0627 \u0627\u0648\u0627\u0641\u0642",  # do not approve (MSA)
    "\u0645\u0648 \u0645\u0648\u0627\u0641\u0642",  # not approved (Gulf)
    "\u0644\u0627 \u062a\u0628\u062f\u0627",  # do not start (Gulf)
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

# Frequency detection tokens.
_FREQ_MAP: tuple[tuple[str, tuple[str, ...]], ...] = (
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
            "every ",
            "cron",
            "\u0645\u062e\u0635\u0635",
            "\u0643\u0644 ",
        ),
    ),
)

# Priority detection tokens.
_PRIORITY_MAP: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("critical", ("critical", "p0", "urgent", "\u062d\u0631\u062c", "\u0637\u0627\u0631\u0626", "\u0636\u0631\u0648\u0631\u064a \u062c\u062f\u0627")),
    ("high", ("high", "p1", "important", "\u0639\u0627\u0644\u064a", "\u0645\u0647\u0645", "\u0627\u0648\u0644\u0648\u064a\u0647 \u0639\u0627\u0644\u064a\u0647")),
    ("low", ("low", "p3", "minor", "\u0645\u0646\u062e\u0641\u0636", "\u0628\u0633\u064a\u0637")),
    ("medium", ("medium", "normal", "p2", "\u0645\u062a\u0648\u0633\u0637", "\u0639\u0627\u062f\u064a")),
)

# Lightweight bilingual concept hints for English metadata extraction when raw text contains Arabic.
_CONCEPT_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("software_quality", ("code", "test", "bug", "ci", "software", "api", "\u062c\u0648\u062f\u0647 \u0627\u0644\u0628\u0631\u0645\u062c\u064a\u0627\u062a", "\u0627\u0644\u0643\u0648\u062f", "\u0627\u062e\u062a\u0628\u0627\u0631", "\u0628\u0631\u0646\u0627\u0645\u062c")),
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

    command: str  # APPROVE | REJECT | AMEND | PAUSE | RESUME | EMERGENCY_STOP | CANCEL | UNKNOWN
    language_profile: LanguageProfile
    normalized_text: str
    matched_token: str | None


@dataclass(frozen=True)
class NormalizedIntake:
    """Normalized strictly-English intake metadata derived from multilingual user input."""

    language_profile: LanguageProfile
    english_objective: str
    detected_frequency: str
    detected_priority: str
    detected_domains: list[str]
    extracted_numbers: list[int]
    translation_required: bool
    translation_note: str


def normalize_arabic_text(text: str) -> str:
    """Normalize Arabic variants, Arabic-Indic numerals, and punctuation for matching."""
    nfkc = unicodedata.normalize("NFKC", text)
    translated = nfkc.translate(_DIGIT_TRANSLATION)
    without_diacritics = _DIACRITICS_RE.sub("", translated)
    # Normalize Alef, Ta Marbuta, and Alef Maksura variants for consistent token lookup.
    normalized = (
        without_diacritics.replace("\u0622", "\u0627")
        .replace("\u0623", "\u0627")
        .replace("\u0625", "\u0627")
        .replace("\u0671", "\u0627")
        .replace("\u0629", "\u0647")
        .replace("\u0649", "\u064a")
    )
    return re.sub(r"\s+", " ", normalized).strip().lower()


def detect_language_profile(text: str) -> LanguageProfile:
    """Classify input text across English, MSA, Gulf/informal Arabic, and mixed modes."""
    arabic_chars = len(ARABIC_SCRIPT_PATTERN.findall(text))
    latin_chars = len(re.findall(r"[A-Za-z]", text))
    has_arabic = arabic_chars > 0
    has_latin = latin_chars > 0
    norm = normalize_arabic_text(text)

    gulf_hits: list[str] = []
    for idx, marker in enumerate(_GULF_MARKERS):
        if marker in norm:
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
        if token.isascii():
            if re.search(rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])", norm):
                return token
        else:
            if token in norm:
                return token
    return None


def parse_governance_command(text: str) -> GovernanceCommandResult:
    """Parse an Owner governance command without ever treating silence or ambiguity as approval."""
    profile = detect_language_profile(text)
    norm = normalize_arabic_text(text)

    if not norm:
        return GovernanceCommandResult(
            command="UNKNOWN",
            language_profile=profile,
            normalized_text="",
            matched_token=None,
        )

    # Check rejections, emergency stop, cancel, pause, and amend BEFORE approval
    # so negated approvals like "not approved" or "do not start" never trigger APPROVE.
    checks: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("EMERGENCY_STOP", _EMERGENCY_STOP_TOKENS),
        ("REJECT", _REJECT_TOKENS),
        ("AMEND", _AMEND_TOKENS),
        ("PAUSE", _PAUSE_TOKENS),
        ("CANCEL", _CANCEL_TOKENS),
        ("RESUME", _RESUME_TOKENS),
        ("APPROVE", _APPROVE_TOKENS),
    )

    for command, token_group in checks:
        matched = _match_token_group(norm, token_group)
        if matched is not None:
            return GovernanceCommandResult(
                command=command,
                language_profile=profile,
                normalized_text=norm if norm.isascii() else f"[normalized:{command.lower()}]",
                matched_token=matched if matched.isascii() else f"unicode_token_{command.lower()}",
            )

    return GovernanceCommandResult(
        command="UNKNOWN",
        language_profile=profile,
        normalized_text=norm if norm.isascii() else "[normalized:unrecognized_non_ascii_command]",
        matched_token=None,
    )


def normalize_intake_payload(
    raw_objective: str,
    *,
    english_translation: str | None = None,
    explicit_frequency: str | None = None,
    explicit_priority: str | None = None,
) -> NormalizedIntake:
    """Normalize multilingual intake input into strictly English governance metadata.

    Persisted repository/workspace deliverables must remain in English. If the
    raw input contains Arabic script and no explicit English translation was
    supplied by the host agent, this function extracts English concepts,
    frequency, priority, and digits while stripping raw Arabic glyphs so no
    Arabic text leaks into official English deliverables.
    """
    safe_raw = redact_sensitive_text(raw_objective.strip())
    profile = detect_language_profile(safe_raw)
    norm = normalize_arabic_text(safe_raw)

    # Extract normalized integer values (including Arabic-Indic numerals).
    extracted_numbers = [int(n) for n in re.findall(r"\b\d+\b", norm)]

    # Detect frequency.
    detected_frequency = "single"
    if explicit_frequency:
        detected_frequency = explicit_frequency.strip().lower()
    else:
        for freq, tokens in _FREQ_MAP:
            if any(tok in norm for tok in tokens):
                detected_frequency = freq
                break

    # Detect priority.
    detected_priority = "medium"
    if explicit_priority:
        detected_priority = explicit_priority.strip().lower()
    else:
        for prio, tokens in _PRIORITY_MAP:
            if any(tok in norm for tok in tokens):
                detected_priority = prio
                break

    # Detect domain hints.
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
        # Preserve any ASCII/English segments from mixed inputs and augment with detected domains.
        ascii_fragments = re.findall(r"[A-Za-z0-9][A-Za-z0-9._:/+\- ]*", norm)
        joined_ascii = " ".join(frag.strip() for frag in ascii_fragments if frag.strip())
        domain_label = ", ".join(d.replace("_", " ") for d in detected_domains)
        if joined_ascii:
            english_objective = (
                f"Multilingual governance objective ({domain_label}): {joined_ascii} "
                f"[frequency={detected_frequency}, priority={detected_priority}]"
            )
        else:
            english_objective = (
                f"Multilingual governance objective in domain(s): {domain_label} "
                f"[frequency={detected_frequency}, priority={detected_priority}]"
            )
        translation_note = (
            f"Normalized {profile.code} input to strictly English internal representation; "
            "provide --english-translation for full semantic narrative preservation."
        )
        translation_required = True

    return NormalizedIntake(
        language_profile=profile,
        english_objective=english_objective,
        detected_frequency=detected_frequency,
        detected_priority=detected_priority,
        detected_domains=detected_domains,
        extracted_numbers=extracted_numbers,
        translation_required=translation_required,
        translation_note=translation_note,
    )
