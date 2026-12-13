# Unattended coordinator restarts

Heads' Home Chats and the Skills Director start one fresh chat once a day and after each dv
release that reaches them, from their saved state, with no step from David. David asked for
this on 2026-12-13 ("Heads and Directors restart on their own after a release or once a day,
with no step from David"). That direction is the owner's request Orca's `orca bot new-chat`
asks for. Each role's owner records it on the role's item before turning the schedule on.

## What Orca supports

Checked in Orca 1.4.299 (orcad `e5e5a0baebf0`) on 2026-12-13. Recheck `orca bot new-chat
--help`, `orca automations create --help` and `orca agent launch --help` after an Orca update.

- **A Head's own Home Chat** runs `orca bot new-chat`. Orca refuses it from any other chat of
  that bot. Orca stops the old Home Chat (the turn that ran the command ends there), opens a
  new chat as Home and renames it Home. The new chat keeps the soul and memory. Orca sends
  the new chat a handover note listing active workers, open items and enabled automations.
  It moves the owner's queued messages and tells each sender of an unread agent question or
  handoff that it was dropped (`new-chat`). The old chat stays in history and takes no mail.
- The same command run from outside the bot, with `--bot`, also replaces the Home Chat. This
  procedure never uses that route: only the Head itself replaces its Home Chat.
- `orchestration send --chat new` and an automation with `--runs-in new` open side chats.
  They never replace a Home Chat.
- A bot automation with `--runs-in chat` runs in the bot's current Home Chat, so it follows a
  replacement. `--precheck` runs a command before each scheduled run and skips the run unless
  it exits 0. `--once --by <time>` runs one time, in the chat that made it, or in the bot's
  Home Chat when that chat is closed.
- **The Skills Director** is an ordinary chat. Its successor starts through the
  [planned handoff](coordinator-handoffs.md), with Skills Home as the launcher.

## The restart ledger

`scripts/coordinator_restart.py` keeps one short JSON ledger per role: the role's current
chat, the last restart (PT date and dv release) and at most one pending attempt. The role's
state file (the Head's `STATE.md`, the Director's state log) still holds the queue, in-flight
work, decisions, pending messages and PR owners. The ledger only decides when to restart and
records who owns the role.

```bash
python3 -I <director-mode directory>/scripts/coordinator_restart.py <ledger> <command> [options]
```

Use the installed dv's newest version directory for the script path: an update removes older
ones. In a precheck, resolve it each run, for example
`d=$(ls -d ~/.claude/plugins/cache/villavicencio-skills/dv/*/ | sort -V | tail -n 1)` and then
`"${d}skills/director-mode/scripts/coordinator_restart.py"`. Keep a Head's ledger in
its bot folder (`restart.json`). Keep the Director's ledger next to its checkpoint on the
owning host, outside worktrees. Commands: `init`, `due`, `begin`, `wake`, `abort`, `resume`,
`adopt`, `status`; the script's own help gives each one's rules. Every write takes a lock and
replaces the file in one step. A refused command prints `Coordinator restart held: <reason>`
and writes nothing.

- A restart is due once a PT day, at the first check after `--daily-after` (default 05:00).
- A release restart is due when a dv release newer than the last restart is published and the
  install the successor will load (`--plugin-home`: `~/.claude` for Claude Code, `~/.codex`
  for Codex) has that version. Until the install catches up the check says so and waits.
- One restart covers both when both are due. A completed restart stamps both, so the other
  trigger does not fire again that day or for that release.
- While an attempt is pending, `due` waits 15 minutes for the successor's wake, then reports
  it for reconciling. `begin` refuses a second attempt, a stale wake and any chat that is not
  the recorded owner.
- `resume` checks Orca's chat list (`--bot`) or the Director checkpoint (`--handoff-ledger`)
  and refuses any chat that is not the one verified successor. Running it twice with the
  same successor is harmless. A different successor is refused.

## Turning it on

The role's owner does this once, from the chat that owns the role: Skills Home for itself and
the Director, Code Review Home for its own Home Chat. Bring any gap in permission or support to
Skills Home before touching a live coordinator. Another department's settings and schedules
stay with that department.

1. `init --role <head-of-skills|head-of-code-review|skills-director> --session <current chat>`
   records today and the current release as the baseline. Add `--release-source none` for a
   role whose releases are not dv releases (Code Review until it names its own release check).
2. Create one hourly bot automation for the role, run in the Head's Home Chat:

   ```bash
   orca automations create --bot "<Head>" --name "Restart <role> when due" \
     --trigger "7 * * * *" --timezone America/Los_Angeles --runs-in chat \
     --precheck "/opt/homebrew/bin/python3 -I <script> <ledger> due --plugin-home <home> [--hold-while-handoff <Director checkpoint>]" \
     --prompt "Restart check for <role>: follow dv director-mode references/coordinator-restarts.md for this role. Ledger <ledger>."
   ```

   Give the Head's own check `--hold-while-handoff` with the Director checkpoint, so the Head
   never replaces itself while it is the launcher of an unfinished Director handoff.
3. Record the automation ID, the ledger path and the owner's request on the role's item.

## Head restart run

This runs in the Head's Home Chat when the check says due.

1. **Reconcile first.** Run `status`. If an attempt is pending and its `outgoing` is this chat,
   the replacement did not happen: check `orca bot chats` shows this chat as Home, run `abort`
   with the reason, remove its wake if `orca automations list` still shows it, and stop. The
   next due check starts a new attempt. If `outgoing` is another chat, this chat is the
   successor: go to "Successor's first turn".
2. **Settle.** Finish the turn's work or hand it to its owner's existing route. Run `orca
   orchestration check`, then answer each unread question or handoff, or record its message
   ID, sender, item and what it asks in the state file. Unread requests are dropped at the
   replacement, and the successor cannot reply to this chat's mail. Leave merge ownership as it
   is: record each PR's exact head and current owner. Refresh the state file: work in flight,
   queue, open decisions, pending messages and PR owners, each with its durable link.
3. **Begin.** `begin --session <this chat>` with the same `--plugin-home` as the check. Keep
   the attempt ID it prints.
4. **Arrange the wake.** Create a one-time wake that fires in the new Home Chat:

   ```bash
   orca automations create --bot "<Head>" --name "Resume restart <attempt>" --once \
     --by <now plus 10 minutes, ISO with offset> --runs-in chat --prompt "<kickoff>"
   ```

   Kickoff: `Planned Home Chat restart <attempt>. Ledger <ledger>. State file <path>. Follow dv
   director-mode references/coordinator-restarts.md, "Successor's first turn", before any other
   work.` Record its ID with `wake --attempt <attempt> --by <this chat> --wake-id <id>`.
5. **Replace.** Run `orca bot new-chat --json` as the last command of the turn. Nothing runs
   after it.

## Successor's first turn

The handover note or the wake starts it. Whichever comes first does the steps; the other finds
the attempt already resumed and goes on with normal work.

1. Check the loaded dv with `dv_latest_check.py` against the copy this chat loaded. Hold on
   anything but `current`.
2. `resume --attempt <attempt> --session <this chat> --bot "<Head>" --loaded <version>`. On a
   refusal, do no Head work: report the reason on the role's item and wait for the next check.
3. Remove the wake if `orca automations list` still shows it.
4. Read the state file and recheck it against Orca, Linear and GitHub. For each pending message
   the outgoing chat recorded, and each sender Orca told of a dropped request, write to the
   sender citing the original message ID. Do not replay a side effect whose result is unknown;
   check its durable record first.
5. Head of Skills only: compare every open ticket in the Skills project with its PR. A merged PR
   moves the ticket to Done; a parked draft makes it Blocked, naming the follow-up; a PR closed
   without merging gets a comment saying why. List what changed in one line in the state file.
6. Add one line to the state file: restarted at <time> for <trigger>, attempt <attempt>. Then
   resume the queue.

## Director rotation

Skills Home runs this from its own hourly automation, with the check on the Director's ledger
(`--plugin-home ~/.claude`).

1. Reconcile a pending attempt the same way, using the Director checkpoint as the evidence.
2. Verify the incumbent Director with `orca agent show`. Run `begin --session <Director>
   --by <Skills Home chat>`.
3. Send the Director a handoff: `Planned Director rotation due: attempt <attempt>, trigger
   <trigger>. At your next quiescent seam, checkpoint per references/coordinator-handoffs.md
   and reply with the frozen digest.` The Director finishes or hands off its owed merges first,
   as that guide says.
4. With the frozen checkpoint, reserve, launch with the protected kickoff, record and accept as
   the launcher, per the planned handoff guide.
5. `resume --attempt <attempt> --session <new Director> --by <Skills Home chat>
   --handoff-ledger <checkpoint> --loaded <the successor's verified loaded dv>`.
6. A Director that has not frozen by the next check is asked again. Before reservation the
   Director can roll back and Skills Home can `abort`. After a reservation, reconcile under that
   attempt; never start a second launch.
