# Board Governance Protocol (Phases 01–05)

This protocol governs how QualityBoard AI conducts executive deliberation and enforces human Owner authority.

## 1. Execution Mode: Subagents vs. Simulated Independence

- **Preferred Mode (`subagent`):** When the host platform provides genuine subagent delegation (for example, Antigravity `invoke_subagent`, Claude Code subagents, or Codex multi-agent roles), spawn four isolated assessments—one each for `CEO`, `CQO`, `CTO`, and `CRO`—passing only the Phase 01 intake summary and the specific role file (`references/ceo.md`, `references/cqo.md`, `references/cto.md`, `references/cro.md`). Instruct each subagent not to mimic consensus.
- **Fallback Mode (`simulated_independent`):** When the host platform does not support genuine independent subagents (or when running offline via CLI), `run_simulated_executive_panel()` grounds assessments dynamically against the objective's exact criteria, priority, cadence, prior rejection amendments, open findings, and read-only workspace inspection, recording `execution_mode: "simulated_independent"` with `limitation_disclosed: true`.

## 2. Five-Phase Lifecycle State Machine

1. **Phase 01 — Objective Intake (`INTAKE_COLLECTED` / `CLARIFICATION_NEEDED`)**
   - Gather primary objective, expected outcomes, scope, constraints, resources, priority, execution frequency (plus `custom_interval_hours`), and success criteria.
   - Run multi-layer prompt-injection screening and normalize all fields into English ([Multilingual Intake](multilingual-intake.md)).
   - If critical fields (scope, expected outcomes, or success criteria) are missing, transition to `CLARIFICATION_NEEDED` before board assembly.
2. **Phase 02 — Independent Executive Assessments (`ASSESSMENTS_COMPLETE`)**
   - All four executives (`CEO`, `CQO`, `CTO`, `CRO`) persist separate assessment records across cycle versions (`v1`, `v2`, ...) including assumptions, uncertainties, alternatives, measurable outcomes, and challenges/objections.
   - Groupthink check rejects board assembly unless at least one substantive challenge or objection is documented.
3. **Phase 03 — Executive Board Meeting (`BOARD_MEETING_HELD`)**
   - CEO chairs a dynamic deliberation synthesizing each executive's findings, cross-executive conflicts, prior Owner rejection amendments, enterprise risk posture, preserved dissents, and actionable resolutions.
   - Full historical assessments and board meetings across all cycle versions are preserved in `final-completion-report`.
4. **Phase 04 — Strategic Action Plan (`AWAITING_OWNER_APPROVAL`)**
   - Draft a versioned Strategic Action Plan (`v1`, `v2`, ...) locking deliverables, responsibilities, KPIs, acceptance criteria, risk register, resources, exact cadence (`execution_frequency` + `custom_interval_hours`), escalation rules, iteration/time/resource/budget caps, stop conditions, and a cryptographic `approval_challenge` token.
   - Render `strategic-action-plan` and `owner-approval-request`.
5. **Phase 05 — Mandatory Human Owner Approval (`APPROVED` / `BOARD_REVISION_REQUIRED` / `PAUSED` / `CANCELLED`)**
   - Reject any approval attributed to AI role/agent names (`CEO`, `CQO`, `CTO`, `CRO`, `AI`, `AGENT`, `SUBAGENT`, etc.) or autonomous channels.
   - When `QUALITYBOARD_OWNER_SECRET` or `QUALITYBOARD_REQUIRE_HUMAN_TTY=1` is set, enforce secret/HMAC verification and interactive TTY confirmation.
   - Never treat silence or ambiguous/hedged phrasing (`ok`, `noted`, `maybe`, `looks interesting`) as approval; raise clarification demand and log an audit event instead.
