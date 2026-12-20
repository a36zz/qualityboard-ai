# ![QualityBoard AI V1.0.0](docs/assets/qualityboard-banner.svg)

QualityBoard AI turns a quality objective into a versioned action plan, routes it to a human Owner for approval, and tracks improvement through measured Plan–Do–Check–Act (PDCA) cycles. The project combines an Agent Skills package with a local Python 3.10+ engine and SQLite. The engine uses the Python standard library.

[**Download V1.0.0**](https://github.com/a36zz/qualityboard-ai/releases/tag/v1.0.0)

[Quick start](#quick-start) · [Compatibility](#compatibility) · [Verification](#verification) · [License](#author-and-license)

## Key capabilities

- Four executive perspectives review scope, acceptance criteria, feasibility, and risk. Board minutes retain challenges and dissent.
- A credential-verified Owner approval authorizes the active plan version. Material changes require a revised plan and renewed approval.
- Live cycles compare actual KPI values with approved targets and validate the SHA-256 digest of each supporting artifact. Dry runs remain unverified simulations.
- SQLite retains decisions, findings, measurements, and evidence. Markdown reports include the board minutes, KPI scorecard, and completion history.
- Intake supports English, Modern Standard Arabic, Gulf Arabic, and mixed input. Reports and repository documentation are written in English.

## Executive board

| Role | Responsibility |
| --- | --- |
| **CEO** · Chief Executive Officer | Sets priorities, challenges scope, and chairs deliberations. |
| **CQO** · Chief Quality Officer | Defines measurable acceptance criteria and reviews evidence and findings. |
| **CTO** · Chief Technology Officer | Assesses feasibility, telemetry, and scheduling. |
| **CRO** · Chief Risk Officer | Reviews risks, authorization boundaries, and escalation conditions. |

```mermaid
flowchart TB
    Objective["Objective and constraints"] --> CEO["CEO · Strategy"]
    Objective --> CQO["CQO · Quality"]
    Objective --> CTO["CTO · Technology"]
    Objective --> CRO["CRO · Risk"]
    CEO --> Board["Board deliberation"]
    CQO --> Board
    CTO --> Board
    CRO --> Board
    Board --> Draft["Versioned action plan"]
    Draft --> Owner{"Human Owner decision"}
    Owner -->|Approve| Ready["Authorize active plan"]
    Owner -->|Reject or amend| Board
    Owner -->|Pause or cancel| Hold["Halt execution"]
    classDef gate stroke:#157e68,stroke-width:2px
    class Owner gate
```

These are AI analytical roles. Use isolated role runs where supported, or the disclosed simulated-independent panel. The human Owner holds approval authority.

## PDCA workflow

```mermaid
flowchart TB
    Approved["Credential-verified plan"] --> Plan["Plan · Review targets and open findings"]
    Plan --> Do["Do · Load measurements and evidence"]
    Do --> Check["Check · Compare KPIs and verify checksums"]
    Check --> Act["Act · Record findings and next steps"]
    Act -->|Material change| Review["Revise plan and request Owner approval"]
    Act -->|All KPIs pass and no open findings| Complete["Complete and report"]
    Act -->|Work remains and limits allow| Plan
    Act -->|Limit reached| Stop["Stop further cycles and review findings"]
    classDef gate stroke:#157e68,stroke-width:2px
    class Approved,Check gate
```

## Install

Run from the repository checkout. Point the installer at your project workspace.

```sh
python3 installers/install.py --platform all --scope project --target "/path/to/workspace"
python3 installers/install.py --platform all --scope project --target "/path/to/workspace" --verify-only
```

On Windows, use PowerShell.

```powershell
.\installers\install.ps1 -Platform all -Scope project -Target 'C:\path\to\workspace'
```

See the [installation guide](docs/installation.md) for platform-specific installation, user scope, and optional hooks.

## Quick start

From the repository checkout, prepare a manual quality gate in a disposable workspace.

```sh
WS="$(mktemp -d)"
CLI="$PWD/skills/qualityboard-ai/scripts/qualityboard_cli.py"
q() { python3 "$CLI" --workspace "$WS" "$@"; }

q intake --objective-id quality-gate --title "Unit test quality gate" \
  --objective "Measure the local unit test pass rate." \
  --scope "Local unit tests and their logs" \
  --outcome "100% of tests pass" --criterion "Unit Test Pass Rate == 100%" --frequency manual
q assess-panel --objective-id quality-gate
q board-meeting --objective-id quality-gate
q draft-plan --objective-id quality-gate --deliverable "Checksummed unit test log" \
  --kpi '{"name":"Unit Test Pass Rate","target":100,"unit":"%","operator":"=="}' \
  --criterion "Unit Test Pass Rate == 100%" --max-iterations 2
q report --objective-id quality-gate --type owner-approval-request
```

After the administrator provisions the [host Owner policy](docs/security.md#provision-the-verifier), the Owner reviews the plan and records their decision in a trusted terminal. Enter the credential at the hidden prompt.

```sh
q owner-decision --objective-id quality-gate --owner "Your Name" --interactive
```

After approval, run the authorized tests and write the measurements and artifact checksums to `metrics/cycle1.json` within the workspace. Then run the cycle and render the report.

```sh
q run-cycle --objective-id quality-gate --live --metrics-file metrics/cycle1.json
q report --objective-id quality-gate --type final-completion-report
```

The [controlled runtime walkthrough](docs/getting-started.md#controlled-runtime-verification) includes a measurement producer and two reproducible cycles. [Synthetic demonstrations](examples/README.md) cover software quality, data quality, and AI output evaluation.

## Compatibility

| Runtime | Installation and discovery | Runtime verification |
| --- | --- | --- |
| **Standalone Python CLI** | Verified on Linux with Python 3.10–3.12 in CI | Two measured cycles completed under an isolated test credential. |
| **Google Antigravity** | Installer parity and generated hook command verified on Linux | Fresh-session invocation and live hook delivery unverified. |
| **OpenAI Codex** | Installer parity and app server skill discovery verified | Model turn blocked by authentication. Personal Owner approval and both cycles in the runtime remain unverified. |
| **Anthropic Claude Code** | Installer parity and generated hook command verified on Linux | Live discovery, invocation, and hook delivery unverified. |

See the [compatibility guide](docs/compatibility.md) for the scope of each check.

## Verification

The implementation baseline `6fec2d7` passed **59 tests** locally and the GitHub Actions matrix on **Python 3.10, 3.11, and 3.12**. Skill validation, 32-file installation parity, and local ZIP packaging passed. [CI results](https://github.com/a36zz/qualityboard-ai/actions/runs/50536894606)

In the controlled CLI run, the single calculator test failed in cycle 1 (**0%**, finding opened) and passed after a code correction in cycle 2 (**100%**, finding verified resolved). The runner logs matched their recorded SHA-256 digests, the objective completed, and the audit chain verified. The credential was provisioned for the test. The Owner-led walkthrough in a signed-in agent runtime remains unverified.

## Security and operating limits

- **Approval and host isolation.** The Owner authorizes execution through a credential pinned by the host. Protect the installed engine, hook configuration, and SQLite state with OS access controls. Processes with unrestricted write access can alter local state and the audit chain.
- **Evidence integrity.** Checksums verify the bytes read by the engine. Trust in measured values depends on the telemetry producer and how the artifacts support those values.
- **Tool policy.** Optional hooks apply to events the host delivers. Validate host routing and permissions before relying on them. Input screening and secret redaction cover recognized patterns.
- **Scheduling.** A scheduler or operator must launch each cycle. Generated systemd units for 36, 48, and 72 hours passed static validation. Live background scheduling and Windows task registration remain unverified.

Read the [security architecture](docs/security.md), [scheduling guide](docs/scheduling.md), and [V1.0.0 release notes](docs/release-notes-v1.0.0.md).

## Author and license

QualityBoard AI is authored and owned by **[Ahmed Alansari](https://github.com/a36zz)**.

The project is source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE). Commercial use outside the license permissions requires prior written authorization from Ahmed Alansari under a separate agreement. [Commercial licensing](COMMERCIAL-LICENSING.md) · [Copyright notice](COPYRIGHT.md)
