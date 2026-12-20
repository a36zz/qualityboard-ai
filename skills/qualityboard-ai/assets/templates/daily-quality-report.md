# Daily Quality Report

- **Objective ID:** `{{OBJECTIVE_ID}}`
- **Objective Title:** {{OBJECTIVE_TITLE}}
- **Workflow Status:** `{{OBJECTIVE_STATUS}}`
- **Active Plan:** `{{PLAN_VERSION}}` (`{{PLAN_STATUS}}`)
- **Report Timestamp (UTC):** `{{GENERATED_AT}}`

---

## 1. Latest PDCA Execution Summary

{{LATEST_CYCLE_SUMMARY}}

## 2. Quality Assessment

{{LATEST_QUALITY_ASSESSMENT}}

## 3. Daily KPI Measurement Snapshot

| Iteration | KPI Name | Target | Actual | Unit | Status | Evidence Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
{{KPI_HISTORY_ROWS}}

## 4. Open Quality Findings

| Finding Code | Severity | Title | Status | Evidence Summary |
| :--- | :--- | :--- | :--- | :--- |
{{FINDING_ROWS}}

## 5. Active Risks

| Risk Code | Title | Owner Role | Likelihood | Impact | Severity | Status | Mitigation |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
{{RISK_ROWS}}

## 6. Improvement Recommendations

{{IMPROVEMENT_RECOMMENDATIONS}}

## 7. Verified Execution Evidence

{{EVIDENCE_TABLE}}

---
*Audit Trail Status:* {{AUDIT_INTEGRITY}}
