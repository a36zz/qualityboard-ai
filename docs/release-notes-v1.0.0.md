# QualityBoard AI v1.0.0 Release Notes (Candidate — Pending Owner Review)

- **Version:** `1.0.0`
- **Branch:** `development/v1.0.0` (PR `#1`, pending independent re-audit and Owner approval)
- **Author & Owner:** Ahmed Alansari
- **Classification:** Source-Available AI Engineering Project (PolyForm Noncommercial License 1.0.0)

---

## Overview

QualityBoard AI v1.0.0 delivers a canonical cross-platform Agent Skills package (`skills/qualityboard-ai/`) and pure Python stdlib governance runtime enabling four specialized AI executives (**CEO**, **CQO**, **CTO**, **CRO**) to evaluate objectives, debate in structured board meetings, gate execution behind explicit human Owner approval, and execute evidence-verified PDCA continuous improvement loops.

---

## Key Capabilities & Audit Remediation Highlights

1. **Empirical Measurement Enforcement (No Stubbed PASS Defaults):**
   - Removed synthetic default KPI auto-PASS stubs; real execution requires `--live --metrics-file <json>` or a verified Python evaluator producing workspace-confined SHA-256 artifact checksums.
   - Dry-run runs permanently record `SIMULATED_DRY_RUN` (`verified=False`) and never advance objectives to `COMPLETED`.
2. **Strengthened Human Owner Gate & Host Guards:**
   - Rejects AI actor/channel self-approvals, requires unambiguous confirmation phrases (flagging hedged or unclear phrases for clarification), and supports `QUALITYBOARD_OWNER_SECRET` (secret or HMAC-SHA256) plus `QUALITYBOARD_REQUIRE_HUMAN_TTY=1` interactive confirmation.
   - Adds opt-in `PreToolUse` hook script ([pretool_guard.py](../skills/qualityboard-ai/scripts/pretool_guard.py)) and Antigravity / Claude hook templates (`--install-hooks`).
3. **Verified Quality Finding Closure & Complete Historical Lineage:**
   - `OPEN` quality findings transition to `VERIFIED_RESOLVED` exclusively when a non-dry-run cycle passes the corresponding KPI with verified SHA-256 evidence.
   - `final-completion-report` preserves all historical assessments across cycle versions (`v1`, `v2`, ...), all board meetings, all plan versions, all Owner decisions, open/resolved findings, and full evidence verification ledgers.
4. **Hardened Security & Multilingual Normalization:**
   - Expanded secret redaction (Anthropic, OpenAI, Google, GitHub, AWS, Slack, JWT, Bearer, URI credentials, PEM keys).
   - Multi-layer prompt-injection defense (NFKC + zero-width/bidi stripping, decoded Base64 payload scanning, HTML comments, role-prefix spoofing, and `wrap_untrusted_data` delimiter sandboxing).
   - Full English normalization across all CLI/engine fields supporting English, MSA, Gulf Arabic, and mixed input while keeping committed files 100% English.
5. **Exact Multi-Day Scheduling & Strict Packaging:**
   - Preserves multi-day custom intervals (`48h`, `72h`, `36h`, `12h`) across plans, scheduler generators (`cron`, Windows Task Scheduler, `systemd` timers), and `--enforce-custom-hours` drift checks.
   - Hardened `validate_skill.py` (`agents/openai.yaml` structural parsing + canonical manifest check) and `install.py` (`--verify-only` byte-for-byte SHA-256 parity).

---

## Verification Summary & Limitations

- Verified with `validate_skill.py`, 40 automated `pytest` tests (`tests/`), all 3 synthetic demos (`examples/`), and an isolated controlled bug-remediation E2E workflow (`/tmp/qa_e2e_verify`) using 4 isolated `self` subagents (`CEO`, `CQO`, `CTO`, `CRO`).
- Live Codex CLI, Claude Code CLI, and fresh Antigravity desktop auto-discovery remain `NOT TESTED` on this host (`codex`, `claude`, `agy`, and `crontab` are not installed; mid-session remote `list_skills` does not dynamically reload).
