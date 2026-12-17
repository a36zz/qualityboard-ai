# Security Architecture and Host Enforcement

## Mandatory Owner approval

Live and dry-run cycles require a credential-verified approval for the active plan ID and version. Legacy approvals remain in the audit history and require fresh approval. Resume requires the Owner credential and a previously approved active plan. Material changes require a new plan version and approval.

The host administrator provisions a verifier containing the 64 hexadecimal digits of the SHA-256 digest of a private, high-entropy Owner credential. Generate at least 32 random bytes, encode them as printable text, and hash the exact UTF-8 text without a trailing newline. Grant write access to trusted administrators only, including on parent directories.

| Host | Owner policy file |
| --- | --- |
| Linux and macOS | /etc/qualityboard/owner.sha256 |
| Windows | ProgramData/QualityBoard/owner.sha256 on the Windows system drive |

The Owner uses `owner-decision --objective-id <id> --owner "<name>" --interactive` in a trusted terminal and enters the credential at the hidden prompt. The engine rejects unavailable policies and incorrect credentials. A TTY and a caller-provided actor or channel label supply no authentication. An optional HMAC integration requires `QUALITYBOARD_OWNER_SECRET` to match the host verifier and a tag over `<objective_id>:<plan_version>:<APPROVE_or_RESUME>:<approval_challenge_hash>`. Keep the secret out of agent environments and logs. `QUALITYBOARD_REQUIRE_HUMAN_TTY=1` and `QUALITYBOARD_REQUIRE_CHALLENGE=1` add terminal and challenge checks.

## Host limits

The opt-in PreToolUse guard handles events the host delivers. It denies agent-side Owner decisions and resumes regardless of language. It denies recognized shell wrappers, direct interpreter access, and direct access to protected code and database paths. Direct cycle commands are checked against the current approval and live telemetry requirements. Other tool actions can require interactive host authorization. Configure the host to enforce these decisions and verify matcher and tool routing in the target runtime. The installer generates Antigravity and Claude Code hook configurations. Codex installation provides skill discovery and leaves sandbox and tool policy to its host.

Run production governance under a trusted OS account or service with exclusive write access to SQLite state, journals and locks, hook configuration, and installed engine code. Give agents only the authorized tools and workspace paths. An unrestricted same-user process can change local SQLite or engine code and forge approval records. Host administrators and Python running inside the trusted process are trusted. The hash-chained audit log can detect changes relative to an externally retained checkpoint. An unrestricted writer can replace the chain.

## Evidence and input handling

The approved plan supplies each KPI's target, unit, and comparison. Every approved KPI must pass before completion. Missing measurements, invalid units or values, and missing or invalid evidence cannot produce PASS. A live PASS requires an on-disk workspace file and a matching SHA-256. Select the artifact by its workspace-relative `evidence_ref`. When exactly one measurement artifact is supplied, it can be associated implicitly. The metrics JSON is logged for traceability and cannot serve as its own evidence. Caller-supplied `status` and `verified` values carry no authority.

A checksum verifies bytes. Measurement authenticity depends on trusted producers, workspace permissions, and the link between the observation and the artifact. A producer who controls both the claimed actual value and its evidence can fabricate both. Evaluator callbacks run trusted Python in the governance process. Dry runs record unverified simulations.

Injection detection covers common English and Arabic instruction overrides, approval bypasses, and encoded text. Redaction handles recognized credentials, including short password assignments. Keep external text untrusted even when a scan is clean.
