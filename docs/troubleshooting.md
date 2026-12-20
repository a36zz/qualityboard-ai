# Troubleshooting Guide

Common errors raised by QualityBoard AI's fail-closed governance engine and how to resolve them cleanly.

---

## 1. Execution Blocked Before Approval (`GovernanceAuthorizationError`)

**Symptom:** `run-cycle` fails with `Execution denied: explicit Owner approval is required` or `Autonomous AI self-approval blocked`.

**Resolution:**
1. Verify all 5 pre-execution phases ran (`intake -> assess-panel/assess-role -> board-meeting -> draft-plan -> owner-decision`).
2. Submit an unambiguous human Owner decision (`APPROVE` or supported Arabic equivalent) using a human `--owner` name (never `CEO`, `AI`, or `AGENT`).
3. Confirm the administrator installed the [host Owner policy](security.md). Use `owner-decision --interactive` in a trusted terminal.

---

## 2. Live Execution Rejected Without Measurements (`GovernanceWorkflowError`)

**Symptom:** `Real PDCA execution requires empirical measurements via --metrics-file or kpi_evaluator`.

**Resolution:**
- For real execution (`dry_run=False`), supply a workspace-relative measurement file via `--live --metrics-file metrics/cycle1.json` containing measured `kpi_results` and supporting workspace artifacts with their SHA-256 digests. The metrics file is recorded separately from the supporting evidence.
- Use `--dry-run` explicitly only when testing workflow transitions without measurements (note: `--dry-run` permanently records `SIMULATED_DRY_RUN` and never sets `COMPLETED`).

---

## 3. Clarification Required on Ambiguous Approval (`GovernanceAuthorizationError`)

**Symptom:** Phrases like `ok`, `maybe`, `noted`, or ambiguous Arabic equivalents return `Owner approval cannot proceed without an unambiguous explicit command`.

**Resolution:** Provide an explicit decision token such as `APPROVE`, `REJECT`, `AMEND`, `PAUSE`, or `CANCEL` (or an unambiguous Modern Standard / Gulf Arabic approval or rejection phrase).

---

## 4. Recurrence Cadence Drift Blocked (`GovernanceAuthorizationError`)

**Symptom:** `Recurrence drift blocked: approved frequency is ...`.

**Resolution:** Do not change `--enforce-frequency` or `--enforce-custom-hours` ad hoc. If cadence must change, initiate a revised plan revision (`board-meeting` + `draft-plan --frequency ... --custom-hours ...`) and obtain renewed human Owner approval.

---

## 5. Interrupted Cycle or Stale Lock (`DuplicateExecutionError` / `GovernanceWorkflowError`)

**Symptom:** `Interrupted cycle detected` or `Execution lock already active`.

**Resolution:** Verify no active worker is still running, then recover cleanly:

```bash
python3 skills/qualityboard-ai/scripts/qualityboard_cli.py --workspace <ws> recover --objective-id <id>
```

---

## 6. Prompt-Injection or Path Escape Blocked (`SecurityViolationError`)

**Resolution:** Ensure all `metrics_file`, `artifact_path`, and `output_path` paths remain cleanly inside `--workspace` without `..` traversal or external symlinks, and remove policy-override strings from untrusted input payloads.
