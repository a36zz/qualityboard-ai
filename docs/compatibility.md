# Cross-Platform Compatibility Matrix & Verification Evidence

QualityBoard AI maintains **one canonical implementation** inside `skills/qualityboard-ai/` supporting Agent Skills discovery across Google Antigravity, OpenAI Codex, and Anthropic Claude Code.

---

## 1. Verified Compatibility Status

| Platform | Discovery Paths | Metadata & Hook Assets | Spec & SHA-256 Parity | Subagent Isolation | Live Host CLI Discovery / Runtime |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Google Antigravity** | `.agents/skills/qualityboard-ai/` (project) / `~/.agents/skills/qualityboard-ai/` (user) | `SKILL.md`, `references/`, opt-in `.agents/hooks.json` (`pretool_guard.py`) | **PASSED** (`32` files SHA-256 matched) | **PASSED** (4 isolated `self` subagents recorded `mode=subagent` in `/tmp/qa_e2e_verify`) | **FAILED** mid-session remote `list_skills` (`skill not found`, provider snapshot loaded at boot); fresh desktop restart **NOT TESTED** |
| **OpenAI Codex** | `.agents/skills/qualityboard-ai/` (project) / `~/.agents/skills/qualityboard-ai/` (user) | `SKILL.md` + `agents/openai.yaml` (`interface` + `policy` validated) | **PASSED** (`validate_skill.py` + `openai.yaml` structural checks) | **NOT TESTED** | **NOT TESTED** (`codex` CLI binary not installed on VM) |
| **Anthropic Claude Code** | `.claude/skills/qualityboard-ai/` (project) / `~/.claude/skills/qualityboard-ai/` (user) | `SKILL.md`, `references/`, opt-in `.claude/settings.json` (`PreToolUse`) | **PASSED** (`32` files SHA-256 matched + hook JSON tested) | **NOT TESTED** | **NOT TESTED** (`claude` CLI binary not installed on VM) |
| **Standalone Python CLI** | `skills/qualityboard-ai/scripts/qualityboard_cli.py` | Pure Python `>= 3.10` stdlib (`sqlite3`) | **PASSED** (`validate_skill.py` + 39 pytest items) | Simulated fallback (`limitation_disclosed=True`) | **PASSED** (3 demos + controlled calculator E2E lifecycle verified) |

---

## 2. Host Enforcement Capability Differences

- **Antigravity & Claude Code (`--install-hooks`):** Support deterministic `PreToolUse` command guards via [pretool_guard.py](../skills/qualityboard-ai/scripts/pretool_guard.py), intercepting pre-approval `run-cycle`, missing `--metrics-file` live runs, AI actor impersonation, and direct `sqlite3` database tampering when hooks are active.
- **OpenAI Codex:** Does **not** expose workspace `hooks.json` `PreToolUse` hooks; relies on `governance.py` state enforcement, `QUALITYBOARD_OWNER_SECRET`, or OS user separation.

---

## 3. Honesty Policy Notice

Platform runtime compatibility with OpenAI Codex CLI, Anthropic Claude Code CLI, and fresh Antigravity desktop auto-discovery is explicitly **not** claimed until runtime discovery and invocation are executed directly inside those host tools.
