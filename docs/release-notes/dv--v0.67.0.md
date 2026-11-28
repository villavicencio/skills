# dv — v0.67.0

Minor release. `dv:director-mode` can launch a ticket's Manager on a chosen model and effort under
the Head of Skills' model-selection pilot (his item 120). A pilot setting applies only once its
ticket comment is posted and read back. If that fails, the Director re-reads the comments and
launches on the default only when the comment is not there or a `none` comment is read back;
otherwise it stops. A successor launch takes the setting from that comment, and `dv:manager-mode`
checks the running session against it. Every other launch is unchanged: no `--model` and no `--effort`, and Manager Mode
expects Opus at high effort. The
other fourteen skills have no changes; their version moves to `0.67.0` only because the suite is
released as one plugin.

Numbering: 0.67.0 follows 0.61.0 (skills PR 137, merged). The Director assigned it; 0.62.0 to
0.66.0 are not used in this release.

Why: the Director's launch procedure forbade `--model` and `--effort`, so a cheaper launch that
fits a ticket with settled scope and verifiable acceptance could not happen, and Manager Mode
warned whenever a session was not Opus at high effort.

## Changed

- **`dv:director-mode`, "Open a worktree on request", step 2.** The "Pass no `--model`, `--effort`,
  `--setup` or `--branch`" line keeps its rule and names one exception, a pilot setting. A new
  "Pilot setting" bullet: when the Director selects a model and effort for a ticket's Manager, it
  first posts the setting as a ticket comment with a one-line reason and reads it back with
  `list_comments`. Only then does it add `--model <id> --effort <level>` to the 2a `worker-start`
  line or the 2b `worktree create` line and put the pilot line in the kickoff prompt. If the
  comment can't be posted or read back, a failed write included, it re-reads the ticket's comments.
  If the pilot comment is not there, it launches on the default (no `--model`, no `--effort`, no
  pilot line). If it is there, or the read can't settle it, it posts a `none` comment, reads that
  back, and launches on the default only once it shows as the latest pilot comment; if it can't,
  it launches nothing, and stops and tells David. It says which happened in its reply, and never
  launches with pilot flags and no record. The
  Director decides eligibility; the skill sets no threshold, and with no setting selected the
  default path runs.
- **`dv:director-mode`, step 2c (new), "Successor launch".** For a ticket whose worktree exists and
  whose earlier Manager session has ended, the Director launches a successor with `orca agent launch` and the step 3 kickoff prompt (step 2c holds the full
  command), after checking that no session is live in the worktree. It stops if it can't read the
  ticket's comments. It adds `--model` and `--effort` from the latest pilot comment written by the Director
  or David (a latest one that reads `none` means no setting), and passes neither when there is
  none. The successor's kickoff prompt has a successor
  line: run `dv:pickup` first, and the worktree, its current branch and the PRs whose head is
  that branch are its own inherited work, read as drafts to check. The launch outcome's `kind` must be `structured`. A lost
  reply is retried with `--retry-launch`, never as a fresh launch. The successor is an ordinary
  session and takes David's close.
- **`dv:director-mode`, steps 3 and 4.** The kickoff prompt gets a bracketed successor line, kept
  only for a 2c launch, and a bracketed
  `- Pilot setting (item 120): model <id>, effort <level>. Reason: <one line>.` line, kept only
  when the setting's comment was read back. The reply names the setting and says whether it ran, the
  launch fell back to the default, or nothing launched because the setting couldn't be neutralized,
  and covers a 2c launch.
- **`dv:manager-mode`, "Expected setting".** When the kickoff prompt carries that pilot line, the
  expected setting is its model and effort instead of Opus at high. The session says in one line
  that they match, or shows a warning line and sends the Director a highlight naming the requested
  and the actual setting. With no pilot line, the text and warning are as before. The Codex
  paragraph says the same check applies. "Highlights" lists the mismatch. In "Before the first
  brief: check the ticket", when the kickoff prompt makes the session a successor, the Ownership
  lookup counts the session's worktree, its current branch and the PRs whose head is that branch as
  its own work; every other branch, PR or session still counts as an owner. "An agent can be lost
  outright" says the same for what a lost session left.
- **README.** The plugin table reads `0.67.0`. The `dv:director-mode` and `dv:manager-mode` entries
  describe the pilot setting.

## Not in this release

- The `orca agent launch` reply shape is unverified: its help names `outcome.kind` and
  `receipt.detail` but not where the reply nests them, so step 2c reuses 2b's
  `result.launch.outcome.kind` and tells the Director to read them where the reply puts them.
- Any test of who wrote a pilot comment beyond "the Director or David".
