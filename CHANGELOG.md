# Changelog

All notable changes to **QualityBoard AI** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - Pending Owner Approval (`development/v1.0.0`)

### Added
- **Canonical Cross-Platform Agent Skill (`skills/qualityboard-ai/`)**:
  - `SKILL.md` compliant with the official Agent Skills specification (`agentskills.io`), plus Codex `agents/openai.yaml` metadata.
  - Four independent 15+-year executive role specifications: `ceo.md`, `cqo.md`, `cto.md`, and `cro.md`.
  - Structured governance references: `board-governance.md`, `quality-loop.md`, `security-controls.md`, and `multilingual-intake.md`.
- **Deterministic Python Governance & PDCA Engine (`skills/qualityboard-ai/scripts/`)**:
  - Pure Python 3 standard library implementation (`security.py`, `multilingual.py`, `storage.py`, `governance.py`, `reports.py`, `scheduler.py`, `validate_skill.py`, `qualityboard_cli.py`).
  - Five-phase mandatory governance workflow: Objective Intake -> Independent Executive Assessments -> Executive Board Meeting -> Strategic Action Plan -> Mandatory Owner Approval Gate.
  - PDCA continuous quality loop (`Plan -> Do -> Check -> Act`) with pause, resume, stop, emergency stop, iteration/time/resource/budget limits, duplicate-execution locking, and safe interruption recovery.
  - Multilingual intake normalization supporting English, Modern Standard Arabic, Gulf Arabic dialects, mixed Arabic-English, and informal Arabic requests while generating strictly English persisted outputs.
  - SQLite persistent state (`WAL` mode + foreign keys) storing objectives, assessments, board meetings, versioned plans, versioned Owner approvals, PDCA iterations, KPI history, risk registers, findings, execution evidence, and audit logs.
  - Security safeguards: path traversal/symlink confinement, prompt-injection detection and quarantine, sensitive data redaction, read-only assessment mode, and dry-run mode.
- **Professional English Report Suite (`skills/qualityboard-ai/assets/templates/`)**:
  - All 10 standard executive, operational, audit, KPI, risk, and completion templates plus dynamic Markdown rendering from persistent state.
- **Platform Installers & Packaging (`installers/`)**:
  - Cross-platform `install.py`, POSIX `install.sh`, Windows `install.ps1`, and deterministic release packager `package_release.py` targeting Google Antigravity, OpenAI Codex, and Anthropic Claude Code.
- **Synthetic Demonstrations (`examples/`)**:
  - End-to-end runnable demos for Software Quality Improvement, Data Quality Monitoring, and AI Output Evaluation and Improvement.
- **Documentation & GitHub Workflows (`docs/`, `.github/`, `README.md`)**:
  - Architecture, installation, getting started, governance, scheduling, compatibility, security, troubleshooting, and v1.0.0 release notes.
  - Automated GitHub Actions CI workflow, issue templates, and pull request template.
- **Copyright & Licensing Governance**:
  - `COPYRIGHT.md`, `COMMERCIAL-LICENSING.md`, and `THIRD-PARTY-NOTICES.md` establishing Source-Available governance terms.

### Changed
- Replaced placeholder `README.md` with comprehensive technical and executive documentation including original SVG banner and Mermaid diagrams.
- Replaced initial placeholder MIT `LICENSE` (preserved in commit `3f7c3c7`) with the official, unmodified **PolyForm Noncommercial License 1.0.0** text, pending final Owner approval prior to merge and public distribution.
- Expanded `.gitignore` to protect local SQLite/JSON runtime state, `.qualityboard/` directories, installed platform copies, and build outputs.

## [0.0.1] - 2026-12-17 (`3f7c3c7` on `main`)

### Added
- Initial repository scaffolding (`.gitignore`, placeholder `LICENSE`, placeholder `README.md`).
