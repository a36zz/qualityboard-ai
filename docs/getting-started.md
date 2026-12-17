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

Configure the [host Owner policy](security.md) first. The Owner runs the following command in a trusted terminal and enters the credential at the hidden prompt.

```bash
python3 "$CLI" --workspace "$WS" owner-decision \
  --objective-id service-qa-01 \
  --owner "<Owner name>" --interactive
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
# Example for a workspace with exactly one unittest at tests/test_release_gate.py.
# The result is derived from the process exit status and the runner summary.
python3 - "$WS" <<'PYTHON'
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ws = Path(sys.argv[1]).resolve()
run = subprocess.run(
    [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_release_gate.py"],
    cwd=ws, capture_output=True, check=False,
)
log = run.stdout + run.stderr
if b"Ran 1 test " not in log or run.returncode not in {0, 1}:
    raise SystemExit("Expected one executed test and a valid test-run result.")
if not re.search(rb"(?m)^(?:OK|FAILED \(failures=1\))$", log):
    raise SystemExit("Unexpected test runner summary.")
path = "metrics/test_output.log"
(ws / path).write_bytes(log)
metrics = {
    "evidence": [{"artifact_path": path, "checksum_sha256": hashlib.sha256(log).hexdigest()}],
    "kpi_results": [{"name": "Unit Test Pass Rate", "actual": 100 if run.returncode == 0 else 0,
                     "evidence_ref": path}],
}
(ws / "metrics/cycle1.json").write_text(json.dumps(metrics), encoding="utf-8")
PYTHON

python3 "$CLI" --workspace "$WS" run-cycle \
  --objective-id service-qa-01 \
  --live \
  --metrics-file metrics/cycle1.json
```

KPI definitions accept an @bt@operator@bt@ of @bt@==@bt@, @bt@!=@bt@, @bt@>=@bt@, @bt@<=@bt@, @bt@>@bt@, or @bt@<@bt@. A named comparison in the acceptance criteria can supply the operator. Otherwise the default is equality. Numeric targets and actual values must be finite, and boolean values use equality or inequality.

Render the full historical report preserving every cycle, plan version, finding, and checksum ledger:

```bash
python3 "$CLI" --workspace "$WS" report \
  --objective-id service-qa-01 \
  --type final-completion-report \
  --output reports/final-completion-report.md
```
