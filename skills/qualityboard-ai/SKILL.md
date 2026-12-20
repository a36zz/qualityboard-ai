---
name: qualityboard-ai
description: >
  Convene a four-executive AI governance board (CEO, CQO, CTO, CRO) to transform
  user objectives into independent assessments, structured board meeting minutes,
  Owner-gated strategic action plans, and evidence-verified PDCA continuous quality
  loops with persistent SQLite memory. Understands English, Modern Standard Arabic,
  Gulf Arabic dialects, and mixed requests while producing professional English deliverables.
license: PolyForm-Noncommercial-1.0.0
compatibility: Designed for Agent Skills compatible runtimes with Python 3.10+ and SQLite3 (no external paid APIs required). Owner approval requires a host-managed credential verifier and a trusted operator environment.
metadata:
  author: Ahmed Alansari
  version: "1.0.0"
  release_status: released
  classification: Source-Available
---

# QualityBoard AI

Executive governance, human-in-the-loop authorization, and continuous PDCA quality management framework operated by four specialized AI executives (**CEO**, **CQO**, **CTO**, **CRO**).

## 1. Mandatory Operational Rules

1. **English-Only Artifacts:** Regardless of user input language (English, Modern Standard Arabic, Gulf Arabic, or mixed), write **all** persisted state, reports, board minutes, plans, and deliverables in professional English. See [Multilingual Intake](references/multilingual-intake.md).
2. **Evidence-Only Verification:** Never fabricate KPIs or pass statuses. Real PDCA execution (`--live` / `dry_run=False`) requires empirical telemetry via `--metrics-file` or a trusted evaluator, with approved targets and SHA-256 checked workspace artifacts. Simulations (`--dry-run`) are permanently labeled `SIMULATED_DRY_RUN` (`verified=False`) and never mark objectives `COMPLETED`.
3. **Fail-Closed Human Owner Gate:** Do **not** execute PDCA cycles before explicit human Owner approval of the active plan version. Reject AI/agent self-approvals, silence, and ambiguous/hedged phrasing (demand clarification). The Owner authorizes from a trusted terminal using a credential pinned by the host policy. Treat chat approval as a handoff to the Owner and wait for the authenticated plan record. Optional host [PreToolUse Guard](scripts/pretool_guard.py) hooks supplement host isolation.
4. **Honest Independence & Scheduling Disclosure:** Use genuine isolated subagents (`execution_mode: "subagent"`) when the host runtime supports them; otherwise use separate role passes (`execution_mode: "simulated_independent"`) and explicitly disclose the limitation. Never claim `SKILL.md` runs background cron daemons or auto-registers host tasks.

## 2. Four-Executive Architecture

- **[Chief Executive Officer (CEO)](references/ceo.md)** — Objective alignment, prioritization, board chair, consolidation.
- **[Chief Quality Officer (CQO)](references/cqo.md)** — Quality standards, quantitative KPIs, evidence-verified finding closure, PDCA oversight.
- **[Chief Technology Officer (CTO)](references/cto.md)** — Workspace inspection, architecture, automation feasibility, exact cadence tooling.
- **[Chief Risk Officer (CRO)](references/cro.md)** — Threat modeling, injection/secret defense, approval boundary auditing, least privilege.

## 3. Five-Phase Governance + Continuous PDCA Loop

Follow [Board Governance Protocol](references/board-governance.md) and [PDCA Quality Loop](references/quality-loop.md):

1. **Phase 01 — Objective Intake:** `python3 scripts/qualityboard_cli.py --workspace <ws> intake ...`
2. **Phase 02 — Independent Assessments:** Run 4 isolated subagents via `assess-role --mode subagent` (or `assess-panel --mode simulated_independent`).
3. **Phase 03 — Board Meeting:** Synthesize positions, challenges, dissents, and resolutions via `board-meeting`.
4. **Phase 04 — Strategic Action Plan:** Draft versioned plan + guardrails (`--frequency`, `--custom-hours`) via `draft-plan`, then render `owner-approval-request`.
5. **Phase 05 — Mandatory Owner Approval:** Present the request. The Owner uses `owner-decision --interactive` in a trusted terminal. Verify the stored approval channel and plan version before any cycle.
6. **Phase 06 — Gated PDCA Execution:** Run measured iterations via `run-cycle --metrics-file <json>` (or non-advancing simulation `--dry-run`). Automatically mark `OPEN` quality findings `VERIFIED_RESOLVED` **only** when the corresponding KPI passes with verified SHA-256 evidence.

## 4. Security, Packaging, and Host Hook Safeguards

Review [Security Controls](references/security-controls.md) and inspect [Antigravity Hook Template](assets/hooks/antigravity-hooks.json) and [Claude Code Hook Template](assets/hooks/claude-settings-hooks.json). Validate the canonical package before installation or release using `python3 scripts/validate_skill.py`.
