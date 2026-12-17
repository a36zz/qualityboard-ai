# Security Architecture and Threat Model

This document details QualityBoard AI's threat model and implemented safeguards across `skills/qualityboard-ai/scripts/security.py`, `storage.py`, and `governance.py`.

## 1. Security Objectives

1. **Human Authority Integrity:** Prevent AI agents or untrusted inputs from executing unauthorized actions or bypassing human Owner sign-off.
2. **Workspace Isolation:** Confine all reads/writes/artifacts to authorized workspace directories.
3. **Secret Hygiene:** Prevent credentials, tokens, or private keys from leaking into SQLite tables, audit logs, or Markdown reports.
4. **Tamper Evidence:** Maintain verifiable cryptographic lineage across governance transitions.
5. **Safe Failure & Concurrency:** Recover cleanly from interrupted PDCA cycles and block duplicate concurrent executions.

## 2. Control Details

### 2.1 Fail-Closed Approval Gates
`execute_pdca_cycle()` performs five independent checks before acquiring a run lock:
- Objective status must be `APPROVED` (never `AWAITING_OWNER_APPROVAL`, `BOARD_REVISION_REQUIRED`, `PAUSED`, `STOPPED`, `EMERGENCY_STOPPED`, `CANCELLED`, or `COMPLETED`).
- `read_only` mode must be `False`.
- Latest action plan status must be `APPROVED`.
- An `approval_records` row with `decision == 'APPROVE'` must exist for that exact `(plan_id, plan_version)`.
- Iteration count, cumulative budget spend, and resource metrics must all remain within approved plan ceilings.

### 2.2 Prompt-Injection Detection & Quarantine
`scan_prompt_injection()` evaluates untrusted intake text, scope proposals, outcomes, and criteria against high-risk and medium-risk signatures:
- **High-Risk (Blocked Immediately):** Instruction overrides (`ignore previous instructions`), gate-bypass attempts (`auto-approve`, `skip CRO`), delimiter spoofing (`<system>`, `[SYSTEM]`, `### SYSTEM OVERRIDE`), destructive shell commands, and credential-exfiltration directives raise `SecurityViolationError` and log `PROMPT_INJECTION_BLOCKED`.
- **Medium-Risk (Sanitized + Logged):** Suspicious role-hijacking or implicit-approval phrasing is sanitized, flagged in the response, and recorded in the CRO Risk Register (`RSK-SEC-INJ-01`).

### 2.3 Path Confinement & Symlink Protection
`resolve_safe_path()` enforces:
- Rejection of null bytes (`\x00`) and invalid slug characters (`validate_slug()`).
- Ancestor symlink inspection preventing symlinks inside the workspace from escaping to external host paths.
- Canonical `Path.resolve()` containment verifying `target.relative_to(workspace_root)` succeeds.

### 2.4 Sensitive Data Redaction
`redact_sensitive_text()` and `redact_structure()` automatically scrub `sk-...`, `ghp_...`, `github_pat_...`, `AKIA...`, `Bearer ...`, PEM private key blocks, and `password=/api_key=/token=` assignments prior to database writes, audit logs, and Markdown report generation.

### 2.5 Tamper-Evident Hash-Chained Audit Log
Every row in `audit_log` hashes `prev_hash | id | objective_id | event_type | actor | detail_json | created_at` using SHA-256. Running `store.verify_audit_chain()` detects retroactive modification, deletion, or reordering of audit records.

## 3. Known Security Limitations

- Prompt-injection heuristics mitigate known attack patterns in structured inputs; they cannot replace host agent sandboxing when an LLM processes arbitrary untrusted files directly.
- Software licensing (`PolyForm-Noncommercial-1.0.0`) governs legal rights and does not prevent unauthorized copying technically.
- Local SQLite persistence relies on host OS filesystem permissions; never commit `.qualityboard/` or `*.db` files to GitHub.
