# Architecture

QualityBoard AI is architected as a **single canonical Agent Skills package** (`skills/qualityboard-ai/`) backed by a deterministic, zero-external-dependency Python 3 standard library engine.

## 1. Design Principles

1. **Single Canonical Implementation:** All skill instructions, executive mandates, report templates, and Python modules live in `skills/qualityboard-ai/`. Platform installers deploy copies or symlinks into `.agents/skills/` (Antigravity, Codex) and `.claude/skills/` (Claude Code) without drifting forks.
2. **Instruction + Deterministic Enforcement:** Prompt instructions (`SKILL.md` + `references/*.md`) direct host AI agents, while `scripts/governance.py` and `scripts/security.py` enforce credential-verified plan authorization, cycle locks, supplied iteration and budget bounds, and workspace path checks. Host controls govern the capabilities of external processes.
3. **Zero Paid APIs or External Backends:** Runs entirely locally on Python `>= 3.10` (`sqlite3`, `json`, `pathlib`, `hashlib`).
4. **English-Only Persistence with Multilingual Understanding:** `scripts/multilingual.py` normalizes English, Modern Standard Arabic, Gulf Arabic dialects, mixed Arabic-English, and informal requests while `storage.py` and `reports.py` record normalized English governance data and generate English reports.

## 2. Layered Component Diagram

```mermaid
flowchart TB
    Owner["Human Owner (English / MSA / Gulf Arabic / Mixed)"] --> Discovery["Agent Runtime (Antigravity / Codex / Claude Code)"]
    Discovery --> Skill["Canonical Skill (skills/qualityboard-ai/SKILL.md)"]
    Skill --> Refs["Executive & Governance References (CEO, CQO, CTO, CRO, PDCA, Security)"]
    Skill --> CLI["Python Governance CLI (scripts/qualityboard_cli.py)"]

    subgraph CoreEngine["Deterministic Core Engine (Python 3 Stdlib)"]
        Multilingual["multilingual.py (Script & Command Normalization)"]
        Security["security.py (Path Confinement, Injection Scan, Redaction, Atomic Locks)"]
        Governance["governance.py (5-Phase Workflow & PDCA Loop)"]
        Reports["reports.py (10 Markdown Report Renderers)"]
        Scheduler["scheduler.py (Opt-In Cron / Task Scheduler Snippets)"]
        Storage["storage.py (SQLite WAL + SHA-256 Audit Chain)"]
    end

    CLI --> Multilingual
    CLI --> Security
    CLI --> Governance
    CLI --> Reports
    CLI --> Scheduler
    Governance --> Storage
    Reports --> Templates["assets/templates/*.md (10 Templates)"]
    Storage --> DB[(".qualityboard/qualityboard.db")]
```

## 3. Persistent SQLite Schema Overview

The persistent store (`storage.py`) operates in `WAL` mode with `PRAGMA foreign_keys = ON` and maintains 12 tables:

- `schema_migrations`: Schema version tracking.
- `objectives`: Normalized English objectives, scope, frequency, status, and safety flags (`read_only`, `dry_run`).
- `executive_assessments`: Per-cycle evaluations for `CEO`, `CQO`, `CTO`, `CRO`, storing `execution_mode` (`subagent` vs `simulated_independent`) and mandatory limitation disclosures.
- `board_meetings`: Structured agenda, challenges, alternatives, dissenting opinions, responsibilities, and resolutions.
- `action_plans`: Versioned plans (`v1`, `v2`, ...) with scope proposals, deliverables, KPIs, acceptance criteria, and iteration, timing, resource, and budget fields used by governance.
- `approval_records`: Recorded Owner decisions (`APPROVE`, `REJECT`, `AMEND`, `PAUSE`, `CANCEL`) tied to exact plan versions.
- `pdca_cycles`: Per-iteration `PLAN`, `DO`, `CHECK`, `ACT` records, timing, budget spend, and recovery status.
- `kpi_history`: Quantitative KPI results linked to evidence references.
- `risk_register`: CRO-tracked risks with likelihood, impact, severity score, status, and trigger conditions.
- `quality_findings`: CQO quality findings linked to acceptance criteria.
- `execution_evidence`: Artifact references with SHA-256 checksums and verification flags.
- `audit_log`: Event stream chained via `prev_hash` and `entry_hash` (`SHA-256`).
