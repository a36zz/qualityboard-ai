# Multilingual Intake and English Deliverable Policy

## 1. Mandatory Output Language Policy

- **Repository & Official Deliverables:** 100% professional English across all source files, docs, reports, board minutes, action plans, risk registers, KPI scorecards, commit messages, and persistent SQLite records.
- **No Arabic Words or Arabic-Script Text in Repository Artifacts:** Never persist Arabic-script characters into saved files, templates, database records, or generated Markdown deliverables.

## 2. Supported User Input Modes

QualityBoard AI processes requests naturally across:

1. **English** (formal or informal)
2. **Modern Standard Arabic (MSA)**
3. **Gulf Arabic Dialects** (colloquial Gulf phrasing for frequency, priority, approval, hold, amendment, cancellation, and multi-day intervals)
4. **Mixed Arabic and English Instructions**
5. **Informal Arabic Requests** (Eastern/Extended Arabic-Indic digits and colloquial punctuation)

## 3. Deterministic Normalization, Multi-Field Coverage, & Ambiguity Rejection

1. **Multi-Field CLI Normalization:** `QualityBoardEngine` normalizes Arabic and mixed text across **all** CLI intake and decision fields (`objective_text`, `title`, `scope`, `expected_outcomes`, `constraints`, `resources`, `success_criteria`, `rationale`, and `amendments_requested`) via `normalize_text_to_english()`, preventing raw Arabic strings from causing SQLite English-only persistence crashes while preserving strictly English database records and Markdown reports.
2. **Idiomatic Semantic Translation:** Agents should still supply an idiomatic `--english-translation` alongside raw multilingual objectives when full prose nuance matters.
3. **Strict Ambiguity & Negation Handling:** `parse_governance_command()` masks matched negation phrases (preventing false ambiguity on negated approvals) while **requiring explicit human clarification** (`requires_clarification=True`) whenever hedged, acknowledger, or conflicting tokens appear (e.g., `ok`, `seen`, `noted`, `maybe`, `looks interesting`, or tentative Arabic equivalents).
4. **Custom Multi-Day Cadence Parsing:** Detects multi-day Arabic and English expressions (such as every N days or every N hours) prior to generic daily/weekly keywords, setting `frequency=custom` and exact `custom_interval_hours`.
