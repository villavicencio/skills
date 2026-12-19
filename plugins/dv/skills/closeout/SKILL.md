---
name: closeout
description: "Close out a finished worktree session and brief the parent session in the main checkout. Verifies from git, gh and the tracker (not from memory) the ticket, the session's PRs, what the worktree holds that is uncommitted, only here or not on the default branch, and the main checkout against its upstream; a check that cannot run makes the verdict 'not confirmed safe'. Archives the session's handoff when safe, then writes a plain-text note for the parent (what shipped, tickets filed or changed, things noticed and not filed, decisions waiting, cleanup, whether to reply), attempts to copy it to the clipboard and sends it to the parent once it can reach and verify it, and says whether the worktree is safe to delete and what would be lost if not. Never removes the worktree without a yes. Use when the user says \"close out this worktree\", \"is this worktree safe to delete\" or \"wrap up this worktree\". NOT for work that continues in a later session (that is dv:handoff), NOT for merging a PR or deleting a merged branch."
license: Apache-2.0
metadata:
  author: villavicencio
  version: "0.111.0"
---

# /closeout — close out a finished worktree session

Use this when a session in a linked git worktree has finished its work. The parent session, the
one in the main checkout, knows nothing about this session. Closeout checks what is true, writes
the parent a note it can act on, and says whether the worktree can be deleted.

A handoff (`/handoff`) is for work that continues. A closeout is for work that is finished. If
the work is not finished, say so and suggest `/handoff` instead.

<closeout_args>
#$ARGUMENTS
</closeout_args>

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

Anything in the block above is context: a ticket id, a PR number, or something the note must
mention. Bare invocation takes none. "I" and "me" in this skill mean the user.

## Rules

- **Verify, don't recall.** Every state in the reply and the note (ticket, PR, merge, clean tree)
  comes from a command run in this closeout, not from what the session remembers doing.
- **Unable to verify is not a pass.** If `gh` is missing, the fetch failed or the tracker can't be
  read, say which fact is unverified. The worktree is then "not confirmed safe", never "safe".
- **Nothing is removed without my yes.** This skill never merges a PR, never deletes a branch and
  never removes the worktree on its own.
- **With a Head, ask me nothing.** When this project names a department Head, the section "With
  a Head" (below) changes the steps it names, and where it and a step differ, it wins. With no
  Head it does not apply, and every step runs as written.
- **Every block is self-contained.** Shell state does not survive between tool calls. The blocks
  take no positional parameters, and awk reads the whole line as `$(0)`: Claude Code replaces `$`
  followed by a digit everywhere in this file.

## Steps

