# Security Controls and Governance Safeguards

QualityBoard AI implements defense-in-depth controls across host-level hooks (where supported), Python state enforcement, and fail-closed data handling.

## 1. Threat Mitigations

| Control | Enforcement Mechanism | Behavior on Violation & Known Scope |
| :--- | :--- | :--- |
| **Owner Approval Gate** | Host-pinned credential and exact plan ID/version | Execution and resume require credential verification. Use a trusted operator terminal. |
| **Host PreToolUse Guard** | [Antigravity](../assets/hooks/antigravity-hooks.json) and [Claude Code](../assets/hooks/claude-settings-hooks.json) | Applies to events the host delivers. Denies agent approval, recognized wrappers, direct Python, and writes to recognized governance paths. The host enforces permissions. |
| **Prompt-Injection Defense** | `scan_prompt_injection()` with NFKC/invisible-bidi normalization, decoded Base64 scanning, HTML-comment/role-prefix checks, & `wrap_untrusted_data()` data sandboxing | Blocks high-severity payloads (`SecurityViolationError`); logs medium risks to CRO register and sandboxes external strings. |
| **Sensitive Data Redaction** | `redact_sensitive_text()` covering Anthropic (`sk-ant-`), OpenAI (`sk-`), Google (`AIza`, `ya29.`), GitHub (`ghp_`, `github_pat_`), AWS, Slack, JWT, Bearer, URI credentials, PEM keys | Replaces credentials with typed redaction tags prior to DB storage and reporting. |
| **Workspace Path Confinement** | `resolve_safe_path()` with ancestor symlink checks and relative path containment | Blocks traversal & symlink escapes (`SecurityViolationError`). |
| **Audit & English Persistence** | Hash-chained SQLite `audit_log`, atomic `ExecutionLock`, `find_arabic_script_issues()` | Detects tamper breaks and prevents duplicate execution or non-English artifact leaks. |

## 2. Prohibited Actions Without Explicit Authorization

Agent runtimes using this skill must **never**:

- Self-approve plans using AI executive names or autonomous channels.
- Modify `.qualityboard/qualityboard.db` directly via `sqlite3` or shell bypasses.
- Send external emails, webhooks, HTTP requests, or commercial transactions.
- Modify files outside the workspace root or alter Git repository visibility / `main`.
- Auto-register scheduled OS background tasks without Owner confirmation.
- Report `PASS`, `COMPLETED`, or `VERIFIED` without verified on-disk SHA-256 evidence.


The administrator pins the SHA-256 digest of a high-entropy Owner credential in `/etc/qualityboard/owner.sha256` on Linux/macOS or `ProgramData/QualityBoard/owner.sha256` on the Windows system drive. The Owner enters their credential from a trusted terminal. Keep SQLite, installed code, and the hook configuration outside unrestricted agent writes. Same-user processes with unrestricted filesystem access can forge accessible records and code. Skill discovery does not enforce host tool policy.

Checksums verify the evidence bytes. Trust the measurement producer and evaluator, and confirm that each artifact supports the actual value used in the approved comparison.
