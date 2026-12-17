# Getting Started

This guide walks you through running your first governed QualityBoard AI workflow from Objective Intake through Owner Approval and PDCA execution.

## Option A: Run a Complete Demonstration Scenario

Run any of the three synthetic demonstrations immediately:

```bash
python3 examples/01_software_quality_improvement/run_demo.py
python3 examples/02_data_quality_monitoring/run_demo.py
python3 examples/03_ai_output_evaluation/run_demo.py
```

## Option B: Step-by-Step CLI Walkthrough

Set a local workspace directory (for example `/tmp/qb_quickstart`):

```bash
CLI="skills/qualityboard-ai/scripts/qualityboard_cli.py"
WS="/tmp/qb_quickstart"
mkdir -p "$WS"
```

### 1. Phase 01 — Objective Intake

```bash
python3 "$CLI" --workspace "$WS" intake \
  --objective-id quickstart-01 \
  --title "API Regression Quality Gate" \
  --objective "Audit regression test stability and eliminate flaky endpoints." \
  --scope "Local test telemetry inside workspace only." \
  --outcome "100% deterministic test pass rate" \
  --criterion "test_pass_rate == 100%" \
  --priority high \
  --frequency daily \
  --dry-run
```

### 2. Phase 02 — Independent Executive Assessments

```bash
python3 "$CLI" --workspace "$WS" assess-panel --objective-id quickstart-01
```

*(Note: When running inside an AI agent host supporting isolated subagents, use `assess-role --execution-mode subagent` once per role; the CLI `assess-panel` command records `execution_mode=simulated_independent` with mandatory limitation disclosure.)*

### 3. Phase 03 — Convene Executive Board Meeting

```bash
python3 "$CLI" --workspace "$WS" board-meeting --objective-id quickstart-01
```

Generate Board Meeting Minutes:

```bash
python3 "$CLI" --workspace "$WS" report --objective-id quickstart-01 \
  --type board-meeting-minutes --output "$WS/reports/board-meeting-minutes.md"
```

### 4. Phase 04 — Draft Strategic Action Plan

```bash
python3 "$CLI" --workspace "$WS" draft-plan \
  --objective-id quickstart-01 \
  --deliverable "Daily Quality Scorecard" \
  --kpi '{"name": "Regression Pass Rate", "target": "100.0", "unit": "%"}' \
  --criterion "Regression Pass Rate == 100.0%" \
  --max-iterations 3 \
  --time-limit 300 \
  --budget-limit 5.0
```

### 5. Phase 05 — Mandatory Human Owner Approval

Attempting `run-cycle` before approval fails closed with `GovernanceAuthorizationError`. Approve explicitly:

```bash
python3 "$CLI" --workspace "$WS" owner-decision \
  --objective-id quickstart-01 \
  --decision "APPROVE" \
  --owner-name "Ahmed Alansari" \
  --rationale "Approved for bounded dry-run PDCA testing."
```

### 6. Execute PDCA Loop & Generate Final Report

```bash
python3 "$CLI" --workspace "$WS" run-cycle --objective-id quickstart-01 --dry-run
python3 "$CLI" --workspace "$WS" report --objective-id quickstart-01 \
  --type final-completion-report --output "$WS/reports/final-completion-report.md"
```
