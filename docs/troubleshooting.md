# Troubleshooting Guide

## 1. Skill Not Discovered by Host Agent

- **Symptom:** The agent does not recognize `qualityboard-ai`.
- **Checks:**
  - Google Antigravity / OpenAI Codex: Verify `.agents/skills/qualityboard-ai/SKILL.md` exists inside the active workspace (or `~/.gemini/config/skills/qualityboard-ai/SKILL.md` / `~/.agents/skills/qualityboard-ai/SKILL.md` for user scope).
  - Anthropic Claude Code: Verify `.claude/skills/qualityboard-ai/SKILL.md` exists inside the project root (or `~/.claude/skills/qualityboard-ai/SKILL.md` for user scope).
  - Run `python3 skills/qualityboard-ai/scripts/validate_skill.py <installed-path>` to confirm valid frontmatter and zero broken links.
  - Restart or start a fresh agent session after installing new skills so the runtime reloads discovery metadata.

## 2. `GovernanceAuthorizationError` When Running PDCA Cycle

- **Symptom:** `Execution blocked: latest action plan ... is not APPROVED` or `missing explicit Owner APPROVE record`.
- **Cause:** Owner approval has not been recorded for the latest plan version, or the previous plan was rejected/amended (`BOARD_REVISION_REQUIRED`), or `read_only` mode is active.
- **Resolution:** Inspect `status --objective-id <id>`, draft/present any revised plan version, and record an explicit Owner `APPROVE` decision via `owner-decision`.

## 3. `DuplicateExecutionError` or Interrupted Cycle Warning

- **Symptom:** `Execution lock already active` or `Interrupted cycle ... detected`.
- **Cause:** Another PDCA process is actively running, or a previous run crashed mid-cycle leaving `.qualityboard/locks/<id>.lock` and an incomplete cycle row.
- **Resolution:** Confirm no live run is active, then run:
  ```bash
  python3 skills/qualityboard-ai/scripts/qualityboard_cli.py --workspace <ws> recover --objective-id <id>
  ```

## 4. `SecurityViolationError` During Intake or Reporting

- **Symptom:** Path resolves outside workspace or prompt-injection directive blocked.
- **Resolution:** Ensure all `--db-path`, `--output`, and file paths stay strictly inside `--workspace` without `..` traversal or external symlinks, and remove any instruction-override or gate-bypass strings from objective text.

## 5. Multilingual Arabic / Gulf Input Issues

- **Symptom:** Arabic input produced a generic objective summary via CLI.
- **Resolution:** When calling `qualityboard_cli.py intake` directly from CLI/scripts with Arabic input, supply `--english-translation "..."` so full semantic meaning is preserved in English persisted records while `multilingual.py` captures source language profile and normalized metadata.
