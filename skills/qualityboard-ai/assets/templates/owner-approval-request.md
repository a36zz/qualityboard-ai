# Owner Approval Request

- **Objective ID:** `{{OBJECTIVE_ID}}`
- **Objective Title:** {{OBJECTIVE_TITLE}}
- **Proposed Plan Version:** `{{PLAN_VERSION}}`
- **Current Authorization Status:** `{{LATEST_APPROVAL_STATUS}}`
- **Generated (UTC):** `{{GENERATED_AT}}`

---

## 1. Executive Summary for Human Owner

{{OBJECTIVE_SUMMARY}}

- **Proposed Scope:** {{SCOPE}}
- **Execution Cadence:** `{{FREQUENCY}}`
- **Iteration / Time / Budget Caps:** `{{MAX_ITERATIONS}}` iterations | `{{TIME_LIMIT_SECONDS}}s` / cycle | `\${{BUDGET_LIMIT_USD}}`

## 2. Deliverables and Acceptance Gates

### Deliverables
{{DELIVERABLES}}

### Acceptance Criteria
{{ACCEPTANCE_CRITERIA}}

## 3. Preserved Board Dissent and Key Risks

### Documented Dissenting Opinions
{{DISSENTING_OPINIONS}}

### Active Risk Register
| Risk Code | Title | Owner Role | Likelihood | Impact | Severity | Status | Mitigation |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
{{RISK_ROWS}}

## 4. Prior Approval History

{{APPROVAL_HISTORY}}

## 5. Required Owner Decision

Execution **remains blocked** until the Human Owner submits an explicit decision for `{{PLAN_VERSION}}`. Silence or incomplete feedback is never treated as approval.

Valid Owner responses (supported in English, Modern Standard Arabic, Gulf Arabic dialects, or mixed phrasing):

- **APPROVE:** Authorize execution within the stated scope and guardrails.
- **REJECT:** Reject this proposal and return it to the Executive Board for revision.
- **AMEND:** Request specific modifications before re-submitting a revised plan version.
- **PAUSE / CANCEL:** Suspend or terminate the initiative.
