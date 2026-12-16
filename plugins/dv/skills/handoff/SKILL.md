---
name: handoff
description: "Write a HANDOFF.md serializing this session — what shipped, decisions, what's next, gotchas — under commit-anchored frontmatter (created_at, branch, head, worktree), and mirror it to a per-branch store every git worktree of the repo can see, so parallel sessions never overwrite each other; `focus: <text>` records what the next session should pick up first. Use at session end; pairs with `dv:pickup`."
license: Apache-2.0
metadata:
  author: villavicencio
  version: "0.110.0"
---

# /handoff — Generate Session Handoff Doc

Use this command at the end of any working session to write `HANDOFF.md` at the repo root.
Captures what was built, decisions made, what's next, and gotchas — so the next session
(yours or a teammate's) can `/pickup` and resume cold.

The handoff is also copied to a per-branch store inside the repo's shared git directory
(`<git-common-dir>/handoffs/<branch>.md`, with the branch name percent-encoded: `%` → `%25`, `/` → `%2F`, so no two branches can share a file). Every git worktree of the
repo sees that store, so several sessions, one per worktree and branch, each keep their own
handoff, and `/pickup` in any of them lists the others. The store is untracked (it lives inside
`.git`), so it never conflicts at merge and survives a worktree's removal. That store is local
to this clone and host: it is never committed or pushed, and another clone or machine sees the
handoff through Git only if `HANDOFF.md` itself is committed and pushed and that clone fetches it. Worked examples of a local-only
and a repository-backed handoff, with their completion reports, are in
[handoff samples](references/handoff-samples.md).

<handoff_args>
#$ARGUMENTS
</handoff_args>

## First step: dv-latest-check

Before anything else, check that the dv this skill was loaded from is the latest stable release
(a `--plugin-dir` development copy passes at or above it). Pass the base directory the client
gave when it loaded this skill (Claude Code: "Base directory for this skill"; Codex: the
directory of this SKILL.md), never a newer path found on disk now:

```bash
python3 -I "<base directory>/../../scripts/dv_latest_check.py" "<base directory>"
```

It calls `gh`, so it needs network access (in a Codex sandbox, run it with network allowed). If
the script is gone because an update removed the loaded copy, run the newest
`…/dv/<version>/scripts/dv_latest_check.py` in the same plugin cache, still passing this base
directory. Run this check alone, in a tool call of its own. Let it complete and read its first
line before sending any dv-dependent action, and start any dv-dependent write only in a later
tool call. Quote the first line; no `dv-latest-check:` line counts as `not verified`. After your
own villavicencio/skills PR merged (one this session merged, at the head it checked, or, in a
Manager session, its own PR), add `--pr <its number>`.

On `current`, go on. On `patch-behind` (only patch releases are newer) or `own-release` (the
newer release came from your `--pr` PR's merge, with no release between), go on up to your next
seam: `dv:handoff`, `dv:closeout`, a merge, or the end of the ticket; on `own-release`, the
Manager whose PR it is goes on until its `dv:closeout` completes. There, hold dv-dependent
actions until a fresh session loads the new dv (re-invoking a skill does not reload):
`dv:handoff` and `dv:closeout` run to completion on this copy first, and a merge waits for the
reload. On `stale` (any other newer release, such as a minor or major one from another merge)
or `not verified` (the check can't run or read a version), hold every dv-dependent action (each
step of this skill, and any commit, push, merge, hire, closeout, or Linear, GitHub or Orca write
that dv's rules govern) and say why in that line's words; work that doesn't depend on dv can
continue, and turning a mode `off` is never held. On `stale` only, two things are not held, so
that what only this session knows is saved before the reload: `dv:handoff` through writing
`HANDOFF.md` and its shared-store copy, with its commit and push of `HANDOFF.md` on the default
branch held; then, with a verified Director (`dv:manager-mode`, "Highlights"), one line to it:
that this session is held on stale dv, with the loaded and latest versions, the PR it owns (if
any), and the uncommitted `HANDOFF.md` and its shared-store path, so the successor or the
Director can commit it after a reload. While a dv mode stays on, run the check again before each
later dv-dependent action.

## Messages to David

Follow [Writing to David](../director-mode/references/writing-to-david.md) for messages addressed to him.

## Arguments

Parse the block above. Bare invocation takes no arguments.

| Arg | Effect |
|---|---|
| `focus: <text>` | Sets `resume_focus` in the frontmatter — the one thing the next session should pick up first. `/pickup` treats it as the default "Next up" unless the handoff body contradicts it. Omitted → the field is omitted. Escape it as YAML (see Frontmatter rules). |

Anything else in the block is free-text context for the handoff body.

## Steps

### Step 1 — Gather context
```bash
if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "(not a git repo — skipping repo context)"
else
  DEFAULT=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's@^origin/@@')
  echo "=== Commits this session (branch vs ${DEFAULT:-main}) ==="
  git log "${DEFAULT:-main}..HEAD" --oneline 2>/dev/null || git log --oneline -10

  if command -v gh >/dev/null 2>&1; then
    REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null || echo "")
    if [ -n "$REPO" ]; then
      echo "=== Recently merged PRs (last 5) ==="
      gh pr list --repo "$REPO" --state merged --limit 5 --json number,title,mergedAt

      echo "=== Open PRs ==="
      gh pr list --repo "$REPO" --state open --json number,title,headRefName,url

      echo "=== Open PR review comments (first open PR) ==="
      OPEN_PR=$(gh pr list --repo "$REPO" --state open --json number --jq '.[0].number' 2>/dev/null)
      if [ -n "$OPEN_PR" ]; then
        gh pr view $OPEN_PR --repo "$REPO" --comments 2>/dev/null | tail -40
      fi
    else
      echo "(No GitHub remote detected — skipping PR info)"
    fi
  else
    echo "(gh not in PATH — skipping GitHub queries)"
  fi

  echo "=== Uncommitted changes ==="
  git status --short

  echo "=== Anchor (copy verbatim into the frontmatter) ==="
  if SHA=$(git rev-parse --short HEAD 2>/dev/null); then
    echo "head: $SHA"
  else
    echo "(unborn HEAD — no commits yet; OMIT the head field entirely)"
  fi
  BRANCH=$(git branch --show-current); echo "branch: ${BRANCH:-(detached)}"
  echo "worktree: $(git rev-parse --show-toplevel)"
fi
echo "created_at: $(date +%Y-%m-%dT%H:%M:%S%z | sed 's/\([0-9][0-9]\)$/:\1/')"
```

### Step 1b — Compare the ticket with its PRs

The ticket is the one this session worked on, from its branch name (`<type>/vil-N-...`), its PR or
the arguments; if none is clear, skip this step. Show its Linear state beside the state of its
linked PRs. Take the PRs from the ticket's Linear PR attachments (`get_issue`), and read each with
`gh pr view <url> --json state,isDraft,mergedAt`; don't search GitHub. Flag a mismatch, such as a
ticket in Todo beside an open PR, in the handoff's Gotchas & Watch-outs and on Step 4's ⚠️ line. What to do
about it is in the Linear rules in the global instructions (dotfiles `claude/CLAUDE.md`, "Linear");
this skill moves nothing. If Linear can't be read, say the ticket's state is unverified. If `gh` is missing or a linked PR can't be read, say that PR's state is unverified, and don't call the ticket state matched.

### Step 1c — Background work still running

A session can leave shells and agents running from earlier work: a command that never returned,
a wait loop with no bound. The only other sign may be `/restart` refusing with "Can't restart
while work is running in the background". This step lists them.

Shells the harness started are child processes of the Claude Code process whose command sources
a file under `shell-snapshots`; the block below reads them with `ps -ww -A -o pid=,ppid=,etime=,lstart=,command=`,
showing parent pid, elapsed time and start time, and skips its own shell. If the session-process line is not
the Claude Code process, the shell list is unverified, and the handoff says so.
If the block prints `(shell list unverified: ps failed)` or `(shell list unverified: awk failed)`,
the list is unverified too: don't report it as empty.
The check is best effort. It lists only direct children of this Claude process whose command line names a shell snapshot, so a shell replaced by `exec`, or work in a deeper or reparented process, can be missed and the list can read `(none)`. Treat `(none)` as "none found", not as proof.
```bash
# This shell is one the harness started, so its parent is the Claude Code process.
ME=$$; CC=$PPID
echo "=== Session process: $(ps -o pid=,command= -p "$CC" 2>/dev/null | cut -c1-120) ==="
echo "=== Shells still running under it (flag, pid, ppid, elapsed, start time, command) ==="
if ! PS_OUT=$(ps -ww -A -o pid=,ppid=,etime=,lstart=,command= 2>/dev/null) || [ -z "$PS_OUT" ]; then
  echo "(shell list unverified: ps failed)"
elif ! printf '%s\n' "$PS_OUT" | awk -v me="$ME" -v cc="$CC" '
  $(2) == cc && $(1) != me && index($(0), "shell-snapshots") {
    n = split($(3), t, /[-:]/); s = 0
    if (n == 4) s = t[1]*86400 + t[2]*3600 + t[3]*60 + t[4]
    else if (n == 3) s = t[1]*3600 + t[2]*60 + t[3]
    else s = t[1]*60 + t[2]
    flag = (s >= 1800) ? "OVER 30 MIN  " : "             "
    print flag $(0); found = 1
  }
  END { if (!found) print "(none)" }'; then
  echo "(shell list unverified: awk failed)"
fi
```

Agents: call ListAgents if the session has it, or else read the harness's task list. ListAgents
also lists the current session and peer sessions: keep only background agents this session
started, and leave out itself and every peer session. If you can't tell which are this
session's own, the agent list is unverified, and the handoff says so. For each agent kept that is
still running, note what it is and how long ago it started.

Anything running longer than about 30 minutes is reported in the handoff: what it is, how long it
has run, and whether it waits on something that has already finished — for example a loop polling
a PID, file, PR or job that is done. Check that with one cheap command when you can.

Only work running longer than about 30 minutes goes under **Gotchas & Watch-outs** in
`HANDOFF.md`, one bullet each: what it is, how long it has run, and whether it waits on something
that has finished. Shorter-lived work is left out.

A handoff written while such work runs says so plainly: start the bullet with "Still running
when this handoff was written:".

This skill stops nothing. The session decides, using TaskStop for a task it owns.

### Step 2 — Write HANDOFF.md

**First `Read` the existing `HANDOFF.md` (if one exists), then overwrite it.** The file-write tool
refuses to overwrite a file you have not `Read` in the current session — and `/pickup`'s `cat
HANDOFF.md` does NOT satisfy that guard (it is a shell command, not a tool `Read`). Skipping this
makes the first write fail with "Error writing file," then succeed only on the retry after a `Read`.
Reading it first makes the overwrite succeed cleanly on the first try.

Then, using everything from this session plus the gathered context, write `HANDOFF.md`:

```markdown
---
created_at: "[ISO-8601 with TZ offset — the created_at line from Step 1's anchor block]"
branch: "[branch from the anchor block]"
head: "[short sha from the anchor block]"
worktree: "[worktree path from the anchor block]"
resume_focus: "[the focus: argument — include this line ONLY when focus: was passed]"
---
# HANDOFF — [YYYY-MM-DD, time of day]

[One paragraph (2-3 sentences) framing the session — what arc you were on, what the goal was, what came before. Sets context for everything below.]

## What We Built
[Pointer-first bullet list. Each bullet names the artifact — PR number, `file:line`, doc path —
plus one clause on what matters there. "Fixed hero clip-path" is weak: it names no artifact.
"PR #28 — tuned the dome ellipse, reduced top padding, moved the brand label below the subtitle,
and here is the full CSS diff…" is also weak, in the opposite direction: it re-narrates what the
PR already holds. "PR #28 — hero dome geometry; the ellipse values were eyeballed against the
Figma frame, so re-check them if the frame moves" is good — pointer, then the one thing the
artifact does not tell you.]

## Decisions Made
[Architectural, design, or implementation calls and the reasoning behind them. Label each one's provenance:
- `Owner decision:` a decision or preference David (the owner) stated or approved — name where it came from if the artifact doesn't show it.
- `Agent call:` a choice the agent made within its own authority, with the reasoning.
- `Agent inference:` an assumption or conclusion the agent drew without owner confirmation — say it is unconfirmed and what would confirm it.
Never present an agent call or inference as an owner decision.
If a CLAUDE.md rule was added or updated, note it here.
If something was explicitly ruled out, say so and why — saves the next session from relitigating it.]

## What Didn't Work
[Approaches that failed, dead ends, or things explicitly ruled out — so the next session
doesn't relitigate or retry them. Include why they failed when known.]

## What's Next
[Prioritized list. Lead with the single most important thing.
Be specific: name the file, PR, or component. Vague summaries don't help the next session.]

## Gotchas & Watch-outs
[Anything that bit us, workarounds in place, known fragile spots, or things to check before
touching related code. List any background shells or agents
from Step 1c that have run longer than about 30 minutes, each with how long it has run.
When in doubt, over-document here.]
```

**Intent provenance:** a receiver must be able to tell owner-stated intent from the agent's own
calls and inferences. In `Decisions Made`, use the `Owner decision:`, `Agent call:` and
`Agent inference:` labels above. Elsewhere, attribute an intent to the owner only when the session
actually observed them state it; if it came secondhand, name that source and mark it unconfirmed.
Never turn an inference into an owner decision to make the handoff read cleaner, and do not
invent an owner decision to fill a section.

**Pointer-first:** every bullet names its artifact and adds one clause on *what matters there* —
never a prose copy of what the artifact already carries. A reader with the repo open should be
following pointers, not rereading a summary of commits they can `git show`. This is not brevity
for its own sake: a restatement drifts from the artifact the moment either changes, and the
handoff is the copy that goes stale. The reasoning, the constraint, the thing that will bite the
next session — that is what belongs here, because it exists nowhere else.

The exception is anything with no artifact to point at: a decision made in conversation, a dead
end that produced no commit, a gotcha discovered while debugging. Those get written out in full,
because there is nothing to link to.

**Frontmatter rules:**

- Copy `head`, `branch`, `worktree`, and `created_at` **verbatim** from the anchor block — never
  from memory, never re-derived. Quote every value. `/pickup` in another worktree uses `branch`
  and `worktree` to say which session a handoff belongs to.
- **Omit `head`** when the anchor block reports an unborn HEAD, and omit `branch`, `head`, and
  `worktree` outside a git repo. An omitted field is correct; a placeholder like `unborn` is not — `/pickup`
  parses `head` as a hex sha and a non-hex value silently disables the anchor path.
- **`resume_focus` must be valid YAML.** In the double-quoted value escape `\` as `\\` and `"` as
  `\"`, and collapse any newline to a space — a raw quote in the focus text ends the scalar early
  and makes the whole block unparseable.
- `/pickup` parses this block to compute commits-since-handoff, so `head` must be the HEAD *at
  write time*. Where the auto-commit in Notes actually runs, it lands one commit after `head`, and
  `/pickup` names that lone `docs: update handoff` as the handoff's own commit rather than drift —
  but it is skipped when `HANDOFF.md` is gitignored or other changes are pending, in which case
  there is no offset at all.

**Quality bar:** Every bullet should be specific enough that someone who wasn't in this session
knows exactly what happened and what to do next. No vague summaries. Pointer-first is how that
bar is met, not a relaxation of it — an artifact reference with no clause on why it matters
fails the bar just as a vague summary does.

**Redaction pass — run this on the draft, before the write:** scan for secrets, credentials,
tokens, private keys, connection strings, internal hostnames/IPs, and personal information the
next session does not need. Redact or generalize rather than delete the context: "the API key"
not the key, "the VPS" when the hostname adds nothing, "the customer" when the name is not the
point. Keep what the next session actually needs to act — *which* credential was rotated and
where it lives, not its value.

Do **not** rely on the pre-commit scanner. Gitleaks and friends match token *shapes* in staged
diffs; a credential described in prose, a hostname in a command you pasted, or a name in a
"decisions made" bullet all sail straight through. In most repos the Notes step below commits
and pushes this file, so an unredacted draft leaves the machine — and a redaction applied after
the push is too late. (Repos that gitignore `HANDOFF.md`, like this one, still get the pass:
local-only today is not local-only forever.)

### Step 2b — Mirror to the shared store

Right after the write, copy `HANDOFF.md` into this branch's slot in the store. It's a copy, not a
symlink: symlinks break on Windows and WSL checkouts. Outside a git repo this does nothing.
```bash
if git rev-parse --git-dir >/dev/null 2>&1 && [ -f HANDOFF.md ]; then
  GCD=$(git rev-parse --git-common-dir) && D="$(cd "$GCD" && pwd -P)/handoffs"
  B=$(git branch --show-current)
  SLUG=$(printf '%s' "${B:-detached-$(git rev-parse HEAD 2>/dev/null)}" | sed -e 's/%/%25/g' -e 's#/#%2F#g')
  mkdir -p "$D" && cp HANDOFF.md "$D/$SLUG.md" && echo "(handoff mirrored to the shared store: $D/$SLUG.md)"
fi
```
If the copy fails, say so in Step 4. `HANDOFF.md` is still written, but sessions in other
worktrees have no confirmed mirror of this handoff. An older copy may still exist.

### Step 3 — Check for blockers
Before confirming, scan for anything that would block the next session and call it out explicitly if found:
- Open PR with unresolved review comments → list them
- Uncommitted changes that should be stashed or committed first
- A decision that's still open / needs input from someone else

### Step 4 — Confirm

After the write, the shared-store mirror and the Notes commit/push check have run, reply with:
- "✅ HANDOFF.md written."
- **Destination and retention**, using the actual paths and outcome (not placeholders):
  - `HANDOFF.md`: give the absolute path and this write's outcome. Use `local-only` with the
    reason, `committed locally, not pushed` with the commit and reason, or `pushed` with the
    remote name, destination branch and commit. Outside Git, report a local-only file.
  - Shared store: give the actual path when the mirror succeeded. The mirror is local to this
    clone and host, visible from its other worktrees and retained after worktree removal. If
    mirroring failed or was skipped, report that no fresh mirror was confirmed and why.
  - Retention: a later handoff in the same worktree overwrites its working file. A successful
    mirror for the same branch replaces the previous shared copy. Removing the worktree loses
    its working copy, and removing the clone's shared Git directory loses the mirror and any
    Git history held only there. A pushed commit remains retrievable while the remote retains
    it and another clone can fetch it. Outside Git, the working file is the sole local copy.
  - Apply the redaction pass to this report too. Use the Git remote name (such as `origin`).
    Generalize sensitive path components and error details before reporting them.
- A 2-sentence plain-English summary of session state — what shipped and what's in flight
- If there are immediate blockers: "⚠️ Before next session: [specific thing]"
- If Step 1c found work running over 30 minutes, add the line "⚠️ Still running in the background: [what, how long]"

## Metered chats: a saved handoff to a fresh chat

A metered chat pays for its whole context again on every turn: a long-lived OpenCode Go chat
re-read about 130k cached tokens a turn (VIL-1367). On a metered lane the default is therefore a
saved handoff to a fresh chat at a safe seam, not one chat kept for ever. A chat on no lane skips
this section.

The policy is `metered_chat_policy.py` in the plugin's `scripts/` (`<base directory>/../../scripts/`;
its header is the full contract), and its lanes and limits are in `metered_chat_policy.json`
beside it. Each lane is one harness and one provider. The shipped lane is the OpenCode Go pilot:
harness `opencode`, provider `opencode-go`, one active work chat plus at most one idle, and a
reminder at 100 assistant turns or 150,000 context tokens. These are pilot settings: tune them,
or add a lane for another harness or provider, in that file (or pass `--config <file>`), not in
the skill. One more pilot default needs no setting: targeted source reads. Read what a step needs
(a search, a line range, one function), not whole files, logs or histories, and let a fresh chat
start from the handoff and its pickup record, not from the old chat.

**When.** At each safe seam (the work is committed or recorded and no step is half done), and
whenever the chat's counts are known, write its chat record (chat id, harness, provider,
`assistant_turns`, `context_tokens`; the script's header says how; the caller supplies the
counts) to a file outside the repo, and run:

```bash
python3 -I "<base directory>/../../scripts/metered_chat_policy.py" remind --chat "<chat record file>" --seam
```

Leave out `--seam` when the chat is not at a seam. Act on the `HANDOFF:` line:

- `not needed` or `not yet`: carry on.
- `at the next safe seam`: finish the step under way, then run it again at the seam with `--seam`.
- `now` or `allowed now` (a normal seam can hand off before the thresholds): save the handoff
  (this skill's Steps 1 to 4 in a repo; elsewhere, the same sections in a file), then write its
  pickup record:

  ```bash
  python3 -I "<base directory>/../../scripts/metered_chat_policy.py" remind --chat "<chat record file>" --seam --handoff "<the saved handoff's path or message id>" --record-out "<a new file outside the repo>"
  ```

  The pickup record is the file `--record-out` names. Send the saved handoff's reference and the
  pickup record to whoever directs this chat, then end the turn and do no more work on it. This chat
  keeps custody of the work until a person confirms the pickup.

**Starting the successor is manual and advisory.** A person starts the successor chat and
confirms its pickup. Nothing in this skill or the script starts a chat, sends a message to
either chat, or closes or moves one. Before starting it, the person may run the admission check
on a chat list: every chat on this host they know of on this lane, the predecessor included,
with its state (`active`, `idle` or `settled`, as the script's header defines them):

```bash
python3 -I "<base directory>/../../scripts/metered_chat_policy.py" admit --harness "<harness>" --provider "<provider>" --chats "<chat list file>" --predecessor "<the predecessor's chat id>"
```

`ADMIT: yes` allows the start. Every other result means start nothing:

- `ADMIT: no - predecessor <id> is settled: its work already passed to a successor, ...`,
  whatever else the line names: the list says the work already passed, so this is a replayed
  handoff.
- `ADMIT: unknown - <what>` (for example `predecessor <id> is not a chat of lane <lane> in the
  list`, or a chat list entry whose state is not `active`, `idle` or `settled`): correct what
  the line names, then run the check again.
- `ADMIT: no - <n> active chats after the launch, max_active <m>` (or `<n> idle chats after the
  launch, max_idle <m>`), or `ADMIT: wait - predecessor <id> is active; ...`: run the check again
  when the lane has room (for `wait`, once the predecessor is idle).

The successor shows the pickup record's `ack` line in its first reply (`dv:pickup`, "Metered
chats"). To confirm the pickup, the person may run `verify-pickup` on that reply, with the
successor's chat id as they know it:

```bash
python3 -I "<base directory>/../../scripts/metered_chat_policy.py" verify-pickup --record "<pickup record>" --reply "<reply file>" --successor "<the successor's chat id>"
```

**Enforced and advisory.** The script enforces its own decisions on the inputs it is given: the
thresholds and limits, `unknown` for an unreadable or malformed input, a state it doesn't know
or a null provider on the lane, `wait` for a busy predecessor, `no` for a settled one, and
`verify-pickup` passing only on the exact ack line from the given successor id, on a record with
every field of its schema and a saved handoff. It runs no process and opens no connection, so it
can't start, message, close or move a chat. Everything else is advisory: the counts and the chat
list are the caller's word, nothing makes a chat run `remind` or stop after its hand-over, and
nothing stops a start that skips `admit` (the Orca UI, `orca agent launch`, `orca orchestration
send --chat new`). Starting the successor and confirming its pickup are a person's steps. Orca's
`orca agent list --json` gives each chat's harness (`agent`) and a state, but not its provider,
and not whether a finished chat still holds work, so it can't fill the chat list alone. That is
the enforcement gap. Orca 1.4.277 documents a plugin hook that can refuse a launch
(`agent.launch.before`), but for an agent CLI started in a terminal, with no provider in its
event; whether a chat or a bot's new chat fires it was not checked, and a trusted plugin needs
David's approval to install, so this pilot does not use it.

## Notes
- Overwrites existing HANDOFF.md — it's always current-session state, not a history log. A
  pre-0.4.0 file without frontmatter is overwritten the same way; nothing is parsed from it
- The store holds one file per branch, so a session only ever overwrites its own branch's
  handoff. Two sessions on the *same* branch, or in the same directory, still collide: the rule
  is one session per worktree
- Commits `HANDOFF.md` only from the default branch. On a feature branch the store already keeps
  the handoff, and committing it there would make every parallel branch's copy conflict at merge
- Commits the file automatically if there are no other uncommitted changes:
  ```bash
  # The default branch: origin/HEAD, else a local main/master. Unknown → no commit (fail closed:
  # committing on a feature branch is the case this rule exists to prevent).
  DEFAULT=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's@^origin/@@')
  [ -z "$DEFAULT" ] && git rev-parse -q --verify refs/heads/main >/dev/null && DEFAULT=main
  [ -z "$DEFAULT" ] && git rev-parse -q --verify refs/heads/master >/dev/null && DEFAULT=master
  if git check-ignore -q HANDOFF.md; then
    echo "(HANDOFF.md is gitignored in this repo — local-only by design; skipping commit)"
  elif [ -z "$DEFAULT" ]; then
    echo "(default branch unknown — origin/HEAD unset and no local main/master; HANDOFF.md not committed)"
  elif [ "$(git branch --show-current)" != "$DEFAULT" ]; then
    echo "(feature branch — HANDOFF.md not committed; this branch's handoff lives in the shared store)"
  elif [ -n "$(git status --porcelain | grep -v '^.. HANDOFF\.md$')" ]; then
    echo "(other uncommitted changes present — skipping the handoff commit; say so in the confirmation)"
  elif git add HANDOFF.md && git commit -m "docs: update handoff"; then
    if git remote | grep -q .; then
      git push || echo "!! committed HANDOFF.md locally but the PUSH FAILED — report this before Step 4; the handoff is not on the remote"
    else
      echo "(no remote — skipping push)"
    fi
  else
    echo "!! HANDOFF.md could not be staged or committed — report this, do not continue silently"
  fi
  ```
  **Never `git add -f` a gitignored `HANDOFF.md`** — repos that ignore it (this one does) keep it
  local-only deliberately, and force-adding would commit session state the repo has opted out of.
  A skipped commit is a normal outcome there, not a failure. The porcelain guard enforces the
  other-uncommitted-changes rule in the block itself rather than leaving it to prose — staged
  changes would otherwise ride along in the handoff commit. A failed push is reported, not
  swallowed: the commit exists locally but the handoff is not on the remote, so say so in Step 4
  rather than confirming a clean write. If the commit or push fails, surface the failure rather
  than continuing silently.
- Pairs with `/pickup` — the next session starts there
