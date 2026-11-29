# dv — v0.66.0

Minor release. `dv:director-mode` can launch a ticket's Manager on a chosen model and effort under
the Head of Skills' model-selection pilot (his item 120). A pilot setting applies only once its
ticket comment is posted and reads back as the latest pilot comment. Before any launch on the
default (no setting selected, a retry after an earlier launch, or the fallback when that comment
can't be posted or read back as the latest), the Director reads the ticket's latest pilot
comment; when it still names a model or the read can't settle it, the Director posts a `none`
comment, reads it back, and launches only once that shows as the latest, and launches nothing if
it can't. A successor launch first checks with `orca worktree show` that the path is a worktree
of this repository linked to the ticket, and that the ticket is not Done, Canceled or Duplicate;
it takes the setting from the latest pilot comment, after running the removal form of the
existing one-session check (ListAgents and the worktree process scan), and `dv:manager-mode`
checks the running session against the setting. Every other launch
passes no `--model` and no `--effort`, and Manager Mode expects Opus at high effort. The
other fourteen skills have no changes; their version moves to `0.66.0` only because the suite is
released as one plugin.

Numbering: 0.66.0 follows 0.65.0 (skills PR 146, merged), the highest dv version on main when main
was merged into this branch. No version is skipped.

Why: the Director's launch procedure forbade `--model` and `--effort`, so a cheaper launch that
fits a ticket with settled scope and verifiable acceptance could not happen, and Manager Mode
warned whenever a session was not Opus at high effort.

## Changed

- **`dv:director-mode`, "Open a worktree on request", step 2.** The "Pass no `--model`, `--effort`,
  `--setup` or `--branch`" line keeps its rule and names one exception, a pilot setting. A new
  "Pilot setting" bullet: when the Director selects a model and effort for a ticket's Manager, it
  first posts the setting as a ticket comment with a one-line reason and reads it back with
  `list_comments`. Only when the read-back shows it as the latest pilot comment by the Director or
  David does it add `--model <id> --effort <level>` to the 2a `worker-start` line or the 2b
  `worktree create` line and put the pilot line in the kickoff prompt. If the comment can't be
  posted or read back, a failed write included, or the read-back shows a later pilot comment by
  the Director or David (`none` included) or can't tell the order, it launches with no pilot
  flags and goes on to the default-launch check below, which settles the latest one. It says
  what happened in its reply, and never launches with pilot flags unless their comment read back
  as the latest pilot comment. The Director decides eligibility; the skill sets no threshold.
- **`dv:director-mode`, "Open a worktree on request", step 2, "Before any default launch" (new
  bullet).** A launch with no pilot flags (no setting selected, a retry after an earlier launch
  left a pilot comment, or the fallback above) first reads the ticket's comments for the latest
  pilot comment, by the Director or David, as step 2c reads it. With none, or one that reads
  `none`, it launches on the default (no `--model`, no `--effort`, no pilot line). When that
  comment names a model, or the read can't settle it, the Director posts
  `Pilot setting (item 120): none. Reason: launched on the default.`, reads it back, and launches
  on the default only once it shows as the latest pilot comment. If the post or the read-back
  fails, it launches nothing, and stops and tells David. Why: a pilot comment left by an earlier
  launch would otherwise still be the latest one when step 2c later launches a successor.
- **`dv:director-mode`, step 2c (new), "Successor launch".** For a ticket whose worktree exists and
  whose earlier Manager session has ended, the Director launches a successor with `orca agent
  launch` and the step 3 kickoff prompt (step 2c holds the full command). First it reads the
  worktree at the given path and the main checkout with `orca worktree show`, and goes on only
  when the worktree's `path` is that path, its `repoId` is the main checkout's (a worktree of this
  repository) and its `linkedLinearIssue` is the ticket (the link the 2a setup reads back); then
  it reads the ticket and goes on only when it is not Done, Canceled or Duplicate. A failed read
  or a mismatch stops it. Why: the successor line makes that worktree's branch and PRs the
  successor's own work, so a wrong path would start a Manager on another ticket's work; the
  successor's own ownership check still counts every other branch, PR and session. Just before
  the launch it runs check 4 of "End a finished worktree session" in its removal form, which allows no session:
  ListAgents lists no peer named for the worktree, and the worktree process scan, run with an
  empty `<claude pid>`, prints `RESULT: pass`. It stops if either part can't run or finds a
  session, and if it can't read the ticket's comments. It adds `--model` and `--effort` from the
  latest pilot comment written by the Director or David (a latest one that reads `none` means no
  setting), and passes neither when there is none. The successor's kickoff prompt has a successor
  line: run `dv:pickup` first, and the worktree, its current branch and the PRs whose head is
  that branch are its own inherited work, read as drafts to check. The launch outcome's `kind`
  must be `structured`. A lost reply is retried with `--retry-launch`, never as a fresh launch.
  The successor is an ordinary session and takes David's close.
- **`dv:director-mode`, steps 3 and 4.** The kickoff prompt gets a bracketed successor line, kept
  only for a 2c launch, and a bracketed
  `- Pilot setting (item 120): model <id>, effort <level>. Reason: <one line>.` line, kept only
  when the setting's comment read back as the latest pilot comment, or, for 2c, when the latest
  pilot comment step 2c reads names a setting. The reply names the setting and says whether it ran or
  the launch fell back to the default. For a 2a or 2b launch on the default it says whether the default-launch
  check found no pilot comment or one reading `none`, posted a `none` comment and read it back, or
  launched nothing because it couldn't settle the latest pilot comment; it also covers a 2c launch.
- **`dv:manager-mode`, "Expected setting".** When the kickoff prompt carries that pilot line, the
  expected setting is its model and effort instead of Opus at high. The session says in one line
  that they match, or shows a warning line and sends the Director a highlight naming the requested
  and the actual setting. With no pilot line, the text and warning are as before. The Codex
  paragraph says the same check applies. "Highlights" lists the mismatch. In "Before the first
  brief: check the ticket", when the kickoff prompt makes the session a successor, the Ownership
  lookup counts the session's worktree, its current branch and the PRs whose head is that branch as
  its own work; every other branch, PR or session still counts as an owner. "An agent can be lost
  outright" says the same for what a lost session left.
- **README.** The plugin table reads `0.66.0`. The `dv:director-mode` and `dv:manager-mode` entries
  describe the pilot setting.

## Not in this release

- The `orca agent launch` reply shape is unverified: its help names `outcome.kind` and
  `receipt.detail` but not where the reply nests them, so step 2c reuses 2b's
  `result.launch.outcome.kind` and tells the Director to read them where the reply puts them.
- Any test of who wrote a pilot comment beyond "the Director or David".
