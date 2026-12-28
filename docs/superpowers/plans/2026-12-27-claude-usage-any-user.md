# Claude usage for any user: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Each user's Claude Code feeds their own usage island with no manual setup.

**Architecture:** `lumen-claude-usage` learns a default file and `--setup`. The shelf runs `--setup` when it reads an
enabled `<usage>` without a command of its own, which covers session start, reconfigure (the settings switch) and
`--config-file`.

**Tech Stack:** Python 3 standard library, C/GLib, bash tests.

**Spec:** `../specs/2026-12-27-claude-usage-any-user-design.md`

## Global Constraints
- Nothing is committed unless the user asks; `lumen-common` already has uncommitted work that must stay as it is.
- Paths below are from `/home/madkoding/src/lumen`.

## Review Focus
- `settings.json` broken or not an object: left byte for byte.
- `settings.json` a symlink (dotfiles): the link stays, its target changes.
- Our status line pointing to an install that is gone: it is replaced.
- No `lumen-claude-usage` in `PATH`: the shelf works as before, without an error dialog.
- No Claude Code: no `~/.claude` is created.

---

### Task 1: the tool (`lumen-session/components/lumen-common`)

**Files:** Modify `src/lumen-claude-usage`; test `tests/usage/run.sh`.

**Interfaces — produces:**
- `lumen-claude-usage [FILE]`: FILE defaults to `${XDG_STATE_HOME:-$HOME/.local/state}/lumen/claude-usage`
  (a relative `XDG_STATE_HOME` is ignored); its directory is made.
- `lumen-claude-usage --setup`: exit 0, prints nothing. Writes
  `"statusLine": {"type": "command", "command": <shlex-quoted absolute path of the script>}`.

- [ ] **Step 1: Failing tests** in `tests/usage/run.sh`, each with its own `HOME` under `$WORK`:
  no `.claude` → none is made; empty `.claude` → `settings.json` (mode 600) has the command; other keys and the
  mode are kept; another `statusLine` → byte for byte; broken JSON and `[]` → byte for byte; symlink → still a
  link, target updated; `statusLine` naming `/gone/lumen-claude-usage /x` → replaced; running twice → same file;
  `CLAUDE_CONFIG_DIR` is honoured; no FILE argument → the default file is written.
- [ ] **Step 2:** `tests/usage/run.sh` → the new cases are `not ok`.
- [ ] **Step 3:** Implement `setup() -> None`. "Ours and gone" means the first word of the command has that
  basename and is neither an existing file nor found in `PATH`. Write through `os.path.realpath`, temp + `os.replace`.
- [ ] **Step 4:** `tests/usage/run.sh` → all `ok`.

### Task 2: the shelf (`worktrees/lumen-wm-wlroots018`, what the running session is built from)

**Files:** Modify `openbox/config.c` (`parse_shelf_usage`), `doc/shelf.md`; test `tests/shelf/usage.sh`.

**Interfaces — consumes:** `lumen-claude-usage --setup`.

- [ ] **Step 1: Failing test:** a fake `lumen-claude-usage` first in `PATH` that appends `$*` to `$WORK/setup`;
  after start, `grep -qx -- --setup "$WORK/setup"` → `ok "the island being on sets Claude Code up"`.
- [ ] **Step 2:** build, `tests/shelf/usage.sh $PREFIX` → that case is `not ok`.
- [ ] **Step 3:** When the command is the default one,
  `g_spawn_command_line_async("lumen-claude-usage --setup", NULL)`.
- [ ] **Step 4:** rebuild, run again → all `ok`. In `doc/shelf.md` replace the manual instructions with the rules.

### Task 3: the words in Settings (`lumen-session/components/lumen-settings`)

**Files:** Modify `src/lumen_pages_wm.py.in`, `po/*.po`.

- [ ] **Step 1:** The hint of "Claude usage" becomes `Connects your Claude Code by itself, if it has no status line`
  (and its translations).
- [ ] **Step 2:** `msgfmt --check -o /dev/null po/*.po` for each file → no errors.

### Task 4: on this computer

- [ ] **Step 1:** Build and install into `/opt/lumen-wayland-prueba` (needs sudo; back up `bin/lumen-wm` and
  `bin/lumen-claude-usage` first, as the earlier `.antes-*` copies). It takes effect at the next session start.
