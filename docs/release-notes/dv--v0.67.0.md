# dv — v0.67.0

Minor release. `dv:director-mode` can launch a ticket's Manager on a chosen model and effort under
the Head of Skills' model-selection pilot (his item 120), records the choice, keeps it for a
successor session, and `dv:manager-mode` checks the running session against it. Every other launch
is unchanged: no `--model` and no `--effort`, and Manager Mode expects Opus at high effort. The
other fourteen skills have no changes; their version moves to `0.67.0` only because the suite is
released as one plugin.

Numbering: 0.67.0 follows 0.58.0 (skills PR 141, merged). The Director assigned it; 0.59.0 to
0.66.0 are not used.

Why: the Director's launch procedure forbade `--model` and `--effort`, so a cheaper launch that
fits a ticket with settled scope and verifiable acceptance could not happen, and Manager Mode
warned whenever a session was not Opus at high effort.

## Changed

- **`dv:director-mode`, "Open a worktree on request", step 2.** The "Pass no `--model`, `--effort`,
  `--setup` or `--branch`" line keeps its rule and names one exception, a pilot setting. A new
  "Pilot setting" bullet: when the Director selects a model and effort for a ticket's Manager, it
  adds `--model <id> --effort <level>` to the 2a `worker-start` line or the 2b `worktree create`
  line, puts a one-line reason in the kickoff prompt, and posts the same fields as a ticket
  comment, read back with `list_comments`. The Director decides eligibility; the skill sets no
  threshold, and with no setting selected the default path runs.
- **`dv:director-mode`, step 2c (new), "Successor launch".** For a ticket whose worktree exists and
  whose earlier Manager session has ended, the Director launches a successor with
  `orca agent launch --agent claude --worktree "path:<worktree>" --surface chat --prompt "$PROMPT" --json`,
  after checking that no session is live in the worktree. It adds `--model` and `--effort` from
  the latest pilot comment written by the Director or David, and passes neither when there is
  none. The launch outcome's `kind` must be `structured`. A lost reply is retried with
  `--retry-launch`, never as a fresh launch.
- **`dv:director-mode`, steps 3 and 4.** The kickoff prompt gets a bracketed
  `- Pilot setting (item 120): model <id>, effort <level>. Reason: <one line>.` line, kept only
  with a pilot setting. The reply names the setting and whether its comment was posted and read
  back, and covers a 2c launch.
- **`dv:manager-mode`, "Expected setting".** When the kickoff prompt carries that pilot line, the
  expected setting is its model and effort instead of Opus at high. The session says in one line
  that they match, or shows a warning line and sends the Director a highlight naming the requested
  and the actual setting. With no pilot line, the text and warning are as before. The Codex
  paragraph says the same check applies. "Highlights" lists the mismatch.
- **README.** The plugin table reads `0.67.0`. The `dv:director-mode` and `dv:manager-mode` entries
  describe the pilot setting.

## Not in this release

- The `orca agent launch` reply shape is unverified: its help names `outcome.kind` and
  `receipt.detail` but not where the reply nests them, so step 2c reuses 2b's
  `result.launch.outcome.kind` and tells the Director to read them where the reply puts them.
- A successor kickoff otherwise reuses step 3's prompt unchanged, with no line saying the earlier
  session ended.
- Any test of who wrote a pilot comment beyond "the Director or David".
