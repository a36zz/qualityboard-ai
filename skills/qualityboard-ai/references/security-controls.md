# Security Controls and Governance Safeguards

QualityBoard AI implements defense-in-depth controls across host-level hooks (where supported), Python state enforcement, and fail-closed data handling.

## 1. Threat Mitigations

| Control | Enforcement Mechanism | Behavior on Violation & Known Scope |
| :--- | :--- | :--- |
| **Owner Approval Gate** | Non-AI actor/channel check, `QUALITYBOARD_OWNER_SECRET` HMAC/secret verification, interactive TTY check, plus optional `PreToolUse` hooks (`scripts/pretool_guard.py`) | Raises `GovernanceAuthorizationError` or returns hook `deny`/`ask`. *Limitation:* Same-UID local shell processes outside hooks require OS user separation or `QUALITYBOARD_OWNER_SECRET` for hard enforcement. |
| **Host PreToolUse Guard** | [Antigravity Hooks Template](../assets/hooks/antigravity-hooks.json) & [Claude Hooks Template](../assets/hooks/claude-settings-hooks.json) | Deterministically blocks pre-approval `run-cycle`, raw `sqlite3` DB tampering, and AI self-approval in supported hosts. *Note:* OpenAI Codex lacks `hooks.json` support. |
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
