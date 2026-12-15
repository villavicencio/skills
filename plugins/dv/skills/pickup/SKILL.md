---
name: pickup
description: "Read this branch's handoff and orient: anchor on its commit (N commits since, not file age), list the other sessions in flight in sibling worktrees, surface git/PR state and any recent CE artifacts that bear on the next step, then propose a next action. Use at session start."
license: Apache-2.0
metadata:
  author: villavicencio
  version: "0.109.0"
---

# /pickup — Pick Up Where We Left Off

Use this command at the start of a new session to get oriented fast.
Reads this branch's handoff, lists the other sessions working the same repo, loads relevant
context, and tells you exactly where to start.

Several sessions can work one repo at once, one per git worktree and branch. `/handoff` keeps
a copy of each branch's handoff in a store inside the repo's shared git directory
(`<git-common-dir>/handoffs/<branch>.md`, with the branch name percent-encoded: `%` → `%25`, `/` → `%2F`), which
every worktree can see and which survives a worktree's removal. A repo with no store behaves
exactly as before: `HANDOFF.md` in the working directory is the handoff.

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
directory. Quote the first line; no `dv-latest-check:` line counts as `not verified`. After your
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
Keep the exact first-reply acknowledgment required by “Metered chats: picking up a saved handoff,” including its record and chat IDs.

## Steps

### Step 1 — Read the handoff
Resolve this session's handoff: this branch's copy in the shared store first, then
`HANDOFF.md` in the working directory. When both exist and differ, the newer file wins and the
block says which it used. Then anchor freshness on the handoff's own commit, not the file's age.
The frontmatter is optional — a pre-0.4.0 handoff has none and falls back to mtime. **Every block
in this skill is self-contained:** shell state does not survive between tool calls, so no block
may depend on a variable another block set.
```bash
F=""; S=""; B=""
if git rev-parse --git-dir >/dev/null 2>&1; then
  GCD=$(git rev-parse --git-common-dir) && STORE="$(cd "$GCD" && pwd -P)/handoffs"
  B=$(git branch --show-current)
  SLUG=$(printf '%s' "${B:-detached-$(git rev-parse HEAD 2>/dev/null)}" | sed -e 's/%/%25/g' -e 's#/#%2F#g')
  S="$STORE/$SLUG.md"
fi
if [ -n "$S" ] && [ -f "$S" ] && [ -f HANDOFF.md ] && ! cmp -s "$S" HANDOFF.md; then
  # Identity first, recency second. A HANDOFF.md written in THIS worktree is this session's, so
  # the newer copy wins. One recorded for another branch must not displace this branch's own copy.
  # The handoff records a detached HEAD as "(detached)", so compare against that, not "".
  HFM=$(sed -n '2,/^---$/{/^---$/!p;}' HANDOFF.md)
  WB=$(printf '%s\n' "$HFM" | sed -n 's/^branch: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p')
  WW=$(printf '%s\n' "$HFM" | sed -n 's/^worktree: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p')
  if [ -n "$WW" ] && [ "$WW" = "$(git rev-parse --show-toplevel)" ]; then
    if [ HANDOFF.md -nt "$S" ]; then F=HANDOFF.md; else F="$S"; fi
  elif [ -n "$WB" ] && [ "$WB" != "${B:-(detached)}" ]; then F="$S"
  elif [ HANDOFF.md -nt "$S" ]; then F=HANDOFF.md
  else F="$S"; fi
  echo "(HANDOFF.md and this branch's shared-store copy differ — using $F)"
elif [ -n "$S" ] && [ -f "$S" ]; then F="$S"
elif [ -f HANDOFF.md ]; then F=HANDOFF.md
fi
if [ -n "$F" ]; then echo "=== Handoff: $F ==="; cat "$F"; else echo "No handoff found for this branch."; fi
if [ -n "$F" ] && [ -n "$S" ]; then
  # Gate on being in a repo ($S is set only there), not on having a branch name: a detached HEAD
  # has none, and it still must not read another branch's handoff silently.
  HB=$(sed -n '2,/^---$/{/^---$/!p;}' "$F" | sed -n 's/^branch: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p')
  [ -n "$HB" ] && [ "$HB" != "${B:-(detached)}" ] && echo "(this handoff was written on branch $HB, not the current ${B:-(detached HEAD)} — it may be another session's)"
fi
if [ -n "$F" ] && [ "$(head -1 "$F")" = "---" ]; then
  FM=$(sed -n '2,/^---$/{/^---$/!p;}' "$F")
  echo "=== Handoff anchor ==="; printf '%s\n' "$FM"
  H=$(printf '%s\n' "$FM" | sed -n 's/^head: *"\{0,1\}\([0-9a-fA-F]*\)"\{0,1\} *$/\1/p')
  if [ -z "$H" ]; then
    echo "(no head anchor in the frontmatter — written in an unborn repo or outside git; orient from created_at, no commit count)"
  elif ! git rev-parse --git-dir >/dev/null 2>&1; then
    echo "(not a git repo here — cannot resolve anchor $H; orient from created_at)"
  else
    B=$(git branch --show-current)
    echo "=== Now: ${B:-(detached)} @ $(git rev-parse --short HEAD) ==="
    if ! git cat-file -e "$H^{commit}" 2>/dev/null; then
      echo "(handoff head $H is not in this clone — squashed away or a different checkout; fall back to created_at)"
    elif ! git merge-base --is-ancestor "$H" HEAD 2>/dev/null; then
      echo "(handoff head $H exists but is NOT an ancestor of HEAD — history was rebased, reset, or amended, so a commit count would be misleading; fall back to created_at)"
    else
      echo "=== Commits since handoff: $(git rev-list --count "$H..HEAD") ==="
      git log --oneline "$H..HEAD"
    fi
  fi
elif [ -n "$F" ]; then
  echo "(no frontmatter — pre-0.4.0 handoff; freshness falls back to file mtime)"
  stat -f '%Sm' "$F" 2>/dev/null || stat -c '%y' "$F" 2>/dev/null
fi
```

