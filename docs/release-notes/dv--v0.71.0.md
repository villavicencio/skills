# dv — v0.71.0

Minor release. `dv:director-mode`'s ordinary start (step 2b) gains a plain-setup start for a repo
that opts in with one line in its `AGENTS.md` or `CLAUDE.md`. The Director checks every input
first, then creates the ticket's worktree with Orca's setup skipped, runs the repo's own setup
script there as a plain process (no terminal, no model), saves the result, and starts the Manager
chat only once setup passed, so Orca leaves no Setup tab; the default shell Orca opens instead is
closed under guards. Only the skills repo opts in. Only `dv:director-mode` changes; the other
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
  `START: 2b`, or 2b runs in a failed 2a's place. Every other repo runs 2b's block exactly as
  before; a `START: 2a` start is unchanged.
  - Nothing is created until every check that changes nothing has passed: the pilot setting is
    settled and read back first, then one shell call writes the kickoff prompt to a file and runs
    `plain_setup.py start`, which checks the name, the ticket id, the pilot flags, the prompt (not
    empty, no NUL), the Orca CLI, the main checkout and its gate before its first Orca call, and
    reads `git worktree list --porcelain` there (`NOT STARTED snapshot: …` when it can't), so a
    failed create reports as left behind only a worktree that is new since then, and a create
    reply's path must be a new worktree of this main checkout under the name asked for (otherwise
    the start touches nothing there and ends `PARTLY STARTED`).
  - Then `orca worktree create ... --linear-issue VIL-N --setup skip --json` with no agent, the
    default shell's handle recorded, the setup, and only on `SETUP: ok` `orca agent launch
    --agent claude --worktree path:<path> --surface chat ...` (pilot flags on the launch), read
    at `result.outcome`.
  - **The default shell (Director decision Q4).** Every terminal list is read whole, by the same
    test as `terminals()` in the skill ("Release a supervised Manager chat"); any other list can't
    be read. Right after the create, before setup, a whole list must show exactly one terminal,
    whose `worktreePath` is the new worktree: its handle is recorded (an empty list is read again,
    up to three reads 1 s apart). After `SETUP: ok` and a `structured` launch with a session, a
    whole list must show only that handle, with the new worktree as its `worktreePath`, and
    neither the handle nor its listed `tabId` may be an identifier the run created or received
    (the create's worktree id or instance id; the launch's session id, handle, tab or operation
    id), so the close can't end the Manager; then `orca terminal close --terminal <handle> --json`
    without `--tab`, whose reply must show `ptyKilled` true for it, and a whole re-list must show
    no terminal in the worktree. The `SHELL:` line says `closed`, `left open: <why>` (before the
    close was sent) or `close not confirmed: <why>` (after it, an unforeseen failure after it
    included), and the output prints both lists, the close reply and
    the re-list. A closed shell is recorded as opened, then closed. `resume` makes no create, so it
    records no shell and leaves the shell open.
  - Every path `start` and `resume` take ends with exactly one `START:` line (`started`, `PARTLY
    STARTED`, `NOT STARTED`), as the tests check for each: bad or missing arguments (`--help`
    included), an ok launch reply with no outcome or a `structured` one with no session (`PARTLY
    STARTED`, session unknown), exceptions in the checks, after the create was sent, in setup,
    during the launch and in the shell step, a create reply with no worktree, and a create, a
    launch and a setup with no reply or end in time, and a SIGTERM, SIGINT or SIGHUP to `start`
    while setup runs. Before every `START:` line but `NOT STARTED` comes exactly one `SHELL:` line
    (a failed or unanswered create that left, or may have left, a worktree, or a failure before
    the launch, gives `left open`: no shell was recorded, so the run closed none). A run that a
    signal ends outside the setup's span (from just before its runner is written until right
    after the wait for it), or a SIGKILL at any time, is the one exception.
  - On a setup that did not pass, no Manager starts and the worktree stays. The Director reports
    what the script printed (the result's and the log's paths and the log's last lines when an
    attempt was saved; for `SETUP: NOT RUN`, that nothing ran and no log or result exists, with the
    cause to fix first). The retry, on David's word, is `plain_setup.py resume`: it checks the
    inputs and finds the worktree's top level, then takes the worktree's lock and holds it to its
    end (`NOT STARTED lock: …` when another start, resume or setup run there holds it), then checks
    the gate, the worktree's ticket link and repo, and that `orca agent list` shows no agent there
    (a list it can read), then reruns setup in the same worktree and launches only on `SETUP: ok`.
    It creates no worktree. After a lost launch reply whose error carried an operation id, `resume
    --retry-launch <operationId>` relaunches without setup. Just before either `resume`, the
    Director reruns step 1's ticket-state check and Ownership lookup, with this worktree (its path,
    its current branch and that branch's PRs) counted as the start's own work and every other
    branch, PR or session, one in this worktree included, as an owner; a failed check runs neither,
    unless it is a ticket-state failure David says yes to in a start he asked for himself, as in
    step 1.
    A `session unknown` start with no
    `relaunch after a lost reply:` line relaunches nothing, and the Director reports what `orca
    agent list` shows for the worktree. An owner-approved start's receipt and a Head's reply say
    `Partly started` for a worktree left behind, never "nothing started"; `NOT STARTED` is
    `Refused`. A `SHELL:` line that is not `closed` goes under `Left to David:` in a `Started` and
    in a `Partly started` receipt, in a Head's reply and in the Director's highlight of it, and in
    step 4's reply; a `Refused` one has none.
- **`plugins/dv/skills/director-mode/scripts/plain_setup.py`.**
  - `gate --repo <main checkout>` prints a first line that starts `PLAIN SETUP: on` only when
    every `Worktree setup:` line in the repo's `AGENTS.md` and `CLAUDE.md` says `plain process`.
  - `start` and `resume` as above. They give setup at most 240 s, each Orca call 30 s and each git
    call 60 s. Setup, its stop, the Orca calls and the 1 s pauses between the first terminal lists
    take under 9 minutes together; the git calls (up to eleven in a start, seven in a resume) are
    outside that bound.
  - `run --worktree <path>` (also each attempt inside `start` and `resume`) takes `scripts.setup`
    from the worktree's `orca.yaml`, read against an allowlist: blank and comment lines, `scripts:`
    at column 0 once, one `setup: |` or `|-` key under it indented with spaces, the script, and
    blank and comment lines to the end. Any other file is `NOT RUN`, never guessed: another key at
    any level, `scripts` or `setup` in any other form or place, a document marker, a byte-order
    mark, a `#!` script, a script line indented less than its first, or a nonblank line whose
    indentation holds a tab or other non-space whitespace. Nothing to run (`SETUP: ok`) is only no
    `orca.yaml` when the worktree's HEAD has none either, a file of blank and comment lines, or an
    empty `setup: |` block, from each of which Orca runs nothing too. It writes the script after
    Orca's own two runner lines (`#!/usr/bin/env bash`, `set -e`), and runs it under bash in the
    worktree with no input. Its environment is the caller's, less every variable that names the
    calling session or terminal: every `ORCA_` variable but the seven an Orca terminal also has with
    the host's values (`ORCA_APP_VERSION`, `ORCA_VERSION`, `ORCA_CLI_BIN_DIR`, `ORCA_CLI_COMMAND`,
    `ORCA_USER_DATA`, `ORCA_USER_DATA_PATH`, `ORCA_CLAUDE_PROFILE_POINTER`), so
    `ORCA_AGENT_SESSION_ID`, `ORCA_TERMINAL_HANDLE`, `ORCA_CHAT_SCRATCH_DIR`, `ORCA_PAIRING_CODE`
    and the rest go, and the calling Claude Code session's own (`CLAUDE_CODE_*`, `CLAUDECODE`,
    `CLAUDE_PID`, `CLAUDE_EFFORT`, `CLAUDE_AGENT_SDK_VERSION`, `AI_AGENT`); plus the seven Orca sets
    for setup: `ORCA_ROOT_PATH`, `ORCA_WORKTREE_PATH`, `ORCA_WORKSPACE_NAME`, `CONDUCTOR_ROOT_PATH`,
    `CONDUCTOR_WORKSPACE_PATH`, `CONDUCTOR_WORKSPACE_NAME` and `GHOSTX_ROOT_PATH` (Orca sets no
    other `GHOSTX_` variable). Default 540 s, which bounds setup only: the up to four git calls
    before it each have their own 60 s timeout, and stopping a setup that timed out takes up to
    13 s more, so a `run` whose setup uses all 540 s fits a 10-minute tool timeout only when its
    git calls and the rest of the run take under 47 s.
    On timeout it sends SIGTERM to the setup's process
    group, waits 3 s, then sends SIGKILL to the group whether or not its leader has exited (a group
    with nothing left to signal is skipped). It stops the group the same way when SIGTERM, SIGINT or
    SIGHUP comes to the script during the wait, or the script fails unforeseen while it waits, while
    it still holds the worktree's lock. That lock has one holder at a time: a `run`, a `start` from
    just after its create to its end, or a `resume` from just after it finds the worktree to its
    end, so two resumes, or a resume and a start, can't both set up or launch there; any of those
    signals from just before the runner write until right after the wait fails the attempt (`SETUP:
    FAILED interrupted by <signal>: …`, or `… after the setup ended`), as does the unforeseen
    failure (`… failed unforeseen while the setup ran: …`). The setup inherits the lock's file, so
    the lock stays held while any setup process still has it open (a background child an exited
    setup left running, or a setup still running after the script was killed); meanwhile a later run
    there is `SETUP: NOT RUN` and a later `resume` is `NOT STARTED lock: …`.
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
  session" names a default shell the plain-setup start left open beside the Setup terminal as a
  terminal that fails the check.

## Known limit

Orca 1.4.277 opens its ordinary default shell in a worktree created without an agent:
`orca worktree create --help` says "By default this creates the worktree and its first
terminal", and no flag or setting it offers skips that terminal (`orca repo set` sets only
worktree visibility and a browser profile). With `--agent`, Orca opens no terminal, but the
plain-setup start must create the worktree before its agent so setup can finish first. So the
shell is opened, then closed under the guards above, never "not opened"; when a guard fails it
stays open and, like the Setup terminal, fails check 4 under "End a finished worktree session"
until it is closed. A `resume` always leaves it open.