Run the steps in this order: Step 1, Step 2, the pairing check before Step 4, Step 4, Step 3,
Step 5. They keep their numbers, and the sections below are in that run order. On the standing-yes
route the pairing check ("The pairing check before Step 4", below) runs before Step 4, so the
archive happens only after the check has passed. Step 4 (the handoff archive) runs before Step 3
writes and saves the note, so the note is written once, after the archive, and its Worktree
verdict and CLEANUP carry this turn's Step 4 result. When Step 4 is skipped (Step 2 did not say
safe to delete, the pairing check before Step 4 did not pass and its fallback applies, or the
losses it lists wait on my yes: no standing yes covers every one, Step 2), Step 3 follows Step 2
(and the check, when it ran) and the note
records that the archive has not run. Run the first block under "Optional: Orca delivery and
removal" before Step 3 as well (it only reads, and says when there is no Orca CLI): the removal
command Step 5 picks, which a cleared note names in CLEANUP, depends on it. Writing the note
again later (after my yes, after a recheck that found a change, or before the note's send) runs
Steps 1 and 2 again first, then Step 4 when its gate allows it, in the same order.

### Step 1 — Verify the worktree, its PRs and the main checkout

Read and follow [Step 1](references/worktree-verification.md) in full before deciding safety in Step 2. Read and rerun it whenever a closeout recheck calls for Step 1.

### Step 2 — Decide whether the worktree is safe to delete

Every verdict here means "by these checks". Git keeps state in more places than any list of
checks covers, so the reply and the note always carry the **Not checked** list below with the
verdict, and never say "safe" without it.

**Safe to delete** only when all of these hold:

- This is a linked worktree, not the main checkout.
- Nothing is uncommitted or untracked, `HANDOFF.md` aside.
- No commit is listed under "Commits here that are not on" the default branch.
- Every ignored entry is the same as the main checkout's. No ignored entry is "only here",
  "different", "not examined" or a nested git repo, on a build-output line or a top-level line.
- "Worktree-private git state" says none: an operation in progress, a per-worktree ref or
  per-worktree config goes with the worktree.
- No commit is listed as reachable only from this worktree's HEAD reflog or ORIG_HEAD.
- No submodule was listed under a `==` header (when the repo has submodules): its uncommitted,
  untracked or ignored entries, stashes, and commits on local branches that no remote-tracking
  branch has. Remote-tracking refs can be stale, so for a worktree with
  initialized submodules also apply the checks in `dv:orca-setup` Step 5 before any removal.
- No stash is listed as made on this branch or detached HEAD. A stash survives the removal but
  nobody will look for it, so name it.
- "Checks that did not run" says none. Any line there makes the verdict not confirmed safe.

**Safe once you accept losing** the listed items: every rule above holds except two, and what
breaks them is only this. Ignored entries that are not the same as the main checkout's are all
build output, whatever their kind: "only here", "different" or "not examined" (a nested git repo
is never build output; see below). Build output is
an entry inside a directory named `.venv/`, `venv/`, `node_modules/`, `__pycache__/`,
`.pytest_cache/`, `.mypy_cache/` or `.ruff_cache/`, at any depth (a setup step or the next run
recreates it), and Step 1 lists it on that name's `<name>/ (any depth)` line, never on a
top-level line. A top-level line named after a build-output directory (`.venv/  1 entries: …`)
is not build output: it holds what Step 1 kept off the build-output line, such as a nested repo.
The name must be a whole directory name: `myvenv/`, `venv_notes/` and a file named `venv` are not
build output. An entry under two such names (`node_modules/pkg/__pycache__/x.pyc`)
counts once, under the outermost. A nested git repository (kind `nested-repo`: a folder below the
worktree's top holding a `.git` file or folder, or both `objects/` and `refs/` directories, ignored or not, such as a `pip install -e git+…`
clone in `.venv/src/<pkg>/`; an initialized submodule is not one) is never build output, even
under a build-output name: it can hold unpushed commits, Step 1 lists it on its
top-level line and by path, and any one of them rules this verdict out. And commits listed as
reachable only from this worktree's HEAD reflog or ORIG_HEAD (usually commits amended or reset away; removal ends their recovery path).
The verdict names every build-output line Step 1 printed, in Step 1's order, whole and word for word as printed:
its name, entry count, directory count, every per-kind count (same as the main checkout, only
here, different, not examined), its fingerprint and its kinds hash, for example
`__pycache__/ (any depth): 666 entries in 87 directories: 600 same as the main checkout, 66 only here, 0 different, 0 not examined; fingerprint 3f9a0c1e2b7d; kinds hash 8c41d07e5a93`.
The per-kind counts and the kinds hash are in it because a change only to the main checkout's
copy that moves an entry between same, only here and different leaves the fingerprint as it was:
a later recheck that compares this line word for word (Step 5's, and `dv:director-mode`'s against
the note's Worktree line) sees that move only through them. The kinds hash covers each entry's
path and kind, so it changes even when two such moves offset each other (one entry moving from
same to only here while another moves from only here to same) and leave every per-kind count as
it was. A change to the main checkout's copy that leaves the entry's kind as it was (a copy
already different, edited again) shows in none of them; the worktree's copy it would lose is the
one this line already counts.
The verdict also names the reflog-only commits, after the build-output lines: `reflog-only commits: `
and Step 1's line for them, `<n> commit(s); list id <12 hex>`, then `: <the commits as listed>`,
or, when Step 1's line goes on with `; the first 50:` (more than 50 commits),
`; the first 50: <the first 50 as listed>`. The commits as listed are Step 1's lines under that
line, in its order, each without its leading spaces, joined by `; `. Nothing else wraps or
rewords them: no parentheses, no `1 commit,` for `1 commit(s);`. Between
`safe once you accept losing: ` and `, by these checks` the verdict holds only its losses, each
two joined by `; ` (Step 3, "The losses on the Worktree line", gives the forms), so that the
rechecks (Step 5's, and `dv:director-mode`'s against the note's Worktree line) and
`dv:director-mode`'s pairing script read it word for word. It is not "safe" until my answer for them is given: my yes, or a
standing yes that covers every one ("A standing yes for the losses", below). Nothing in Steps 4
and 5 that needs "safe" runs before that answer, and when no standing yes covers them, the
question that asks for it names the build-output lines and the reflog-only commits.

**A standing yes for the losses.** A standing yes I already wrote can be my answer for those
losses, in place of my yes to Step 5's question (with a Head, in place of the losses item: "With
a Head", "The losses"). It covers a listed loss (one build-output line, or the reflog-only
commits as one) only when all three of these hold, judged in this run and never inferred:

- **Where.** It is in the global instructions, this project's `AGENTS.md` or `CLAUDE.md` as the
  default branch has them (`git show <what Step 1 compared against>:AGENTS.md`), or memory, read
  from its file in this run. Words that only this branch has, or that this session wrote or
  changed, are not one.
- **What.** Its own words name that kind of loss, such as that build-output line's directory
  name, or commits reachable only from the reflog. Words that leave it unclear whether they cover
  the loss don't cover it.
- **Conditions.** Every condition its words state matches (for the reflog-only commits, for
  each commit), each shown by Step 1's output or a command run in this closeout, such as a merged
  PR in Step 1's PR list. A condition nothing in this run shows does not match, with one
  exception: a condition that this session has ended can't hold while it runs. That one is still
  to be met: the yes then covers only a removal made after this session has ended (Step 5,
  "Removal cleared"), and the note names it.

It gives my answer only when every listed loss is covered, by one standing yes or several. If any
loss is not covered, none is: all of them wait on my yes, as with no standing yes. They wait the
same way when the check file that quotes it still fails the pairing check before Step 4 after its
one fix ("The pairing check before Step 4", below): that run's note can't show the pairing
`dv:director-mode`'s check 1 needs, so for the rest of that run no standing yes covers the
losses, wherever a step asks whether one does (Step 3's cases, Step 5's removal and its
question, "With a Head"). The yes is
not withdrawn: its words stay in their source, and a later run judges it afresh. Each run
judges this afresh against its own Step 2 verdict; a standing yes is not a yes to one verdict.
The verdict does not change: it stays `safe once you accept losing: …`, and the note quotes each
covering yes on a line of its own (Step 3, "The note follows Step 4", case 1).

Safe to delete is about data. Whether a given removal command can do it is separate: see the
initialized-submodule case in Step 5.

**Not checked** (a fixed list; copy it into the reply and the note under the verdict):

- Tags created inside a submodule. A tag-only commit there is lost with the clone; push such tags
  by hand.
- Whether a submodule's remote-tracking refs are current. They can be stale, so "on no
  remote-tracking branch" is a strong hint, not proof.
- Anything outside git's view of the worktree that refers to it: editor or tool state, running
  processes, paths written into other repos' configuration.
- An ignored file compared only by content with the main checkout's copy, not by whether either
  copy is the one that matters.

Otherwise it is **not safe to delete**, and the reply names exactly what would be lost: each
file outside build output (an edited `.env`, anything "different", "not examined" or "only here"
on a top-level line), each nested git repository by path (wherever it is, build-output names
included), and each commit by short sha and subject. Build output is named by its
per-name lines, as above. Say where a commit still lives. On a named branch
the commit stays on that branch after the worktree goes, and on the remote if it says pushed; on a
detached HEAD nothing refers to it once the worktree is gone. When a check could not run, the
verdict is **not confirmed safe**, with the check that is missing.

An open or unmerged PR, or a ticket that is not in a finished state, does not by itself put files
at risk, but the work is not finished. Say so first, and suggest `/handoff` if it will continue.

### The pairing check before Step 4

This runs between Steps 2 and 4, and only on the standing-yes route: Step 2's verdict is `safe
once you accept losing: …`, a standing yes of mine covers every loss it lists ("A standing yes
for the losses", above), and no matching explicit acceptance exists — my yes in this session
(Step 4's gate) or a Head-verified yes ("With a Head", "The losses"). Where both are available,
the explicit acceptance has precedence: Step 4's gate admits the archive on it, without this
check, and the note follows the accepted answer's format (Step 3's cases), not case 1's. On the
standing-yes route, prove before Step 4 runs that the pairing the note will carry checks out: run
the block below, which creates the check file, writes it and runs the pairing script on it. Step
4's gate admits the archive only when the script's last line is `RESULT: all covered`.

The check file holds the two kinds of lines the note will carry and nothing else: the `Worktree:`
line and one `Standing yes for` line per loss, each written exactly as Step 3 writes it (Step 3,
"The losses on the Worktree line" and "The note follows Step 4", case 1), filled from this run's
Step 2 verdict and its standing yes. The block creates the file itself with `mktemp` — a private,
uniquely named file outside the worktree (Step 4's read-only block refuses an untracked file in
the worktree), so no other file or symlink is ever written, and concurrent runs never share a
path — writes the lines into it, runs the pairing script on it only when creation and the write
both succeeded, and removes the file this invocation created, keeping the script's printed result:

```bash
rc=1
F=$(mktemp "${TMPDIR:-/tmp}/closeout-pairing-check.XXXXXX" 2>/dev/null) || F=""
if [ -z "$F" ]; then
  echo "FAILED: creating the check file; the pairing check did not run"
else
  cat > "$F" <<'CHECK'
Worktree: safe once you accept losing: <the losses, as Step 2's verdict lists them and "The losses on the Worktree line" says>, by these checks
Standing yes for <one loss, word for word as the Worktree line names it>: <the rest of the line Step 3's case 1 gives for it>
CHECK
  if [ $? = 0 ]; then
    python3 -I "<base directory>/../../scripts/standing_yes_pairs.py" "$F"
    rc=$?
  else
    echo "FAILED: writing the check file; the pairing check did not run"
  fi
  case "${F##*/}" in
    (closeout-pairing-check.??????) command rm -f -- "$F" || echo "!! could not remove the check file $F" ;;
    (*) echo "!! left the check file $F: it is not named as this run made it" ;;
  esac
fi
exit $rc
```

Its last line decides what comes next:

- `RESULT: all covered`: the pairing the note will carry checks out. Go on to Step 4, whose gate
  admits the archive on this route.
- Anything else (`RESULT: uncovered: …`, `RESULT: cannot run (…)`, the block's `FAILED:` line, or
  no `RESULT:` line): fix the check file once. Run the block again, rewriting its lines the same
  way, changing only how they are written, to "The losses on the Worktree line" (Step 3's
  reference) with one line per loss, never which losses it lists or which yes covers each. A
  `FAILED:` line means the file could not be created or written and the script did not run;
  running the block again re-attempts both.
- When the block's last line is still not `RESULT: all covered`, the pairing the note would carry
  can't be shown, so for the rest of this run no standing yes covers the losses (Step 2, "A
  standing yes for the losses"), though the yes itself is not withdrawn. Step 4 does not run on
  this route and the handoff stays where it is. The note follows case 3 (Step 3, "The note
  follows Step 4"), naming the script's last line as the reason: a pairing check that failed
  before the archive, not a yes withdrawn. Name no removal command (Step 5, "Removal cleared"),
  and ask for the losses as Step 5 does (with a Head, the losses item: "With a Head", "The
  losses"). If that ask draws a matching explicit acceptance — my yes in this session, with Step
  5's recheck matching the lines word for word, or a Head-verified yes — Step 4's gate admits the
  archive on that acceptance, and the note follows the accepted answer's format. A reflog-only
  commit whose subject holds text the script reads as another loss (`reflog-only commits`, or the
  `(any depth)` marker and its colon) ends here: the script refuses such a list, and the check
  file gives it as Step 2's verdict listed it.

### Step 4 — Archive the handoff (only when safe to delete)

Run this right after Step 2 — on the standing-yes route, right after the pairing check before
Step 4 has passed ("The pairing check before Step 4", above) — before Step 3 writes the note, and
only when Step 2 said safe to delete, or said safe once I accept losing the listed build-output
lines and reflog-only commits and my answer for them is given: my yes in this session (my answer
to Step 5's question; with a Head, my yes verified as "With a Head" says, "The losses"), with Step
5's recheck matching the lines I accepted word for word, or a standing yes of mine that covers
every one of them in this run's Step 2 ("A standing yes for the losses"), and on that standing-yes
route the pairing check before Step 4 has passed (its last line `RESULT: all covered`). A changed
"safe once you accept losing" verdict waits on a new yes, unless a standing yes covers every loss
it lists. It moves this session's handoff out of the shared store into `handoffs/_done/`, the way `/pickup` does for a branch whose PR merged, so
`/pickup` in other worktrees stops listing a closed session. It also covers a detached worktree,
which `/pickup` never archives: the handoff is found by the worktree path it records, and archived
under the name `/pickup` looks for. Nothing is deleted and no earlier archive is overwritten.

Step 4 has two blocks. Run the read-only block first. It reads git, the store, `_done` and the
worktree's `HANDOFF.md` (and asks origin for its default branch when that file names another
branch), and no command in it writes a file, so a session with nothing to archive finishes Step 4
without asking to move or copy one (Claude Code 2.1.332 has refused the archive block in headless
and unattended sessions even when there was nothing to move; VIL-1264, 2026-11-28). It finds this
session's handoff by the archive block's own rules, proves an inherited `HANDOFF.md` with the same
function ("An inherited `HANDOFF.md`", below) and fails closed the same way. Its last line
decides what comes next:

- One of the two success lines, `(no handoff for this session — nothing to archive)` or
  `archive complete: this session's handoff is in <store>/_done` (`_done` already holds a handoff
  archived under the name `/pickup` looks for, and nothing is left to archive): Step 4 is done.
  Don't run the archive block.
- `handoff found, not archived yet: <each file> — run Step 4's archive block next`: run the
  archive block, in the same turn. It makes every check again itself, and its last line is Step
  4's result. If the archive block is refused or prints nothing, Step 4 ends on the `handoff
  found` line, and the archive is not confirmed. Don't move or copy the handoff any other way.
- Anything else (`ARCHIVE INCOMPLETE`, `uncommitted changes`, `this is the main checkout`, or no
  output at all): Step 4 stops with that line and archives nothing. Don't run the archive block.

The read-only block:

```bash
# Step 4, read-only block. It only reads: git (origin's default branch too, for an inherited
# HANDOFF.md), the handoff store, its _done and the worktree's HANDOFF.md. Its checks are the
# archive block's own (all but the timestamp, which only names an archive), the inherited
# HANDOFF.md proof included, made and failing the same way: a failed read, a here-doc whose
# sentinel line is missing, a symlink or an entry of the wrong kind prints ARCHIVE INCOMPLETE,
# never a success line. A handoff the archive block would act on prints "handoff found, not
# archived yet", never a success line. git status runs without its optional index lock, so no
# command here writes a file.
if ! git rev-parse --git-dir >/dev/null 2>/dev/null; then
  echo "!! ARCHIVE INCOMPLETE: not a git repository — nothing archived"
else
  PFAIL=""; TOP=""; MAIN=""; STORE=""; B=""; SLUG=""
  TOP=$(git rev-parse --show-toplevel) && [ -d "$TOP" ] || PFAIL="$PFAIL; the worktree's top could not be read"
  if WTL=$(git worktree list --porcelain) && MAIN=$(printf '%s\n' "$WTL" | sed -n '/^worktree /{s/^worktree //p;q;}') && [ -n "$MAIN" ]; then :
  else MAIN=""; PFAIL="$PFAIL; the main checkout could not be read"; fi
  # cd's own output (a shell hook that prints on cd) stays out of GA.
  if GCD=$(git rev-parse --git-common-dir) && GA=$(cd "$GCD" >/dev/null 2>/dev/null && pwd -P) && [ -d "$GA" ]; then STORE="$GA/handoffs"
  else PFAIL="$PFAIL; the handoff store could not be resolved"; fi
  B=$(git branch --show-current) || PFAIL="$PFAIL; git branch --show-current failed"
  if [ -n "$B" ]; then SLUG=$(printf '%s' "$B" | sed -e 's/%/%25/g' -e 's#/#%2F#g') || PFAIL="$PFAIL; encoding the branch name failed"
  elif HS=$(git rev-parse HEAD) && [ -n "$HS" ]; then SLUG="detached-$HS"
  else PFAIL="$PFAIL; HEAD could not be read"; fi
  [ -n "$SLUG" ] || PFAIL="$PFAIL; the handoff name could not be worked out"
  if [ -n "$STORE" ]; then
    if [ -L "$STORE" ]; then PFAIL="$PFAIL; $STORE is a symlink"
    elif [ -e "$STORE" ] && [ ! -d "$STORE" ]; then PFAIL="$PFAIL; $STORE is not a directory"
    elif [ -L "$STORE/_done" ]; then PFAIL="$PFAIL; $STORE/_done is a symlink"
    elif [ -e "$STORE/_done" ] && [ ! -d "$STORE/_done" ]; then PFAIL="$PFAIL; $STORE/_done is not a directory"; fi
  fi
  if [ -n "$TOP" ]; then
    if [ -L "$TOP/HANDOFF.md" ]; then PFAIL="$PFAIL; $TOP/HANDOFF.md is a symlink"
    elif [ -e "$TOP/HANDOFF.md" ] && [ ! -f "$TOP/HANDOFF.md" ]; then PFAIL="$PFAIL; $TOP/HANDOFF.md is not a regular file"; fi
  fi
  # The tree must be clean, HANDOFF.md aside, filtered in the shell as the archive block does.
  DIRTY=""; ST=""; SEEN=""
  if [ -z "$PFAIL" ] && [ "$TOP" != "$MAIN" ]; then
    if ST=$(git --no-optional-locks status --porcelain --untracked-files=all); then
      while IFS= read -r l; do case "$l" in __ST_END__) SEEN=1 ;; ""|??" HANDOFF.md") ;; *) DIRTY=1 ;; esac; done <<ST_END
