# dv — v0.71.0

Minor release. `dv:director-mode`'s ordinary start (step 2b) gains a plain-setup start for a repo
that opts in with one line in its `AGENTS.md` or `CLAUDE.md`: the Director creates the ticket's
worktree with Orca's setup skipped, runs the repo's own setup script there as a plain process (no
terminal, no model), saves the result, and starts the Manager chat only once setup passed, so Orca
leaves no Setup tab. Only the skills repo opts in. Only `dv:director-mode` changes; the other
fifteen skills have no behaviour changes, and their version moves to `0.71.0` only because the
suite is released as one plugin (with the `VERSION` in `head_wait.py`, `head_request_check.py`
and `owner_start_check.py`).

Numbering: 0.71.0 follows 0.70.0, the highest dv version on main when this branch was cut.

Why: each Skills start left a Setup tab in Orca, which cluttered David's sidebar and, as an open
terminal in the worktree, fails the Director's one-session check before cleanup. David approved a
Skills-only pilot on 2026-11-29. VIL-1325.

## Added

- **`dv:director-mode`, step 2b, "2b's plain-setup start".** Taken when the repo has a line that
  starts `Worktree setup: plain process` (after any list marker) and the start probe printed
  `START: 2b`. Every other repo runs 2b's block exactly as before; a `START: 2a` start is
  unchanged.
  1. `orca worktree create ... --linear-issue VIL-N --setup skip --json`, with no agent.
  2. One shell call: build the kickoff prompt, run
     `python3 -I <skill>/scripts/plain_setup.py run --worktree <path>`, and only when it passes,
     `orca agent launch --agent claude --worktree path:<path> --surface chat --prompt ... --json`
     (pilot flags go on this line). Its outcome is read from `result.outcome.kind`, where
     `orca agent launch` puts it.
  - On a setup that did not pass, no Manager starts and the worktree stays. The Director reports
    the setup's first line, the saved result and log and the retry: on David's word, check
    `orca agent list --worktree path:<path>` lists no agent, then run the same block again. It
    reruns setup in the same worktree and creates none. An owner-approved start's receipt and a
    Head's reply say `Partly started` for it, and for a launch that failed after setup, never
    "nothing started".
- **`plugins/dv/skills/director-mode/scripts/plain_setup.py`.**
  - `gate --repo <main checkout>` prints `PLAIN SETUP: on` only when every `Worktree setup:` line
    in the repo's `AGENTS.md` and `CLAUDE.md` says `plain process`.
  - `run --worktree <path>` takes `scripts.setup` from the worktree's `orca.yaml` (a `|` or `|-`
    block; any other form is `NOT RUN`, never guessed), writes it after Orca's own two runner lines
    (`#!/usr/bin/env bash`, `set -e`), and runs it under bash in the worktree with no input,
    `ORCA_ROOT_PATH`, `ORCA_WORKTREE_PATH` and `ORCA_WORKSPACE_NAME` set (and Orca's
    `CONDUCTOR_`/`GHOSTX_` copies), without the caller's variables whose names start
    `ORCA_AGENT_SESSION` or `ORCA_STRUCTURED_SESSION`, for at most 540 s, stopping the whole
    process group on timeout. Each attempt's log and the latest
    `result.json` go to `<the worktree's git dir>/dv-setup/`, which git doesn't track and removing
    the worktree deletes. First line `SETUP: ok`, `SETUP: FAILED <why>` or `SETUP: NOT RUN <why>`;
    exit 0, 1 or 2. After a failure it also prints a `rerun setup only:` command, which is not
    the Director's retry (that reruns the whole set-up-then-launch block).
  - Tests: `tooling/evals/test_plain_setup.py` (stdlib, throwaway git repos), run by `validate`
    with the other `tooling/evals/test_*.py`.
- **This repo opts in:** `AGENTS.md` gains the `Worktree setup: plain process` line.

## Changed

- **`orca.yaml`:** `uv venv` takes `--allow-existing`, so a rerun after a setup that failed once
  `.venv` existed reuses it; uv 0.13 refuses an existing `.venv` without it. A fresh worktree runs
  as before.
- **`dv:director-mode`:** step 2's "Pass no `--setup`" bullet names the plain-setup start's
  `--setup skip`; step 4's reply adds the gate's and the setup's first lines, the result's path
  and the default shell; check 4 under "End a finished worktree session" names that default shell
  beside the Setup terminal as a terminal that fails the check.

## Known limit

Orca 1.4.277 still opens its ordinary default shell in a worktree created without an agent:
`orca worktree create --help` says "By default this creates the worktree and its first
terminal", and no flag or setting it offers skips that terminal (`orca repo set` sets only
worktree visibility and a browser profile). With `--agent`, Orca opens no terminal, but the
plain-setup start must create the worktree before its agent so setup can finish first. So the
Setup tab is gone and one default shell takes its place; like the Setup terminal, that shell
fails check 4 under "End a finished worktree session" until it is closed.
