# dv — v0.89.0

Minor release. `dv:orca-setup` makes plain-process setup the standard for a repo with a setup
script, records how a prompt at shell start can swallow the setup command Orca types, and tests
a plain-setup repo by plain setup's own result and log.

Why: Orca runs a repo's `scripts.setup` by typing a command that starts with `bash` into an
interactive shell in a "Setup" tab. On 2026-12-05 UTC, in a review-stack worktree on hal,
oh-my-zsh's update prompt ("Would you like to update? [Y/n]") took the first character, `b`, as
its answer; zsh then ran `ash …` and failed with "command not found", so setup never ran and the
worktree had no `.venv`. The Setup tab's tail showed it. The prompt appears only when an update
is due, so the failure comes and goes. `dv:director-mode`'s plain-setup start already runs setup
as a plain process with no terminal; David approved making it the standard on 2026-12-05 UTC.

## Changed

- **`dv:orca-setup`, new Step 3b, "Make setup a plain process (the standard)".** A repo whose
  `orca.yaml` has a `scripts.setup` adds a line that starts `Worktree setup: plain process` to its
  `AGENTS.md` or `CLAUDE.md`. The step gives the line's form as `plain_setup.py gate` reads it,
  the `orca.yaml` shape `plain_setup.py` reads (one `scripts.setup` block scalar and nothing else),
  the environment setup runs with, what it saves (`dv-setup/attempt-<n>.log` and
  `dv-setup/result.json` in the worktree's git directory), and what it doesn't cover: a worktree
  made in the Orca app or with `orca worktree create` without `--setup skip`, and a Director's 2a
  supervised start, still run setup in Orca's Setup tab.
- **`dv:orca-setup`, Step 4.** A plain-setup repo's test creates the worktree with
  `--setup skip`, runs `plain_setup.py run --worktree <path> --timeout 240`, and is judged by the
  `SETUP:` line, `result.json` (`ok` true, `scriptSha256` not null, `note` null) and the attempt
  log, plus `plain_setup.py gate` on the PR branch's line; `SETUP: ok (nothing to run: …)` fails
  the test. A repo that doesn't opt in keeps the Setup-tab reading. Each `git status --short`
  check in Step 4 now names the test worktree (`git -C "<worktreePath>"`).
- **`dv:orca-setup`, Gotchas.** A prompt at shell start can swallow the setup command: how to see
  it (the Setup tab's tail) and the two fixes, turning the prompt off in the shell config
  (oh-my-zsh: `zstyle ':omz:update' mode reminder`) and plain-process setup.
- **`dv:orca-setup`, Step 3's "Process" bullet and template comment.** Plain setup gets the
  calling session's `PATH`, not an interactive shell's, so the script sets `PATH` for each tool it
  needs from a directory the interactive shell adds.
- **`dv:orca-setup`'s description** names plain-process setup and the shell-start prompt.
- **`README.md`, `plugin.json` and every skill's `metadata.version`**, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`, read `0.89.0`.

Not changed: `dv:director-mode` and `plain_setup.py`, and the text of every other skill (their
version lines are the only change).

Numbering: 0.89.0 is the next minor after 0.88.0, the highest dv version on main.
