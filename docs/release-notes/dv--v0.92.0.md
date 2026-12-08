# dv — v0.92.0

**Manager Mode hires engineers by job needs through OrcaCompass and proves each route at startup (VIL-1363).**
A Manager no longer picks a Haiku, Sonnet or Opus tier when OrcaCompass routes. It rates each brief on three needs
(coding, agentic, reasoning) and, separately, an effort demand, routes Claude and Codex hires
through OrcaCompass, which picks the model and effort and reserves the quota, launches them on
the native path (Claude Code's Agent tool, Codex's `spawn_agent`), and sends the production brief
only after a startup check shows, in that engineer's own transcript or rollout, that it runs on
the authorized harness, provider, model and effort (agents a procedure starts are checked from their own transcripts before their output is relied on). Effort is never lowered on its own. The
Orca-worker launch is not part of this release (VIL-1528).

Why: the provider-specific tiers did not carry over to Codex or OpenCode, the Codex rule took the
nearest lower effort when a model lacked the one asked for, and nothing checked that a launched
engineer ran on the requested model and effort. In live checks on hal (2026-12-06) every engineer
misreported its own effort or could not state it, while its transcript or session export showed the real one.

- **`dv:manager-mode`, "Hiring an engineer"** (replaces "Choosing the tier" and "Choosing the
  effort"). Needs start from the approved mappings: mechanical work is `low` on all three axes,
  engineering is `mid` on all three, and an open brief is rated on each axis from its work. The
  effort demand (`low`, `moderate`, `high`, `exceptional`) is chosen per brief; OrcaCompass maps
  it to an effort the route supports, the next higher one when a model lacks it, never a lower
  one. An agent, model or effort the owner set is kept as given and cited in the brief on every
  path: an owner's agent replaces the session's own harness in `--agent`, and a native hire
  that can't use the owner's agent or model holds. An owner's exact effort that no route can
  apply waits for that owner's explicit choice. The Manager changes no OrcaCompass or Orca
  setting.
- **Launch.** The Manager routes with the `orcacompass route` command, limited to its own
  harness unless an owner names another agent, whose hire then holds, since the native launch starts only that harness's models, then the Agent tool (the route model's family as
  `model`, its effort as `effort`) or `spawn_agent` (the route's slug and `reasoning_effort`).
  No Orca dispatch attaches to the reservation, so `orcacompass verify` does not apply; the
  Manager ends the reservation by its id: `orcacompass release --reservation <id>` when the unit
  ends, `--outcome cancelled` for an engineer it stopped, and `--outcome failed-before-launch`
  (which stops counting the quota at once) only when no engineer started on it. When an
  owner-named agent can't launch natively and the hire holds, the `ok` route's reservation is
  released with `orcacompass release --reservation <id> --outcome failed-before-launch`. No eligible
  route (`decide`, `none`, or a reservation refused with `quota could not be reserved`)
  launches nothing: the options returned (wait when set, each use, each lower with its
  shortfall; wait after `none` or a refused reservation) go to the Director as a question, and
  the unit waits meanwhile or holds. An option that changes or drops an owner's exact
  effort, or another effort the reasons name, needs that owner, never a Director's or Head's
  answer, and is routed again before any route it gives is offered. A mistake in the
  Manager's own call is fixed and routed again, after an `ok` route that carried an
  unknown-agent warning has its unused reservation released as `failed-before-launch`. Only when OrcaCompass itself fails (missing,
  a config error, or another error outside its routing answer) does the Manager hire natively
  by the needs-to-model rule, or hold when the startup check can't verify the settings, and
  record why.
- **Codex.** The model-list command and role rules are kept under "Native hires". The "take the
  nearest level below" rule is gone: a demand's effort the model lacks takes the next higher
  level it lists, or a stronger model, or a question; an owner's exact effort takes the owner's
  choice or a hold. `fork_turns` stays `"none"`.
- **OpenCode.** Only when David names it, and held for now: no OpenCode launch has startup
  evidence tied to its engineer until VIL-1528. The role mapping stays: a default and an
  alternate come from the live `opencode models` catalog on the engineer's host, account and
  project, apart from OrcaCompass's quota routing; effort is a model variant
  (`provider/model#variant`), proven only by launch evidence that shows it. No host
  configuration changes.
- **The startup check.** The first task of every engineer you hire yourself is a one-line startup report. The Manager reads
  runtime evidence found by the id the launch returned: for Claude, the transcript
  `subagents/agent-<agent id>.jsonl` under the top-level session's id (its model and effort);
  for Codex, the one rollout whose `session_meta` names the Manager's thread as
  `parent_thread_id` and the `task_name` `spawn_agent` returned as its `agent_path`, with no
  verified evidence when the Manager can't read its own thread id or not exactly one rollout
  matches. The route output, `launchArgs`, a sidecar `.meta.json` and the engineer's own words
  are not evidence. It records the route reason, requested and actual harness, provider, model
  and effort, and how the effort is set. The production brief goes only after the evidence
  matches and the startup task has finished. With no match, or no evidence within 10 minutes,
  the production brief is held, a still-running engineer stopped and its reservation released
  as cancelled, and a re-hire retries the same route with corrected arguments when only the
  launch got them wrong, and otherwise excludes that route for the same job class only, never
  as a ban, and takes another model.
- **Elsewhere in `dv:manager-mode`.** The escalation, reviewer, sub-agent and record rules, the
  brief's "Needs, effort and route" line and the Codex expected-setting pointer use needs and
  routes instead of tiers.
- **`dv:director-mode`.** Its two pointers to the Manager's tier rules now point to "Hiring an
  engineer", and a `decide` result or other question from the Director's own hire goes by the
  Director's own question rules, not to "the Director".
- **Descriptions.** `README.md`'s `dv:manager-mode` entry, `plugin.json`'s description and the
  manager-mode trigger-eval description no longer name model tiers, and the README's
  `dv:director-mode` entry points to the Manager's hiring rules.

**A project can have its Director remove a finished ordinary Manager's worktree with the chat still
in it, instead of holding it (VIL-1518).** In a project whose `AGENTS.md` or `CLAUDE.md` has a line
that starts `Finished Manager removal: remove now` (skills now has one), `dv:director-mode`'s "End a
finished worktree session" runs every check it runs before a hold today (checks 1, 3 and 4 after
the idle notice, "Before holding it", and "Holding it"'s same-turn rechecks), then runs
`orca worktree rm --worktree "path:<worktree path>" --force` with the chat still in it. When that
command runs, nothing may still use the worktree but the session's `claude` process and its
individually identified, session-owned Orca wrappers: an `orca agent show` check that the chat
is in this worktree, then, in the same block as the command, a check that the wrapper and the child
wrapper (when there is one) are the session's own and a final scan must show that. Any other process of the user using the worktree,
any other descendant of `claude` wherever it runs, or a process of the user the scan can't read
means the hold. It records no `OWED hold`
line while it can read the line, except when a check just before the removal fails, or a loss is
covered only by a standing yes of another kind that waits on the session's end.

Under the line, the session's end that David's 2026-11-21 standing yes (regenerable ignored output,
a stale `.claude/settings.local.json`, reflog-only superseded commits) and his 2026-11-28 `.venv`
yes wait for is met by the session going idle after its note, owing nothing and passing the
one-session scan. Only that timing changes, for those kinds of loss only; which losses a yes covers
is still check 1's reading. The Director (skills-91) applied David's "Remove now, standing" to this
timing for him on 2026-12-06.

Before any branch cleanup it confirms, first, that the directory and Git's registration are gone,
then that the session's processes are gone: `claude`, its parent Orca wrapper and, when there is
one, its child Orca wrapper, each by pid and start time, checked up to 10 times a second apart.
Still running after that is not a failure: the record stays, nothing is asked of David, and the
Director runs the confirmations again at its next turn. Then it confirms Orca's registration and
Orca's places for the chat are gone, and that the transcript still reads and has no message from
David after the note. Orca's registration counts as gone only on a whole worktree list (not
truncated, `totalCount` the row count, no host left out), and the chat's places only on a reply for
its own Orca session id with no place, or on exactly `agent_unknown`. If one fails or can't run, it
tells David what is left, cleans up nothing more, never retries, and leaves what is left for David's
word. An `OWED hold` line carried forward from before the line is settled by that removal, with its
checks, at its next recheck. A project without the line holds exactly as before.

