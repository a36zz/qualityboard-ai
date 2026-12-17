<div align="center">

<img src="docs/assets/qualityboard-banner.svg" alt="QualityBoard AI — Intelligent Governance. Continuous Improvement." width="100%" />

# QualityBoard AI

**Intelligent Governance. Continuous Improvement.**

*Source-Available Cross-Platform Agent Skills Framework • Version 1.0.0*

[![Version](https://img.shields.io/badge/version-1.0.0--rc-0F766E?style=flat-square)](CHANGELOG.md)
[![Classification](https://img.shields.io/badge/classification-Source--Available-1E293B?style=flat-square)](COPYRIGHT.md)
[![License](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-38BDF8?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-%3E%3D%203.10%20stdlib%20only-334155?style=flat-square)](THIRD-PARTY-NOTICES.md)
[![Agent Skills Spec](https://img.shields.io/badge/Agent%20Skills-agentskills.io%20compliant-0F766E?style=flat-square)](skills/qualityboard-ai/SKILL.md)

**Author & Project Owner:** Ahmed Alansari · [Repository](https://github.com/a36zz/qualityboard-ai)

</div>

---

## Executive Summary

**QualityBoard AI** is a reusable, cross-platform **Agent Skills** framework that converts user-defined objectives into independent four-executive evaluations, structured board deliberations, Owner-approved strategic action plans, and evidence-verified **Plan-Do-Check-Act (PDCA)** continuous improvement loops backed by persistent SQLite memory.

Built as a **single canonical Agent Skill package** (`skills/qualityboard-ai/`) powered exclusively by Python 3 standard library modules, QualityBoard AI enforces fail-closed human authority, non-groupthink executive checks, prompt-injection safeguards, workspace path confinement, and cryptographic audit trails—without paid APIs, external databases, or proprietary agent frameworks.

---

## Problem Statement

Autonomous AI coding and operations agents frequently suffer from four structural governance failures:

1. **Premature Execution Without Oversight:** Agents often jump straight from vague prompts to mutating files or running commands without structured review, scope sign-off, or risk boundaries.
2. **Single-Context Groupthink:** Asking one monolithic prompt to both propose and critique a plan yields superficial agreement rather than rigorous trade-off analysis.
3. **Ephemeral Quality Loops:** Metrics, defects, approvals, and execution evidence vanish when a chat session resets, preventing disciplined continuous improvement or crash recovery.
4. **Language & Platform Fragmentation:** Teams communicate across English, Modern Standard Arabic, Gulf Arabic dialects, and mixed code-switched prompts across Antigravity, Codex, and Claude Code, yet require consistent, auditable English engineering deliverables.

---

## Solution Overview

QualityBoard AI resolves these gaps through five integrated layers:

- **Canonical Cross-Platform Skill (`skills/qualityboard-ai/`):** Compliant with the open `agentskills.io` specification, deployable to Google Antigravity (`.agents/skills/`), OpenAI Codex (`.agents/skills/` + `agents/openai.yaml`), and Anthropic Claude Code (`.claude/skills/`).
- **Virtual Executive Board (CEO, CQO, CTO, CRO):** Four distinct 15+-year executive role specifications requiring assumptions, uncertainties, alternatives, measurable outcomes, and genuine challenges/objections—using isolated subagents when available or transparently disclosed simulated evaluations when not.
- **Fail-Closed Five-Phase Governance State Machine:** Objective Intake → Independent Assessments → Board Meeting → Versioned Strategic Action Plan → Mandatory Human Owner Approval (`APPROVE`, `REJECT`, `AMEND`, `PAUSE`, `CANCEL`).
- **Bounded PDCA Quality Loop:** Enforces `Plan → Do → Check → Act` iterations capped by `max_iterations`, `time_limit_seconds`, `resource_limit`, and `budget_limit_usd`, guarded by atomic duplicate-execution locks and interruption recovery.
- **Multilingual Input Understanding + English-Only Deliverables:** Normalizes English, Modern Standard Arabic, Gulf Arabic dialects, mixed Arabic-English, and informal requests (including Arabic-Indic numerals) while keeping all repository code, reports, minutes, and database artifacts strictly in professional English.

---

## Key Capabilities

- **Four Independent Executive Roles:** Dedicated role specifications for `CEO`, `CQO`, `CTO`, and `CRO` with non-groupthink verification and dissenting-opinion preservation.
- **Mandatory Owner Authority Gate:** Execution is programmatically blocked unless a version-matched `APPROVE` record exists; silence or ambiguous responses are never treated as approval.
- **PDCA Continuous Quality Engine:** Multi-iteration tracking of KPIs, quality findings, risk registers, and SHA-256 checksummed evidence, automatically pausing for renewed Owner approval on material scope or budget changes.
- **Operational & Safety Controls:** `read-only` assessment mode, `dry-run` simulation mode, `pause`, `resume`, `stop`, `emergency-stop`, atomic concurrency locking, and safe crash/interruption recovery.
- **Persistent SQLite Memory & Hash-Chained Audit Log:** 12-table `WAL`-mode SQLite store with cryptographic SHA-256 hash chaining (`verify_audit_chain()`).
- **Security Defense-in-Depth:** Workspace path confinement, ancestor symlink boundary enforcement, prompt-injection detection/quarantine, and automatic credential/token redaction.
- **10 Executive & Audit Report Templates:** Ready-to-render English Markdown deliverables for meetings, plans, approvals, daily/weekly reports, audits, KPI scorecards, risks, continuous improvement, and final closure.
- **Zero External Dependencies:** Pure Python `>= 3.10` standard library core; zero paid APIs or third-party runtime packages.

---

## System Architecture

```mermaid
flowchart TB
    Owner["Human Owner (English / MSA / Gulf Arabic / Mixed)"] --> Runtime["Host Agent Runtime (Antigravity / Codex / Claude Code)"]
    Runtime --> Skill["Canonical Agent Skill (skills/qualityboard-ai/SKILL.md)"]
    Skill --> Roles["Executive Role Specs (CEO, CQO, CTO, CRO)"]
    Skill --> CLI["Python Governance CLI (scripts/qualityboard_cli.py)"]

    subgraph Engine["Deterministic Python 3 Stdlib Engine"]
        ML["multilingual.py<br/>Script, Numeral & Command Normalizer"]
        SEC["security.py<br/>Path Confinement, Injection Scan, Redaction & Locks"]
        GOV["governance.py<br/>5-Phase Workflow & PDCA Loop"]
        REP["reports.py<br/>10 Markdown Report Renderers"]
        SCH["scheduler.py<br/>Opt-In Cron / Windows Task Snippets"]
        DB["storage.py<br/>SQLite WAL + SHA-256 Audit Chain"]
    end

    CLI --> ML
    CLI --> SEC
    CLI --> GOV
    CLI --> REP
    CLI --> SCH
    GOV --> DB
    REP --> TPL["assets/templates/*.md (10 Templates)"]
    DB --> SQLite[(".qualityboard/qualityboard.db")]
```

---

## Executive Board Structure

> **Role Transparency Notice:** All four executives are simulated AI analytical personas modeled on 15+ years of executive standards. They are **not** human employees and do **not** hold real-world licenses, certifications, or legal authority. The human **Owner** holds sole ultimate decision-making authority.

| Executive | Role Focus | Core Responsibilities | Non-Groupthink Gate |
| :--- | :--- | :--- | :--- |
| **CEO** | Chief Executive Officer | Strategic planning, objective clarity, business priorities, meeting leadership, resource allocation, consolidation | Challenges scope creep and low-impact deliverables |
| **CQO** | Chief Quality Officer | QA/QC, quality standards, KPI definition, acceptance criteria, independent verification, PDCA improvement | Objects to vague criteria lacking quantitative/boolean thresholds and evidence |
| **CTO** | Chief Technology Officer | Technical feasibility, architecture planning, automation strategy, performance evaluation, resource sizing | Challenges fragile dependencies and unrealistic background-scheduling assumptions |
| **CRO** | Chief Risk Officer | Risk register, security & privacy, compliance, operational bounds, escalation, unauthorized action prevention | Blocks execution lacking Owner gates, path bounds, or stop conditions |

---

## Mandatory Governance Workflow

```mermaid
flowchart LR
    P1["Phase 01<br/>Objective Intake"] --> Check1{"Complete?"}
    Check1 -- No --> Clarify["Clarification Questions"]
    Clarify --> P1
    Check1 -- Yes --> P2["Phase 02<br/>Independent Assessments<br/>(CEO, CQO, CTO, CRO)"]
    P2 --> P3["Phase 03<br/>Executive Board Meeting<br/>(Debate & Dissent)"]
    P3 --> P4["Phase 04<br/>Strategic Action Plan<br/>(vN + KPIs + Limits)"]
    P4 --> P5{"Phase 05<br/>Owner Decision"}
    P5 -- "REJECT / AMEND" --> Revise["Board Revision (vN+1)"]
    Revise --> P2
    P5 -- "PAUSE / CANCEL" --> Halt["Paused or Cancelled"]
    P5 -- "Explicit APPROVE" --> PDCA["PDCA Continuous Quality Loop"]
```

---

## PDCA Continuous Quality Improvement Loop

```mermaid
flowchart TB
    Start["Explicit Owner Approval Active"] --> Lock["Acquire Atomic Execution Lock & Verify Caps"]
    Lock --> Plan["PLAN: Review Objective, Prior KPIs, Findings & Risks"]
    Plan --> Do["DO: Execute Bounded Authorized Checks + Capture Checksummed Evidence"]
    Do --> Check["CHECK: Measure KPIs vs Acceptance Criteria & Update Findings"]
    Check --> Act["ACT: Recommend Improvements & Evaluate Next Cycle"]
    Act --> Material{"Material Scope / Budget / Risk Change?"}
    Material -- Yes --> ReApprove["Transition to AWAITING_OWNER_APPROVAL"]
    Material -- No --> Done{"Stop Condition or Max Iterations?"}
    Done -- No --> Plan
    Done -- Yes --> Close["COMPLETED / ITERATION_LIMIT_REACHED + Final Report"]
```

Every completed PDCA iteration produces and persists:
1. Execution summary (`execution_summary`)
2. Quality assessment (`quality_assessment`)
3. Performance results (`performance_results` & `kpi_history`)
4. Identified risks (`risk_register`)
5. Improvement recommendations (`improvement_recommendations`)
6. Verified evidence (`execution_evidence` with SHA-256 checksums)
7. Next-cycle action plan (`next_cycle_plan`)

---

## Supported Platform Compatibility Matrix

| Platform | Discovery Location | Format & Extensions | Installer & Spec Parity | Live Subagent Test | Live Runtime Discovery & Invocation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Google Antigravity** | `.agents/skills/qualityboard-ai/` (project) / `~/.agents/skills/qualityboard-ai/` (user) | `SKILL.md` (`agentskills.io`) + `references/` + opt-in `.agents/hooks.json` | **PASSED** (`32` files SHA-256 matched) | **PASSED** (4 isolated `self` subagents verified in `/tmp/qa_e2e_verify`) | **FAILED** mid-session remote `list_skills` (`skill not found`); fresh desktop restart **NOT TESTED** |
| **OpenAI Codex** | `.agents/skills/qualityboard-ai/` (project) / `~/.agents/skills/qualityboard-ai/` (user) | `SKILL.md` + `agents/openai.yaml` | **PASSED** (`install.py` parity & `openai.yaml` check) | **NOT TESTED** | **NOT TESTED** (`codex` CLI unavailable in VM) |
| **Anthropic Claude Code** | `.claude/skills/qualityboard-ai/` (project) / `~/.claude/skills/qualityboard-ai/` (user) | `SKILL.md` + `references/` + opt-in `.claude/settings.json` | **PASSED** (`32` files SHA-256 matched + hook JSON tested) | **NOT TESTED** | **NOT TESTED** (`claude` CLI unavailable in VM) |
| **Standalone Python CLI** | `skills/qualityboard-ai/scripts/qualityboard_cli.py` | Pure Python `>= 3.10` stdlib | **PASSED** (`39` pytest items) | Simulated fallback (`limitation_disclosed=True`) | **PASSED** (3 demos + controlled calculator E2E run) |

> See [docs/compatibility.md](docs/compatibility.md) for strict runtime verification details and host-hook boundaries.

---

## Installation

Install the canonical package (`skills/qualityboard-ai/`) into your target workspace or user config using the automated installers (full guide in [docs/installation.md](docs/installation.md)):

```bash
# Linux / macOS — install for Antigravity, Codex, and Claude Code in a target project
./installers/install.sh --platform all --scope project --target /path/to/project

# Include opt-in PreToolUse host guard hooks (.agents/hooks.json & .claude/settings.json)
python3 installers/install.py --platform all --scope project --target /path/to/project --install-hooks

# Verify SHA-256 manifest parity of an existing installation
python3 installers/install.py --platform all --scope project --target /path/to/project --verify-only

# Or install at user scope
python3 installers/install.py --platform antigravity --scope user
python3 installers/install.py --platform codex --scope user
python3 installers/install.py --platform claude --scope user
```

```powershell
# Windows PowerShell
.\installers\install.ps1 -Platform all -Scope project -Target C:\path\to\project -InstallHooks
```

Validate any installation against the Agent Skills specification, `agents/openai.yaml`, and canonical manifest:

```bash
python3 skills/qualityboard-ai/scripts/validate_skill.py skills/qualityboard-ai --json
```

---

## Quick-Start Guide

```bash
CLI="skills/qualityboard-ai/scripts/qualityboard_cli.py"
WS="/tmp/qb_demo"

# 1. Phase 01 — Intake (supports English, MSA, Gulf Arabic, & --custom-hours)
python3 "$CLI" --workspace "$WS" intake \
  --objective-id obj-01 \
  --title "API Regression Quality Gate" \
  --objective "Verify test reliability and enforce 100% pass rate." \
  --scope "Local workspace regression suite only" \
  --outcome "100% passing tests" \
  --criterion "test_pass_rate == 100%" \
  --priority high --frequency custom --custom-hours 48

# 2. Phase 02 & 03 — Assessments (CLI simulated fallback) + Dynamic Board Meeting
python3 "$CLI" --workspace "$WS" assess-panel --objective-id obj-01
python3 "$CLI" --workspace "$WS" board-meeting --objective-id obj-01

# 3. Phase 04 — Strategic Action Plan
python3 "$CLI" --workspace "$WS" draft-plan \
  --objective-id obj-01 \
  --deliverable "Daily Quality Report" \
  --kpi '{"name": "Regression Pass Rate", "target": "100.0", "unit": "%"}' \
  --criterion "Regression Pass Rate == 100.0%" \
  --max-iterations 2 --time-limit-seconds 300 --budget-limit-usd 5.0

# 4. Phase 05 — Explicit Human Owner Approval Gate (AI roles & ambiguous phrases rejected)
python3 "$CLI" --workspace "$WS" owner-decision \
  --objective-id obj-01 --decision "APPROVE" --owner "Ahmed Alansari"

# 5. Execute Live Measured PDCA Cycle & Generate Full Historical Report
# (Use --dry-run for unverified walk-through; live mode requires --metrics-file inside $WS)
python3 "$CLI" --workspace "$WS" run-cycle --objective-id obj-01 --dry-run
python3 "$CLI" --workspace "$WS" report --objective-id obj-01 \
  --type final-completion-report --output "$WS/reports/final-completion-report.md"
```

See [docs/getting-started.md](docs/getting-started.md) for preparing verified `--live --metrics-file` telemetry and SHA-256 artifact checksums.

---

## Practical Usage Examples (Synthetic Demonstrations)

Three runnable, non-sensitive demonstrations live under [`examples/`](examples/README.md):

| Demo | Focus | Command |
| :--- | :--- | :--- |
| [01 — Software Quality Improvement](examples/01_software_quality_improvement/README.md) | 2-cycle unit test, static lint, and coverage remediation | `python3 examples/01_software_quality_improvement/run_demo.py` |
| [02 — Data Quality Monitoring](examples/02_data_quality_monitoring/README.md) | Schema completeness, duplicate ID detection, and verified finding closure | `python3 examples/02_data_quality_monitoring/run_demo.py` |
| [03 — AI Output Evaluation](examples/03_ai_output_evaluation/README.md) | Owner `REJECT` on `v1` → board revision `v2` → LLM groundedness & refusal PDCA loop | `python3 examples/03_ai_output_evaluation/run_demo.py` |

Multilingual intake supports English, Modern Standard Arabic, Gulf Arabic dialects, mixed Arabic-English, and informal requests across all CLI intake and decision fields via [Multilingual Intake](skills/qualityboard-ai/references/multilingual-intake.md) and `scripts/multilingual.py`, requiring explicit clarification on hedged phrases while persisting strictly English deliverables.

---

## Scheduling Requirements

- **`SKILL.md` alone does not execute persistent background schedules.**
- QualityBoard AI supports `single`, `manual`, `daily`, `weekly`, and `custom` recurrence (`--custom-hours`, preserving multi-day intervals like `48h` / `72h` via `0 8 */2 * *`, Windows `/SC DAILY /MO 2`, and `systemd` `OnUnitActiveSec=48h` without silent truncation).
- Background tasks are **never auto-registered**. Generated triggers pin `--enforce-frequency` and `--enforce-custom-hours` to prevent silent cadence drift while enforcing Owner approval gates and atomic duplicate locks. See [docs/scheduling.md](docs/scheduling.md).

---

## Persistent Memory Architecture

All workflow state is persisted locally in `<workspace>/.qualityboard/qualityboard.db` (SQLite `WAL` mode, foreign keys enforced) across 12 tables: `objectives`, `executive_assessments`, `board_meetings`, `action_plans`, `approval_records`, `pdca_cycles`, `kpi_history`, `risk_register`, `quality_findings`, `execution_evidence`, `audit_log`, and `schema_migrations`.

- Runtime databases and `.qualityboard/` directories are excluded via [`.gitignore`](.gitignore) and never committed to GitHub.
- Crash/interruption recovery (`recover --objective-id <id>`) reconciles interrupted PDCA phases and clears stale locks without losing historical versions, open/resolved findings, or KPI history.

---

## Security and Governance Safeguards

- **Fail-Closed Human Owner Approval Gates:** Version-matched `APPROVE` required before `DO`; AI role/agent self-approvals, silence, and ambiguous/hedged phrasing are rejected; optional `QUALITYBOARD_OWNER_SECRET` HMAC/secret and `QUALITYBOARD_REQUIRE_HUMAN_TTY=1` authentication supported.
- **Host-Level PreToolUse Hooks:** Opt-in `scripts/pretool_guard.py` hook prevents pre-approval CLI runs, live runs lacking `--metrics-file`, AI self-approval, and raw `sqlite3` DB manipulation in Antigravity and Claude Code.
- **Measurement & Dry-Run Integrity:** Live cycles require empirical metrics (`--metrics-file` / callable) and verified workspace SHA-256 artifact checksums; `--dry-run` records `SIMULATED_DRY_RUN` (`verified=False`) and never completes an objective or auto-closes findings.
- **Path & Symlink Confinement:** `resolve_safe_path()` prevents directory traversal and outside symlink escapes.
- **Hardened Prompt-Injection Defense:** NFKC/zero-width/bidi stripping, decoded Base64 payload checks, HTML-comment and role-prefix detection, plus checksummed `wrap_untrusted_data()` data sandboxing.
- **Expanded Secret Redaction & Tamper-Evident Audit Chain:** Redacts Anthropic, OpenAI, Google, GitHub, AWS, Slack, JWT, Bearer, URI credentials, PEM keys, and generic secrets before DB/report writes; `audit_log` rows are SHA-256 hash-chained (`verify_audit_chain()`).

See [SECURITY.md](SECURITY.md) and [docs/security.md](docs/security.md).

---

## Report Templates

All 10 official English report templates live in `skills/qualityboard-ai/assets/templates/` and render dynamically via `report --type <name>`:

`board-meeting-minutes` · `strategic-action-plan` · `owner-approval-request` · `daily-quality-report` · `weekly-executive-report` · `quality-audit-report` · `risk-register` · `kpi-scorecard` · `continuous-improvement-report` · `final-completion-report`

---

## Automated Verification & Test Results

Verification commands executed on `development/v1.0.0` (Python `3.12.3` / `3.12.16` on Linux):

| Check | Command | Status | Observed Result |
| :--- | :--- | :--- | :--- |
| Automated Test Suite (`tests/`) | `pytest tests/ -v` | **PASSED** | `39 passed` across unit, security, PreToolUse hook, multilingual, license, CLI, and demo regression tests |
| Agent Skills Spec & Manifest Check | `python3 skills/qualityboard-ai/scripts/validate_skill.py skills/qualityboard-ai --json` | **PASSED** | `"valid": true`, `0` errors (`agents/openai.yaml` + canonical manifest validated) |
| Installer Parity Verification | `install.py --install-hooks` + `--verify-only` in `/tmp/qa_e2e_verify` | **PASSED** | `32` files SHA-256 matched across `.agents/skills/` and `.claude/skills/` |
| Controlled Calculator E2E & Subagents | 4 isolated `self` subagents (`CEO`, `CQO`, `CTO`, `CRO`) + live `unittest` PDCA cycles | **PASSED** | Plan v1 `REJECT` → v2 `APPROVE` (secret-verified) → Cycle 1 `FAIL` (`FND-01-01` `OPEN`) → Pause/Resume → Crash Recovery → Cycle 2 `PASS` (`VERIFIED_RESOLVED` → `COMPLETED`) |
| Standalone Synthetic Demos | `examples/01..03/run_demo.py` | **PASSED** | All 3 demos transitioned findings to `VERIFIED_RESOLVED` (`audit_chain_verified: true`) |
| Release ZIP Packaging | `python3 installers/package_release.py --json` | **PASSED** | Deterministic ZIP archive + SHA-256 generated (`dist/` gitignored) |
| Mid-Session Remote Discovery Check | `list_skills` / `lookup_skill` in isolated subagent | **FAILED** | Remote VM provider snapshot loaded at boot (`skill not found`); fresh desktop restart `NOT TESTED` |
| Live OpenAI Codex CLI Runtime | N/A | **NOT TESTED** | `codex` CLI binary not installed on VM (`agents/openai.yaml` & install parity passed) |
| Live Anthropic Claude Code CLI Runtime | N/A | **NOT TESTED** | `claude` CLI binary not installed on VM (`SKILL.md`, hook JSON & install parity passed) |

---

## Known Limitations

1. **Host Scheduling Dependency:** Background recurrence requires an external OS scheduler (`schtasks`, `cron`, `systemd`) or agent runtime; `SKILL.md` does not run background daemons autonomously.
2. **Same-UID Host Boundary:** In hosts without `PreToolUse` hooks (such as OpenAI Codex) or when shell processes execute as the exact same OS user outside hook interception, hard enforcement against direct disk access requires configuring `QUALITYBOARD_OWNER_SECRET` or OS-level user isolation.
3. **Subagent Availability Varies by Host:** Hosts without isolated subagent delegation fall back to grounded simulated evaluations (`execution_mode=simulated_independent`) with mandatory disclosure.
4. **CLI Multilingual Translation:** When passing raw Arabic text straight to `qualityboard_cli.py`, all fields normalize safely to English; supplying `--english-translation` provides full idiomatic narrative prose rather than keyword glosses.
5. **Unverified External CLI Runtimes:** Live execution in OpenAI Codex CLI, Anthropic Claude Code CLI, and fresh Antigravity desktop startup remains `NOT TESTED` until run in those environments.

---

## Roadmap

- **v1.0.0 (Current Candidate):** Pending Owner review, acceptance, and merge approval on `development/v1.0.0`.
- **v1.1.0 (Planned Post-Acceptance):** Live verification evidence across desktop Antigravity, OpenAI Codex CLI, and Anthropic Claude Code CLI; optional JSON Schema validation of custom evaluator hooks.
- **v1.2.0 (Planned):** Optional signed evidence bundle export and multi-objective portfolio summary reporting.

---

## Contributing

Contributions must follow [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and the mandatory **English-only repository policy** (no Arabic words or Arabic-script text committed to tracked files). All contributions are subject to the repository's Source-Available licensing terms.

---

## Licensing & Copyright

**Classification:** **Source-Available Software** (Not OSI-Approved Open Source).  
**Copyright:** Copyright © 2026 Ahmed Alansari. All rights reserved.

### Free Noncommercial Use
Permitted free of charge for personal use, noncommercial learning, research, experimentation, and qualifying noncommercial organizations under the unmodified **PolyForm Noncommercial License 1.0.0** ([LICENSE](LICENSE) · [COPYRIGHT.md](COPYRIGHT.md)). *(Note: Initial scaffolding commit `3f7c3c7` carried a placeholder MIT License; transitioning to PolyForm Noncommercial 1.0.0 applies prospectively from v1.0.0 onward pending Owner approval and does not retroactively revoke prior rights.)*

### Commercial Licensing Required
Selling the Skill commercially, commercial resale, commercial product/SaaS integration, paid commercial services, white-label distribution, marketplace distribution, unauthorized commercial sublicensing, and for-profit business deployment require a **separate written commercial license** from **Ahmed Alansari**. See [COMMERCIAL-LICENSING.md](COMMERCIAL-LICENSING.md).

Direct commercial licensing inquiries through the repository's [Commercial Licensing Inquiry issue template](https://github.com/a36zz/qualityboard-ai/issues/new/choose) or to the Project Owner via GitHub (`@a36zz`).

---

## Author

**Ahmed Alansari** — Author & Project Owner  
GitHub: [@a36zz](https://github.com/a36zz) · Repository: https://github.com/a36zz/qualityboard-ai