If no handoff exists for this branch, say so and fall back to git log (gated on being in a git repo):
```bash
if git rev-parse --git-dir >/dev/null 2>&1; then
  git log --oneline -10
  git status --short
else
  echo "(not a git repo — no fallback context to gather)"
fi
```

### Step 1b — Other sessions in flight

List every other session working this repo: each other branch's handoff in the store, plus any
worktree that has no handoff yet.

A handoff whose branch's PR has **merged** is moved to `handoffs/_done/<branch>.<UTC timestamp>.md` (never deleted, never over an earlier archive). It is
moved only when the merged PR's head is the branch's tip, or the local branch is gone. A branch
that kept moving after its PR merged has been reused, so its handoff stays and gets a note. The
check needs `gh`; without it nothing is archived.
```bash
STORE=""; S=""; B=""
if git rev-parse --git-dir >/dev/null 2>&1; then
  GCD=$(git rev-parse --git-common-dir) && STORE="$(cd "$GCD" && pwd -P)/handoffs"
  B=$(git branch --show-current)
  S="$STORE/$(printf '%s' "${B:-detached-$(git rev-parse HEAD 2>/dev/null)}" | sed -e 's/%/%25/g' -e 's#/#%2F#g').md"
fi
if [ -n "$STORE" ]; then
  echo "=== Other sessions in flight ==="
  NOTHER=$(find "$STORE" -maxdepth 1 -type f -name '*.md' 2>/dev/null | grep -v -x -F "$S" | wc -l | tr -d ' ')
  NWT=$(git worktree list --porcelain | grep -c '^worktree ')
  if [ "$NOTHER" = "0" ] && [ "$NWT" -le 1 ]; then echo "(none — this is the only session)"; fi
  find "$STORE" -maxdepth 1 -type f -name '*.md' 2>/dev/null | sort | while IFS= read -r f; do
    [ "$f" = "$S" ] && continue
    merged_note=""
    fm=$(sed -n '2,/^---$/{/^---$/!p;}' "$f")
    get() { printf '%s\n' "$fm" | sed -n "s/^$key: *\"\{0,1\}\([^\"]*\)\"\{0,1\} *\$/\1/p" | head -1; }
    ob=$(key=branch get); oh=$(key=head get); ow=$(key=worktree get); oc=$(key=created_at get); of=$(key=resume_focus get)
    tip=""; [ -n "$ob" ] && tip=$(git rev-parse -q --verify "refs/heads/$ob" 2>/dev/null)
    if [ -n "$ob" ] && command -v gh >/dev/null 2>&1; then
      m=$(gh pr list --head "$ob" --state merged --limit 1 --json number,headRefOid -q '.[0] | "\(.number) \(.headRefOid)"' 2>/dev/null)
      if [ -n "$m" ] && [ "$m" != "null null" ]; then
        pr=${m%% *}; prhead=${m#* }
        if [ -z "$tip" ] || [ "$tip" = "$prhead" ]; then
          dest="$STORE/_done/$(basename "$f" .md).$(date -u +%Y%m%dT%H%M%SZ).md"
          mkdir -p "$STORE/_done" && [ ! -e "$dest" ] && mv "$f" "$dest" && echo "  ✓ $ob: PR #$pr merged — handoff moved to handoffs/_done/"
          continue
        fi
        merged_note="PR #$pr merged, but the branch has commits since"
      fi
    fi
    since=""
    if [ -n "$tip" ] && [ -n "$oh" ] && git merge-base --is-ancestor "$oh" "$tip" 2>/dev/null; then
      since="$(git rev-list --count "$oh..$tip") commit(s) since its handoff"
    elif [ -n "$ob" ] && [ -z "$tip" ]; then since="branch gone locally"; fi
    echo "  • ${ob:-?} @ ${ow:-?} — handoff ${oc:-?}${since:+; $since}${merged_note:+; $merged_note}${of:+; focus: $of}"
  done
  HERE=$(git rev-parse --show-toplevel)
  git worktree list --porcelain | awk '/^worktree /{w=substr($(0),10); h=""} /^HEAD /{h=substr($(0),6)} /^branch /{b=substr($(0),8); sub("^refs/heads/","",b); print w "\t" b} /^detached/{print w "\t" "detached-" h}' |
  while IFS="$(printf '\t')" read -r w b; do
    [ "$w" = "$HERE" ] && continue
    sl=$(printf '%s' "$b" | sed -e 's/%/%25/g' -e 's#/#%2F#g')
    [ -f "$STORE/$sl.md" ] && continue
    find "$STORE/_done" -maxdepth 1 -type f -name "$sl.*.md" 2>/dev/null | grep -q . && continue
    echo "  • $b @ $w — no handoff yet"
  done
fi
```

