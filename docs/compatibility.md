# Compatibility and verification

QualityBoard AI uses one canonical package at `skills/qualityboard-ai/`. The table records the scope of checks for implementation baseline [`6fec2d7`](https://github.com/a36zz/qualityboard-ai/commit/6fec2d7ffbe8489a8961c8fa9d93f7d2aa893b4d).

| Platform | Project discovery path | Verified | Open verification |
| --- | --- | --- | --- |
| **Standalone Python CLI** | `skills/qualityboard-ai/scripts/qualityboard_cli.py` | Linux CI on Python 3.10–3.12. Controlled approval and two measured PDCA cycles with an isolated test credential. | Personal Owner approval in a model-driven host session. |
| **Google Antigravity** | `.agents/skills/qualityboard-ai/` | Installed package parity and direct execution of the generated hook command on Linux. | Fresh-session discovery and invocation, isolated role runs on this baseline, and live hook delivery. |
| **OpenAI Codex** | `.agents/skills/qualityboard-ai/` | Installed package parity, metadata validation, and discovery through the app server. | The model turn returned HTTP 401. End-to-end invocation, personal Owner approval, and two measured cycles in the host remain open. |
| **Anthropic Claude Code** | `.claude/skills/qualityboard-ai/` | Installed package parity and direct execution of the generated hook command on Linux. | Live discovery, invocation, isolated role runs, and hook delivery. |

Cross-platform installation checks compared 32 files per installed package with the canonical package. The hook checks passed payloads directly to the installed command. Verify event routing and enforcement inside the target host before relying on hooks. [Installation guide](installation.md) · [Security architecture](security.md)

## Reproducible evidence

- The baseline passed 59 automated tests locally. GitHub Actions passed the Python 3.10, 3.11, and 3.12 matrix, including specification validation, installer parity, and ZIP packaging. [CI run](https://github.com/a36zz/qualityboard-ai/actions/runs/50536894606)
- The controlled CLI run exercised four simulated-independent roles, plan v1, and a verifier at the production policy path in an isolated Linux namespace. A fixture credential authorized the plan. One actual unit test failed in the first cycle and passed after a calculator code correction in the second. The finding resolved, both log digests matched, and the audit chain verified. [Owner walkthrough](getting-started.md#controlled-beta-verification)
- Generated systemd service and timer units for 36-, 48-, and 72-hour intervals passed static validation. Windows task XML and interval calculations have automated coverage. Live Windows registration and background task execution remain unverified. [Scheduling guide](scheduling.md)

Public beta acceptance awaits a signed-in runtime walkthrough with personal Owner approval and two measured cycles.
