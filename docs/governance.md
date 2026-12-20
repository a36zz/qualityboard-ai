# Governance Model & Executive Mandate Rules

QualityBoard AI replaces single-prompt agent guesses with structured, role-separated executive governance where the human Owner holds final authority.

---

## 1. Four-Executive Board Architecture

| Role | Executive Focus | Veto & Challenge Scope |
| :--- | :--- | :--- |
| **CEO** | Business priority, outcome alignment, scope boundaries, Chair of Board Meetings | Challenges scope drift, priority-vs-cadence mismatches, unaddressed Owner rejection feedback |
| **CQO** | Quantitative KPIs, acceptance criteria, SHA-256 verification, finding resolution | Challenges non-numeric criteria, simulated claims, and attempts to close findings without verified evidence |
| **CTO** | Workspace structure inspection, technical telemetry hooks, scheduler accuracy, locking | Challenges empty/uninstrumented workspaces, cron approximations on multi-hour cadences, missing locks |
| **CRO** | Threat modeling, injection defense, secret hygiene, approval boundaries, host limits | Challenges missing host Owner policy, high-risk domains lacking constraints, injection indicators |

No AI executive is represented as a human employee or holder of professional licensure.

---

## 2. Dynamic Deliberation & Historical Lineage

- `run_simulated_executive_panel()` grounds every assessment in concrete objective attributes (`expected_outcomes`, `success_criteria`, `constraints`, `priority`, `execution_frequency`), persisted historical `OPEN` findings, prior Owner `REJECT`/`AMEND` amendments, and read-only workspace inspection (`_inspect_workspace_context()`).
- `convene_board_meeting()` synthesizes actual executive challenges, logged dissents, tracked risk register items, and concrete mitigation resolutions—and rejects rubber-stamp consensus (`groupthink` gate).
- Every assessment cycle (`v1`, `v2`, ...), board meeting, action plan version, Owner decision, open/resolved finding, and verified/simulated evidence entry is recorded in local SQLite and rendered in `final-completion-report`.

---

## 3. Fail-Closed Approval & Finding Closure Rules

1. **Owner Authorization:** Approval and resume require a credential that matches the host-managed verifier. AI actor names and automated approval channels are rejected.
2. **Unambiguous Phrasing Required:** Empty inputs, silence, or hedged responses (`ok`, `noted`, `maybe`, tentative Arabic expressions) raise clarification errors and write audit events rather than approving execution.
3. **Negation Accuracy:** Negative English and Arabic approval phrases (such as `not approved` or equivalent Arabic/Gulf negations) parse accurately as `REJECT` without spurious conflict ambiguity.
4. **Verified Finding Resolution:** `OPEN` `quality_findings` transition to `VERIFIED_RESOLVED` **exclusively** when a non-dry-run cycle passes the corresponding KPI (`kpi_name`) backed by verified workspace SHA-256 evidence.
5. **Material Change Gate:** Changes to scope, budget caps, cadence, or material assumptions set `requires_renewed_approval=True` and halt execution until a revised plan receives explicit Owner approval.
