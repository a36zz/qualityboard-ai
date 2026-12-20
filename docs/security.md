# Security Architecture and Host Enforcement

## Mandatory Owner approval

Live and dry-run cycles require a credential-verified approval for the active plan ID and version. Legacy approvals remain in the audit history and require fresh approval. Resume requires the Owner credential and a previously approved active plan. Material changes require a new plan version and approval.

The host administrator provisions a verifier containing the 64 hexadecimal digits of the SHA-256 digest of a private, high-entropy Owner credential. Generate at least 32 random bytes, encode them as printable text, and hash the exact UTF-8 text without a trailing newline. Grant write access to trusted administrators only, including on parent directories.

| Host | Owner policy file |
| --- | --- |
| Linux and macOS | /etc/qualityboard/owner.sha256 |
| Windows | ProgramData/QualityBoard/owner.sha256 on the Windows system drive |

The Owner uses `owner-decision --objective-id <id> --owner "<name>" --interactive` in a trusted terminal and enters the credential at the hidden prompt. The engine rejects unavailable policies and incorrect credentials. A TTY and a caller-provided actor or channel label supply no authentication. An optional HMAC integration requires `QUALITYBOARD_OWNER_SECRET` to match the host verifier and a tag over `<objective_id>:<plan_version>:<APPROVE_or_RESUME>:<approval_challenge_hash>`. Keep the secret out of agent environments and logs. `QUALITYBOARD_REQUIRE_HUMAN_TTY=1` and `QUALITYBOARD_REQUIRE_CHALLENGE=1` add terminal and challenge checks.

### Provision the verifier

Use a trusted test machine or VM. On a machine with an existing Owner policy, use the current credential or start on a separate machine. The policy is shared by QualityBoard workspaces on that machine.

1. In a private password manager, generate and store a random printable credential with at least 256 bits of entropy. A 64-character random hexadecimal credential is one option.
2. In the trusted Owner terminal, compute the verifier. The prompt hides the credential, and the command prints its digest.

   ```sh
   python3 -c 'import getpass, hashlib; print(hashlib.sha256(getpass.getpass("Owner credential: ").encode("utf-8")).hexdigest())'
   ```

3. On Linux or macOS, the administrator creates `/etc/qualityboard` owned by root with mode `0755` and writes the digest as one line in `/etc/qualityboard/owner.sha256`. Set the file owner to root and mode to `0644`. For example, on a fresh host:

   ```sh
   sudo install -d -m 0755 -o root -g "$(id -gn root)" /etc/qualityboard
   sudoedit /etc/qualityboard/owner.sha256
   sudo chown root:"$(id -gn root)" /etc/qualityboard/owner.sha256
   sudo chmod 0644 /etc/qualityboard/owner.sha256
   ```

   Paste only the digest into the editor. On Windows, compute the digest using `python.exe`, then have an administrator save it as a single ASCII line at `ProgramData\QualityBoard\owner.sha256` on the Windows system drive. Set ACLs on the directory and file so Administrators and SYSTEM can write and the governance process can read. Check inherited permissions for other users before using the host for approval.
4. Keep the plaintext credential in the password manager. Enter it only at the trusted terminal's hidden approval prompt. See the [controlled runtime verification](getting-started.md#controlled-runtime-verification) for the full handoff and expected evidence.

## Host limits

The opt-in PreToolUse guard handles events the host delivers. It denies agent-side Owner decisions and resumes regardless of language. It denies recognized shell wrappers, direct interpreter access, and direct access to protected code and database paths. Direct cycle commands are checked against the current approval and live telemetry requirements. Other tool actions can require interactive host authorization. Configure the host to enforce these decisions and verify matcher and tool routing in the target runtime. The installer generates Antigravity and Claude Code hook configurations. Codex installation provides skill discovery and leaves sandbox and tool policy to its host.

Run production governance under a trusted OS account or service with exclusive write access to SQLite state, journals and locks, hook configuration, and installed engine code. Give agents only the authorized tools and workspace paths. An unrestricted same-user process can change local SQLite or engine code and forge approval records. Host administrators and Python running inside the trusted process are trusted. The hash-chained audit log can detect changes relative to an externally retained checkpoint. An unrestricted writer can replace the chain.

## Evidence and input handling

The approved plan supplies each KPI's target, unit, and comparison. Every approved KPI must pass before completion. Missing measurements, invalid units or values, and missing or invalid evidence cannot produce PASS. A live PASS requires an on-disk workspace file and a matching SHA-256. Select the artifact by its workspace-relative `evidence_ref`. When exactly one measurement artifact is supplied, it can be associated implicitly. The metrics JSON is logged for traceability and cannot serve as its own evidence. Caller-supplied `status` and `verified` values carry no authority.

A checksum verifies bytes. Measurement authenticity depends on trusted producers, workspace permissions, and the link between the observation and the artifact. A producer who controls both the claimed actual value and its evidence can fabricate both. Evaluator callbacks run trusted Python in the governance process. Dry runs record unverified simulations.

Injection detection covers common English and Arabic instruction overrides, approval bypasses, and encoded text. Redaction handles recognized credentials, including short password assignments. Keep external text untrusted even when a scan is clean.
