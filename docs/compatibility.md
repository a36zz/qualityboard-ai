# Platform Compatibility Matrix

QualityBoard AI implements the open **Agent Skills Specification** (`https://agentskills.io/specification`) using a single canonical package (`skills/qualityboard-ai/`).

## 1. Platform Discovery and Execution Verification Matrix

| Platform / Runtime | Discovery Path | Metadata & Format | Installer Deployment | Live Subagent Delegation | Live Skill Discovery & Invocation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Google Antigravity** | `.agents/skills/qualityboard-ai/` (project) / `~/.gemini/config/skills/qualityboard-ai/` (user) | Standard `SKILL.md` + `references/` | **PASSED** (`install.py` verified copy & spec check) | **PASSED** (4 isolated `self` subagents verified in `/tmp` sandbox) | **NOT TESTED** in fresh session (mid-session remote VM provider snapshot returned `skill not found`) |
| **OpenAI Codex** | `.agents/skills/qualityboard-ai/` (project) / `~/.agents/skills/qualityboard-ai/` (user) | Standard `SKILL.md` + `agents/openai.yaml` | **PASSED** (`install.py` deployment & `openai.yaml` syntax verified) | **NOT TESTED** | **NOT TESTED** (`codex` CLI unavailable in VM) |
| **Anthropic Claude Code** | `.claude/skills/qualityboard-ai/` (project) / `~/.claude/skills/qualityboard-ai/` (user) | Standard `SKILL.md` + `references/` | **PASSED** (`install.py` deployment & `SKILL.md` spec verified) | **NOT TESTED** | **NOT TESTED** (`claude` CLI unavailable in VM) |
| **Standalone Python CLI** | Direct CLI (`scripts/qualityboard_cli.py`) | Pure Python `>= 3.10` stdlib | **PASSED** | Simulated fallback (`execution_mode=simulated_independent`, disclosed) | **PASSED** (full `pytest` suite & 3 synthetic demos) |

## 2. Verification Honesty Policy

Per QualityBoard AI engineering standards:

- **Spec & Structure Compliance** (`SKILL.md` frontmatter, directory name match, description limits, relative references, `agents/openai.yaml` syntax, and installer placement into `.agents/skills/` and `.claude/skills/`) is tested automatically via `validate_skill.py` and `pytest`.
- **Live Runtime Discovery & Execution** is marked `PASSED` **only** where actual runtime execution was observed:
  - In the remote Antigravity VM, four parallel isolated subagents (`CEO`, `CQO`, `CTO`, `CRO`) genuinely executed `assess-role --execution-mode subagent` and produced a verified Board Meeting and intact SHA-256 audit chain.
  - Because the remote VM mounts skills at session launch, newly installed `.agents/skills/qualityboard-ai` files were not picked up mid-conversation by `lookup_skill`; therefore fresh-session Antigravity auto-discovery remains **`NOT TESTED`**.
  - Because `codex` and `claude` CLIs are not present in the build VM, live OpenAI Codex and Anthropic Claude Code runtime tests remain **`NOT TESTED`**.

## 3. Host Environment Requirements

- Python `>= 3.10` (`sqlite3`, `json`, `pathlib`, `hashlib`, `zipfile` — standard library only).
- Zero additional paid APIs, external LLM keys, or proprietary orchestration frameworks required.
- Multilingual support (English, Modern Standard Arabic, Gulf Arabic dialects, mixed Arabic-English, informal Arabic) combines the host agent's language understanding with deterministic normalization in `scripts/multilingual.py`.
