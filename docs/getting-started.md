# Getting Started with QualityBoard AI

Run a complete 5-phase executive governance cycle and evidence-verified PDCA loop locally using only Python 3.

---

## 1. Initialize Workspace Objective (Phase 01)

```bash
CLI="skills/qualityboard-ai/scripts/qualityboard_cli.py"
WS="/tmp/qb_quickstart"

python3 "$CLI" --workspace "$WS" intake \
  --objective-id service-qa-01 \
  --title "Service Reliability & Test Coverage Gate" \
  --objective "Achieve 100% unit test pass rate with zero critical vulnerabilities every 48 hours." \
  --scope "Local service repository under workspace root." \
  --outcome "Zero failing unit tests and audited release gate" \
  --criterion "unit_test_pass_rate_pct == 100.0" \
  --priority high \
  --frequency custom \
  --custom-hours 48
```

---

## 2. Executive Assessments & Board Deliberation (Phases 02–03)

When your host agent supports isolated subagents, spawn four separate role runs via `assess-role --mode subagent`. When running locally via CLI or single-session fallback, invoke the workspace-grounded simulated panel (disclosure is recorded automatically):

```bash
python3 "$CLI" --workspace "$WS" assess-panel --objective-id service-qa-01
python3 "$CLI" --workspace "$WS" board-meeting --objective-id service-qa-01
```

---

## 3. Draft Strategic Action Plan & Review Packet (Phase 04)

```bash
python3 "$CLI" --workspace "$WS" draft-plan \
  --objective-id service-qa-01 \
  --deliverable "Verified Test & Security Scorecard" \
  --kpi '{"name":"Unit Test Pass Rate","target":"100.0","unit":"%"}' \
  --criterion "Unit Test Pass Rate == 100.0%" \
  --max-iterations 3 \
  --time-limit-seconds 300 \
  --budget-limit-usd 5.0

python3 "$CLI" --workspace "$WS" report --objective-id service-qa-01 --type owner-approval-request
```

Execution attempts before explicit Owner approval fail deterministically (`GovernanceAuthorizationError`).

---

## 4. Human Owner Decision (Phase 05)

```bash
python3 "$CLI" --workspace "$WS" owner-decision \
  --objective-id service-qa-01 \
  --decision "APPROVE" \
  --owner "Ahmed Alansari" \
  --rationale "Approved 48h empirical quality monitoring plan."
```

*Note:* Ambiguous phrases (such as `maybe`, `noted`, or `ok`) and AI actor names (`CEO`, `AGENT`, etc.) are rejected cleanly.

---

## 5. Run Measured PDCA Cycle vs. Dry-Run Simulation (Phase 06)

- **Dry-run walk-through (never advances objective to `COMPLETED`):**

```bash
python3 "$CLI" --workspace "$WS" run-cycle --objective-id service-qa-01 --dry-run
```

- **Live empirical cycle (requires real measurements in `--metrics-file` inside workspace):**

```bash
mkdir -p "$WS/metrics"
echo "Test run log evidence" > "$WS/metrics/test_output.log"
SHA=$(sha256sum "$WS/metrics/test_output.log" | awk '{print $1}')

cat > "$WS/metrics/cycle1.json" <<EOF
{
  "actions_executed": ["Executed workspace pytest suite cleanly."],
  "evidence": [
    {
      "evidence_type": "test_run_log",
      "description": "Pytest execution log verified on disk",
      "artifact_path": "metrics/test_output.log",
      "checksum_sha256": "$SHA",
      "verified": true
    }
  ],
  "kpi_results": [
    {"name": "Unit Test Pass Rate", "target": "100.0", "actual": "100.0", "unit": "%", "status": "PASS"}
  ]
}
EOF

python3 "$CLI" --workspace "$WS" run-cycle \
  --objective-id service-qa-01 \
  --live \
  --metrics-file metrics/cycle1.json
```

Render the full historical report preserving every cycle, plan version, finding, and checksum ledger:

```bash
python3 "$CLI" --workspace "$WS" report \
  --objective-id service-qa-01 \
  --type final-completion-report \
  --output reports/final-completion-report.md
```
