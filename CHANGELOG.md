# Changelog

All notable changes to **QualityBoard AI** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - Candidate (`development/v1.0.0`, Pending Re-Audit & Owner Acceptance)

### Added
- **Canonical Cross-Platform Agent Skill (`skills/qualityboard-ai/`)**:
  - `SKILL.md` compliant with the official Agent Skills specification (`agentskills.io`), structurally validated `agents/openai.yaml`, and canonical manifest checks.
  - Four independent 15+-year executive role specifications (`ceo.md`, `cqo.md`, `cto.md`, `cro.md`) and governance references (`board-governance.md`, `quality-loop.md`, `security-controls.md`, `multilingual-intake.md`).
  - Host-level `PreToolUse` deterministic guard script (`scripts/pretool_guard.py`) plus opt-in Antigravity (`.agents/hooks.json`) and Claude Code (`.claude/settings.json`) hook templates.
- **Deterministic Python Governance & PDCA Engine (`skills/qualityboard-ai/scripts/`)**:
  - Pure Python 3 standard library implementation (`security.py`, `multilingual.py`, `storage.py`, `governance.py`, `reports.py`, `scheduler.py`, `validate_skill.py`, `pretool_guard.py`, `qualityboard_cli.py`).
  - Five-phase workflow (`intake -> independent assessments -> dynamic board meeting -> action plan -> authenticated human Owner gate`) and bounded PDCA loop requiring empirical `--metrics-file` or callable verification with workspace SHA-256 checksums.
  - Verified finding auto-resolution (`VERIFIED_RESOLVED` only when matching KPI passes in live mode with verified evidence), human-only approval enforcement (`QUALITYBOARD_OWNER_SECRET` / HMAC / interactive TTY, blocked AI actor/channel self-approvals), exact multi-day custom recurrence scheduling (`48h`, `72h`, `systemd` timers), and full historical lineage in `final-completion-report`.
  - Multilingual intake and multi-field normalization supporting English, MSA, Gulf Arabic dialects, and mixed instructions with explicit ambiguity clarification rejection (`ok`, `noted`, `maybe`, etc.) and strict English-only output persistence.
  - Expanded sensitive data redaction (Anthropic, OpenAI, Google, GitHub, AWS, Slack, JWT, Bearer, URI credentials, PEM keys) and multi-layer prompt-injection defense (NFKC/bidi stripping, decoded Base64 payload scanning, comment/role-prefix spoofing, `wrap_untrusted_data` sandboxing).
- **Platform Installers, Packaging, Demos, & Tests**:
  - Cross-platform `install.py` (with SHA-256 file-manifest parity `--verify-only` and opt-in `--install-hooks`), `install.sh`, `install.ps1`, `package_release.py`, 3 working demonstrations (`examples/`), comprehensive docs (`docs/`), GitHub Actions CI, and 40 automated `pytest` tests (`tests/`).
- **Copyright & Licensing Governance**:
  - `COPYRIGHT.md`, `COMMERCIAL-LICENSING.md`, `THIRD-PARTY-NOTICES.md`, and official unmodified **PolyForm Noncommercial License 1.0.0** `LICENSE` replacing placeholder MIT from `3f7c3c7`.

### Security & Audit Remediation Fixes
- Removed fabricated default KPI PASS stub (`_default_kpi_evaluator`) and labeled dry-run executions strictly as `SIMULATED_DRY_RUN` (`verified=False`, never marking objectives `COMPLETED`).
- Hardened `pretool_guard.py` against path-substring bypasses and bogus `--owner-secret` flags when `QUALITYBOARD_OWNER_SECRET` is unset.
- Masked matched Arabic/English negations cleanly prior to approve-token checking so negated approvals (`not approved` and Arabic equivalents) classify unambiguously as `REJECT`.

## [0.0.1] - 2026-12-17 (`3f7c3c7` on `main`)

### Added
- Initial repository scaffolding (`.gitignore`, placeholder `LICENSE`, placeholder `README.md`).
