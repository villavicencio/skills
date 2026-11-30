# dv — v0.71.0

Minor release. `dv:director-mode`'s ordinary start (step 2b) gains a plain-setup start for a repo
that opts in with one line in its `AGENTS.md` or `CLAUDE.md`. The Director checks every input
first, then creates the ticket's worktree with Orca's setup skipped, runs the repo's own setup
script there as a plain process (no terminal, no model), saves the result, and starts the Manager
chat only once setup passed, so Orca leaves no Setup tab. Only the skills repo opts in. Only
`dv:director-mode` changes; the other fifteen skills have no behaviour changes, and their version
moves to `0.71.0` only because the suite is released as one plugin (with the `VERSION` in
`head_wait.py`, `head_request_check.py` and `owner_start_check.py`).

Numbering: 0.71.0 follows 0.70.0, the highest dv version on main when this branch was cut.

Why: each Skills start left a Setup tab in Orca, which cluttered David's sidebar and, as an open
terminal in the worktree, fails the Director's one-session check before cleanup. David approved a
Skills-only pilot on 2026-11-29. VIL-1325.

## Added

- **`dv:director-mode`, step 2b, "2b's plain-setup start".** Taken when the repo has a line that
  starts `Worktree setup: plain process` (after any list marker) and the start probe printed
  `START: 2b`, or 2b runs in a failed 2a's place. Every other repo runs 2b's block exactly as
  before; a `START: 2a` start is unchanged.
  - Nothing is created until every check that changes nothing has passed: the pilot setting is
    settled and read back first, then one shell call writes the kickoff prompt to a file and runs
    `plain_setup.py start`, which checks the prompt (not empty, no NUL), the name, the ticket id,
    the pilot flags, the main checkout and its gate, and the Orca CLI before its first Orca call.
  - Then `orca worktree create ... --linear-issue VIL-N --setup skip --json` with no agent, the
    setup, and only on `SETUP: ok` `orca agent launch --agent claude --worktree path:<path>
    --surface chat ...` (pilot flags on the launch), read at `result.outcome`.
  - The default shell Orca opens in the new worktree is closed (`orca terminal close --terminal
    <handle> --tab`) only when (a) setup passed and the launch is a `structured` chat, (b) the
    handle is the one this run's `worktree create` reply named, differs from the chat's handle
    and tab, and is the only terminal `orca terminal list` shows there, and (c) the close reply
    names it with `ptyKilled` true. Otherwise it stays open and the `SHELL:` line says which guard
    failed. A closed shell is recorded as opened then closed. On Orca 1.4.277 the create reply
    names no terminal, so (b) never holds and the shell stays open.
  - The last line starts `START:` (`started`, `PARTLY STARTED`, `NOT STARTED`). On a setup that
    did not pass, no Manager starts and the worktree stays. The Director reports what the script
    printed (the result's and the log's paths and the log's last lines when an attempt was saved;
    for `SETUP: NOT RUN`, that nothing ran and no log or result exists, with the cause to fix
    first). The retry, on David's word, is `plain_setup.py resume`: it checks the inputs, the
    gate, the worktree's ticket link and repo, and that `orca agent list` shows no agent there,
    then reruns setup in the same worktree and launches only on `SETUP: ok`. It creates no
    worktree. After a lost launch reply, `resume --retry-launch <operationId>` relaunches without
    setup. An owner-approved start's receipt and a Head's reply say `Partly started` for a
    worktree left behind, never "nothing started"; `NOT STARTED` is `Refused`.
- **`plugins/dv/skills/director-mode/scripts/plain_setup.py`.**
  - `gate --repo <main checkout>` prints a first line that starts `PLAIN SETUP: on` only when
    every `Worktree setup:` line in the repo's `AGENTS.md` and `CLAUDE.md` says `plain process`.
  - `start` and `resume` as above. They give setup at most 300 s and each Orca call 45 s.
  - `run --worktree <path>` (also each attempt inside `start` and `resume`) takes `scripts.setup`
    from the worktree's `orca.yaml` (a `|` or `|-` block; any other form is `NOT RUN`, never
    guessed), writes it after Orca's own two runner lines (`#!/usr/bin/env bash`, `set -e`), and
    runs it under bash in the worktree with no input. Its environment is the caller's, less the
    variables whose names start `ORCA_AGENT_SESSION` or `ORCA_STRUCTURED_SESSION`, plus the seven
    Orca sets for setup: `ORCA_ROOT_PATH`, `ORCA_WORKTREE_PATH`, `ORCA_WORKSPACE_NAME`,
    `CONDUCTOR_ROOT_PATH`, `CONDUCTOR_WORKSPACE_PATH`, `CONDUCTOR_WORKSPACE_NAME` and
    `GHOSTX_ROOT_PATH` (Orca sets no other `GHOSTX_` variable). Default 540 s. On timeout it sends
    SIGTERM to the setup's process group, waits 3 s, then sends SIGKILL to the group whether or
    not its leader has exited.
  - Each attempt's log and the latest `result.json` go to `<the worktree's git dir>/dv-setup/`,
    which git doesn't track and removing the worktree deletes. A failure after the log opens (a
    runner it can't write, bash that can't start) still saves `result.json` with a note naming
    the cause. First line `SETUP: ok`, `SETUP: FAILED <why>` or `SETUP: NOT RUN <why>` (nothing
    ran, no log or result written); exit 0, 1 or 2. After a failed attempt it also prints a
    `rerun setup only:` command, which is not the Director's retry.
  - Tests: `tooling/evals/test_plain_setup.py` (stdlib, throwaway git repos and a fake `orca`),
    run by `validate` with the other `tooling/evals/test_*.py`.
- **This repo opts in:** `AGENTS.md` gains the `Worktree setup: plain process` line.

## Changed

- **`orca.yaml`:** `uv venv` takes `--allow-existing`, so a rerun after a setup that failed once
  `.venv` existed reuses it; uv 0.13 refuses an existing `.venv` without it. A fresh worktree runs
  as before.
- **`dv:director-mode`:** step 2's "Pass no `--setup`" bullet names the plain-setup start's
  `--setup skip`, and its pilot bullet names the `plain_setup.py start` line; step 4's reply adds
  the gate's, `SETUP:`, `SHELL:` and `START:` lines; check 4 under "End a finished worktree
  session" names the default shell the plain-setup start leaves open beside the Setup terminal as
  a terminal that fails the check.

## Known limit

Orca 1.4.277 opens its ordinary default shell in a worktree created without an agent:
`orca worktree create --help` says "By default this creates the worktree and its first
terminal", and no flag or setting it offers skips that terminal (`orca repo set` sets only
worktree visibility and a browser profile). With `--agent`, Orca opens no terminal, but the
plain-setup start must create the worktree before its agent so setup can finish first. The guarded
close above can't act on 1.4.277, whose `worktree create` reply names no terminal. So the Setup
tab is gone and one default shell takes its place; like the Setup terminal, that shell fails
check 4 under "End a finished worktree session" until it is closed.
