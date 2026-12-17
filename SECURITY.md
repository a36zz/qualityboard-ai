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

- **Mandatory Owner Approval Gates:** Execution is blocked unless an explicit, version-matched `APPROVED` record exists in persistent storage. Silence, timeouts, or rejected/amended plans never permit execution.
- **Default Non-Destructive Mode:** Supports `--read-only` assessment and `--dry-run` simulation modes without mutating external files or systems.
- **Least-Privilege Execution:** Prohibits external network requests, irreversible filesystem actions, commercial transactions, repository visibility changes, or unapproved publishing.
- **Path Confinement and Sanitization:** Canonicalizes paths with `Path.resolve()`, blocks path traversal (`..`), prevents symlink escapes outside authorized workspaces, and validates report/project identifiers.
- **Prompt Injection Safeguards:** Scans untrusted intake objectives, artifact metadata, and external text inputs for common instruction-override patterns, delimiter spoofing, shell-injection markers, and credential-exfiltration phrasing; quarantines flagged inputs for explicit Owner review.
- **Sensitive Data Redaction:** Redacts common credential/token/secret patterns (`Bearer`, `sk-...`, `ghp_...`, `AKIA...`, private key blocks, password assignments) from persisted audit logs, reports, and terminal output.
- **Atomic Execution Locking:** Prevents concurrent duplicate PDCA cycle runs using PID/timestamp lock files with stale-lock recovery.
- **Append-Only Audit Logging:** Records every governance transition, validation failure, approval decision, and emergency stop in SQLite with structured metadata.

See [docs/security.md](docs/security.md) for the complete security architecture and threat model.