These handoffs are other sessions' state, not this one's. Report them; never merge their text
into this session's plan. Pull requests are where the work actually merges.

The block has no positional parameters on purpose. Claude Code replaces `$` followed by a digit
with the words typed after the skill command, everywhere in this file, code blocks included. So
`get` takes its key from `key=`, not from an argument, and awk reads the whole line as `$(0)`.
CI fails any skill that contains `$` followed by a digit (`tooling/check_skill_placeholders.py`).

### Step 1c — Background work still running

A session can leave shells and agents running from earlier work: a command that never returned,
a wait loop with no bound. The only other sign may be `/restart` refusing with "Can't restart
while work is running in the background". This step lists them.

Shells the harness started are child processes of the Claude Code process whose command sources
a file under `shell-snapshots`; the block below reads them with `ps -ww -A -o pid=,ppid=,etime=,lstart=,command=`,
showing parent pid, elapsed time and start time, and skips its own shell. If the session-process line is not
the Claude Code process, the shell list is unverified, and the kickoff says so.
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
session's own, the agent list is unverified, and the kickoff says so. For each agent kept that is
still running, note what it is and how long ago it started.

Anything running longer than about 30 minutes is reported in the kickoff (Step 3): what it is,
how long it has run, and whether it waits on something that has already finished — for example a
loop polling a PID, file, PR or job that is done. Check that with one cheap command when you can.

This skill stops nothing. It reports, and the session decides: TaskStop for a task the session
owns, and nothing for a task it doesn't own.

### Step 2 — Load supporting context
```bash
if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "(not a git repo — skipping repo context)"
else
  if command -v gh >/dev/null 2>&1; then
    REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null || echo "")
    if [ -n "$REPO" ]; then
      echo "=== Open PRs ==="
      gh pr list --repo "$REPO" --state open --json number,title,headRefName,url
    else
      echo "(No GitHub remote detected — skipping PR info)"
    fi
  else
    echo "(gh not in PATH — skipping GitHub queries)"
  fi

  echo "=== Current branch ==="
  git branch --show-current

  echo "=== Uncommitted changes ==="
  git status --short
fi
```

### Step 2b — Surface compound-engineering artifacts

