# Security Policy

**Project:** QualityBoard AI  
**Owner:** Ahmed Alansari  
**Repository:** https://github.com/a36zz/qualityboard-ai

---

## 1. Supported Versions

| Version | Security Support Status | Notes |
| :--- | :--- | :--- |
| `development/v1.0.0` (Pre-release) | Active Development | Pending Owner review and v1.0.0 approval |
| Prior initial scaffolding (`3f7c3c7`) | Unsupported | Placeholder repository scaffolding only |

## 2. Reporting a Vulnerability

**Do not report undisclosed security vulnerabilities in public GitHub Issues, Discussions, or Pull Requests.**

To report a suspected vulnerability privately:

1. Use GitHub's private vulnerability reporting feature (**Security -> Advisories -> Report a vulnerability**) on:  
   https://github.com/a36zz/qualityboard-ai/security/advisories
2. If private advisories are unavailable for your account, open a minimal issue asking the repository Owner (`@a36zz`) for a private coordination channel **without** disclosing exploit details, payloads, or sensitive reproduction artifacts.

Please include in a private advisory:

- Affected component (`SKILL.md`, `scripts/*.py`, `installers/*`, or documentation/configuration).
- Reproduction steps, inputs, and expected vs. actual security control behavior.
- Potential impact (e.g., path traversal, prompt-injection bypass, unauthorized execution bypass, secret leakage, or lock bypass).

## 3. Built-In Security Architecture

QualityBoard AI enforces defense-in-depth safeguards across both agent instructions and deterministic Python scripts:

- **Mandatory Owner Approval Gates:** Execution is blocked unless a credential-verified Owner decision matches the active plan ID and version. Silence, timeouts, or rejected/amended plans never permit execution.
- **Local Assessment and Simulation:** Supports `--read-only` assessment and `--dry-run` simulation modes. Both can write local governance records.
- **Host Access Controls:** Use trusted OS accounts, restricted tool permissions, and protected state. The host enforces restrictions on external commands and filesystem access.
- **Path Confinement and Sanitization:** Canonicalizes paths with `Path.resolve()`, blocks path traversal (`..`), prevents symlink escapes outside authorized workspaces, and validates report/project identifiers.
- **Prompt Injection Safeguards:** Scans untrusted intake objectives, artifact metadata, and external text inputs for common instruction-override patterns, delimiter spoofing, shell-injection markers, and credential-exfiltration phrasing. Scanning covers recognized patterns and supports rejection or review of flagged inputs.
- **Sensitive Data Redaction:** Redacts common credential/token/secret patterns (`Bearer`, `sk-...`, `ghp_...`, `AKIA...`, private key blocks, password assignments) from persisted audit logs, reports, and terminal output.
- **Atomic Execution Locking:** Prevents concurrent duplicate PDCA cycle runs using PID/timestamp lock files with stale-lock recovery.
- **Hash-Chained Audit Logging:** Records governance events in SQLite with structured metadata. Protect the database and retain a trusted checkpoint for independent verification.

See [docs/security.md](docs/security.md) for the complete security architecture and threat model.
