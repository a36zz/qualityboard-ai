# Security Architecture & Host-Level Enforcement Boundaries

QualityBoard AI implements defense-in-depth across host-level hook guards (where supported by the host runtime), deterministic Python state-machine enforcement, SQLite integrity, and input/secret hardening.

---

## 1. Threat Model & Implemented Controls

| Security Domain | Mechanism | Module / Artifact |
| :--- | :--- | :--- |
| **Owner Approval Gate** | Rejects AI/agent impersonation (`CEO`, `CQO`, `CTO`, `CRO`, `AI`, `AGENT`, `SUBAGENT`, etc.) and blocked autonomous channels; enforces `QUALITYBOARD_OWNER_SECRET` (secret or HMAC tag match), `QUALITYBOARD_REQUIRE_HUMAN_TTY=1` interactive TTY gate, and cryptographic `approval_challenge` token when enabled | `governance.py`, `security.py` |
| **Host-Level PreToolUse Hooks** | Opt-in deterministic hook script inspecting shell tool payloads (`PreToolUse`) to block pre-approval `run-cycle`, live runs lacking `--metrics-file`, AI self-approval, and raw `sqlite3` tampering against `.qualityboard/qualityboard.db` | `scripts/pretool_guard.py`, `assets/hooks/antigravity-hooks.json`, `assets/hooks/claude-settings-hooks.json` |
| **Measurement Integrity** | Removes all stubbed KPI auto-PASS logic; live cycles require `--metrics-file` or `kpi_evaluator` with workspace-confined SHA-256 checksums; `--dry-run` is permanently tagged `SIMULATED_DRY_RUN` (`verified=False`) | `governance.py`, `reports.py` |
| **Prompt-Injection Defense** | `scan_prompt_injection()` with NFKC compatibility normalization + zero-width/bidi control character stripping, Base64 decoded payload scanning, HTML-comment/system-role spoofing detection, synonym coverage, and `wrap_untrusted_data()` checksummed delimiter sandboxing | `security.py`, `governance.py` |
| **Sensitive Data Redaction** | Redacts Anthropic (`sk-ant-...`), OpenAI (`sk-...`), Google (`AIza...`, `ya29...`), GitHub (`ghp_/gho_/github_pat_...`), AWS (`AKIA/ASIA`), Slack (`xox...`), JWTs, Bearer tokens, URL basic-auth passwords, PEM private keys, and `password=/api_key=/secret=` assignments | `security.py`, `storage.py`, `reports.py` |
| **Path Confinement** | `resolve_safe_path()` checks `Path.resolve()`, ancestor symlinks, and strict containment inside `workspace_root` | `security.py` |
| **Concurrency & Tamper Audit** | `O_CREAT \| O_EXCL` `.lock` files (`ExecutionLock`) with PID/TTL metadata; sequential SHA-256 hash-chained `audit_log` verified by `verify_audit_chain()` | `security.py`, `storage.py` |

---

## 2. Optional Cryptographic Owner Verification

To strengthen approval isolation beyond workspace state checks, configure an environment secret held outside agent instructions:

```bash
export QUALITYBOARD_OWNER_SECRET="your-private-owner-passphrase"
# Optional strict interactive terminal & challenge checks:
export QUALITYBOARD_REQUIRE_HUMAN_TTY=1
export QUALITYBOARD_REQUIRE_CHALLENGE=1
```

When `QUALITYBOARD_OWNER_SECRET` is set, `owner-decision --decision APPROVE` requires either `--owner-secret <secret>` or an HMAC-SHA256 tag over `<objective_id>:<plan_version>:APPROVE` computed via `scripts.security.compute_hmac_tag()`.

---

## 3. Honest Disclosure: Host Enforcement Limitations

QualityBoard AI documents all trust boundaries transparently:

1. **Antigravity & Claude Code (`PreToolUse` Hooks):** When `--install-hooks` deploys `.agents/hooks.json` or `.claude/settings.json`, the host runtime evaluates `scripts/pretool_guard.py` before shell tool execution. However, if a user configures project hooks locally in Antigravity/Claude Code without organization-level policy enforcement, disabling or editing hook JSON files or running direct commands manually outside the agent remains under OS user permissions.
2. **OpenAI Codex:** Codex uses `.agents/skills/` for skill discovery and does **not** support `hooks.json` `PreToolUse` interception. In Codex or plain shells, approval enforcement relies on `governance.py` state checks plus OS user isolation or `QUALITYBOARD_OWNER_SECRET`.
3. **Same-UID Local Shell Access:** Any process running as the exact same OS user without container/VM sandboxing can theoretically access local workspace files directly on disk. Hard cryptographic enforcement against a malicious local process running as the same UID requires running QualityBoard storage under an isolated service user or requiring out-of-band HMAC signatures validated via `QUALITYBOARD_OWNER_SECRET`.
4. **Never-Committed Secret Hygiene:** `.gitignore` ignores `.qualityboard/`, `runtime_state/`, `*.db`, `*.lock`, and test scratch outputs so runtime artifacts and private state never enter Git history.
