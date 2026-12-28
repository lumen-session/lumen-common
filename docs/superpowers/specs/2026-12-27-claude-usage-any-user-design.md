# Claude usage for any user (approved 2026-12-27, approach A)

## Intent
Every user with their own Claude Code sees their own usage in their taskbar, without editing files by hand.

## Rules
- The taskbar's usage island being on is the consent: Lumen then registers `lumen-claude-usage` as that user's
  Claude Code status line, at session start and when the island is switched on.
- Only for a user who has Claude Code (`$CLAUDE_CONFIG_DIR`, else `~/.claude`, exists).
- Another status line is never touched. Nothing else in `settings.json` changes. A file that can't be read as a JSON
  object is left as it is.
- The command needs no file argument: each user writes `${XDG_STATE_HOME:-~/.local/state}/lumen/claude-usage`.
  With the argument it works as before (root's current setup).

## Approaches
- **A, automatic (picked):** nothing to do for the user; Lumen writes into another program's settings.
- **B, only the settings switch:** explicit, but whoever already has the island on never learns of the step.
- **C, `/etc/claude-code` for the whole computer:** replaces every user's own status line.

## Not covered
A `claude` run as root inside a user's desktop is root's, not the user's.