$ST
__ST_END__
ST_END
      [ -n "$SEEN" ] || PFAIL="$PFAIL; the clean-tree check did not run"
    else PFAIL="$PFAIL; git status failed"; fi
  fi
  if [ -n "$PFAIL" ]; then
    echo "!! ARCHIVE INCOMPLETE: ${PFAIL#; } — nothing archived; offer no removal until this is fixed"
  elif [ "$TOP" = "$MAIN" ]; then
    echo "(this is the main checkout — nothing archived)"
  elif [ -n "$DIRTY" ]; then
    echo "!! uncommitted changes — not safe to delete, nothing archived"
  else
    RFAIL=""; LIST=""; FOUND=""
    # The proof that a HANDOFF.md naming another branch or worktree is the tracked file this
    # worktree inherited, and that the default branch had it: one regular file at the path
    # HANDOFF.md, mode 100644, with the same bytes (hashed with no filters) in the worktree, in a
    # single plain index entry (stage 0, tag H: no assume-unchanged or skip-worktree flag) and at
    # HEAD, and the same mode and bytes at HANDOFF.md in a commit on the first-parent line of the
    # tip of origin's default branch, a tip that must already be here. That commit can be the tip
    # or an older one, also when the branch has since changed or removed the file; bytes that
    # only a side branch merged into it had do not count. Origin names that branch and its tip
    # itself, in one answer to git ls-remote --symref origin HEAD; the local origin/HEAD (a fetch
    # need not update it) and local branches are not read. git rev-list --first-parent lists the
    # commits on that line that changed HANDOFF.md (it compares a merge with its first parent
    # only, so the walk stays on that line), git diff-tree gives the file each of them left, and
    # the newest that left this file is read again with git ls-tree and named. Each read is
    # checked. It sets IHOK to what it proved, or IHWHY to the first thing it could not prove.
    # The archive block and dv:director-mode's handoff check hold the same function, word for word.
    dv_inherited_handoff() {
      IHOK=""; IHWHY=""; IHF="$TOP/HANDOFF.md"; IHTAB=$(printf '\t'); IHNL='
'
      if [ -L "$IHF" ] || [ ! -f "$IHF" ]; then IHWHY="it is not a regular file"; return; fi
      if ! IHL=$(command ls -ld -- "$IHF") || [ -z "$IHL" ]; then IHWHY="reading its mode failed"; return; fi
      case "$IHL" in
        (-??[xs]*) IHWHY="its owner-execute bit is set, so it is not a plain 100644 file"; return ;;
        (-*) ;;
        (*) IHWHY="it is not a regular file"; return ;;
      esac
      if ! IHW=$(git -C "$TOP" hash-object --no-filters -- "$IHF") || [ -z "$IHW" ]; then IHWHY="hashing it failed"; return; fi
      if ! IHI=$(git -C "$TOP" ls-files -s -v -- HANDOFF.md); then IHWHY="reading the index failed"; return; fi
      case "$IHI" in
        ("") IHWHY="the index has no entry for it (it is not tracked)"; return ;;
        (*"$IHNL"*) IHWHY="the index has more than one entry for it (a conflict leaves one per stage)"; return ;;
        (*"${IHTAB}HANDOFF.md") ;;
        (*) IHWHY="the index entry is not for the path HANDOFF.md"; return ;;
      esac
      IHE=${IHI%"${IHTAB}HANDOFF.md"}; IHG=${IHE%% *}; IHE=${IHE#* }; IHM=${IHE%% *}; IHE=${IHE#* }
      IHB=${IHE%% *}; IHS=${IHE#* }
      if [ "$IHS" != 0 ]; then IHWHY="the index entry is conflicted (stage $IHS)"; return; fi
      if [ "$IHG" != H ]; then IHWHY="the index entry carries the tag $IHG, not H (assume-unchanged or skip-worktree hides changes from git)"; return; fi
      if [ "$IHM" != 100644 ]; then IHWHY="the index entry's mode is $IHM, not 100644"; return; fi
      if [ "$IHB" != "$IHW" ]; then IHWHY="its bytes differ from the index entry (an unstaged change)"; return; fi
      if ! IHH=$(git -C "$TOP" ls-tree HEAD -- HANDOFF.md); then IHWHY="reading HEAD's tree failed"; return; fi
      if [ -z "$IHH" ]; then IHWHY="HEAD has no HANDOFF.md (it is only staged)"; return; fi
      if [ "$IHH" != "100644 blob $IHB${IHTAB}HANDOFF.md" ]; then IHWHY="the index entry differs from HEAD's (a staged change)"; return; fi
      if ! IHR=$(git -C "$TOP" ls-remote --symref origin HEAD); then IHWHY="asking origin for its default branch and that branch's tip failed (git ls-remote --symref origin HEAD)"; return; fi
      IHA=$(printf '%s\n' "$IHR" | awk -F '\t' '$(2) != "HEAD" { next } $(1) ~ /^ref: / { n++; d = substr($(1), 6); next } { t++; s = $(1) } END { if (n == 1 && t == 1 && d ~ /^refs\/heads\/./) print s " " substr(d, 12) }')
      if [ -z "$IHA" ]; then IHWHY="origin's answer does not name one default branch with one tip (git ls-remote --symref origin HEAD)"; return; fi
      IHT=${IHA%% *}; IHD=${IHA#* }
      if ! git -C "$TOP" cat-file -e "$IHT^{commit}" 2>/dev/null; then IHWHY="origin's tip of $IHD ($IHT) is not in this repository yet (fetch, then check again)"; return; fi
      if ! IHV=$(git -C "$TOP" rev-list --first-parent "$IHT" -- HANDOFF.md); then IHWHY="listing the commits on the first-parent line of $IHD that changed HANDOFF.md failed (git rev-list)"; return; fi
      if ! IHX=$(printf '%s\n' "$IHV" | git -C "$TOP" diff-tree --stdin --root -m --no-abbrev -- HANDOFF.md); then IHWHY="reading the HANDOFF.md each of those commits left failed (git diff-tree)"; return; fi
      if ! IHC=$(printf '%s\n' "$IHX" | awk -v b="$IHB" '$(1) ~ /^[0-9a-f]+$/ { c = $(1); next } $(1) ~ /^:/ && NF == 6 && $(2) == "100644" && $(4) == b && $(6) == "HANDOFF.md" && c != "" && f == "" { f = c } END { print f }'); then IHWHY="reading the answer of git diff-tree failed"; return; fi
      if [ -z "$IHC" ]; then IHWHY="no commit on the first-parent line of $IHD at origin's tip $IHT, as far back as this repository holds that line, had this file (mode 100644, blob $IHB) as HANDOFF.md"; return; fi
      if ! IHO=$(git -C "$TOP" ls-tree "$IHC" -- HANDOFF.md); then IHWHY="reading the tree of $IHC failed"; return; fi
      if [ "$IHO" != "100644 blob $IHB${IHTAB}HANDOFF.md" ]; then IHWHY="$IHC, found on the first-parent line of $IHD, does not hold this file (mode 100644, blob $IHB) as HANDOFF.md"; return; fi
      IHOK="the same file (mode 100644, blob $IHB) is in the worktree, the index and HEAD, and was HANDOFF.md at $IHC, on the first-parent line of $IHD at origin's tip $IHT"
    }
    if [ -d "$STORE" ]; then
      if FL=$(find "$STORE" -maxdepth 1 -type f -name '*.md'); then
        LIST=$(printf '%s\n' "$FL" | sort) || RFAIL="$RFAIL; sorting the handoff store's listing failed"
        if NREG=$(find "$STORE" -maxdepth 1 -name '*.md' ! -type f); then
          [ -z "$NREG" ] || RFAIL="$RFAIL; the handoff store holds a .md entry that is not a regular file: $(printf '%s' "$NREG" | tr '\n' ' ')"
        else RFAIL="$RFAIL; listing the handoff store's other entries failed"; fi
      else RFAIL="$RFAIL; listing the handoff store failed"; fi
    fi
    [ -f "$TOP/HANDOFF.md" ] && LIST=$(printf '%s\n%s\n' "$LIST" "$TOP/HANDOFF.md")
    [ -n "$RFAIL" ] && LIST=""
    LSEEN=""
    while IFS= read -r f; do
      [ "$f" = __LIST_END__ ] && { LSEEN=1; continue; }
      [ -n "$f" ] || continue
      if ! fm=$(sed -n '2,/^---$/{/^---$/!p;}' "$f"); then RFAIL="$RFAIL; reading $f failed"; continue; fi
      if ! fb=$(printf '%s\n' "$fm" | sed -n '/^branch:/{s/^branch: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p;q;}') ||
         ! fw=$(printf '%s\n' "$fm" | sed -n '/^worktree:/{s/^worktree: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p;q;}'); then
        RFAIL="$RFAIL; reading the front matter of $f failed"; continue
      fi
      mine=""
      [ "$f" = "$STORE/$SLUG.md" ] && mine=1
      [ "$fw" = "$TOP" ] && [ "$fb" = "${B:-(detached)}" ] && mine=1
      # A HANDOFF.md that does not name this branch and worktree is left in place only when the
      # proof above shows it is the inherited file the default branch had, as in the archive
      # block; otherwise it fails, with the first thing the proof could not show.
      if [ -z "$mine" ] && [ "$f" = "$TOP/HANDOFF.md" ]; then
        dv_inherited_handoff
        if [ -n "$IHOK" ]; then echo "left in place: $f names another branch or worktree, and it is inherited: $IHOK"
        else RFAIL="$RFAIL; $f does not name this branch and worktree, and it is not proven to be an inherited file the default branch had: $IHWHY; so it was not archived"; fi
        continue
      fi
      [ -n "$mine" ] || continue
      # A store file of this session's always needs the archive block. HANDOFF.md needs it when
      # no regular file in _done matches it byte for byte, as the archive block decides (that
      # block may still find it a copy of the store file it moves first).
      if [ "$f" = "$TOP/HANDOFF.md" ] && [ -d "$STORE/_done" ]; then
        if ! DL=$(find "$STORE/_done" -maxdepth 1 -type f -name "$SLUG.*.md"); then RFAIL="$RFAIL; listing $STORE/_done failed"; continue; fi
        # cmp exits 0 for the same bytes, 1 for different ones, 2 or more for an error.
        dup=""; DSEEN=""; DERR=""
        while IFS= read -r a; do
          [ "$a" = __DL_END__ ] && { DSEEN=1; continue; }
          [ -n "$a" ] || continue
          cmp -s "$a" "$f"; rc=$?
          if [ "$rc" = 0 ]; then dup=1; elif [ "$rc" != 1 ]; then DERR=1; fi
        done <<DL_END
$DL
__DL_END__
DL_END
        [ -n "$DSEEN" ] || { RFAIL="$RFAIL; the duplicate check against $STORE/_done did not run"; continue; }
        [ -z "$DERR" ] || { RFAIL="$RFAIL; comparing HANDOFF.md with an archived copy failed"; continue; }
        [ -n "$dup" ] && continue
      fi
      FOUND="$FOUND; $f"
    done <<LIST_END
$LIST
__LIST_END__
LIST_END
    [ -n "$LSEEN" ] || RFAIL="$RFAIL; the handoff list could not be read"
    # This session's store slot holds only a handoff the loop found; anything else there fails.
    if [ -z "$FOUND" ] && { [ -e "$STORE/$SLUG.md" ] || [ -L "$STORE/$SLUG.md" ]; }; then RFAIL="$RFAIL; $STORE/$SLUG.md is in the store but was not read as this session's handoff"; fi
    # A failed listing of _done is not "no handoff", as in the archive block; the store, _done
    # and HANDOFF.md are checked for a symlink once more, last.
    DONE=""
    if [ -d "$STORE/_done" ]; then
      DONE=$(find "$STORE/_done" -maxdepth 1 -type f -name "$SLUG.*.md") || RFAIL="$RFAIL; listing $STORE/_done failed"
    elif [ -e "$STORE/_done" ]; then RFAIL="$RFAIL; $STORE/_done is not a directory"; fi
    [ -L "$STORE" ] && RFAIL="$RFAIL; $STORE is a symlink"
    [ -L "$STORE/_done" ] && RFAIL="$RFAIL; $STORE/_done is a symlink"
    [ -L "$TOP/HANDOFF.md" ] && RFAIL="$RFAIL; $TOP/HANDOFF.md is a symlink"
    if [ -n "$RFAIL" ]; then echo "!! ARCHIVE INCOMPLETE: ${RFAIL#; } — nothing archived; offer no removal until this is fixed"
    elif [ -n "$FOUND" ]; then echo "handoff found, not archived yet: ${FOUND#; } — run Step 4's archive block next"
    elif [ -z "$DONE" ]; then echo "(no handoff for this session — nothing to archive)"
    else echo "archive complete: this session's handoff is in $STORE/_done"; fi
  fi
fi
```

The archive block, run only when the read-only block's last line in this turn is `handoff found,
not archived yet: …`:

```bash
# Fails closed: every command whose failure could look like success adds to PFAIL (before
# anything moves) or AFAIL (after), and either one prints ARCHIVE INCOMPLETE instead of a success
# line. Only the last line's two success forms confirm the archive. A symlink is never followed:
# -d and -f follow one and find does not, so a link at the store, _done, HANDOFF.md or a store
# .md entry could send a move or copy outside the store, or hide a handoff, and still end in a
# success line. Each of those fails the block instead.
if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "!! ARCHIVE INCOMPLETE: not a git repository — nothing archived"
else
  PFAIL=""; TOP=""; MAIN=""; STORE=""; B=""; SLUG=""
  TOP=$(git rev-parse --show-toplevel) && [ -d "$TOP" ] || PFAIL="$PFAIL; the worktree's top could not be read"
  if WTL=$(git worktree list --porcelain) && MAIN=$(printf '%s\n' "$WTL" | sed -n '/^worktree /{s/^worktree //p;q;}') && [ -n "$MAIN" ]; then :
  else MAIN=""; PFAIL="$PFAIL; the main checkout could not be read"; fi
  # cd's own output (a shell hook that prints on cd) stays out of GA.
  if GCD=$(git rev-parse --git-common-dir) && GA=$(cd "$GCD" >/dev/null 2>&1 && pwd -P) && [ -d "$GA" ]; then STORE="$GA/handoffs"
  else PFAIL="$PFAIL; the handoff store could not be resolved"; fi
  B=$(git branch --show-current) || PFAIL="$PFAIL; git branch --show-current failed"
  if [ -n "$B" ]; then SLUG=$(printf '%s' "$B" | sed -e 's/%/%25/g' -e 's#/#%2F#g') || PFAIL="$PFAIL; encoding the branch name failed"
  elif HS=$(git rev-parse HEAD) && [ -n "$HS" ]; then SLUG="detached-$HS"
  else PFAIL="$PFAIL; HEAD could not be read"; fi
  [ -n "$SLUG" ] || PFAIL="$PFAIL; the handoff name could not be worked out"
  # Each path's own kind, symlink first. GA is a real path already (pwd -P); TOP is the worktree
  # itself, and only its HANDOFF.md entry is used.
  if [ -n "$STORE" ]; then
    if [ -L "$STORE" ]; then PFAIL="$PFAIL; $STORE is a symlink"
    elif [ -e "$STORE" ] && [ ! -d "$STORE" ]; then PFAIL="$PFAIL; $STORE is not a directory"
    elif [ -L "$STORE/_done" ]; then PFAIL="$PFAIL; $STORE/_done is a symlink"
    elif [ -e "$STORE/_done" ] && [ ! -d "$STORE/_done" ]; then PFAIL="$PFAIL; $STORE/_done is not a directory"; fi
  fi
  if [ -n "$TOP" ]; then
    if [ -L "$TOP/HANDOFF.md" ]; then PFAIL="$PFAIL; $TOP/HANDOFF.md is a symlink"
    elif [ -e "$TOP/HANDOFF.md" ] && [ ! -f "$TOP/HANDOFF.md" ]; then PFAIL="$PFAIL; $TOP/HANDOFF.md is not a regular file"; fi
  fi
  # The tree must be clean, HANDOFF.md aside. Filtered in the shell, not by grep, so a failing
  # filter cannot read as a clean tree. Each here-doc that decides a result ends with a sentinel
  # line: a here-doc that could not be written (zsh writes them to temp files) skips its loop,
  # and the missing sentinel then fails the block instead of reading as "nothing there".
  # The ?? in that case pattern is any two characters, so HANDOFF.md is set aside in any status
  # (untracked, modified, staged or conflicted), as Step 1 sets it aside; the loop below decides
  # about it.
  DIRTY=""; ST=""; SEEN=""
  if [ -z "$PFAIL" ] && [ "$TOP" != "$MAIN" ]; then
    if ST=$(git status --porcelain --untracked-files=all); then
      while IFS= read -r l; do case "$l" in __ST_END__) SEEN=1 ;; ""|??" HANDOFF.md") ;; *) DIRTY=1 ;; esac; done <<ST_END
