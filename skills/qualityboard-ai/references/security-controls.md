# Security Controls and Governance Safeguards

QualityBoard AI implements defense-in-depth controls across prompt-level rules and deterministic Python enforcement in `scripts/security.py`.

## 1. Threat Mitigations

| Control | Enforcement Mechanism | Behavior on Violation |
| :--- | :--- | :--- |
| **Owner Approval Gate** | Version-matched `APPROVE` check in `storage.py` & `governance.py` | Raises `GovernanceAuthorizationError`; blocks execution |
| **Least-Privilege & Non-Destructive Default** | `read_only` & `dry_run` flags; no network calls; no auto-scheduling | Blocks `DO` execution in read-only; simulates safely in dry-run |
| **Workspace Path Confinement** | `resolve_safe_path()` using `Path.resolve()` + relative containment + symlink ancestor check | Raises `SecurityViolationError` on traversal or outside symlinks |
| **Input & Slug Validation** | Strict regex slug checks (`^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$`), null-byte removal | Raises `InputValidationError` |
| **Prompt-Injection Defense** | `scan_prompt_injection()` scans for gate-bypass, role-spoofing, and destructive shell strings | Blocks high-severity payloads (`SecurityViolationError`); sanitizes & logs medium risks to CRO register |
| **Sensitive Data Redaction** | `redact_sensitive_text()` masks API keys, GitHub tokens, AWS keys, Bearer tokens, private keys, and password assignments | Replaces secret values with `[REDACTED_SECRET]` before DB/report writes |
| **Duplicate Execution Prevention** | Atomic `O_CREAT | O_EXCL` file lock in `.qualityboard/locks/<id>.lock` with PID + TTL metadata | Raises `DuplicateExecutionError` on concurrent execution |
| **Tamper-Evident Audit Log** | Sequential SHA-256 hash chain across `audit_log` rows (`verify_audit_chain()`) | Reports cryptographic chain mismatch if logs are altered |
| **English-Only Persistence Check** | `find_arabic_script_issues()` validates stored state and rendered reports | Rejects any non-English script leakage into persisted deliverables |

## 2. Prohibited Actions Without Explicit Authorization

Agent runtimes using this skill must **never**:

- Send external emails, webhooks, HTTP requests, or API writes.
- Modify files outside the designated workspace root.
- Execute commercial transactions or publish artifacts/releases publicly.
- Push to or merge into `main`, or alter repository visibility.
- Auto-register Windows Task Scheduler jobs, `cron` entries, or background daemons.
- Claim success or passing metrics without verified persisted evidence.
