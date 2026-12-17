# Multilingual Intake and English Deliverable Policy

## 1. Mandatory Output Language Policy

- **Repository & Official Deliverables:** 100% professional English across all source files, docs, reports, board minutes, action plans, risk registers, KPI scorecards, commit messages, and persistent SQLite records.
- **No Arabic Words or Arabic-Script Text in Repository Artifacts:** Never persist Arabic-script characters or Arabic words into saved files, templates, database records, or generated Markdown deliverables.

## 2. Supported User Input Modes

QualityBoard AI must understand and process user requests naturally across:

1. **English** (formal or informal)
2. **Modern Standard Arabic (MSA)**
3. **Gulf Arabic Dialects** (colloquial Gulf phrasing, regional expressions for frequency, priority, approval, hold, amendment, or cancellation)
4. **Mixed Arabic and English Instructions** (code-switching within a single sentence or specification)
5. **Informal Arabic Requests** (including Eastern/Extended Arabic-Indic numerals and colloquial punctuation)

## 3. Agent Translation and Normalization Procedure

When a user provides an objective, clarification, or approval command in Arabic or mixed Arabic-English:

1. **Understand Full Semantics:** Interpret the user's Arabic or Gulf dialect intent accurately, including frequency cues (e.g., daily, weekly, one-time, manual), urgency cues, scope boundaries, and governance decisions.
2. **Translate to Professional English:** Produce an accurate, idiomatic English translation (`--english-translation`) for Phase 01 intake and English rationales for Phase 05 decisions before calling `scripts/qualityboard_cli.py`.
3. **Deterministic Fallback Normalization:** `scripts/multilingual.py` automatically normalizes Arabic-Indic numerals (`0-9`), Arabic punctuation, and common MSA/Gulf governance command tokens (approval, rejection, amendment, pause, resume, stop, emergency stop, cancel) using pure Unicode codepoint logic. Ambiguous or unmapped phrases always return `UNKNOWN` and never count as Owner approval.
4. **Conversational Response Policy:** Keep all saved deliverables and tool artifacts strictly in English. If—and only if—the user explicitly requests a conversational explanation in Arabic in chat, summarize the English deliverable conversationally while leaving all repository and workspace files exclusively in English.
