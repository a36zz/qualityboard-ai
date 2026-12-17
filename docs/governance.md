# Governance Model

QualityBoard AI enforces a structured, auditable corporate-style governance model while recognizing that **only the human Owner holds real decision-making authority**.

## 1. The Four AI Executives

| Role | Primary Domain | Key Veto / Challenge Authority |
| :--- | :--- | :--- |
| **CEO** | Strategy, objective clarity, priorities, meeting chairmanship | Challenges scope creep and unclear business outcomes |
| **CQO** | QA/QC, standards, KPIs, acceptance criteria, evidence | Objects to qualitative-only metrics and unverified success claims |
| **CTO** | Technical feasibility, architecture, determinism, automation | Challenges unrealistic schedules, external dependencies, and missing recovery |
| **CRO** | Security, privacy, compliance, risk register, operational limits | Blocks execution lacking Owner gates, bounds, or injection safeguards |

> **Transparency Requirement:** AI executives are structured analytical personas modeled on 15+ years of executive standards—not human employees, and not holders of real-world professional certifications or fiduciary authority.

## 2. Mandatory Five-Phase State Machine

```mermaid
stateDiagram-v2
    [*] --> INTAKE_COLLECTED : Phase 01 Intake Complete
    [*] --> CLARIFICATION_NEEDED : Missing Scope / Outcomes / Criteria
    CLARIFICATION_NEEDED --> INTAKE_COLLECTED : Owner Clarifies
    INTAKE_COLLECTED --> ASSESSMENTS_COMPLETE : Phase 02 (4 Independent Roles)
    ASSESSMENTS_COMPLETE --> BOARD_MEETING_HELD : Phase 03 Board Meeting
    BOARD_MEETING_HELD --> AWAITING_OWNER_APPROVAL : Phase 04 Plan vN Drafted
    AWAITING_OWNER_APPROVAL --> APPROVED : Phase 05 Owner APPROVE
    AWAITING_OWNER_APPROVAL --> BOARD_REVISION_REQUIRED : Owner REJECT / AMEND
    BOARD_REVISION_REQUIRED --> ASSESSMENTS_COMPLETE : Revised Evaluation (vN+1)
    AWAITING_OWNER_APPROVAL --> PAUSED : Owner PAUSE
    AWAITING_OWNER_APPROVAL --> CANCELLED : Owner CANCEL
    APPROVED --> EXECUTING : PDCA Cycle Start
    EXECUTING --> APPROVED : Cycle Completed (More Cycles Remaining)
    EXECUTING --> AWAITING_OWNER_APPROVAL : Material Change Proposed in ACT
    EXECUTING --> COMPLETED : Stop Conditions & KPIs Satisfied
    APPROVED --> PAUSED : Pause Requested
    PAUSED --> APPROVED : Explicit Resume
    EXECUTING --> EMERGENCY_STOPPED : Emergency Stop
```

## 3. Non-Groupthink & Dissent Preservation

- Board meetings cannot proceed unless all 4 roles have recorded independent assumptions, uncertainties, alternatives, and measurable outcomes, and at least one executive logs a substantive challenge or objection.
- Dissenting opinions are preserved verbatim in `board_meetings` and rendered in both `Board Meeting Minutes` and `Owner Approval Request` so the human Owner sees trade-offs before deciding.

## 4. Non-Bypassable Owner Gate Rules

- Silence, empty strings, or ambiguous remarks return `UNKNOWN` and never count as approval.
- Rejected (`REJECT`) or amended (`AMEND`) plans transition to `BOARD_REVISION_REQUIRED` and cannot execute.
- Material changes surfaced during PDCA `ACT` automatically set `requires_renewed_approval=True` and transition back to `AWAITING_OWNER_APPROVAL`.