$ST
__ST_END__
ST_END
      [ -n "$SEEN" ] || PFAIL="$PFAIL; the clean-tree check did not run"
    else PFAIL="$PFAIL; git status failed"; fi
  fi
  if [ -n "$PFAIL" ]; then
    echo "!! ARCHIVE INCOMPLETE: ${PFAIL#; } — nothing archived; offer no removal until this is fixed"
  elif [ "$TOP" = "$MAIN" ]; then
    echo "(this is the main checkout — nothing archived)"
  elif [ -n "$DIRTY" ]; then
    echo "!! uncommitted changes — not safe to delete, nothing archived"
  else
    AFAIL=""; LIST=""; ANAMES=""
    # The proof that a HANDOFF.md naming another branch or worktree is the tracked file this
    # worktree inherited, and that the default branch had it: one regular file at the path
    # HANDOFF.md, mode 100644, with the same bytes (hashed with no filters) in the worktree, in a
    # single plain index entry (stage 0, tag H: no assume-unchanged or skip-worktree flag) and at
    # HEAD, and the same mode and bytes at HANDOFF.md in a commit on the first-parent line of the
    # tip of origin's default branch, a tip that must already be here. That commit can be the tip
    # or an older one, also when the branch has since changed or removed the file; bytes that
    # only a side branch merged into it had do not count. Origin names that branch and its tip
    # itself, in one answer to git ls-remote --symref origin HEAD; the local origin/HEAD (a fetch
    # need not update it) and local branches are not read. git rev-list --first-parent lists the
    # commits on that line that changed HANDOFF.md (it compares a merge with its first parent
    # only, so the walk stays on that line), git diff-tree gives the file each of them left, and
    # the newest that left this file is read again with git ls-tree and named. Each read is
    # checked. It sets IHOK to what it proved, or IHWHY to the first thing it could not prove.
    # dv:director-mode's handoff check holds the same function, word for word.
    dv_inherited_handoff() {
      IHOK=""; IHWHY=""; IHF="$TOP/HANDOFF.md"; IHTAB=$(printf '\t'); IHNL='
'
      if [ -L "$IHF" ] || [ ! -f "$IHF" ]; then IHWHY="it is not a regular file"; return; fi
      if ! IHL=$(command ls -ld -- "$IHF") || [ -z "$IHL" ]; then IHWHY="reading its mode failed"; return; fi
      case "$IHL" in
        (-??[xs]*) IHWHY="its owner-execute bit is set, so it is not a plain 100644 file"; return ;;
        (-*) ;;
        (*) IHWHY="it is not a regular file"; return ;;
      esac
      if ! IHW=$(git -C "$TOP" hash-object --no-filters -- "$IHF") || [ -z "$IHW" ]; then IHWHY="hashing it failed"; return; fi
      if ! IHI=$(git -C "$TOP" ls-files -s -v -- HANDOFF.md); then IHWHY="reading the index failed"; return; fi
      case "$IHI" in
        ("") IHWHY="the index has no entry for it (it is not tracked)"; return ;;
        (*"$IHNL"*) IHWHY="the index has more than one entry for it (a conflict leaves one per stage)"; return ;;
        (*"${IHTAB}HANDOFF.md") ;;
        (*) IHWHY="the index entry is not for the path HANDOFF.md"; return ;;
      esac
      IHE=${IHI%"${IHTAB}HANDOFF.md"}; IHG=${IHE%% *}; IHE=${IHE#* }; IHM=${IHE%% *}; IHE=${IHE#* }
      IHB=${IHE%% *}; IHS=${IHE#* }
      if [ "$IHS" != 0 ]; then IHWHY="the index entry is conflicted (stage $IHS)"; return; fi
      if [ "$IHG" != H ]; then IHWHY="the index entry carries the tag $IHG, not H (assume-unchanged or skip-worktree hides changes from git)"; return; fi
      if [ "$IHM" != 100644 ]; then IHWHY="the index entry's mode is $IHM, not 100644"; return; fi
      if [ "$IHB" != "$IHW" ]; then IHWHY="its bytes differ from the index entry (an unstaged change)"; return; fi
      if ! IHH=$(git -C "$TOP" ls-tree HEAD -- HANDOFF.md); then IHWHY="reading HEAD's tree failed"; return; fi
      if [ -z "$IHH" ]; then IHWHY="HEAD has no HANDOFF.md (it is only staged)"; return; fi
      if [ "$IHH" != "100644 blob $IHB${IHTAB}HANDOFF.md" ]; then IHWHY="the index entry differs from HEAD's (a staged change)"; return; fi
      if ! IHR=$(git -C "$TOP" ls-remote --symref origin HEAD); then IHWHY="asking origin for its default branch and that branch's tip failed (git ls-remote --symref origin HEAD)"; return; fi
      IHA=$(printf '%s\n' "$IHR" | awk -F '\t' '$(2) != "HEAD" { next } $(1) ~ /^ref: / { n++; d = substr($(1), 6); next } { t++; s = $(1) } END { if (n == 1 && t == 1 && d ~ /^refs\/heads\/./) print s " " substr(d, 12) }')
      if [ -z "$IHA" ]; then IHWHY="origin's answer does not name one default branch with one tip (git ls-remote --symref origin HEAD)"; return; fi
      IHT=${IHA%% *}; IHD=${IHA#* }
      if ! git -C "$TOP" cat-file -e "$IHT^{commit}" 2>/dev/null; then IHWHY="origin's tip of $IHD ($IHT) is not in this repository yet (fetch, then check again)"; return; fi
      if ! IHV=$(git -C "$TOP" rev-list --first-parent "$IHT" -- HANDOFF.md); then IHWHY="listing the commits on the first-parent line of $IHD that changed HANDOFF.md failed (git rev-list)"; return; fi
      if ! IHX=$(printf '%s\n' "$IHV" | git -C "$TOP" diff-tree --stdin --root -m --no-abbrev -- HANDOFF.md); then IHWHY="reading the HANDOFF.md each of those commits left failed (git diff-tree)"; return; fi
      if ! IHC=$(printf '%s\n' "$IHX" | awk -v b="$IHB" '$(1) ~ /^[0-9a-f]+$/ { c = $(1); next } $(1) ~ /^:/ && NF == 6 && $(2) == "100644" && $(4) == b && $(6) == "HANDOFF.md" && c != "" && f == "" { f = c } END { print f }'); then IHWHY="reading the answer of git diff-tree failed"; return; fi
      if [ -z "$IHC" ]; then IHWHY="no commit on the first-parent line of $IHD at origin's tip $IHT, as far back as this repository holds that line, had this file (mode 100644, blob $IHB) as HANDOFF.md"; return; fi
      if ! IHO=$(git -C "$TOP" ls-tree "$IHC" -- HANDOFF.md); then IHWHY="reading the tree of $IHC failed"; return; fi
      if [ "$IHO" != "100644 blob $IHB${IHTAB}HANDOFF.md" ]; then IHWHY="$IHC, found on the first-parent line of $IHD, does not hold this file (mode 100644, blob $IHB) as HANDOFF.md"; return; fi
      IHOK="the same file (mode 100644, blob $IHB) is in the worktree, the index and HEAD, and was HANDOFF.md at $IHC, on the first-parent line of $IHD at origin's tip $IHT"
    }
    TS=$(date -u +%Y%m%dT%H%M%SZ) && [ -n "$TS" ] || AFAIL="$AFAIL; date failed"
    # find alone, then sort, each checked: a pipe reports only its last command's status.
    if [ -d "$STORE" ]; then
      if FL=$(find "$STORE" -maxdepth 1 -type f -name '*.md'); then
        LIST=$(printf '%s\n' "$FL" | sort) || AFAIL="$AFAIL; sorting the handoff store's listing failed"
        # That listing takes regular files only, so any other .md entry there (a symlink, say)
        # would be skipped unread, even one that is this session's handoff.
        if NREG=$(find "$STORE" -maxdepth 1 -name '*.md' ! -type f); then
          [ -z "$NREG" ] || AFAIL="$AFAIL; the handoff store holds a .md entry that is not a regular file: $(printf '%s' "$NREG" | tr '\n' ' ')"
        else AFAIL="$AFAIL; listing the handoff store's other entries failed"; fi
      else AFAIL="$AFAIL; listing the handoff store failed"; fi
    fi
    [ -f "$TOP/HANDOFF.md" ] && LIST=$(printf '%s\n%s\n' "$LIST" "$TOP/HANDOFF.md")
    # A here-doc, not a pipe, so AFAIL survives the loop in bash. An AFAIL set above stops every move.
    [ -n "$AFAIL" ] && LIST=""
    LSEEN=""
    while IFS= read -r f; do
      [ "$f" = __LIST_END__ ] && { LSEEN=1; continue; }
      [ -n "$f" ] || continue
      if ! fm=$(sed -n '2,/^---$/{/^---$/!p;}' "$f"); then AFAIL="$AFAIL; reading $f failed"; continue; fi
      if ! fb=$(printf '%s\n' "$fm" | sed -n '/^branch:/{s/^branch: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p;q;}') ||
         ! fw=$(printf '%s\n' "$fm" | sed -n '/^worktree:/{s/^worktree: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p;q;}'); then
        AFAIL="$AFAIL; reading the front matter of $f failed"; continue
      fi
      mine=""
      [ "$f" = "$STORE/$SLUG.md" ] && mine=1
      [ "$fw" = "$TOP" ] && [ "$fb" = "${B:-(detached)}" ] && mine=1
      # A HANDOFF.md in the worktree that does not name this branch and worktree would go with
      # the worktree unarchived. It is left in place, untouched, only when the proof above shows
      # it is the inherited file the default branch had; otherwise it leaves the archive not
      # confirmed, with the first thing the proof could not show.
      if [ -z "$mine" ] && [ "$f" = "$TOP/HANDOFF.md" ]; then
        dv_inherited_handoff
        if [ -n "$IHOK" ]; then echo "left in place: $f names another branch or worktree, and it is inherited: $IHOK"
        else AFAIL="$AFAIL; $f does not name this branch and worktree, and it is not proven to be an inherited file the default branch had: $IHWHY; so it was not archived"; fi
        continue
      fi
      [ -n "$mine" ] || continue
      # The store file is always moved, so the active slot is cleared even on a rerun. HANDOFF.md is
      # copied only when no archived file already matches it byte for byte (it mirrors the store copy).
      if [ "$f" = "$TOP/HANDOFF.md" ] && [ -d "$STORE/_done" ]; then
        if ! DL=$(find "$STORE/_done" -maxdepth 1 -type f -name "$SLUG.*.md"); then AFAIL="$AFAIL; listing $STORE/_done failed"; continue; fi
        # cmp exits 0 for the same bytes, 1 for different ones, 2 or more for an error.
        dup=""; DSEEN=""; DERR=""
        while IFS= read -r a; do
          [ "$a" = __DL_END__ ] && { DSEEN=1; continue; }
          [ -n "$a" ] || continue
          cmp -s "$a" "$f"; rc=$?
          if [ "$rc" = 0 ]; then dup=1; elif [ "$rc" != 1 ]; then DERR=1; fi
        done <<DL_END
$DL
__DL_END__
DL_END
        [ -n "$DSEEN" ] || { AFAIL="$AFAIL; the duplicate check against $STORE/_done did not run"; continue; }
        [ -z "$DERR" ] || { AFAIL="$AFAIL; comparing HANDOFF.md with an archived copy failed"; continue; }
        [ -n "$dup" ] && continue
      fi
      n=0; dest="$STORE/_done/$SLUG.$TS.md"
      while [ -e "$dest" ] || [ -L "$dest" ]; do n=$((n+1)); dest="$STORE/_done/$SLUG.$TS-$n.md"; done
      if ! mkdir -p "$STORE/_done" || [ ! -d "$STORE/_done" ]; then AFAIL="$AFAIL; mkdir $STORE/_done failed"; continue; fi
      # The archived file must be a regular file at dest, not a link. ANAMES keeps each name
      # (no "/" in it: the slug encodes it) for the check at the end.
      if [ "$f" = "$TOP/HANDOFF.md" ]; then
        if [ -L "$f" ]; then AFAIL="$AFAIL; $f is a symlink"
        elif cp "$f" "$dest" && [ -f "$dest" ] && [ ! -L "$dest" ] && cmp -s "$f" "$dest"; then ANAMES="$ANAMES${dest##*/}/"; echo "archived a copy of HANDOFF.md: $dest"
        else AFAIL="$AFAIL; copying HANDOFF.md failed"; fi
      elif mv "$f" "$dest" && [ ! -e "$f" ] && [ -f "$dest" ] && [ ! -L "$dest" ]; then ANAMES="$ANAMES${dest##*/}/"; echo "archived: $f -> $dest"
      else AFAIL="$AFAIL; moving $f failed"; fi
    done <<LIST_END
$LIST
__LIST_END__
LIST_END
    [ -n "$LSEEN" ] || AFAIL="$AFAIL; the handoff list could not be read"
    { [ -e "$STORE/$SLUG.md" ] || [ -L "$STORE/$SLUG.md" ]; } && AFAIL="$AFAIL; $STORE/$SLUG.md is still in the store"
    # A failed listing of _done is not "no handoff": only a _done that is absent, or listed with
    # no match, counts as nothing archived. Each file archived in this run must still be a regular
    # file there, and the store, _done and HANDOFF.md are checked for a symlink once more, last, so
    # a success line speaks only for the store's own _done and the worktree's own HANDOFF.md.
    DONE=""
    if [ -d "$STORE/_done" ]; then
      DONE=$(find "$STORE/_done" -maxdepth 1 -type f -name "$SLUG.*.md") || AFAIL="$AFAIL; listing $STORE/_done failed"
    elif [ -e "$STORE/_done" ]; then AFAIL="$AFAIL; $STORE/_done is not a directory"; fi
    rest=$ANAMES
    while [ -n "$rest" ]; do
      a=${rest%%/*}; rest=${rest#*/}
      { [ -f "$STORE/_done/$a" ] && [ ! -L "$STORE/_done/$a" ]; } || AFAIL="$AFAIL; $STORE/_done/$a, archived in this run, is no longer a regular file there"
    done
    [ -L "$STORE" ] && AFAIL="$AFAIL; $STORE is a symlink"
    [ -L "$STORE/_done" ] && AFAIL="$AFAIL; $STORE/_done is a symlink"
    [ -L "$TOP/HANDOFF.md" ] && AFAIL="$AFAIL; $TOP/HANDOFF.md is a symlink"
    if [ -n "$AFAIL" ]; then echo "!! ARCHIVE INCOMPLETE: ${AFAIL#; } — offer no removal until this is fixed"
    elif [ -z "$DONE" ]; then echo "(no handoff for this session — nothing to archive)"
    else echo "archive complete: this session's handoff is in $STORE/_done"; fi
  fi
fi
```

The archive is confirmed only when Step 4's last line in this turn, the last line it printed,
is one of its two success lines: `archive complete: this session's handoff is in
<store>/_done` or `(no handoff for this session — nothing to archive)`. Either block can print
them: the read-only block when nothing needs archiving, the archive block after it archived. The
`archived:` and `left in place:` lines alone do not confirm it, and neither does `handoff found,
not archived yet: …`: that line only sends Step 4 on to the archive block, and as Step 4's last
line (the archive block did not run, was refused or printed nothing) it leaves the archive not
confirmed. Every other outcome leaves the archive not confirmed: `ARCHIVE INCOMPLETE` (say what
failed; either block prints it when a command whose failure could look like success fails, when
the store, `_done` or `HANDOFF.md` path is a symlink or of the wrong kind (checked before anything
moves, and for a symlink again at the end; the archive block checks `HANDOFF.md` also right before
its copy), when a `.md` entry at the store's top level is not a regular file (a symlink, say), when
a here-doc it reads could not be read to its end (each block's three end with a sentinel line),
when `cmp` errors (exit 2 or more) in the duplicate check, when a `HANDOFF.md` in the worktree does
not name this branch and worktree and is not proven to be the inherited file the default branch
had (the line gives the reason; "An inherited `HANDOFF.md`", below), and outside a git
repository; the read-only block also when this session's store file is there but was not read as
its handoff, and the archive block also when a file it archived in this run is not a regular file
in `_done` at the end or this session's store file is still there afterwards), `uncommitted
changes`, `this is the main checkout`, no output at all (a block stopped early or was refused), or
Step 4 not run. A symlink at any of
those paths is rejected, not resolved: `/handoff` and `/pickup` make none there, so one means the
store is not as they left it. Only the git common directory is resolved (`pwd -P`), as `/handoff`
and `/pickup` resolve it, so the store is the same real directory they use. Step 1's recheck, not
these blocks, decides the verdict; their own `git status` only guards the archive. Then offer and name no removal: the session would stay listed by `/pickup`, and a
handoff copy that exists only in the worktree would go with it. The `HANDOFF.md` in the worktree is left in place; it goes with the worktree. When Step 2 did not
say safe (or the listed losses still wait on my yes: I have not accepted them, and no standing
yes covers every one, Step 2), skip this step and say the handoff was left where it is. Either way, Step 3 comes next and writes this result into the note (Step 3,
"The note follows Step 4").

**An inherited `HANDOFF.md`.** In a repo that tracks `HANDOFF.md`, `/handoff` commits it only on
the default branch, so a new worktree checks out the default branch's copy, which names the
default branch and the main checkout. That file is not this session's handoff, and removing the
worktree loses nothing of it while the default branch's history holds the same bytes, also after
the home session commits a newer `HANDOFF.md` there or removes it, as a home session that
commits it after each merge often does before a closeout. This session's own
handoff in the store is archived as always when the proof holds (the read-only block reports it
as found, and the archive block's loop takes the store's entries first). Each block leaves such a
file in place, untouched, and can end with one of its two success lines (`archive complete: …`,
or `(no handoff for this session — nothing to archive)` when there was none to archive), only
when the function `dv_inherited_handoff`, the same text in both blocks, proves all of this on
reads made in this run: one regular file at the path `HANDOFF.md`, mode `100644`, with the same bytes
(hashed with no filters) in the worktree, in a single plain index entry (stage 0, no
assume-unchanged or skip-worktree flag) and at HEAD, and the same mode and bytes at `HANDOFF.md`
in a commit on the first-parent line of the tip of origin's default branch, that tip already in
this repository (a fetch, such as Step 1's, must have brought it). That commit can be the tip
itself or an older commit on that line, also when the default branch has since changed or removed
the file. The line is the tip, its first parent, that commit's first parent and so on, so the
commits of a side branch merged into the default branch are not on it, and bytes only they had
do not count. The function lists the commits on that line that changed `HANDOFF.md`
with `git rev-list --first-parent` (with that option git compares a merge with its first parent
only, so the walk does not step onto a side branch), reads the file each of them left with `git
diff-tree`, and reads the newest one that left this file once more with `git ls-tree`, so a pass
rests on a direct read of the commit it names. In a shallow clone the line ends at the clone's
boundary, and bytes only an older commit had are not found. Origin names that branch and its tip
itself, in one answer to `git ls-remote --symref origin HEAD` made in this run; the local
`origin/HEAD`, which a fetch need not update, and local branches are not read. So the proof is
about the branch origin named as its default at that read, and says nothing about the branch
after it. A block that leaves the file in place prints a `left in place:` line naming the blob,
the commit on that line that had it, that branch and its tip. That this branch's work is merged is Step 2's check, which Step 4 needs
before it runs: no commit here that is not on the default branch as Step 1 names it, at the tip
origin reports for it. Step 1 takes that branch and its tip from origin too, in its own answer to
`git ls-remote --symref origin HEAD`, read with the `awk` program this function reads that answer
with, word for word, and checks the branch against the local guess (the local `origin/HEAD`, else a local `main`, else a
local `master`). It compares against `origin/<name>` when that remote-tracking ref is at that tip,
and against the tip itself otherwise; it never uses a local branch of that name. No remote named
`origin`, an answer that can't be read or names no single branch, a local guess that differs from
it (after origin makes another branch its default, say, while the local `origin/HEAD` still names
the old one), an `origin/<name>` that is missing or not at the tip, or a tip not in this
repository yet (then nothing is compared) is listed under "Checks that did not run", so the
verdict is `not confirmed safe` and Step 4 does not run. With no local guess at all, Step 1 uses
origin's answer alone. Only when origin's answer can't be used does Step 1 compare against the
local guess, as `origin/<name>` when that ref exists and as the local branch otherwise, with the
verdict already not confirmed safe. Anything else keeps the
refusal: a staged or unstaged change, bytes that no commit on that line had at `HANDOFF.md` with
mode `100644` (the same bytes there as a symlink or with mode `100755` do not count), the
owner-execute bit set in the worktree, a conflicted, flagged or missing
index entry, an answer from origin that does not name one default branch with one tip (a
detached `HEAD` on origin, say), a repo with no reachable origin, that tip not yet fetched, or a
read that fails.
Each ends in `ARCHIVE INCOMPLETE` with the first thing the proof could not show, so the note is
`not confirmed safe` (Step 3, "The note follows Step 4", case 2), and every other check in either
block still applies. The read-only block makes the proof before anything moves, so on a failed
proof Step 4 stops there and archives nothing, this session's store handoff included. A
`HANDOFF.md` that is a symlink or not a regular file never reaches the proof: either block
refuses it before anything moves. The reply's line on where the handoff went names the `left in
place:` line. `dv:director-mode`'s recheck makes the same proof again on its
own reads before any removal ("The closeout recheck", "The handoff check").

### Step 3 — Write the parent note and copy it

Write and save the note using [Step 3](references/parent-note.md), including the exact verdict and evidence forms and their read-backs. Follow it after Step 4 or immediately after Step 2 when Step 4 is skipped.

### Step 5 — Reply, and leave the removal to me

Follow [Step 5](references/reply.md) after Step 3. Use its rechecks, delivery rules and removal gates before giving a removal command.

## Optional: Orca delivery and removal

Follow [Optional: Orca delivery and removal](references/orca-delivery.md) before Step 3 for the read-only Orca check and again when delivering the note or determining the removal command.

## With a Head

When the project has a Head, follow [With a Head](references/with-a-head.md) when preparing and delivering the closeout note and its open items.

## Notes

- Closeout does not replace `/handoff`. If anything continues after this session, write a handoff
  too, before Step 4 moves it.
- The verdict is about what the worktree holds, not about whether the ticket is finished. Both
  are in the reply, and neither stands in for the other.
- When the handoff or the session's memory disagrees with what the commands returned, the
  commands win and the difference goes in the note.
