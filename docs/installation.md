# Installation Guide

Install QualityBoard AI from the single canonical package in `skills/qualityboard-ai/` to preserve identical governance scripts, schemas, and controls across supported platforms.

---

## 1. Prerequisites

- Python **3.10+** (verified on Python 3.12 with standard library `sqlite3`; no external `pip` packages or paid third-party APIs required)
- Write permissions to target `.agents/skills/` (Antigravity / Codex) or `.claude/skills/` (Claude Code)

---

## 2. Canonical Package Validation

Always verify specification compliance, `agents/openai.yaml` structure, and manifest integrity before installing:

```bash
python3 skills/qualityboard-ai/scripts/validate_skill.py
```

---

## 3. Automated Installation (Project or User Scope)

### Linux / macOS (`install.sh` or `install.py`)

```bash
# Install into the current project workspace (.agents/skills/ & .claude/skills/)
python3 installers/install.py --platform all --scope project --target /path/to/workspace

# Install with optional PreToolUse host guard hooks (.agents/hooks.json & .claude/settings.json)
python3 installers/install.py --platform all --scope project --target /path/to/workspace --install-hooks

# Symlink canonical copy during active development
bash installers/install.sh --platform antigravity --scope project --target /path/to/workspace --mode symlink

# Verify existing installation SHA-256 parity without modifying files
python3 installers/install.py --platform all --scope project --target /path/to/workspace --verify-only

# Clean uninstall
python3 installers/install.py --platform all --scope project --target /path/to/workspace --uninstall
```

### Windows PowerShell (`install.ps1`)

```powershell
# Project install with post-install verification
.\installers\install.ps1 -Platform all -Scope project -Target .

# Include opt-in PreToolUse host hooks
.\installers\install.ps1 -Platform all -Scope project -Target . -InstallHooks

# Verify SHA-256 file parity only
.\installers\install.ps1 -Platform all -Scope project -Target . -VerifyOnly
```

---

## 4. Platform Hook Deployment Notes

- **Google Antigravity & Anthropic Claude Code:** Passing `--install-hooks` safely merges a `PreToolUse` rule calling `scripts/pretool_guard.py` into `.agents/hooks.json` or `.claude/settings.json` without overwriting existing hooks.
- **OpenAI Codex:** Uses `.agents/skills/qualityboard-ai/` (including `agents/openai.yaml`), and currently does not implement `hooks.json`; configure `QUALITYBOARD_OWNER_SECRET` for secret-verified Owner sign-off.
