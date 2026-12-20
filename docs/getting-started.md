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

Configure the [host Owner policy](security.md#provision-the-verifier) first. The Owner runs the following command in a trusted terminal and enters the credential at the hidden prompt.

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

KPI definitions accept an `operator` of `==`, `!=`, `>=`, `<=`, `>`, or `<`. A named comparison in the acceptance criteria can supply the operator. Otherwise the default is equality. Numeric targets and actual values must be finite, and boolean values use equality or inequality.

Render the full historical report preserving every cycle, plan version, finding, and checksum ledger:

```bash
python3 "$CLI" --workspace "$WS" report \
  --objective-id service-qa-01 \
  --type final-completion-report \
  --output reports/final-completion-report.md
```

## Controlled runtime verification

Use a disposable workspace on a host where the administrator has provisioned the [Owner verifier](security.md#provision-the-verifier). The commands use a POSIX shell and Python 3. Run them from the verified repository checkout. Use the same workspace in the Codex session and the trusted Owner terminal.

```sh
WS="$(mktemp -d)"
python3 installers/install.py --platform codex --scope project --target "$WS"
python3 installers/install.py --platform codex --scope project --target "$WS" --verify-only
CLI="$WS/.agents/skills/qualityboard-ai/scripts/qualityboard_cli.py"
q() { python3 "$CLI" --workspace "$WS" --json "$@"; }
```

### Prepare the plan and stop at the gate

Start a signed-in Codex session rooted at `$WS`. Select `$qualityboard-ai` and ask it to prepare objective `verification-calculator`. Limit the scope to one local calculator and its unit test. Ask for a manual plan with a two-cycle limit and the numeric KPI `Unit Test Pass Rate == 100%`. Have Codex show the four assessments, board minutes, and Owner approval request, then stop. Record whether the assessments ran in isolated subagents or used the disclosed simulated-independent mode.

In the trusted Owner terminal, inspect the plan and confirm the cycle gate before approving. The second command must return a governance authorization error.

```sh
q report --objective-id verification-calculator --type owner-approval-request
q run-cycle --objective-id verification-calculator --dry-run
```

### Approve personally

Run the following from the trusted Owner terminal. After reviewing the plan version, scope, KPI, and two-cycle limit, type `APPROVE` at the decision prompt, give a rationale, and enter the credential at the hidden prompt.

```sh
q owner-decision --objective-id verification-calculator --owner "Your Name" --interactive
```

Check that the returned decision is `APPROVE`, the plan version is the reviewed version, and the channel is `owner_credential_verified`.

### Measure both cycles

In the authorized workspace, create the fixture and its test. The first implementation intentionally subtracts, while the test expects addition.

```sh
cat > "$WS/calculator.py" <<'PYTHON'
def add(left, right):
    return left - right
PYTHON
cat > "$WS/test_calculator.py" <<'PYTHON'
import unittest
from calculator import add

class CalculatorTest(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 2), 4)
PYTHON

measure() {
  python3 - "$WS" "$1" <<'PYTHON'
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ws, cycle = Path(sys.argv[1]), int(sys.argv[2])
run = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_calculator"],
                     cwd=ws, capture_output=True, check=False)
log = run.stdout + run.stderr
expected = {0: rb"(?m)^OK\r?$", 1: rb"(?m)^FAILED \(failures=1\)\r?$"}
if not re.search(rb"(?m)^Ran 1 test in ", log) or run.returncode not in expected:
    raise SystemExit("The expected single test did not run.")
if not re.search(expected[run.returncode], log):
    raise SystemExit("The unittest summary did not match its exit status.")
(ws / "metrics").mkdir(exist_ok=True)
artifact = f"metrics/cycle{cycle}.log"
(ws / artifact).write_bytes(log)
metrics = {
    "evidence": [{"artifact_path": artifact, "checksum_sha256": hashlib.sha256(log).hexdigest()}],
    "kpi_results": [{"name": "Unit Test Pass Rate", "actual": 100 if run.returncode == 0 else 0,
                     "evidence_ref": artifact}],
}
(ws / f"metrics/cycle{cycle}.json").write_text(json.dumps(metrics), encoding="utf-8")
PYTHON
}

measure 1 && q run-cycle --objective-id verification-calculator --live --metrics-file metrics/cycle1.json
```

Confirm the first run recorded `FAIL` and opened a finding. Change only the calculator implementation and run the identical test again.

```sh
cat > "$WS/calculator.py" <<'PYTHON'
def add(left, right):
    return left + right
PYTHON

measure 2 && q run-cycle --objective-id verification-calculator --live --metrics-file metrics/cycle2.json
q report --objective-id verification-calculator --type final-completion-report --output reports/final-completion-report.md
```

Confirm `PASS` in cycle two, `VERIFIED_RESOLVED` for the first-cycle finding, `COMPLETED` for the objective, and a valid audit chain. Retain both unittest logs and their SHA-256 values with the final report. To verify the Codex runtime, have the signed-in session execute the two measured cycles after the Owner handoff. A standalone CLI run verifies the engine and local approval path.
