# Contributing to QualityBoard AI

Thank you for your interest in contributing to **QualityBoard AI** (Source-Available software authored and owned by **Ahmed Alansari**).

---

## 1. Licensing and Contribution Terms

QualityBoard AI is **Source-Available** software licensed under the **PolyForm Noncommercial License 1.0.0** ([LICENSE](LICENSE)), with separate commercial licensing options ([COMMERCIAL-LICENSING.md](COMMERCIAL-LICENSING.md)).

By submitting a pull request, issue patch, or documentation improvement to this repository, you certify that:

1. You authored the contribution or have the legal right to submit it.
2. You grant the Project Owner (Ahmed Alansari) and downstream recipients permission to use, modify, and distribute your contribution under the repository's **PolyForm Noncommercial License 1.0.0** as well as any commercial license granted by the Project Owner for QualityBoard AI.
3. Your contribution does not introduce incompatible third-party dependencies or copyleft/proprietary code without explicit Owner approval.

## 2. Mandatory Repository Language Policy

**English is the exclusive language of all repository files and public-facing content.**

- All source code, comments, variable names, file/directory names, `SKILL.md`, executive role files, templates, examples, tests, docs, commit messages, and pull requests must be written in professional English.
- **Zero Arabic words or Arabic-script text** may be committed to any tracked file in this repository.
- Multilingual input handling (including English, Modern Standard Arabic, Gulf Arabic dialects, mixed Arabic-English, and informal Arabic user requests) must be implemented and tested using abstract normalization tables / Unicode codepoint escapes (`\u06xx`) so that repository sources remain strictly English.

## 3. Code and Skill Engineering Standards

- **Single Canonical Skill:** Keep the canonical Agent Skill inside `skills/qualityboard-ai/`. Do not create drifting copies in `.agents/skills/` or `.claude/skills/` in git; update `installers/` instead.
- **Agent Skills Spec Compliance:** Keep `skills/qualityboard-ai/SKILL.md` compliant with https://agentskills.io/specification (only standard frontmatter fields, concise body under 500 lines, one-level-deep relative references).
- **Zero External Runtime Dependencies:** Keep `skills/qualityboard-ai/scripts/` strictly Python 3 standard library (`>= 3.10`). Do not introduce paid APIs, external network calls, or mandatory third-party packages.
- **Never Fabricate Verification:** Do not mark platform compatibility, tests, or security guarantees as `PASSED` without reproducible execution evidence.

## 4. Development Workflow

1. Fork or branch from `development/v1.0.0` (never push directly to `main`).
2. Make focused changes with clear, descriptive English commit messages.
3. Run the full test and validation suite locally before opening a pull request:

```bash
python3 -m pytest tests/ -v
python3 skills/qualityboard-ai/scripts/validate_skill.py skills/qualityboard-ai
```

4. Ensure `git status` contains no runtime databases (`*.db`, `*.sqlite*`), local state directories (`.qualityboard/`), `.env` files, or secrets.
5. Open a pull request against the active development branch using [the pull request template](.github/PULL_REQUEST_TEMPLATE.md).