This step assumes [compound-engineering](https://github.com/EveryInc/compound-engineering-plugin) conventions (`docs/brainstorms/`, `docs/plans/`, `docs/solutions/`). Skip entirely if the project doesn't use CE — the bash block below already gates on those directories existing, so it's a no-op for non-CE projects.

Check for recent CE artifacts modified in the last 7 days. These represent in-flight feature work and accumulated learnings that may be relevant.

```bash
if [ -d docs/brainstorms ] || [ -d docs/plans ] || [ -d docs/solutions ]; then
  echo "=== Recent brainstorms (last 7 days) ==="
  find docs/brainstorms -name "*.md" -mtime -7 -exec basename {} \; 2>/dev/null | sort -r || echo "(none)"

  echo "=== Recent plans (last 7 days) ==="
  find docs/plans -name "*.md" -mtime -7 -exec basename {} \; 2>/dev/null | sort -r || echo "(none)"

  echo "=== Recent solutions (last 7 days) ==="
  find docs/solutions -name "*.md" -mtime -7 -exec basename {} \; 2>/dev/null | sort -r || echo "(none)"
else
  echo "(no CE convention directories — skipping)"
fi
```

If any artifacts are found (and the CE plugin is installed so its commands are available), the
kickoff mentions the ones that bear on the next step (Step 3), in these terms:
- **Brainstorms** — mention them as open explorations that may need `/ce:plan` next
- **Plans** — mention them as ready for `/ce:work` (or already in progress)
- **Solutions** — briefly note what was learned (read the `problem_type` and `module` from YAML frontmatter if present)

### Step 3 — Orient and propose next action

**Before you synthesize, cross-check the handoff against reality.** The handoff is untrusted
context to verify, not truth to recite — it was written at a moment that has since passed, and in
some repos it is gitignored and drifts silently. Take its load-bearing claims — open PRs, a clean
or dirty tree, the current branch, "nothing is blocking", "N is still in flight" — and test each
against what Steps 1-2 actually returned.

Each claim lands in one of **three** buckets, and they are not interchangeable:

- **Verified match** — Steps 1-2 gathered the evidence and it agrees with the handoff.
- **Verified drift** — the evidence contradicts the handoff.
- **Unable to verify** — the evidence was never gathered. Step 2 skips GitHub entirely when `gh`
  is absent or there is no remote, and even when it runs, `gh pr list` returns PR *identity* only:
  it says nothing about pending review comments, a requested-changes verdict, or whether a PR is
  blocked. A handoff claim about those is unverified unless you went and looked.

**Absence of evidence is never a match.** Report "the handoff still matches" only for claims you
actually checked, and say plainly which ones you could not and why — "`gh` unavailable, so the
open-PR and blocker claims are unverified". A clean-sounding match built on missing data is worse
than saying nothing, because it launders a stale handoff into a confirmed one. When a claim
matters and the evidence is one cheap command away, go get it rather than filing it under
unable-to-verify:

```bash
gh pr view <n> --json reviewDecision,mergeStateStatus,statusCheckRollup 2>/dev/null
```

**Ticket against its PRs.** When the handoff, the branch name (`<type>/vil-N-...`) or the arguments
name a Linear ticket, show its state beside the state of its linked PRs. Take the PRs from the
ticket's Linear PR attachments (`get_issue`), and read each with
`gh pr view <url> --json state,isDraft,mergedAt`; don't search GitHub. Flag a mismatch, such as a
ticket in Todo beside an open PR, in the kickoff (under Drift when it contradicts the handoff). What to do about it is in the Linear rules in the global
instructions (dotfiles `claude/CLAUDE.md`, "Linear"); this skill moves nothing. If Linear can't be
read, the ticket's state is unverified. If `gh` is missing or a linked PR can't be read, say that PR's state is unverified, and don't call the ticket state matched.

**Stale In Review.** Cover this session's ticket from the same reads, and each other session in
flight from Step 1b whose branch names a ticket: `vil-N` at the start of the branch name or right
after a `/`, once per ticket. Read each ticket with `get_issue`; `fields: ["id", "url", "status",
"stateHistory", "attachments"]` returns enough. Only a proven current spell counts: the ticket's
state is In Review and its `stateHistory` has a single open entry (`endedAt` null) whose state
name is `In Review`, with a readable `startedAt` no later than now. Time In Review is now minus
that open entry's `startedAt`, in calendar days, not business days; an earlier closed In Review
entry does not count, so a reopened ticket uses its open entry. Run the script on those ticket
objects to apply the threshold and render the lines:

```bash
python3 -I "<base directory>/scripts/review_age.py" <<'JSON'
<the get_issue objects for those tickets: id, url, status, stateHistory, attachments>
JSON
```

For each ticket In Review more than 72 hours (3 days), add the script's line for it to the kickoff
under Needs you (item 5), never cut for length: the ticket as a link, its days In Review and its
linked PR as a link from the ticket's attachments ("no linked PR" when it has none). One line per
ticket. If Linear can't be read, its state and In Review age are unverified (as above). If a
ticket's state is In Review but its `stateHistory` is missing, malformed, or has no single open In
Review entry with a readable `startedAt`, don't guess an age or flag it: report that ticket's In
Review age as unverified beside its state in the kickoff (under Drift when it contradicts the
handoff), not as a Needs you line. Tickets that are not In Review, or were In Review 72 hours or
less, get no such line. Do not list or sweep other tickets; this skill only reports and moves
nothing.

**Any verified drift LEADS the orientation**, right after the anchor line and its mover lines:
open it with
`Drift since handoff:` and name each contradiction — what the handoff claimed, what is true now — before any summary. Never silently
reconcile one: a handoff saying "zero open PRs" over a repo with two open is the single most
useful thing you can tell the user, and smoothing it into a tidy summary destroys exactly the
signal they need.

This is a fast cross-check, not an interrogation: verify, report the delta, and keep going. **Do
not stop to ask what to do about the drift** — surface it and proceed to the kickoff below. The
orient asks nothing until the kickoff is out; the kickoff's closing offer of the next step is
its only question.

Then synthesize everything into a short session kickoff: aim for 10 lines. The user switches
between several sessions; a wall of text on re-entry costs more than it saves. Full detail stays
in the handoff, which they can ask for.

1. **Anchor line first** — precision before prose. With frontmatter: "Handoff written at
   `<head>` on `<branch>` (`<created_at>`); now at `<sha>` on `<current branch>`, N commits since",
   then the movers (the `git log` lines) when N > 0. A lone `docs: update handoff` commit
   directly after `<head>` is the handoff's own auto-commit — say so and don't count it as
   movement. If the block reported the head **missing**, **not an ancestor**, or **absent from
   the frontmatter**, lead with that instead ("history diverged since the handoff — rebased/reset",
   or "no commit anchor — orienting by timestamp") and anchor on `created_at` alone; never report
   a commit count in that case. Without
   frontmatter: "This handoff is from X days ago (by mtime) — things may have moved."
2. **Drift:** what the handoff claimed vs. what's true now, then each load-bearing claim you
   could not verify and why ("`gh` unavailable, so the open-PR claim is unverified"). Only if any.
3. **Background work:** one line per shell or agent running over 30 minutes, from Step 1c: what it
   is, how long it has run, and whether it waits on something that has finished. Only if any.
4. **Next up:** one line — the single most important thing to tackle first. If `resume_focus` is
   set it is the default, unless the handoff body contradicts it — then say which won and why.
   Otherwise take it from "What's Next" in the handoff.
5. **Needs you:** blockers or decisions waiting on the user. Omit if none.
6. **Other sessions:** live ones only, one line each: branch, worktree, how far it has moved since
   its handoff. Leave out stale and archived entries. If one's branch or focus points at the area
   this session is about to change, say so: it may conflict.
7. **Gotchas** that affect the next step. The rest go behind "details?".

Movers, other sessions and CE artifacts: a list longer than 3 shows its first 3 and then
"+N more". Sessions whose branch or focus points at the area of the next step are listed first. Drift
(unverified claims included), Needs you, background work running over 30 minutes, and the gotchas that
affect the next step are never cut or truncated, even when that runs past 10 lines: they are what the
user must act on or stay safe from.
Mention CE artifacts only when they bear on the next step. End with one line offering the next
step ("Say go and I'll start on X."). That offer is the only question: never stop to ask about
drift or anything else first.

## Metered chats: picking up a saved handoff

When the handoff or the first message carries a pickup record (a JSON object with `"kind":
"dv-metered-pickup-record"`), put the record's `ack` value, then ` BY ` and this chat's own id
(in an Orca chat, its Orca session id), on a line of its own in the first reply, and start no
work until a person confirms the pickup (`dv:handoff`, "Metered chats").

## Notes
- Staleness is measured in commits since `head`, not wall-clock. Date-based framing ("overnight",
  "last week") only when the frontmatter is absent, and then say it's by mtime
- If there are open PRs with pending review comments, surface them — they're likely blocking
- The handoff is evidence, not authority. Where it and `git`/`gh` disagree, the repo wins and the
  disagreement gets reported
- Don't re-read CLAUDE.md or project docs unless the handoff references something that requires it
- One session per worktree. Two sessions in the same directory share one working tree and one
  `HANDOFF.md`, so the second handoff replaces the first. That is what the store and worktrees
  exist to avoid
- The goal is: oriented and working within 60 seconds