Why: a held worktree kept its chat's tab open until Orca's idle stop, up to 24 hours. At 2026-12-06
07:06 UTC (2026-12-05 23:06 PT) David decided that Skills holds no finished Manager (Skills Director
chat, interview answer "Remove now, standing"), accepting the rare cost that a message arriving
mid-removal could restart a chat that has no worktree left. Other departments keep the global guard
and the hold; their guarded live-removal path is VIL-1523.

- **`dv:director-mode`, "End a finished worktree session".**
  - The opening paragraph states both modes.
  - A new paragraph, "Removing it with its chat still in it", does this in order:
    - reads the line with one block: only `REMOVAL: on` takes the path, every such line must say
      `remove now` right after its colon, and a file that exists but can't be read turns it off;
    - reads the chat's Orca session id from the `claude` process (that one field only) and finds
      its child Orca wrapper;
    - writes a prepared `OWED removal` line to the state log;
    - checks with `orca agent show` that the chat is in this worktree;
    - runs one block that takes its inputs byte for byte and, with nothing waiting in between,
      checks the wrappers' identity, runs a fresh final scan (only `claude` and its parent and
      child wrappers may use the worktree, `claude` may have no other descendant, and every
      process of the user must be readable), writes a second `OWED removal` line ("command
      issued"), runs the command once, and waits up to a minute for Orca to finish;
    - runs the confirmations, deletes the branch by the global branch bullets, settles every
      `OWED removal` line for the worktree and reports a highlight naming the host, worktree,
      session and each confirmation's result.
  - A failed confirmation is written as a third `OWED removal` line and waits for David's word,
    across restarts too. A restarted Director that finds a "command issued" line and no failed
    one runs only the confirmations; one that finds only a prepared line records a hold in its
    place, whose next recheck runs the path again from check 1. A hold taken when a check just
    before a removal fails is rechecked the same way.
  - "Holding it" finds the session's wrapper by its executable's file name, `orca-provider-exec`,
    the same test the removal block makes, not by the start of its command line, which on hal is
    a full path.
  - "Holding it" goes on to the new paragraph in place of the hold, and its failure points now say
    remove nothing too.
  - Check 4's pre-hold form allows the one session whose worktree is about to be removed, and the
    final scan narrows that to `claude` and its identified wrappers; that is the only
    relaxation of the section's own checks (the steps before the command add checks). Separately, the project line overrides the global rule that keeps a
    worktree while its session is in it, including the guard in step 5 of the global exception, and
    meets the two standing yeses' timing as above.
  - The `OWED hold` line's live path is now VIL-1523.
- **`dv:director-mode`, elsewhere.** These now name the removal beside the hold:
  - the roles and the Head's 1% list;
  - "Take closeout notes": the removal cleans up its own branch, a failed post-removal
    confirmation reports what is left rather than "stays until the session has ended", and the
    reason closeout asks no removal question;
  - the supervised fallbacks;
  - check 1's waiting-decision rule and its deferred-condition sentence;
  - check 4's limits;
  - "Merge and clean up", whose check-4 removal form doesn't apply to this removal;
  - step 2's choice of start.

  The 2a, 2c and setup-failure lines that said a chat "is held" now say it takes the ordinary path,
  which is the hold or this removal. The announcement skips sessions an unsettled `OWED removal`
  line names.
- **`dv:closeout`.** Step 5's bullet "The probe's peer has the note", the reply wording, and the
  passage on why closeout asks no removal question now say a Director removes a finished worktree
  after the session ends or, in a project with the line, with the session still in it.
- **Outside the plugin.** Skills' `AGENTS.md` carries the `Finished Manager removal: remove now`
  line, `README.md`'s `dv:director-mode` entry describes both modes, and
  `tooling/evals/test_director_live_removal_blocks.py` tests the three new blocks (the line read,
  the removal block and the processes check) under bash and zsh.

Numbering: 0.92.0 is the next minor after 0.91.0, the higher of main's plugin.json version and the highest dv release or tag.
