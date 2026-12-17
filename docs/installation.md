# Installation Guide

QualityBoard AI maintains a single canonical package at `skills/qualityboard-ai/` and provides automated installers for:

- **Google Antigravity** (`.agents/skills/qualityboard-ai` in project, or `~/.gemini/config/skills/qualityboard-ai` user-wide)
- **OpenAI Codex** (`.agents/skills/qualityboard-ai` in project, or `~/.agents/skills/qualityboard-ai` user-wide)
- **Anthropic Claude Code** (`.claude/skills/qualityboard-ai` in project, or `~/.claude/skills/qualityboard-ai` user-wide)

## Prerequisites

- Python `>= 3.10` (only the standard library is required).
- Git (optional, for cloning the repository).

## 1. Automated Installation (Recommended)

Clone the repository, then run the cross-platform installer targeting your project workspace or user configuration.

### Linux / macOS (`install.sh` or `install.py`)

```bash
# Install for all three platforms into a target project workspace
./installers/install.sh --platform all --scope project --target /path/to/your/project

# Or install for a specific platform into user home configuration
python3 installers/install.py --platform antigravity --scope user
python3 installers/install.py --platform codex --scope user
python3 installers/install.py --platform claude --scope user
```

### Windows PowerShell (`install.ps1`)

```powershell
# Install for all platforms into your target project (copy mode is default)
.\installers\install.ps1 -Platform all -Scope project -Target C:\path\to\your\project

# Install user-wide for Claude Code
.\installers\install.ps1 -Platform claude -Scope user
```

### Installer Options

| Flag | Values | Default | Purpose |
| :--- | :--- | :--- | :--- |
| `--platform` | `antigravity`, `codex`, `claude`, `all` | `all` | Target agent platform(s) |
| `--scope` | `project`, `user` | `project` | Project directory vs. user home directory |
| `--target` | `<directory>` | `.` | Target workspace when `--scope=project` |
| `--mode` | `copy`, `symlink` | `copy` | Copy files (cross-OS safe) or create directory symlink |
| `--verify` / `--no-verify` | flag | `--verify` | Validate installed `SKILL.md` against Agent Skills spec |
| `--uninstall` | flag | `false` | Remove installed skill copy or symlink |

## 2. Manual Installation

Copy `skills/qualityboard-ai/` into your platform's discovery path:

- **Google Antigravity (Project):** `<project>/.agents/skills/qualityboard-ai/` (or declare `"entries": [{"path": "skills"}]` in `.agents/skills.json`)
- **OpenAI Codex (Project):** `<project>/.agents/skills/qualityboard-ai/`
- **Anthropic Claude Code (Project):** `<project>/.claude/skills/qualityboard-ai/`

## 3. Post-Install Verification

Validate any installed location using the bundled validator:

```bash
python3 skills/qualityboard-ai/scripts/validate_skill.py /path/to/installed/qualityboard-ai --json
```
