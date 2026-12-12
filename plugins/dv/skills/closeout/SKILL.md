---
name: closeout
description: "Close out a finished worktree session and brief the parent session in the main checkout. Verifies from git, gh and the tracker (not from memory) the ticket, the session's PRs, what the worktree holds that is uncommitted, only here or not on the default branch, and the main checkout against its upstream; a check that cannot run makes the verdict 'not confirmed safe'. Archives the session's handoff when safe, then writes a plain-text note for the parent (what shipped, tickets filed or changed, things noticed and not filed, decisions waiting, cleanup, whether to reply), attempts to copy it to the clipboard and sends it to the parent once it can reach and verify it, and says whether the worktree is safe to delete and what would be lost if not. Never removes the worktree without a yes. Use when the user says \"close out this worktree\", \"is this worktree safe to delete\" or \"wrap up this worktree\". NOT for work that continues in a later session (that is dv:handoff), NOT for merging a PR or deleting a merged branch."
license: Apache-2.0
metadata:
  author: villavicencio
  version: "0.104.0"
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

Follow [Writing to David](../director-mode/references/writing-to-david.md) for messages addressed to him, including
any examples or reply formats below. Keep required fields in the records and agent
handoffs that use them.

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

Run the steps in this order: Step 1, Step 2, Step 4, Step 3, Step 5. They keep their numbers,
and the sections below are in that run order. Step 4 (the handoff archive) runs before Step 3
writes and saves the note, so the note is written once, after the archive, and its Worktree
verdict and CLEANUP carry this turn's Step 4 result. When Step 4 is skipped (Step 2 did not say
safe to delete, or the losses it lists wait on my yes: no standing yes covers every one, Step 2),
Step 3 follows Step 2 and the note
records that the archive has not run. Run the first block under "Optional: Orca delivery and
removal" before Step 3 as well (it only reads, and says when there is no Orca CLI): the removal
command Step 5 picks, which a cleared note names in CLEANUP, depends on it. Writing the note
again later (after my yes, after a recheck that found a change, or before the note's send) runs
Steps 1 and 2 again first, then Step 4 when its gate allows it, in the same order.

### Step 1 — Verify the worktree, its PRs and the main checkout

```bash
# FAILS collects every check that did not run. It is only ever changed at the top level of
# this block, never inside a pipeline, so the change survives in both bash and zsh.
FAILS=""
NL='
'
if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "(not a git repo — nothing to close out)"
else
  # Each read is checked: one that fails makes the verdict "not confirmed safe".
  TOP=$(git rev-parse --show-toplevel) && [ -n "$TOP" ] || FAILS="$FAILS- git rev-parse --show-toplevel failed: the worktree's path is unknown$NL"
  HEAD_SHA=$(git rev-parse HEAD) && [ -n "$HEAD_SHA" ] || FAILS="$FAILS- git rev-parse HEAD failed: this worktree's commit is unknown$NL"
  if WTL=$(git worktree list --porcelain) && MAIN=$(printf '%s\n' "$WTL" | sed -n '/^worktree /{s/^worktree //p;q;}') && [ -n "$MAIN" ]; then :
  else MAIN=""; FAILS="$FAILS- reading the main checkout's path failed: every comparison with the main checkout is unknown$NL"; fi
  BOK=1; B=$(git branch --show-current) || { BOK=""; FAILS="$FAILS- git branch --show-current failed: the branch is unknown$NL"; }
  echo "=== Session ==="
  echo "worktree: ${TOP:-(unknown)}"
  if [ -n "$BOK" ]; then echo "branch: ${B:-(detached)} @ $(git rev-parse --short HEAD)"; else echo "branch: (unknown)"; fi
  echo "main checkout: ${MAIN:-(unknown)}"
  [ "$TOP" = "$MAIN" ] && echo "!! this IS the main checkout, not a linked worktree: never report it safe to delete"
  [ -n "$B" ] && echo "ticket id in the branch name (a hint, confirm it): $(printf '%s' "$B" | grep -o -i -E '[a-z]{2,10}-[0-9]+' | head -1 | tr '[:lower:]' '[:upper:]')"

  # No --prune: the remote-tracking refs are shared with every worktree and are not this skill's
  # to delete. Where a commit lives on origin is asked of origin directly (ls-remote) further down.
  FETCH=ok
  if git remote | grep -q -x origin; then git fetch --quiet origin 2>/dev/null || FETCH=FAILED; else FETCH=no-origin; fi
  echo "fetch from origin: $FETCH"
  [ "$FETCH" = ok ] || FAILS="$FAILS- fetch from origin ($FETCH): remote state is the last fetched copy$NL"
  # The default branch and its tip are the ones origin names itself, in one answer to git
  # ls-remote --symref origin HEAD, read with the awk program Step 4's dv_inherited_handoff reads
  # that answer with, word for word. The local guess (the local origin/HEAD, which a fetch need
  # not update, else a local main, else a local master) checks the branch. Each of these is listed as a check that
  # did not run: no remote named origin, an answer that can't be read or names no single branch
  # (the comparisons below then use the local guess), and a local guess that differs from
  # origin's answer (they use origin's). With no local guess, origin's answer stands alone. When
  # origin names the branch, the comparisons are at the tip it names, never at a local branch of
  # that name: origin/<branch> when that ref is at the tip, else the tip itself, which is listed;
  # a tip not in this repository yet is listed too, and then nothing is compared.
  GUESS=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's@^origin/@@'); GFROM="the local origin/HEAD"
  if [ -z "$GUESS" ]; then
    GFROM="a local branch, with no origin/HEAD here"
    if git rev-parse -q --verify refs/heads/main >/dev/null; then GUESS=main
    elif git rev-parse -q --verify refs/heads/master >/dev/null; then GUESS=master; fi
  fi
  if [ -n "$GUESS" ]; then GUSE="compared against the local guess, $GUESS"; else GUSE="and there is no local guess to compare against"; fi
  ODEF=""; ODT=""
  if [ "$FETCH" = no-origin ]; then
    FAILS="$FAILS- origin's default branch is unknown (there is no origin): $GUSE$NL"
  elif ! ODR=$(git ls-remote --symref origin HEAD); then
    FAILS="$FAILS- asking origin for its default branch failed (git ls-remote --symref origin HEAD): $GUSE$NL"
  else
    ODA=$(printf '%s\n' "$ODR" | awk -F '\t' '$(2) != "HEAD" { next } $(1) ~ /^ref: / { n++; d = substr($(1), 6); next } { t++; s = $(1) } END { if (n == 1 && t == 1 && d ~ /^refs\/heads\/./) print s " " substr(d, 12) }')
    if [ -n "$ODA" ]; then ODT=${ODA%% *}; ODEF=${ODA#* }
    else FAILS="$FAILS- origin's answer does not name one default branch with one tip (git ls-remote --symref origin HEAD): $GUSE$NL"; fi
  fi
  if [ -n "$ODEF" ] && [ -n "$GUESS" ] && [ "$ODEF" != "$GUESS" ]; then
    FAILS="$FAILS- origin names $ODEF as its default branch, but the local guess, from $GFROM, is $GUESS: Step 1 uses origin's $ODEF (git remote set-head origin --auto brings the local origin/HEAD up to date)$NL"
  fi
  DEFAULT=${ODEF:-$GUESS}
  BASE=""
  if [ -n "$ODEF" ]; then
    if ! git cat-file -e "$ODT^{commit}" 2>/dev/null; then
      FAILS="$FAILS- origin's tip of $ODEF ($ODT) is not in this repository yet (fetch it, or check origin's fetch refspec): unmerged commits cannot be checked$NL"
    elif [ "$(git rev-parse -q --verify "refs/remotes/origin/$ODEF")" = "$ODT" ]; then BASE="origin/$ODEF"
    else
      BASE=$ODT
      FAILS="$FAILS- origin/$ODEF here is missing or not at origin's tip of $ODEF ($ODT): compared against that tip$NL"
    fi
  elif [ -n "$DEFAULT" ]; then
    if git rev-parse -q --verify "refs/remotes/origin/$DEFAULT" >/dev/null; then BASE="origin/$DEFAULT"; else BASE="$DEFAULT"; fi
  fi
  echo "default branch: ${DEFAULT:-UNKNOWN} (origin names: ${ODEF:-unknown}; local guess: ${GUESS:-none}); comparing against: ${BASE:-NOTHING}"
  [ -n "$BASE" ] || [ -n "$ODEF" ] || FAILS="$FAILS- no default branch found: unmerged commits cannot be checked$NL"

  # One status call, every entry listed on its own line (-uall stops git collapsing a directory).
  if STATUS=$(git status --porcelain --ignored --untracked-files=all); then
    echo "=== Uncommitted or untracked (HANDOFF.md aside) ==="
    DIRTY=$(printf '%s\n' "$STATUS" | grep -v '^!! ' | grep -v '^.. HANDOFF\.md$' | grep .)
    if [ -n "$DIRTY" ]; then printf '%s\n' "$DIRTY"; else echo "(none)"; fi

    echo "=== Ignored entries and nested git repos (removing the worktree deletes them), by build-output name, then by top-level path ==="
    # A second status call with -z, read from a temp file: its paths arrive unquoted and
    # NUL-terminated, so a name with a space, tab, quote or non-ASCII character is compared and
    # matched as it is (the call above quotes such names). A newline in a name is shown as "?".
    IGNF=$(mktemp 2>/dev/null) || IGNF=""
    if [ -n "$IGNF" ] && git status --porcelain -z --ignored --untracked-files=all > "$IGNF"; then
      # Each entry: same (identical in the main checkout), different, only-here, nested-repo (a
      # directory holding a .git file or directory, or both objects/ and refs/: a git repository, which can hold unpushed
      # commits), or not-examined (anything else that is not a regular file or symlink).
      # Symlinks compare by target. In the main checkout itself entries are listed, not compared.
      # Build output: an entry inside a directory named .venv, venv, node_modules, __pycache__,
      # .pytest_cache, .mypy_cache or .ruff_cache, matched as a whole directory name at any depth
      # (myvenv/ and venv_notes/ are not build output, nor is a file named venv). An entry counts
      # once, under the outermost such directory on its path. Build output is grouped one line
      # per name, with its entry count and how many directories of that name hold the entries;
      # everything else is grouped by top-level path, and only it feeds the examples list. A
      # nested-repo entry is never build output: it goes on its top-level line even under a
      # build-output name, and every one is listed by path (the 10-example cap does not apply).
      # A repo git cannot open (a .git file pointing nowhere, a .git directory without HEAD) is
      # walked into and its files listed one by one, so every entry is also checked for a .git
      # in each directory above it, up to the worktree; the repo is then listed once, by path.
      # Git lists nothing at all for a repo it cannot open that holds only its .git folder,
      # ignored or not, so a find also looks for every .git (file or folder) below the worktree's
      # top, as well as candidate objects entries whose parent also holds refs/ (including
      # unopenable bare repos). Checking only those candidates avoids a process per directory.
      # Each one is listed as a nested repo, except an initialized submodule's (those have
      # their own checks below); one git already listed is listed once.
      # Each build-output line ends with a fingerprint, then a kinds hash (below). The fingerprint
      # is the first 12 hex digits of a hash over the line's entries, one line each in the order
      # git lists them (sorted by path, byte by byte):
      # the entry's path with the hash of its regular file's contents or of its symlink's target
      # (as readlink prints it, into a temp file; the link is never followed), or with neither for
      # an entry not examined. One xargs run of git hash-object --no-filters hashes them all. A
      # path with a newline, shown with "?", also adds all its bytes in hex (od -v, so repeated
      # rows are not shortened to "*"), so it never matches the same path written with "?". A file edited, replaced or renamed in place, or a symlink
      # pointed elsewhere, changes it even when every count stays the same; file modes and times
      # are not part of it. After the fingerprint comes a kinds hash: the first 12 hex digits of a
      # hash over the same entries in the same order, each one's kind (same, only here, different,
      # not examined) with its path (and the same hex for a path with a newline). The fingerprint
      # reads only the worktree, so a change only to the main checkout's copy that moves an entry
      # between kinds leaves it as it was; the kinds hash changes, even when another entry's move
      # the other way leaves every per-kind count as it was. Every fingerprint and kinds hash is
      # worked out before any line is printed: if anything cannot be hashed, they all read
      # "unknown" and the check is listed as not run.
      # The case patterns open with "(" (bash 3.2 needs that inside a command substitution).
      BOL=".venv/venv/node_modules/__pycache__/.pytest_cache/.mypy_cache/.ruff_cache"
      NRF=""; SUBP=""
      if [ "$TOP" != "$MAIN" ]; then
        if NRF=$(mktemp 2>/dev/null) && find "$TOP" -mindepth 1 \( -name .git -prune -print0 -o -name objects -print0 \) > "$NRF"; then :
        else FAILS="$FAILS- finding nested repositories below the worktree failed: a nested repo git does not list may be missed$NL"; fi
        if [ -f "$TOP/.gitmodules" ]; then
          SUBP=$(git -C "$TOP" submodule foreach --quiet --recursive 'printf "%s\n" "$displaypath"') \
            || FAILS="$FAILS- listing submodule paths failed: a submodule may be listed as a nested repo$NL"
        fi
      fi
      # One record per entry: kind, tab, what the fingerprint takes from it, tab, path. In build
      # output a regular file is marked F and a symlink L, and the file, or the temp file holding
      # the link's target, goes NUL-terminated to fd 3 in the same order, so the batch's hashes
      # line up with the F and L records. The "end" record is written only when the loop over
      # git's list ran, so a redirection that failed cannot pass as no entries.
      FPD=$(mktemp -d "${TMPDIR:-/tmp}/closeout-fp.XXXXXX" 2>/dev/null) || FPD=""
      ARC=1; FPOK=1; SLN=0
      if [ -n "$FPD" ]; then
        { { while IFS= read -r -d '' r; do
          case "$r" in ('!! '*) ;; (*) continue ;; esac
          p=${r#'!! '}; [ "$p" = HANDOFF.md ] && continue
          a="$TOP/$p"; m="$MAIN/$p"; t=-; bo=""
          if [ "$TOP" = "$MAIN" ]; then k=listed
          elif [ -L "$a" ]; then
            t=l
            if [ -L "$m" ] && [ "$(readlink "$a")" = "$(readlink "$m")" ]; then k=same
            elif [ -e "$m" ] || [ -L "$m" ]; then k=different; else k=only-here; fi
          elif [ -f "$a" ]; then
            t=f
            if [ -f "$m" ] && [ ! -L "$m" ]; then if cmp -s "$a" "$m"; then k=same; else k=different; fi
            elif [ -e "$m" ] || [ -L "$m" ]; then k=different; else k=only-here; fi
          elif [ -d "$a" ] && { [ -e "$a/.git" ] || [ -L "$a/.git" ] || { [ -d "$a/objects" ] && [ -d "$a/refs" ]; }; }; then k=nested-repo
          else k=not-examined; fi
          if [ "$k" != listed ] && [ "$k" != nested-repo ]; then
            d=${p%/}
            while :; do
              case "$d" in (*/*) d=${d%/*} ;; (*) break ;; esac
              if [ -e "$TOP/$d/.git" ] || [ -L "$TOP/$d/.git" ] || { [ -d "$TOP/$d/objects" ] && [ -d "$TOP/$d/refs" ]; }; then k=nested-repo; p="$d/"; break; fi
              case "/$BOL/" in (*"/${d##*/}/"*) bo=1 ;; esac
            done
          fi
          if [ -n "$bo" ] && [ "$k" != nested-repo ]; then
            case "$t" in
              (f) printf '%s\0' "$a" >&3; t=F ;;
              (l) SLN=$((SLN + 1))
                if readlink "$a" > "$FPD/link$SLN"; then printf '%s\0' "$FPD/link$SLN" >&3; t=L; else t=-; fi ;;
            esac
          fi
          case "$p" in (*"$NL"*) t="$t $(printf '%s' "$p" | od -v -An -tx1 | tr -d ' \n')"; p=$(printf '%s' "$p" | tr '\n' '?') ;; esac
          printf '%s\t%s\t%s\n' "$k" "$t" "$p"
        done; printf 'end\t-\t-\n'; } < "$IGNF" 3> "$FPD/paths"
        if [ -n "$NRF" ]; then while IFS= read -r -d '' g; do
          p=${g#"$TOP"/}
          case "$p" in
            (.git|objects) continue ;;
            (*/.git) p=${p%/.git} ;;
            (*/objects) [ -d "$g" ] && [ -d "${g%/objects}/refs" ] || continue; p=${p%/objects} ;;
          esac
          case "$p" in (*"$NL"*) ;; (*) [ -n "$SUBP" ] && printf '%s\n' "$SUBP" | grep -q -x -F -e "$p" && continue ;; esac
          case "$p" in (*"$NL"*) p=$(printf '%s' "$p" | tr '\n' '?') ;; esac
          printf 'nested-repo\t-\t%s/\n' "$p"
        done < "$NRF"; fi; } > "$FPD/recs"
        : > "$FPD/hashes"
        if [ -s "$FPD/paths" ]; then xargs -0 git hash-object --no-filters -- < "$FPD/paths" > "$FPD/hashes" || FPOK=""; fi
        # awk exits 2 when the loop did not run, and 3 when it printed the listing but a
        # fingerprint or kinds hash is unknown. LC_ALL=C keeps it reading bytes, so neither
        # depends on the locale.
        IGNOUT=$(BOL="$BOL" FPD="$FPD" FPOK="$FPOK" LC_ALL=C awk '
        BEGIN { nb=split(ENVIRON["BOL"], bn, "/")
                for (i=1; i<=nb; i++) { isb[bn[i]]=1; gi[bn[i]]=i }
                fpd=ENVIRON["FPD"]; hs=fpd "/hashes"; if (ENVIRON["FPOK"] == "") fpbad=1 }
        # The kind and the fingerprint part come before the first two tabs; the path is all of the
        # rest, tabs included. nx is the hex of a path with a newline, or empty.
        { j=index($(0), "\t"); k=substr($(0), 1, j - 1); rest=substr($(0), j + 1)
          j=index(rest, "\t"); t=substr(rest, 1, j - 1); path=substr(rest, j + 1)
          if (k == "end") { ended=1; next }
          nrec++
          tc=substr(t, 1, 1); nx=substr(t, 2)
          if (tc == "F" || tc == "L") { h=""; if ((getline h < hs) <= 0 || length(h) < 40 || h ~ /[^0-9a-f]/) fpbad=1
            t=(tc == "F" ? "f " : "l ") h substr(t, 2) }
          if (k == "listed") { print "  " path; next }
          if (k == "nested-repo") { if (path in nr_seen) next; nr_seen[path]=1 }
          np=split(path, part, "/"); g=""; dir=""
          # Every component but the last is a directory; the last is the entry itself.
          for (i=1; i<np; i++) { dir=dir part[i] "/"; if (part[i] in isb) { g=part[i]; break } }
          if (g != "" && k != "nested-repo") { bn_n[g]++; bn_c[g, k]++; if (!((g, dir) in seen)) { seen[g, dir]=1; bn_d[g]++ }
            # A file or symlink here that the loop did not hash means the two build-output tests
            # disagree, or its link could not be read; a hex name part must be there in full.
            if (k == "not-examined") { if (t !~ /^-( [0-9a-f]+)?$/) fpbad=1 }
            else if (t !~ /^[fl] [0-9a-f]+( [0-9a-f]+)?$/) fpbad=1
            print t "\t" path > (fpd "/" gi[g])
            # The record the kinds hash takes from this entry, kept in order until END.
            kr[g, ++kn[g]]=k nx "\t" path; next }
          top=path; if (index(top, "/")) top=substr(top, 1, index(top, "/")); n[top]++; c[top, k]++
          if (k == "nested-repo") ex[++shown]=k ": " path
          else if (k != "same" && k != "only-here" && capped < 10) { capped++; ex[++shown]=k ": " path } }
        END { if (!ended) exit 2
              if (!nrec) print "(none)"
              if ((getline h < hs) > 0) fpbad=1
              for (i=1; i<=nb; i++) { g=bn[i]; if (!(g in bn_n) || fpbad) continue
                close(fpd "/" i); fp=""; cmd="git hash-object --stdin < \"$FPD/" i "\""
                if ((cmd | getline fp) <= 0 || length(fp) < 40 || fp ~ /[^0-9a-f]/) fpbad=1
                else fps[g]=substr(fp, 1, 12)
                close(cmd); if (fpbad) continue
                kf=fpd "/k" i; for (e=1; e<=kn[g]; e++) print kr[g, e] > kf
                close(kf); kh=""; cmd="git hash-object --stdin < \"$FPD/k" i "\""
                if ((cmd | getline kh) <= 0 || length(kh) < 40 || kh ~ /[^0-9a-f]/) fpbad=1
                else khs[g]=substr(kh, 1, 12)
                close(cmd) }
              for (i=1; i<=nb; i++) { g=bn[i]; if (!(g in bn_n)) continue
                printf "  %s/ (any depth): %d entr%s in %d director%s: %d same as the main checkout, %d only here, %d different, %d not examined; fingerprint %s; kinds hash %s\n",
                  g, bn_n[g], (bn_n[g] == 1 ? "y" : "ies"), bn_d[g], (bn_d[g] == 1 ? "y" : "ies"),
                  bn_c[g,"same"], bn_c[g,"only-here"], bn_c[g,"different"], bn_c[g,"not-examined"],
                  (fpbad ? "unknown" : fps[g]), (fpbad ? "unknown" : khs[g]) }
              for (t in n) printf "  %s  %d entries: %d same as the main checkout, %d only here, %d different, %d not examined, %d nested git repos\n",
                t, n[t], c[t,"same"], c[t,"only-here"], c[t,"different"], c[t,"not-examined"], c[t,"nested-repo"]
              for (i=1; i<=shown; i++) print "    " ex[i]
              exit (fpbad ? 3 : 0) }' < "$FPD/recs"); ARC=$?
      fi
      if [ "$ARC" = 0 ] || [ "$ARC" = 3 ]; then
        printf '%s\n' "$IGNOUT"
        [ "$ARC" = 3 ] && FAILS="$FAILS- fingerprinting the build output failed: a fingerprint or kinds hash is unknown, so a file edited in place, or an entry whose kind changed, may go unnoticed$NL"
      else
        FAILS="$FAILS- grouping the ignored entries failed: ignored files unknown$NL"
        echo "(not listed — see the checks that did not run)"
      fi
      # Remove only this run's own folder, named as mktemp made it above.
      if [ -n "$FPD" ]; then
        case "${FPD##*/}" in
          (closeout-fp.??????) command rm -rf -- "$FPD" || echo "!! could not remove the temp folder $FPD" ;;
          (*) echo "!! left the temp folder $FPD: it is not named as this run made it" ;;
        esac
      fi
    else
      FAILS="$FAILS- git status -z for the ignored entries failed: ignored files unknown$NL"
      echo "(not listed — see the checks that did not run)"
    fi
    [ -n "$IGNF" ] && rm -f "$IGNF"
    [ -n "$NRF" ] && rm -f "$NRF"
  else
    FAILS="$FAILS- git status in the worktree failed: uncommitted and ignored files unknown$NL"
  fi

  # State that lives in this worktree's own git dir and goes with it: an operation in progress,
  # per-worktree refs, a lock.
  echo "=== Worktree-private git state ==="
  WGD=$(git rev-parse --absolute-git-dir); PRIV=""
  for x in rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD BISECT_LOG; do
    [ -e "$WGD/$x" ] && PRIV="$PRIV  in progress: $x$NL"
  done
  if WREFS=$(git for-each-ref --format='%(refname)' refs/worktree/); then
    [ -n "$WREFS" ] && PRIV="$PRIV$(printf '%s\n' "$WREFS" | sed 's/^/  per-worktree ref: /')$NL"
  else FAILS="$FAILS- listing per-worktree refs failed$NL"; fi
  [ -e "$WGD/locked" ] && PRIV="$PRIV  worktree is locked: $(cat "$WGD/locked" 2>/dev/null)$NL"
  [ -s "$WGD/config.worktree" ] && PRIV="$PRIV  per-worktree config: $WGD/config.worktree$NL"
  if [ -n "$PRIV" ]; then printf '%s' "$PRIV"; else echo "(none)"; fi

  # This worktree's HEAD reflog and ORIG_HEAD go with it. Commits reachable from them and from no
  # ref (a commit reset or amended away) lose their last recovery path when the worktree goes.
  echo "=== Commits reachable only from this worktree's HEAD reflog or ORIG_HEAD ==="
  RL=""; RLOK=1
  if git reflog exists HEAD; then RL=$(git rev-list --walk-reflogs HEAD) || RLOK=""; fi
  OH=$(git rev-parse -q --verify ORIG_HEAD)
  # Everything reachable from the reflog entries or ORIG_HEAD that no ref (or any worktree's HEAD) reaches.
  if [ -n "$RLOK" ] && ONLY=$(printf '%s\n%s\n' "$RL" "$OH" | grep . | sort -u | git rev-list --stdin --not --all); then
    ONLY=$(printf '%s\n' "$ONLY" | grep . | sort -u)
    if [ -n "$ONLY" ]; then
      NO=$(printf '%s\n' "$ONLY" | grep -c .)
      echo "$NO commit(s); list id $(printf '%s\n' "$ONLY" | git hash-object --stdin | cut -c1-12)$( [ "$NO" -gt 50 ] && echo "; the first 50:")"
      printf '%s\n' "$ONLY" | head -50 | while IFS= read -r c; do echo "  $(git log -1 --format='%h %s' "$c")"; done
    else echo "(none)"; fi
  else FAILS="$FAILS- reflog check failed: commits reachable only from this worktree's reflog are unknown$NL"; fi

  if [ -f "$TOP/.gitmodules" ]; then
    echo "=== Submodules ==="
    if SMST=$(git -C "$TOP" submodule status --recursive); then
      NINIT=$(printf '%s\n' "$SMST" | grep -c '^[^-]')
      echo "initialized submodules: $NINIT"
      [ "$NINIT" -gt 0 ] && echo "!! a plain worktree removal refuses a worktree with an initialized submodule (see Step 5)"
    else FAILS="$FAILS- git submodule status failed$NL"; fi
    echo "--- per submodule: uncommitted, untracked and ignored entries, stashes, commits on local branches that no remote-tracking branch has:"
    # Each git call must succeed, or the foreach fails and the check is listed as not run.
    if SUB=$(git -C "$TOP" submodule foreach --quiet --recursive \
        'a=$(git status --porcelain --ignored --untracked-files=all) && b=$(git stash list) && c=$(git log --oneline --branches --not --remotes) || exit 1; o="$a$b$c"; [ -z "$o" ] || printf "== %s\n%s\n%s\n%s\n" "$sm_path" "$a" "$b" "$c"'); then
      if [ -n "$SUB" ]; then printf '%s\n' "$SUB" | grep .; else echo "(none)"; fi
    else FAILS="$FAILS- submodule check failed: work inside a submodule clone is unknown$NL"; fi
  fi

  echo "=== PRs with this branch as head (or, detached, containing this commit) ==="
  PRS=""; REPO=""; PRFAIL=""
  if command -v gh >/dev/null 2>&1; then REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null); fi
  if [ -z "$REPO" ]; then
    PRFAIL=1; FAILS="$FAILS- gh missing or no GitHub remote: PR and merge state unknown$NL"
  elif [ -n "$B" ]; then
    PRS=$(gh pr list --repo "$REPO" --head "$B" --state all --limit 1000 --json number,state,headRefOid,baseRefName,url,title \
      -q '.[]|[.number,.state,.headRefOid,.baseRefName,.url,.title]|@tsv' 2>/dev/null) || { PRFAIL=1; FAILS="$FAILS- gh pr list failed: PR state unknown$NL"; }
  else
    PRS=$(gh api --paginate "repos/$REPO/commits/$HEAD_SHA/pulls" \
      -q '.[]|[.number,(if .merged_at then "MERGED" else (.state|ascii_upcase) end),.head.sha,.base.ref,.html_url,.title]|@tsv' 2>/dev/null) || { PRFAIL=1; FAILS="$FAILS- PR lookup by commit failed: PR state unknown$NL"; }
  fi
  TAB=$(printf '\t')
  if [ -n "$PRFAIL" ]; then echo "(lookup did not run — see the checks that did not run)"
  elif [ -n "$PRS" ]; then printf '%s\n' "$PRS" | while IFS="$TAB" read -r n st h base url title; do echo "  #$n $st (into $base) $url — $title"; done
  else echo "(none found for ${B:-this commit})"; fi

  if [ -n "$BASE" ]; then
    echo "=== Commits here that are not on $BASE ==="
    # A squash merge leaves the branch's commits off the default branch, so a merged PR's head
    # counts as merged work too, when that PR went into the default branch.
    NOTS="^$BASE"; UPS="$BASE"
    if [ -n "$PRS" ]; then
      HEADS=$(printf '%s\n' "$PRS" | while IFS="$TAB" read -r n st h base url title; do
        [ "$st" = "MERGED" ] && [ "$base" = "$DEFAULT" ] || continue
        git cat-file -e "$h^{commit}" 2>/dev/null || git fetch --quiet origin "refs/pull/$n/head" 2>/dev/null
        if git cat-file -e "$h^{commit}" 2>/dev/null; then echo "$h"; else echo "(head of merged PR #$n could not be fetched — its commits count as unmerged)" >&2; fi
      done)
      if [ -n "$HEADS" ]; then
        NOTS=$(printf '%s\n%s\n' "$NOTS" "$(printf '%s\n' "$HEADS" | sed 's/^/^/')")
        UPS=$(printf '%s\n%s\n' "$UPS" "$HEADS")
      fi
    fi
    # Drop a commit whose patch is already in the default branch or a merged head (a rebase on
    # GitHub rewrites the shas). git cherry never matches a merge commit, so those stay listed.
    UNMERGED=""; CHOK=1
    if CAND=$(printf '%s\n' "$NOTS" | git rev-list HEAD --stdin); then
      SAME=""
      while IFS= read -r u; do
        if OUT=$(git cherry "$u" HEAD); then SAME="$SAME$(printf '%s\n' "$OUT" | sed -n 's/^- //p')$NL"; else CHOK=""; fi
      done <<UPS_END
$UPS
UPS_END
      [ -n "$CHOK" ] || FAILS="$FAILS- git cherry failed: commits already merged by patch may be listed as unmerged$NL"
      UNMERGED=$(printf '%s\n' "$CAND" | grep . | grep -v -x -F -e "$(printf '%s' "$SAME" | grep . || echo NONE)")
      if [ -z "$UNMERGED" ]; then echo "(none)"; else
        # Ask origin which branch tips exist now, then test each commit against those tips.
        # merge-base --is-ancestor exits 1 for "no" and anything else for an error, so an error is
        # never read as "not on origin". The loops read here-docs, not pipes, so FAILS survives.
        RHOK=""
        if [ "$FETCH" != no-origin ] && LSR=$(git ls-remote --heads origin); then RHOK=1
        else FAILS="$FAILS- git ls-remote origin failed: whether each unmerged commit is on origin is unknown$NL"; fi
        RH=$(printf '%s\n' "$LSR" | cut -f1 | grep .)
        while IFS= read -r c; do
          where="origin unknown"
          if [ -n "$RHOK" ]; then
            where="NOT on any origin branch"
            while IFS= read -r h; do
              [ -n "$h" ] || continue
              if ! git cat-file -e "$h^{commit}" 2>/dev/null; then where="unknown: origin has a tip not fetched here"; continue; fi
              git merge-base --is-ancestor "$c" "$h"; rc=$?
              if [ "$rc" = 0 ]; then where="on an origin branch"; break
              elif [ "$rc" != 1 ]; then where="unknown: git merge-base failed"
                FAILS="$FAILS- git merge-base failed for $c: whether it is on origin is unknown$NL"; fi
            done <<RH_END
$RH
RH_END
          fi
          echo "  $(git log -1 --format='%h %s' "$c") [$where]"
        done <<UNMERGED_END
$UNMERGED
UNMERGED_END
      fi
      echo "this worktree is $(git rev-list --count "HEAD..$BASE") commit(s) behind $BASE"
    else
      FAILS="$FAILS- git rev-list failed: commits not on the default branch are unknown$NL"
    fi
  fi
  if SL=$(git stash list); then
    ST=$(printf '%s\n' "$SL" | grep -F -e " on ${B:-(no branch)}:" -e " On ${B:-(no branch)}:")
    [ -n "$ST" ] && { echo "=== Stashes made on ${B:-a detached HEAD} (they outlive the worktree, but nobody will look for them) ==="; printf '%s\n' "$ST"; }
  else FAILS="$FAILS- git stash list failed$NL"; fi

  echo "=== Main checkout vs its own upstream ==="
  # An unknown main checkout path would make git -C "" read this worktree instead, so skip.
  if [ -z "$MAIN" ]; then echo "(not checked: the main checkout's path is unknown, see the checks that did not run)"
  else
    MB=$(git -C "$MAIN" branch --show-current)
    if MS=$(git -C "$MAIN" status --porcelain); then
      echo "branch: ${MB:-(detached)}; uncommitted entries: $(printf '%s' "$MS" | grep -c .)"
    else FAILS="$FAILS- git status in the main checkout failed$NL"; fi
    MR=""; [ -n "$MB" ] && MR=$(git -C "$MAIN" config "branch.$MB.remote")
    if [ -z "$MR" ] || [ "$MR" = "." ]; then
      FAILS="$FAILS- the main checkout's branch has no remote upstream: level with the remote is unknown$NL"
    else
      # Ask the remote for the upstream branch's tip itself, so a narrow fetch refspec or a stale
      # tracking ref cannot stand in for it. A missing object is fetched by name with an empty
      # --refmap, which turns off the configured mapping, so no remote-tracking ref is updated.
      # Both run in the main checkout, so its own remote configuration applies.
      MM=$(git -C "$MAIN" config "branch.$MB.merge"); RS=""
      if [ -n "$MM" ] && LSU=$(git -C "$MAIN" ls-remote "$MR" "$MM"); then RS=$(printf '%s\n' "$LSU" | awk -v r="$MM" '$(2)==r {print $(1)}')
      fi
      if [ -n "$RS" ] && { git cat-file -e "$RS^{commit}" 2>/dev/null || git -C "$MAIN" fetch --quiet --refmap= "$MR" "$MM" 2>/dev/null; } \
         && git cat-file -e "$RS^{commit}" 2>/dev/null && LR=$(git -C "$MAIN" rev-list --left-right --count "$RS...HEAD"); then
        echo "upstream: $MR $MM, tip $(git rev-parse --short "$RS") per the remote now; behind it: $(printf '%s' "$LR" | cut -f1); ahead of it: $(printf '%s' "$LR" | cut -f2)"
      else
        FAILS="$FAILS- the main checkout's upstream ($MR ${MM:-?}) could not be read from the remote or counted: level with the remote is unknown$NL"
      fi
    fi
  fi

  echo "=== Checks that did not run ==="
  if [ -n "$FAILS" ]; then printf '%s' "$FAILS"; else echo "(none — every check ran)"; fi
fi
```

Outside a git repo, stop here and say there is nothing to close out.

Then complete the picture from the systems, not from memory:

- **Other PRs.** The block finds only PRs whose head is this branch (or, on a detached HEAD, PRs
  containing this commit). A session may have opened others from another branch, such as a
  release PR. List every PR you opened in this repo since the session began, with the date the
  session started (or the date of this branch's oldest commit not on the default branch):
  `gh pr list --author @me --state all --search "created:>=<YYYY-MM-DD>" --limit 1000 --json number,title,headRefName,state,createdAt,url`.
  Pick out this session's and check each with `gh pr view <n> --json number,state,mergedAt,baseRefName,url`.
  This covers PRs opened under your account in this repo only. The note names the PRs you checked
  and does not call the list complete; a PR in another repo, or opened under another account, is
  named only if the session knows of it.
- **The ticket.** Find its id from the arguments, the branch name, the PR titles or the session.
  Read its state from the tracker now, with whatever access this session has (for Linear, the
  `get_issue` tool or a CLI). Read its acceptance checklist too and note each line that is not
  yet true. If the tracker can't be read, the ticket state is unverified: say so.
- **The ticket beside its PRs.** Show the ticket's Linear state beside the state of its linked PRs.
  Take the PRs from the ticket's Linear PR attachments (`get_issue`), and read each with
  `gh pr view <url> --json state,isDraft,mergedAt`; this comparison uses no GitHub search. Flag a
  mismatch, such as a ticket in Todo beside an open PR, in the reply's **Needs you:** and under
  WAITING ON in the note, recommending the move the Linear rules give.
  What to do about it is in the Linear rules in the global instructions (dotfiles `claude/CLAUDE.md`,
  "Linear"); this skill moves nothing.
- **Releases and tags** the session made, if any: `gh release view <tag>` or `git ls-remote --tags origin <tag>`.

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
same way when the note that quotes it still fails Step 3's pairing check after its one fix (Step
3, "The pairing check"): that run's note can't show the pairing `dv:director-mode`'s check 1
needs, so for the rest of that run no standing yes covers the losses, wherever a step asks
whether one does (Step 3's cases, Step 5's removal and its question, "With a Head"). The yes is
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

### Step 4 — Archive the handoff (only when safe to delete)

Run this right after Step 2, before Step 3 writes the note, and only when Step 2 said safe to
delete, or said safe once I accept losing the listed build-output lines and reflog-only commits
and my answer for them is given: my yes in this session (my answer to Step 5's question; with a
Head, my yes verified as "With a Head" says, "The losses"), with Step 5's recheck matching the
lines I accepted word for word, or a standing yes of mine that covers every one of them in this
run's Step 2 ("A standing yes for the losses"). A changed "safe once you accept losing" verdict
waits on a new yes, unless a standing yes covers every loss it lists. It moves this session's handoff out of
the shared store into `handoffs/_done/`, the way `/pickup` does for a branch whose PR merged, so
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

Run this after Step 4, in the same turn, or right after Step 2 when Step 4 is skipped. Write the
note as plain text, no markdown, for a reader who was not in this session. Include only what the
parent needs to act on or to avoid redoing. Every state in it comes from Steps 1, 2 and 4 as run
in this turn. Use these headings in this order, and write "none" under one with nothing to say.
The `Standing yes for` lines appear only as case 1 below says, one per loss; otherwise leave
them out:

```
CLOSEOUT NOTE from <branch or "detached"> at <worktree path>, <date and time with zone>
Session: <this session's Claude Code session id, or "unknown">
Worktree: <safe to delete | safe once you accept losing: <losses> | NOT safe to delete: what would be lost, each nested git repo by path | not confirmed safe: what is unverified>, by these checks
Not checked: <the fixed list from Step 2>
Standing yes for <one loss, word for word as the Worktree line names it>: "<my words that name it and state its conditions, quoted>" (<source file>, <the date the words give for the yes, or else the file's modified date, saying which>); conditions: <each, with what in this run showed it>; still to be met at removal: <that this session has ended, or none>

WHAT SHIPPED
<ticket id, title and state now; each PR with number, merge state and link; releases and tags>

TICKETS FILED OR CHANGED
<id, what changed>

NOTICED, NOT FILED
<things seen along the way that nobody has written down anywhere else>

WAITING ON <the user's name; with a Head, the Head's name ("With a Head")>
<decisions only they can make, each with a recommendation>

CLEANUP THE PARENT OWNS
<pull the main checkout if it is behind; the removal command only where "The note follows Step 4" allows it, otherwise "no removal command" and why; anything else>

REPLY NEEDED: <no | yes: the question; with a Head, its Qk>
```

**The losses on the Worktree line.** `<losses>` is Step 2's verdict list, in one of these forms:

```
<build-output line>; <build-output line>
<build-output line>; reflog-only commits: <n> commit(s); list id <12 hex>: <the commits as listed>
<build-output line>; reflog-only commits: <n> commit(s); list id <12 hex>; the first 50: <the first 50 as listed>
```

Each `<build-output line>` is one build-output line Step 1 printed, whole and word for word, its
leading spaces aside. Write each one Step 1 printed, in its order, however many there are (none
when the reflog-only commits are the only loss), each two losses joined by `; `. `<n>` and
`<12 hex>` are the count and list id Step 1 printed for the reflog-only commits: the second form
is for 50 commits or fewer, the third for more, when Step 1's line goes on with `; the first 50:`.
`<the commits as listed>` is each commit line Step 1 listed under it, and
`<the first 50 as listed>` the 50 it listed, without their leading spaces, in its order, joined
by `; `. Nothing else goes between `safe once you accept losing: ` and `, by these checks`: no
parentheses, no other wording of a loss, no `reflog-only commits: none`, and no word on who
accepted what. Each `Standing yes for` line names one loss word for word as the Worktree line
names it: a build-output line whole, and the reflog-only commits from `reflog-only commits: ` to
the end of the losses, their list included. With `…` for the rest of the template's line:

```
Standing yes for <build-output line>: …
Standing yes for reflog-only commits: <n> commit(s); list id <12 hex>: <the commits as listed>: …
Standing yes for reflog-only commits: <n> commit(s); list id <12 hex>; the first 50: <the first 50 as listed>: …
```

**The Session line.** Write the value `printf '%s\n' "${CLAUDE_CODE_SESSION_ID:-unknown}"` prints
in this session (Claude Code sets that variable for its Bash tool), or `unknown` when it prints
nothing or anything but letters, digits and `-`. The Director matches the note to the session
that wrote it by this line, so an older session's note does not stand for a later session that
left none, as far as the Director can see that later session: one that left a Claude Code
transcript of its account on its host, attributed to this worktree by its `cwd`
(`dv:director-mode`, "The note's session check", which states its limits). A note that names no
session (`unknown`) never lets the Director remove the worktree: its check can't run, so the
worktree is kept for me.

**Open decisions on the ticket.** Before you write WAITING ON, read the comments
(`list_comments`) of the ticket and of each other ticket that this session, or an earlier one on
this ticket, wrote an open decision on (`dv:manager-mode`, "An open decision on the ticket"; the
other tickets come from your written state, the handoff and earlier copies of the note), and
find every open decision there, this session's and earlier sessions'. One whose closing record
counts is settled: leave it out of WAITING ON, and so out of the REPLY NEEDED line. Every copy of
the note reads them afresh. Every other open decision is still open and goes under WAITING ON
(with a Head, as an item that keeps its key: "With a Head", "Open items"), its entry naming the
link of any closing record that doesn't count, so the Director can check it ("A record the
Director confirms", below). A closing record counts only when all of these hold:

- It is a comment on the open decision's own ticket in `dv:manager-mode`'s closing form, outside
  every excerpt, and its `Key:` is the open decision's original key, compared exactly as the
  whole value.
- Its `Settled by:` is one that form allows for this decision, judged against the open
  decision's own fields: the verified Director with an answer that counts (its `Confirmed` line
  included, below); my own explicit yes with its source; with a Head, for a choice a written
  rule reserves for someone else's explicit yes, the yes, with its source, of the person the open
  decision's `Reserved:` names; with a Head, the Head, by a verified receipt
  (`the Head, verified receipt <key>, answer <message id>`), only for a decision in
  `dv:director-mode`'s Head-only set; `own call`, only for a decision of a kind `dv:manager-mode`'s
  "'Ask David' becomes this" makes the session's own; or `way forward`, only when the way
  forward, which needs no one's yes, settled it.
- Its settlement is one you can verify yourself. A yes, mine or that person's, in its source
  (below), and a receipt (below), you can verify whoever posted the record. The other three rest on what only the
  closing session saw (the Director's reply from its verified `from` address, its own call, its
  own way forward), so they count only in a closing record this session posted itself: one your
  written state records, by its comment id and text, with the answer or call it rests on, and
  whose text on the ticket still matches it. A record another session or the Director posted
  with one of those three doesn't count here; the decision stays listed with that record's link
  until your own closing record on the Director's confirmation of it reads back ("A record the
  Director confirms"). With a Head, a
  decision under `dv:director-mode`'s "What no default decides" (`Reversible: no`, `CEO's 1%:
  yes`, or a `Reserved:` other than none) counts only as that bullet says, never by `own call`,
  `way forward` or the Director's own answer. A yes counts only once you have checked its source
  yourself, as `dv:director-mode`'s "An approval travels in its own field" says: that person's
  own ticket comment (its Linear author that person's own account; for mine, my own account) or
  that person's message in a chat you can read. A source you can't read (a chat that isn't yours)
  keeps the decision open, and so does a copy of the words in anyone else's comment. A receipt
  counts only once you have read it as `dv:director-mode`'s "A verified Head receipt" says ("A
  later reader"): its comment on the open decision's ticket, matched field by field with the
  claim file under `<git-common-dir>/head-decisions/` of the repository the check ran in, read
  from a worktree of that same repository on this host (another clone of it has its own); the
  question's body, read from the `Body sent:` block of its Head record, whose sha256 must be the
  claim's `questionSha256` and which must pass that section's "Eligibility" check (every option's
  scope a Head-only kind; not one of the CEO's 1%, no reserved option and no `Approved by:`
  field); for a receipt with `Re-asks:`, the re-ask's link to its original question; and, for
  every receipt, the one settlement per original (the earliest claim wins, "A later reader" and
  "One settlement per original question"). A claim
  you can't read or match keeps the decision open, and so does a receipt for a choice outside the
  Head-only set, a failed eligibility check (list the decision as open, with the key, the check
  that failed and the answer's message id) a re-ask whose link doesn't verify and a claim that lost to an earlier one. The
  Head's advice (an answer with no verified receipt), a timeout, a send, an acknowledgement, an
  `Ask the Head` or a `Forwarded to the Head`, or a yes with no source or another author keeps it
  open.
- Its `Verified:` names a check and a result that shows the action done, and, where this session
  can run that check now (`get_issue` for a ticket's state, `gh pr view` for a PR), the action
  still stands: the result it names, or a later one the work reached in its normal course (a
  ticket set to In Review now Done, a PR opened now merged). A check that fails, or a result that
  shows the action undone (the ticket moved back, the PR closed unmerged, the change reverted),
  keeps the decision open.
- No other closing record for that key names another `Answer:`. Two that disagree keep it open.

**A record the Director confirms.** A closing record that another session or the Director
posted, settled by the Director, `own call` or `way forward`, never counts here itself, but the
Director can confirm it to this session: the verified Director's acknowledgement of a copy of
this note (with no Head, its reply to that copy, from the `from` address of the Director the
probe verified, which is why such a copy goes by SendMessage: "Deliver the note") has a line `Confirmed, VIL-N, Qk: <that record's link>`, its
link naming a closing record this copy lists, compared exactly, and its `VIL-N` and `Qk` those of
that record's `Key:` (`dv:director-mode`, "Take closeout notes"). It confirms only a record that
meets every condition above but the third, which the line stands in for: so its `Settled by:`
must be one the form allows for this decision, and with a Head a `Confirmed` line for a decision
under "What no default decides" confirms nothing, and a receipt never counts through one. That line is then the Director's answer that
counts, given to this session. On it, run the record's `Verified:` check yourself, and when it shows the
action still standing, post your own closing record for that key in `dv:manager-mode`'s form:
its action and `Answer:` the confirmed record's, word for word; its `Verified:` your check and
its result; its `Settled by:` the verified Director, by its ListAgents name, with that
`Confirmed` line. Post it under the item's pickup note too when that note is on another ticket,
read it back, and write it and the line in your written state. Your own record then counts, so
write the note again (Step 3) and send that copy to the same Director as the first one went (a
later copy is a new note, not a resend: "Deliver the note", step 5): its WAITING ON leaves the
decision out, for the Director's check on the note (`dv:director-mode`, "End a finished worktree
session", check 1). When the check fails, or the line names no closing record this copy lists,
the decision stays listed: write the note again all the same, its entry saying the line was not
used and why, and send that copy the same way, so the Director's check reads why (with a Head,
the line takes nothing, and the item is mailed: "The acknowledgement"). A later session on the ticket lists the decision again until the Director
confirms it to that session too.

A read that fails or can't be done keeps every open decision this session knows of (from its
written state, the handoff and earlier copies of the note) under WAITING ON, and WAITING ON also
gets the line `Open decisions on <ticket id>: not read (<the error, or why the read can't be
done>)`, so it is never `none` while a ticket's open decisions are unread. That line is not an
item: it has no Qk, is mailed to no one and is never handed over, and a later copy whose read
succeeds leaves it out. With no ticket, there is nothing on a ticket to read.

**The note follows Step 4.** The Worktree line and CLEANUP say what Step 4 printed in this
turn. Only the first case names a removal command:

1. Step 2 said safe to delete, or said safe once you accept losing and my answer for those
   losses is given (my yes, the recheck matching, Step 5; or a standing yes that covers every
   one, Step 2, "A standing yes for the losses"), and Step 4's last line in this turn (the last
   line it printed) is one of its two success lines: the Worktree line is Step 2's
   verdict word for word, with nothing added to it (the Director's recheck compares it word for
   word; say who accepted which losses elsewhere in the note: for a standing yes, one `Standing
   yes for` line per loss, under the Not checked line, each naming its loss as "The losses on the
   Worktree line" says, and the note then passes "The pairing check" below), and CLEANUP names the removal command
   Step 5 gives (with an initialized submodule, the guarded procedure Step 5 names instead of a
   command), after the condition still to be met, when a standing yes has one (Step 2).
2. Step 2 said either of those, but in this turn Step 4 printed anything else (`ARCHIVE
   INCOMPLETE`, `uncommitted changes`, the main-checkout line, `handoff found, not archived yet:
   …` with no archive block result after it, or nothing) or did not run: the Worktree line is
   `not confirmed safe: handoff archive not confirmed (Step 4 printed "<its last line>", or "Step
   4 has not run in this turn"), by these checks`.
3. Step 2 said safe once you accept losing and my answer for those losses is not given (I have
   not said yes to them, and no standing yes covers every one, Step 2): Step 4 has not run,
   since it waits on that yes. The Worktree line is `not confirmed safe: losing <each
   build-output line and the reflog-only commits, as Step 2's verdict lists them> waits on <the
   user's name>'s yes, and the handoff archive (Step 4) has not run, by these checks`, and
   CLEANUP says there is no removal command until those losses are accepted and Step 4 confirms
   the archive. When a failed pairing check ("The pairing check", below) brought the note here,
   Step 4 has already run in this turn: the line then leaves out `, and the handoff archive
   (Step 4) has not run`, and CLEANUP says what Step 4 printed. After my yes, the turn that acts on it rechecks (Step 5), runs Step 4 and writes
   the note again with this step, as a new copy that follows case 1 or case 2.
4. Step 2 said NOT safe to delete or not confirmed safe: Step 4 did not run, and the Worktree
   line is Step 2's verdict as it is.

Outside case 1 no removal command appears anywhere in the note: CLEANUP says `no removal command`
and why removal is blocked (what would be lost, the check that did not run, the archive not
confirmed, or the losses waiting on my yes), and, when Step 4 did not run, that the handoff was
left where it is. The Director's check on the note (`dv:director-mode`, "End a finished worktree
session", check 1) refuses `NOT safe to delete` and `not confirmed safe`, so it leaves the
worktree and tells me instead of holding it for removal or releasing the session. If the session
ends anyway, the Director reads the worktree's latest saved note before it removes the worktree,
a note that never reached it included, and keeps the worktree on those verdicts too, and when it
finds no note (one saved before a branch rename or a detached HEAD, or hidden by a newer copy
for another worktree, counts as none), or a note that a later session in the worktree, with no
note of its own, outdates (`dv:director-mode`, "The note's session check"). Its recheck before a removal also needs the worktree's
`HANDOFF.md`, if there is one, to match an archived copy in `handoffs/_done/`, byte for byte, or
to be proven on its own reads the inherited file the default branch had, as Step 4 proves it
(`dv:director-mode`, "Take closeout notes", "Merge and clean up" and "End a finished worktree
session", "The closeout recheck").

**One saved copy per run.** Each run of this step writes the note once and saves it once, with the
block below, which never overwrites a saved copy. The pairing check's fix and its case 3 rewrite
(below, "The pairing check") are such runs, in the same turn and from that turn's Steps 1, 2 and
4, which they don't run again; every other writing of the note again follows the rule below. Writing the note again later (after my yes,
after a recheck that found a change, and before every send of the note, "Deliver the note") first
runs Steps 1 and 2 again, and Step 4 when its gate allows it, then saves that note as a new copy
under a new `<branch slug>.<YYYYMMDDTHHMMSSZ>.txt` name (with `-<n>` on a clash). The newest copy
supersedes the earlier ones, and the reply shows it and names its path. A sent note is always the
copy saved for that send, in the send's own turn, after that turn's Steps 1, 2 and 4 (Step 4
when its gate allows it; by SendMessage, the copy its `Saved at:` line names): the Director reads that copy and takes the note's time from its
file name (`dv:director-mode`, "The note's header, time and sender"), and a copy from an earlier
turn would give it that turn's Step 4 result and time. An earlier copy stays in `closeouts/` as
the record of its own turn, written after that turn's Step 4.

Leave out secrets, credentials and tokens. Then save the note and attempt to copy it, with the note's text
in place of the placeholder line:

```bash
if git rev-parse --git-dir >/dev/null 2>&1; then
  GCD=$(git rev-parse --git-common-dir) && D="$(cd "$GCD" && pwd -P)/closeouts"
  B=$(git branch --show-current)
  SLUG=$(printf '%s' "${B:-detached-$(git rev-parse HEAD 2>/dev/null)}" | sed -e 's/%/%25/g' -e 's#/#%2F#g')
  BASEN="$D/$SLUG.$(date -u +%Y%m%dT%H%M%SZ)"; NOTE="$BASEN.txt"; n=0
  while [ -e "$NOTE" ]; do n=$((n+1)); NOTE="$BASEN-$n.txt"; done
  # set -C refuses to overwrite a file that appeared after the check above.
  if mkdir -p "$D" && ( set -C; cat > "$NOTE" ) <<'CLOSEOUT_NOTE_END'
[the note]
CLOSEOUT_NOTE_END
  then
    echo "note saved: $NOTE"
    COPY_HELPER=""; COPY_ACCEPTED=""
    if command -v pbcopy >/dev/null 2>&1; then COPY_HELPER=pbcopy; pbcopy < "$NOTE" && COPY_ACCEPTED=1
    elif command -v wl-copy >/dev/null 2>&1; then COPY_HELPER=wl-copy; wl-copy < "$NOTE" && COPY_ACCEPTED=1
    elif command -v xclip >/dev/null 2>&1; then COPY_HELPER=xclip; xclip -selection clipboard < "$NOTE" && COPY_ACCEPTED=1
    elif command -v xsel >/dev/null 2>&1; then COPY_HELPER=xsel; xsel --clipboard --input < "$NOTE" && COPY_ACCEPTED=1
    elif command -v clip.exe >/dev/null 2>&1; then COPY_HELPER=clip.exe; clip.exe < "$NOTE" && COPY_ACCEPTED=1
    fi
    if [ -n "$COPY_ACCEPTED" ]; then
      echo "clipboard command accepted the note ($COPY_HELPER); clipboard copy unconfirmed — paste from the reply if needed"
    elif [ -n "$COPY_HELPER" ]; then
      echo "!! clipboard command failed ($COPY_HELPER); clipboard copy unconfirmed — paste from the reply"
    else
      echo "(no clipboard command found — copy not attempted; paste from the reply)"
    fi
  else
    echo "!! the note could NOT be saved to $NOTE — nothing was copied; paste it from the reply"
  fi
fi
```

The saved copy lives in the repo's shared git directory (`<git-common-dir>/closeouts/`), so it
survives the worktree's removal and the parent session can read it by path. A clipboard command's
exit status only shows whether it accepted the note, not whether it reached the clipboard I paste from. This
also applies outside Orca: the command may run on another machine or in a different clipboard
context. A same-shell readback (`pbpaste` or `osascript`) does not confirm my paste either.
Report command accepted / copy unconfirmed, command failed / copy unconfirmed, or no command /
copy not attempted, as the block printed. Only say the clipboard copy is confirmed if I have
verified pasting this note in my UI. Always include the full note in the reply's code block,
whatever the clipboard status.

**The pairing check.** When the copy just saved follows case 1 with `Standing yes for` lines (a
`safe once you accept losing: …` verdict that a standing yes covers), run the pairing script that
`dv:director-mode` runs on the note (its check 1, "The standing-yes pairing") on that copy, before
the reply and before any send of it. `<note path>` is the path the block above printed after
`note saved: `. Write it on its own line as it is, with no quotes or escapes; if it has a line
break in it, don't run the block: the check fails.

```bash
IFS= read -r N <<'VALUES'
<note path>
VALUES
python3 -I "<base directory>/../../scripts/standing_yes_pairs.py" "$N"
```

Its last line decides what comes next:

- `RESULT: all covered`: go on to Step 5 with this copy.
- Anything else (`RESULT: uncovered: …`, `RESULT: cannot run (…)`, or no `RESULT:` line): fix
  the note once. Write it again with this step from this turn's Steps 1, 2 and 4 (not a later
  writing, so they don't run again), changing only how its Worktree line and its `Standing yes
  for` lines are written, to "The losses on the Worktree line" above with one line per loss,
  never which losses it lists or which yes covers each. Save it as a new copy with the block
  above and run the script on that copy.
- When the fixed copy's last line is still not `RESULT: all covered`, the note can't show the
  pairing, so for the rest of this run no standing yes covers the losses (Step 2, "A standing yes
  for the losses"), though the yes itself is not withdrawn. Write the note again as a new copy
  from the same Steps 1, 2 and 4, with no `Standing yes for` lines, as case 3 gives it, name no
  removal command (Step 5, "Removal cleared"), and ask for the losses as Step 5 does
  (with a Head, the losses item: "With a Head", "The losses"), naming the script's last line as
  the reason: a pairing check that failed, not a yes withdrawn. A reflog-only commit whose subject
  holds text the script reads as another loss (`reflog-only commits`, or the `(any depth)` marker
  and its colon) ends here: the script refuses such a list, and the note gives it as Step 1
  listed it. The handoff Step 4 archived in this turn stays in `_done`.

The newest copy is the note: the reply shows it and names its path, and a send in this turn sends
it. The earlier copies stay in `closeouts/`.

### Step 5 — Reply, and leave the removal to me

When the removal is cleared (the bullet "Removal cleared", below), name the removal command for
the tool that made the worktree, to be run from the main checkout after this session has ended.
Do not run it.

- A worktree under `<main checkout>/.claude/worktrees/<topic>`, where `wt` is on PATH:
  `wt done <topic>`.
- Otherwise: `git -C <main checkout> worktree remove <worktree path>`. It keeps the branch;
  deleting a merged branch is a separate procedure and not this skill's.
- If the worktree lives in Orca and its CLI resolved (section below), the Orca removal offer
  replaces this command; otherwise keep the command above.
- While the note waits for the probe answers ("Deliver the note", below), say that removing the
  worktree ends this session, and the note is then not sent.
- **Removal cleared.** Name a removal command, in the reply or the note, only when Step 2 said
  safe to delete, or it said safe once I accept losing and my answer for those losses is given (I
  accepted those build-output lines and reflog-only commits, the recheck below still matching, or
  a standing yes of mine covers every one, Step 2, "A standing yes for the losses", its note not
  failed by Step 3's pairing check), and Step 4's
  latest run confirmed the archive (its two success lines, Step 4), before Step 3 wrote the latest
  note (Step 3, "The note follows Step 4"). When that standing yes has a condition still to be
  met (Step 2: that this session has ended), say with the command, in the reply and in CLEANUP,
  that it is only for a removal after this session has ended. Otherwise, whether or not the note went to the session the probe picked, name
  no command and don't leave the removal to a Director: say why removal is blocked (what would be
  lost, the check that did not run, or the archive not confirmed or not yet run), and for losses
  not yet accepted, and not covered by a standing yes (Step 2), ask the question in the paragraph
  below.
- **The probe's peer has the note.** This bullet applies when the removal is cleared, the note
  has been sent to the session the probe picked ("Deliver the note", steps 4 and 5) with Step 4's
  archive confirmed in that send's turn (so the note sent says safe: Step 3, "The note follows
  Step 4", case 1), and either Step 2 said safe to delete or a standing yes of mine covers every
  listed loss (Step 2, "A standing yes for the losses"), as the sent note's `Standing yes for`
  lines quote it. Closeout then knows only that the session the
  probe picked answered it with the main checkout's path: the answer is that session's own
  claim, not proof that it runs `dv:director-mode` ("Deliver the note", step 4, known limit). "Offer the
  removal", below, asks no removal question, because a Director Mode session in the main checkout
  removes a finished worktree after its session ends, or, in a project whose `AGENTS.md` or
  `CLAUDE.md` has a `Finished Manager removal: remove now` line, with this session still in it,
  if its checks pass (`dv:director-mode`, "Take closeout notes" and "End a finished worktree
  session"). Never say that the Director removes this worktree. Say that the note went to
  `<that session's name>`, which answered the probe from the main checkout; that no removal
  question is asked; and that if no Director removes the worktree (after this session ends, or
  under that line with this session still in it), I can run the removal command, which the reply always
  names (with an initialized submodule, the guarded procedure the bullet "Initialized
  submodules" names instead). Losses I accepted only in this session, with no standing yes
  covering every one, fail the Director's check on the note
  (`dv:director-mode`, "End a finished worktree session", check 1), and an acceptance after the
  note is a message from me after it (check 3), so in either case the removal stays mine and the
  question is asked, as when no note was sent. Those checks hold while a Director ends this
  session itself, removing the worktree after this session ends or, in a project whose
  `AGENTS.md` or `CLAUDE.md` has a `Finished Manager removal: remove now` line, with this session
  still in it; if the session ends another way, the Director reads the worktree's latest saved
  note before any removal and keeps the worktree on any verdict check 1 refuses, when it finds no
  note, or when the closeout recheck fails (`dv:director-mode`, "Take closeout notes" and "Merge
  and clean up").
- **Initialized submodules.** When the removal is cleared and Step 1 printed "initialized
  submodules" above 0, `wt done`, `git worktree remove` and a plain `orca worktree rm` all refuse
  this worktree. Say so, and point to the guarded procedure instead of a plain command:
  `dv:orca-setup` Step 5 (`orca worktree rm --force`, after its submodule checks) or dotfiles
  `docs/agents/code-review.md`, "Worktrees with submodules are detached, not removed". Do not
  offer `--force` yourself.

When the worktree is not safe, or not confirmed safe, name no removal command and offer none.
When a standing yes of mine covers every listed loss (Step 2, "A standing yes for the losses"),
its note not failed by Step 3's pairing check, ask no question about them: Step 4's gate lets it run, and a case 1 note quotes it (case 2 when
the archive is not confirmed; Step 3, "The note follows Step 4"). When Step 2 said safe once I accept losing (never while a nested git repo is
listed: that is not safe), I have not said yes yet, and no standing yes covers every listed loss,
the note says the losses wait on my yes (Step 3, "The note
follows Step 4", case 3). With a Head this question is not asked: it is an open item ("With a
Head", "The losses"). Otherwise end the reply with one plain question that names what would be lost:
each build-output line whole, as Step 1 printed it, per-kind counts, fingerprint and kinds hash included, for example
`__pycache__/ (any depth): 666 entries in 87 directories: 600 same as the main checkout, 66 only here, 0 different, 0 not examined; fingerprint 3f9a0c1e2b7d; kinds hash 8c41d07e5a93`,
and the reflog-only commits as the verdict names them, count, list id and list included (Step 3,
"The losses on the Worktree line"). Accept losing them? On my yes, recheck first
(below), then run Step 4, then write the note again with Step 3 (a new copy that follows this
Step 4), then, only if Step 4 confirmed the archive, name the removal command (or make the Orca
offer below); otherwise say why removal is blocked (the bullet "Removal cleared").

**Recheck in every later turn.** A yes arrives in a later turn, and the worktree may have changed
since the verdict. Before acting on any yes (accepting losses, archiving, removing), run the Step 1
block again and apply Step 2 to its output. Act only if the verdict is the same and, for "safe
once you accept losing", every build-output line is the same as printed, word for word: its
name, entry count, directory count, every per-kind count (same, only here, different, not
examined), its fingerprint and its kinds hash. The fingerprint covers each entry's path and a regular file's
contents or a symlink's target, so a build-output file edited, replaced or renamed in place, or a
symlink pointed elsewhere, changes it even when every count stays the same; file modes and times
are not part of it. The kinds hash covers each entry's path and kind, so a change only to the
main checkout's copy that moves any entry between same, only here and different changes it, even
when another entry's move the other way leaves every count as it was. A fingerprint or kinds hash
that reads `unknown` comes with a check that did not run, so the verdict is not the same. The reflog-only commit count and list id must be the same too, and
no nested git repo may be listed. If anything changed, act on nothing: report the new verdict,
write the note again with Step 3 if the saved one no longer holds (a new copy, after Step 4 only
when its gate allows it for the new verdict: safe to delete, or a standing yes that covers every
loss it lists, Step 2; otherwise a changed "safe once you accept losing" verdict waits on a new
yes, Step 3's case 3), and ask again for any yes still needed.

Reply in this order, short:

1. One line: the verdict as the note's Worktree line gives it (Step 3, "The note follows
   Step 4"): safe to delete; safe once you accept losing (each build-output line whole, as Step 1
   printed it, per-kind counts, fingerprint and kinds hash included, and the reflog-only commits,
   as the Worktree line gives them: Step 3, "The losses on the Worktree line"); not safe to delete (and what
   would be lost, each nested git repo by path); or not confirmed safe (and which check is
   missing, that the handoff archive is not confirmed, or that the listed losses wait on my yes).
   Then the Not checked list from Step 2.
2. **Needs you:** decisions waiting on me, and anything still owed on the ticket that this
   session could not close. Leave it out if there is none. With a Head, it holds only what "With
   a Head" leaves there.
3. The verified facts, one line each: the ticket and its state; each PR and its merge state; what
   the worktree holds beyond the default branch; the main checkout against its remote (behind,
   ahead, dirty); where the handoff went, or that it was left; each `Standing yes for` line the
   note gives, when a standing yes covers the losses (Step 2); where this turn's copy of the note
   was saved (when an earlier turn saved one, that this copy supersedes it) and
   the clipboard attempt status from Step 3 (unconfirmed unless I verified pasting this note);
   what happened with the Director, as one of the outcomes in "Deliver the note" (not sent and why, probe sent and the note waiting for the answers, send
   failed and probe sent again with the note waiting for the answers, answered but not verified
   (a wrong path, or ambiguous), note sent with no reply yet, note sent and replied); the removal
   command only when the removal is cleared (Step 5's bullet "Removal cleared"; otherwise no
   command, and why removal is blocked), and, when Step 5's bullet "The probe's peer has the
   note" applies, the words that bullet gives: the note went to `<that session's name>`, which
   answered the probe from the main checkout; no removal question is asked; and if no Director
   removes the worktree (after this session ends, or, in a project with the
   `Finished Manager removal: remove now` line, with this session still in it), I can run the
   removal command named here (with
   an initialized submodule, the guarded procedure Step 5 names instead).
4. The line the optional section below tells you to add, if any.
5. The full note itself in a fenced code block, whatever the clipboard status, so I can copy it.

## Optional: Orca delivery and removal

The terminal send and the removal offer in this section need the worktree to live in Orca and
its CLI to be on PATH. The worktree lives in Orca when `"<orca CLI>" worktree list --json` lists
its path. The chat path in "Deliver the note" (the "None" case) needs only
ListAgents, so it runs without Orca too. Everything above works without either. Resolve the CLI
and look for the parent's agent terminal:

```bash
C="${ORCA_CLI_COMMAND:-}"
if [ -z "$C" ]; then if [ "$(uname -s)" = Linux ]; then C=orca-ide; else C=orca; fi; fi
if ! command -v "$C" >/dev/null 2>&1; then
  echo "Orca steps skipped: no Orca CLI on PATH"
elif ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "Orca steps skipped: not a git repository"
elif ! { WTL=$(git worktree list --porcelain) && MAIN=$(printf '%s\n' "$WTL" | sed -n '/^worktree /{s/^worktree //p;q;}') && [ -n "$MAIN" ]; }; then
  echo "Orca steps skipped: the main checkout's path could not be read"
else
  echo "Orca CLI: $C"
  echo "Main checkout: $MAIN"
  "$C" terminal list --worktree "path:$MAIN" --json
fi
```

If the block printed "Orca steps skipped", add that line as printed to the reply, skip the
terminal send and the removal offer, and go to the chat path in "Deliver the note" (the "None"
case, steps 1 to 5). (On Linux a bare `orca` is usually the GNOME screen reader, which is why the
block does not try it there.)

**Deliver the note.** A parent terminal qualifies only when its entry has an `agentIdentity`
field: that marks a running agent. A terminal without it is a plain shell, and a note sent there
would be run as commands, so never send to one.

A supervised session (`dv:manager-mode`, "A supervised session": its first message opened with
Orca's worker preamble, naming a task ID and a dispatch ID) skips both terminal bullets below and
takes the chat path (the "None" case, steps 1 to 5), even when the parent has exactly one
qualifying terminal. The Director releases that session's chat only on a note sent by
SendMessage, whose `from` address names this session's `claude` process, and only once it has
replied; a terminal input receipt (`input_accepted`, a turn seen to start) is neither, and never
authorizes a release or `worker_done`. Wait for the Director's reply (the outcome "note sent and
replied") before `dv:manager-mode` lets the session send `worker_done`. With a Head, every
session takes the chat path the same way, and that reply is the acknowledgement ("With a Head",
"Delivery" and "The acknowledgement"). With no Head, a copy whose WAITING ON names a closing
record that doesn't count (Step 3, "Open decisions on the ticket") takes the chat path the same
way, even with exactly one qualifying terminal, and so does every later copy once one has gone
by SendMessage (step 5): the Director confirms such a record only in its reply to a note sent by
SendMessage, the only kind with a `from` address to reply to (`dv:director-mode`, "Take closeout
notes"), so a copy typed into its terminal or pasted gets no `Confirmed` line. While no copy has
gone by SendMessage, when that path can't run (Codex) or ends with the copy not sent (the
outcomes "not sent" and "answered but not verified", below), its "send nothing" ends only that
path: the terminal bullets route that copy, and every later one, after all (with no qualifying
terminal, the copy stays not sent), unless the session is supervised, and the decision stays
listed. Every other session routes as the bullets say.

- Exactly one qualifying terminal (not for a supervised session): send the newest copy Step 3 saved in
  this turn, after "The pairing check" (in a later turn, run Steps 1, 2, 4 and 3 again first, Step 3's "One saved copy per
  run"), once, with the CLI path the block printed in place of `<orca CLI>`, kept inside the quotes (no variable from that block survives to this call):
  `"<orca CLI>" terminal send --terminal <handle> --text "$(cat "<note path>")" --enter --wait-submit 20 --json`
  Report what the result says (`input_accepted`, and whether a turn was seen to start), not
  "delivered". Do not resend on a timeout. After a transport error, reissue the same command with
  the `--retry-request` id the error reports.
- More than one (not for a supervised session): ask me which, as a plain question, before sending.
- None, the Orca steps were skipped, or a supervised session: the parent may run as an Orca
  chat, which is not a terminal, or outside Orca, and a chat is never sent a note through `terminal send`. Look for
  the Director with ListAgents instead, and send the note only after it answers a probe with the
  main checkout's path:
  1. Candidates. A candidate is a peer session in ListAgents, other than this one, whose name is
     the main checkout folder's basename, then `-`, then a suffix (for example `skills-03` for
     `/Users/david/Projects/skills`). ListAgents shows no working directory, and sessions have
     been named this way so far without it being a Claude Code contract, so a name proves
     nothing; the probe does. With no candidate, or more than three, send nothing and name what
     ListAgents showed.
  2. The probe. Send each candidate this probe, once per round (a new round only after the note's
     send fails, step 5), with SendMessage. Nothing from the note goes in it:

     ```
     Director check, <ticket id, or the branch when there is none>: which directory are you running in? Reply with one line, its absolute path.
     ```

     A send that returns an error (such as "socket path is stale" or "No agent named ... is
     reachable") was not delivered: handle it as a failure, never as silence, a pending answer or
     a send. A probe with no answer 10 minutes after it was sent has failed too. A candidate
     whose probe failed leaves the candidates for this round, as if ListAgents had not listed it:
     it doesn't count toward the three and isn't probed again in this round. Step 1's rules apply
     to those left; with none left, send nothing. An answer that arrives after its probe failed
     changes nothing.

     Answers come back later as messages, often after this turn has ended. So that a turn comes
     back to notice the 10 minutes, start a background timer when the probes go out (a background
     shell command such as `sleep 600`), and stop it once every probe sent has an answer. When it
     ends, drop each candidate still silent and apply step 4 to those left. If every probe's send
     failed, the note is not sent: end this turn saying so, with each error. Otherwise end it with
     the reply, naming the candidates whose probe was sent and each failed send with its error,
     and saying the note waits for their answers.
  3. The answers. A probed candidate's answer passes when its `from-name` is that candidate and
     its path, with surrounding spaces and one trailing `/` removed, equals as text the main
     checkout's path as `git worktree list` prints it, or that path's real path (`pwd -P` run in
     the main checkout). Compare it as text; never run it in a shell. A passing answer shows
     where that session says it runs, not that it runs `dv:director-mode`.
  4. The Director. With one candidate, its passing answer makes it the Director. With two or
     three, the Director is the one whose answer passed, and only once every other probed
     candidate has answered with a different path. While a probed candidate is silent, wait: the
     note stays where it is, and silence never counts as a different path. Silence lasts at most
     10 minutes, and a probe whose send failed is not silence (step 2). If two or more
     answers pass, it is ambiguous: send nothing. In every case where no Director is found,
     report who answered what.

     Known limit: the answer is the session's own claim. A session that misstates its directory,
     or a non-Director session in the main checkout that is the only one to answer with its path,
     is taken for the Director. I accepted this on 2026-11-23: every session is one of my own
     agents on one machine, and the note holds nothing secret. So "the Director" in steps 4 and 5
     is the session the probe picked; whether it runs `dv:director-mode`, and so whether it will
     remove the worktree, is not checked (Step 5, "The probe's peer has the note").
  5. The note. Send the note once, with SendMessage to the Director's answer's `from` address.
     The answer arrives in a later turn, so first run Steps 1, 2 and 4 again in the run order
     (Step 4 when its own gate allows it: safe to delete, or safe once I accept losing with those
     very losses accepted and the recheck matching them, or with a standing yes covering every
     one, Step 2), then Step 3, which writes the note from this turn's results, saves it as
     a new copy (more than one when "The pairing check" fixes or rewrites it) and attempts to copy it to the clipboard (Step 3, "The note follows Step 4" and
     "One saved copy per run"). Send the newest copy; `<note path>` is the last `note saved:` path Step 3
     printed in this turn. The receiver sees only the first line until it expands the
     message, so the first line must say what the message is:

     ```
     Closeout note, <ticket id, or the branch when there is none>: <the note's Worktree verdict line>
     Saved at: <note path>
     <the note, from its Worktree line to its REPLY NEEDED line>
     Please reply with one line to say you received it, plus any Confirmed line dv:director-mode's "Take closeout notes" gives.
     ```

     With a Head, the last line differs ("With a Head", "Delivery").

     If the note's send fails (SendMessage returns an error, such as "socket path is stale" for
     a session that has ended, or "No agent named ... is reachable"), the Director may have
     restarted under a new name. Probe again from scratch, steps 1 to 4, with the candidates
     ListAgents lists now, and send the note to the Director that passes, by this step: in the
     turn of that send, Steps 1, 2 and 4 run again and Step 3 saves a new copy, which is the one
     sent. If that
     second note send fails too, send nothing more and report the note not sent. After a send that
     succeeded, resend neither the probe nor the note. A later copy that Step 3's "A record the
     Director confirms" or "With a Head" sends is a new note, not a resend: it goes the same way, to
     the Director already verified.

  Report one of these outcomes: not sent, naming what failed or could not run; probe sent, the
  note waits for the answers; send failed and probe sent again, the note waits for the answers;
  answered but not verified (a wrong path, or ambiguous), with who answered what, and nothing
  sent; note sent with no reply yet; or note sent and replied, quoting the reply. A
  message has no read receipt, so never write "delivered" without a reply. Until the note is
  sent, it stays at its saved path and in the reply; the clipboard copy stays unconfirmed unless
  I verified pasting it. Under Codex there is no ListAgents view of other sessions, so this path
  cannot run there.

What a test showed (VIL-836, 2026-11-18, from a worktree to the main checkout): the text arrived
in the main checkout's terminal. Not tested: whether a parent agent acts on a note, and whether
one that is mid-turn reads it. So for a terminal, say in the reply that the note was sent and that
the parent may still need it pasted. For a chat Director (VIL-918, 2026-11-23, on hal): this
step, run by hand from a worktree, found one candidate, `skills-03`. It answered the probe with
one line, the main checkout's absolute path, under that same `from-name`; SendMessage accepted
the answer's `from` address for the note, and the Director replied. Not tested: a Director that
is mid-turn when a message arrives (that one was idle), a wrong or ambiguous answer, several
candidates, and a full closeout run end to end with a real Director. Full runs in a throwaway lab
(dv 0.42.0, 2026-11-26), with a stub Orca CLI and a stub peer session standing in for the
Director, showed the probe, the note's send and the Director's reply over three turns, and a run
with no candidate sending nothing. A send to a stale address fails (VIL-1141,
2026-11-25): SendMessage returns `success: false` with "socket path is stale" for a session's old
socket path, and "No agent named ... is reachable" for a name ListAgents no longer lists. Not
tested: a socket file left behind by a session that crashed.

**Offer the removal.** Only when the worktree lives in Orca, the block printed an Orca CLI, and
the removal is cleared (Step 5's bullet "Removal cleared"), end the reply with one question
(with a Head, never: "With a Head"). Never ask it when a standing yes that covers the losses has
a condition still to be met (Step 2, "A standing yes for the losses": that this session has
ended): this removal would run inside this session, so name the command below in the reply
instead, for a removal after this session has ended. Before running the removal on my yes,
recheck as Step 5 says and run Step 4 again; if the verdict changed, or Step 4 does not print one
of its two success lines, do not remove: report it and write the note again with Step 3. While the note waits for the
probe answers, say so before the question: the removal ends this session, and the note is
then not sent. The question is: remove this worktree now? Run the removal only after my yes, in a later turn, as the last action
of the session, because it stops this worktree's sessions:

`"<orca CLI>" worktree rm --worktree "path:<worktree path>" --json`

**When the probe's peer has the note, ask nothing.** This applies only where this question would
be asked (above) and Step 5's bullet "The probe's peer has the note" holds: the removal is cleared
(Step 4 confirmed the archive), the note has been sent to the session the probe picked ("Deliver
the note", steps 4 and 5) with a safe verdict, which Step 3 writes only after Step 4 confirmed the
archive in the send's turn ("The note follows Step 4", case 1), and Step 2 said safe to delete
or a standing yes of mine covers every listed loss (Step 2, "A standing yes for the losses"), as
the sent note quotes it. When the removal is not cleared there is no
question and no command: say why removal is blocked (Step 5). Where it applies, from the turn the
note is sent, in that turn and every later one, end the reply without this question, whether or
not that session has replied (the outcomes "note sent with no reply yet" and "note sent and
replied"). The probe shows only that the session answered from the main checkout's path, not that
it runs `dv:director-mode` (the known limit under "Deliver the note", step 4). The question is
skipped because a Director Mode session there removes a finished worktree after this session ends,
or, in a project whose `AGENTS.md` or `CLAUDE.md` has a `Finished Manager removal: remove now`
line, with this session still in it, if its checks pass (`dv:director-mode`, "Take closeout
notes" and "End a finished worktree session"); never say that the Director removes this
worktree. Say instead what Step 5's bullet gives: the note went to `<that session's name>`, which
answered the probe from the main checkout; no removal question is asked; and if no Director
removes the worktree (after this session ends, or under that line with this session still in
it), I can run the command above from the main checkout (with an initialized submodule, the guarded
procedure Step 5 names instead), which the reply names. When a Director ends this
session itself, it keeps the worktree and tells me which check failed when, for example, the note
has anything under WAITING ON or a REPLY NEEDED question (with a Head, an item not handed over:
"With a Head", "Handed over"), or I message this session after the note. If the session ends another way, the Director's later removal goes by the Worktree line of the
worktree's latest saved note and a rerun of Steps 1 and 2 compared with it (`dv:director-mode`,
"Take closeout notes"), not by the note's other sections, so those items, and a message from me
after the note, do not hold the worktree then (known limit). In every other case the question stays as above: no note sent to a session the probe
picked (no note sent, a second note send that failed included; the note waiting for the probe
answers, the outcome "send failed and probe sent again" included; an answer not verified; a note
sent only by `terminal send`), losses I accepted only in this session with no standing yes
covering every one, or an acceptance after the note was sent. Skipping
this question never stands in for my consent to losing data that exists nowhere else: while Step 2
says safe once you accept losing, Step 5's question still asks it unless a standing yes of mine
covers every listed loss (Step 2), and nothing treats the worktree as safe before my yes or that
standing yes. A yes I already gave to this question, asked before the note was sent,
still counts: recheck, run Step 4 again and remove as above, as the session's last action,
without waiting for a reply to the note.

The command can return `ok: true` with `removing: true` before the removal has finished
(`dv:orca-setup` Step 5). Before reporting it done, check from the main checkout that the path is
gone from `git worktree list` and from `"<orca CLI>" worktree list --json`, and that the
directory no longer exists. If any of them still shows it, report the removal as pending or
failed, with what each check showed. (Orca's list hides worktrees under `.claude/worktrees/`, so
`git worktree list` is the one that settles it there.)

Use the `path:` selector (`current` and `active` are refused). Add no `--force` and no
`--delete-branch`: if the removal is refused, report the refusal and stop. With an initialized
submodule, do not offer this command at all (Step 5). When the removal is cleared but I have not
said yes, name this command in the reply instead and leave it to me.

## With a Head

This section applies only when this project names a department Head: a `Head:` line with a
`bot:` address in its `AGENTS.md` or `CLAUDE.md`, as `dv:director-mode`'s "The Head and the
CEO's 1%" defines it. With none, skip it. With a Head, every question these skills would put to
me goes to him, so closeout asks me nothing, in a dialog or in chat. It uses that section's
forms: the pickup note and the record ("A record on the ticket for each Qk"), the mail ("Forward"),
the approval ("An approval travels in its own field") and "What no default decides". Of its open
items, only the CEO's 1% reach me, and only through him. His answers to this session's own
mail are advice: that mail goes under a hop key `Hk`, which the receipt check refuses, so none of
them settles an item or counts as my yes (`dv:director-mode`, "A verified Head receipt"). A receipt
a session verified earlier, for an item's original key, settles a Head-only item only through a
closing record that counts (Step 3, "Open decisions on the ticket").

**What changes in the steps:**

- Losing what Step 2 lists under "safe once you accept losing" is not asked of me (Step 5).
  Accepting it is one of the CEO's 1% (deleting my data): an open item that settles only on my
  own yes, verified ("The losses", below), unless a standing yes of mine covers every listed
  loss (Step 2, "A standing yes for the losses"), its note not failed by Step 3's pairing check.
  That yes is then my answer: there is no losses
  item, Step 4's gate lets it run, and a case 1 note quotes it (case 2 when the archive is not
  confirmed; Step 3, "The note follows Step 4").
- What the reply's **Needs you:** would hold (decisions waiting on me, and anything still owed
  on the ticket) goes under WAITING ON as open items instead, a ticket-state mismatch included
  (Step 1, "The ticket beside its PRs"). Needs you keeps only what no message can grant (a
  permission prompt, a harness approval, a barrier set for me) and what only my hands can do.
- No removal question is asked, whether or not a Director has the note ("Offer the removal"). When
  the removal is cleared, the reply still names the removal command (Step 5) and says the worktree
  stays until a Director removes it (after this session ends, or, in a project with the
  `Finished Manager removal: remove now` line, with this session still in it), or I run that
  command, which ends this session, so an item not yet delivered then gets no mail. With no Director verified, nothing
  else removes it.
- The note goes only by the chat path ("Delivery", below), so neither terminal bullet runs, and
  no question about which terminal is asked.

**Open items** are the decisions under WAITING ON and the REPLY NEEDED question. In the note,
the heading reads `WAITING ON <the Head's name>`, the REPLY NEEDED question is listed there too,
and the REPLY NEEDED line names its Qk (`REPLY NEEDED: yes: Qk`). Each item is one entry in the
fields of `dv:manager-mode`'s question message: `Qk: <the item>. Key: <its original key>.
Re-sent: <yes or no>. Handed over: <yes or no> ("Handed over"). PR: <its link, or none>. Options: <numbered>. Recommended: <the option>,
because <why>. Reversible: <yes or no, and how>.`, with `CEO's 1%: yes` on one of the five, and `Mail: <each send's hop key, route and result>` (the route is `new` or the reused chat's id) once this session has mailed it ("Mail to him"). The
message's `Sent:`, guard and reply lines are left out: the note's time is in its saved copy's
name, and its message's last line ("Delivery") asks for the reply. With no ticket, every key and
line form in this section that names `VIL-N` takes the branch in its place, apart from the mail's
subject ("Mail to him").

- An item that already has a key keeps it: a question asked earlier on this ticket that is
  still open (`dv:manager-mode`, "With a Head"), by this session or by one before it, such as an
  open decision on the ticket with no closing record that counts (Step 3, "Open decisions on the
  ticket").
- A new item takes the next Qk this session has not used: above every Qk in its written state, in
  the ticket's records under its session ID and in the note. Its original key is `VIL-N/<session
  ID>/Qk` (`dv:director-mode`, "A record on the ticket for each Qk"), and every later copy of the
  note keeps it.
- `Re-sent:` is yes for an item already sent, as a question or in a copy of the note, to a
  Director (a send that failed included) or to him, as `dv:manager-mode` marks a question.

**Delivered.** Each item is this session's until one of two things delivers it, each read back:
the verified Director's acknowledgement takes it ("The acknowledgement"), or this session's own
mail to him ("Mail to him"), under a hop key of its own, returns a message id with no error.
Nothing else delivers an item: no record or pickup note on the ticket, no mention, and no mail
another session sent. A delivered item stays open until it closes ("The ticket log").

**The ticket log.** The ticket's comments are a log, kept for people and for his pickup: no
delivery waits on one, and none stops a send. After Step 3 saves each copy of the note, before any
probe or send of it, read the ticket's comments (`list_comments`). For each item the copy lists
that has no pickup note posted by this session, post one (its form is in "A record on the ticket
for each Qk"), with the reason `it is a closeout item; any mail of it has its own record` and
`Resumes: this session while it runs, then the Director that takes the note`, and read the
comments back to see it there. Its mention wakes him through Orca's Linear trigger, so he can pick
the item up if this session ends before anything delivers it. A read or a post that fails or
doesn't read back is tried again in a later turn; the note still goes meanwhile, and until the
pickup note reads back, the reply says so and the item is not handed over. With no ticket there is
no log.

An item stays open until a `Closed` reply under its pickup note closes it (`dv:director-mode`, "A
closeout item"): a send, an acknowledgement, an answer, a receipt or advice closes nothing by itself. An item that is
also an open decision on the ticket closes only by a closing record that counts (Step 3, "Open
decisions on the ticket"), on the open decision's own ticket, and posted under its pickup note
too when that note is on another ticket; a `Closed` reply not in that form leaves it open. While this
session runs, it closes its items: only after the action an item calls for has been carried out,
by it or by the Director, and it has verified the result in the system that action changed, such
as the ticket's state read back with `get_issue`, or for the losses Step 4's success line. Before
each later copy, check again any action an answer called for. Until it closes, every copy of the
note lists it; a `Closed` reply that can't be posted or doesn't read back is posted in a later
turn, and until then the item stays open. An item with no pickup note closes by a `Closed` comment
on the ticket, or, when none can be posted, in the reply, with what was done and the check; an
item that is also an open decision stays open until its closing record reads back. Once
this session has ended, its open items are the Director's to resume (`dv:director-mode`, "Take
closeout notes"). When an item closes, write the note again (Step 3) and send that copy as
"Delivery" says, so the Director's check on the note reads the new WAITING ON.

**Delivery.** The note goes only to a Director its probe verified: the chat path in "Deliver the
note" (the "None" case, steps 1 to 5), as for a supervised session, even with exactly one
qualifying terminal. In the note's message (step 5), the last line reads instead:

```
Reply with "Closeout note received, <ticket id, or the branch>: <note path>", then one line only for each Qk under WAITING ON that you decided or forwarded to the Head by your own mail, and one Confirmed line for each open decision whose closing record you confirm (two that share a Qk get one each), as dv:director-mode's "Take closeout notes" says.
```

A later copy is a new note, not a resend: it goes the same way, to the Director already
verified, and a send that fails is handled as step 5 says.

**The acknowledgement.** Once the note's send succeeds, start the background timer step 2 uses
and wait up to 10 minutes from the send. The acknowledgement is a message whose `from-name` is
the Director's, as step 3 checks the probe's answer, and whose first line is `Closeout note
received, <ticket id, or the branch>: <the path on the sent message's Saved at: line>`, compared
as text. Any other reply is not one, and the wait goes on. The sender check (the `from-name` and
the address are the verified Director's) applies to the whole acknowledgement. It takes an item
when a line for it is one of these (an `Answer` or `Forwarded to the Head` line names the item by
its Qk, a `Confirmed` line by its closing record's link):

- `Answer, VIL-N, Qk: <option>`, when that line passes `dv:manager-mode`'s "What counts as the
  answer" checks other than the one that the reply starts with `Answer`: it names one of that
  item's options, and the decision is one the Director may make, with the same carve-outs,
  `dv:manager-mode`'s recommended-option check among them (on a question that is not a fix round,
  a decline, a merge, a delete or cutting scope, it names the item's `Recommended:` option). With
  no ticket, the branch takes the place of `VIL-N`.
  Carry out what it calls for when that is this session's to do; the item stays open until that is
  verified.
- `Forwarded to the Head, VIL-N, Qk: <the way forward>`, except in a note with no ticket. The
  Director sends it only once its own mail of the item has read back (`dv:director-mode`, "A
  closeout item"). Take the way forward.
- `Confirmed, VIL-N, Qk: <a closing record's link>`, for an open decision this copy lists with
  that record's link, when it confirms that record and your rerun of the record's `Verified:`
  check shows the action still standing (Step 3, "A record the Director confirms"); otherwise it
  takes nothing, and the item is mailed like any other the acknowledgement doesn't take. Post
  your own closing record on it; the item stays open until that record reads back.

A line whose Qk fits more than one item the copy lists takes none of them, except a `Confirmed`
line, which goes by the record its link names: that record's `Key:` is one item's whole key, so
two items that share a Qk can each be taken by a `Confirmed` line of its own.

An acknowledgement leaves out the line of an item the Director neither decided, delivered by its
own mail nor confirmed; it is still a valid acknowledgement, and this session then mails that item to the
Head, as the next paragraph says.

When the acknowledgement arrives, stop the timer and report "note sent and acknowledged", quoting
it; that is the outcome "note sent and replied". Each item not yet delivered that it doesn't take
goes to him by mail ("Mail to him") at once, and every such item does when the timer ends with no
acknowledgement, so the wait for a later copy covers only items not yet delivered. An
acknowledgement that comes after its timer ended still takes its items, and no mail already sent
is undone.

**Handed over.** An item's entry reads `Handed over: yes` only when all three of these read back
as the copy is written: an acknowledgement from the Director took it with `Forwarded to the
Head` (an `Answer` or a `Confirmed` line leaves an action to carry out, and this session's own
mail gives the item to no Director, so none of them counts); `list_comments` on its ticket shows its pickup note; and nothing more is owed by this session (it is not the losses item, which needs Step 4; the way forward its `Forwarded` line names asks nothing of this session that is still undone; and no answer that counts, and no reply from him under its records or by mail, calls for an action of this session's still undone). Every other entry reads `Handed over: no`,
and so does every item with no ticket; a read that fails or can't be done gives
no. A handed-over item stays open, and every copy still lists it, but it no longer holds this
session: the Director's check on the note, and `dv:manager-mode`'s `worker_done`, let it pass
once they read the same three facts back themselves (`dv:director-mode`, "End a finished
worktree session", check 1); any other item still holds it. Every copy works each value out afresh. When an acknowledgement, an answer, his reply or a read of its pickup note changes an item's `Handed over:` value, write the note again (Step 3) and send that copy ("Delivery"); a later acknowledgement that changes no value needs no new copy.

**Mail to him.** Delivery fails for every item when the note can't reach a verified Director (the
outcomes "not sent" and "answered but not verified" in "Deliver the note", the probe's timer
ending with none verified, a second note send that failed, or Codex, where the chat path can't
run). It fails for one item when no acknowledgement takes it within the 10 minutes. Then send him
each item not yet delivered, by agent mail, one message per item, with this command, run with the
CLI path the block in "Optional: Orca delivery and removal" printed in place of `<orca CLI>` (if
it printed none, the send can't run and counts as one that returned an error):
`"<orca CLI>" orchestration send --to "<his bot: address>" --chat new --type question --subject "<VIL-N> <Qk>: closeout item" --body-file "<a file outside the repo>" --json`.
When the `Head:` line has `chat reuse: on` and the item has a ticket, `--chat new` becomes
`--chat <id>` when `dv:director-mode`'s "Reuse a settled chat" finds a settled chat for that
ticket; pick the route as it says just before each send, run its `orca` commands with the same CLI
path, and treat a check that can't run as a failed one (`--chat new`). Step 2 there keeps every
send of an item off each chat an earlier mail of the item is known to have gone to: the item's
`Mail:` routes in this session's saved copies and the routes on any record for the item's
original, the Director's included, each route matched only as the exact chat id. The subject holds none of the item's text: only the ticket id, the item's Qk and the words
`closeout item`. Before the send, check that the whole ticket id is ASCII letters, one hyphen and
ASCII digits, in that order, and the whole Qk is `Q` followed only by ASCII digits, with nothing
else in either. With no ticket, or when either check fails, the subject is `closeout item`.
The body is the item as "Forward" gives it, its keys on the first line, the CEO's 1% marked, an
`Approved by:` field asked for where an approval is needed, quotes in excerpts, and it asks him to
reply `Answer from the Head, VIL-N, Qk: <option>`. Each send takes a hop key of this session's own
that no send has used: `VIL-N/<session ID>/Hk`, where `<session ID>` is the one `dv:director-mode`
defines ("A record on the ticket for each Qk"), with k above every k this session has sent under
(the `Mail:` lines of its saved copies, and this turn's sends), even for an item whose key is this
session's, rather than its original key, which an earlier send may have used. Only the session
whose ID is in a hop key mails under it, so two sessions never mail under one key. Nothing on the
ticket is claimed first and no record there stops a send: steps 1 to 4 of "A record on the ticket
for each Qk" don't apply. So he can get one item more than once, each time under its own key (an
earlier send of the question, a Director's forward, this session's own): each is advice (these mails go under a hop key `Hk`, which the receipt check
refuses), the keys show it, and a second one changes nothing ("The limit" there).

A send whose result shows a message id and no error delivers the item. One that returns an error,
or whose result can't be read, doesn't: unless something delivers the item first, send it once
more in a later turn, under a new hop key (start the background timer step 2 uses, so that one
comes), and after a second such send mail it no more; it stays this session's, undelivered. Each
send's hop key and result go on the item's entry in the next saved copy (`Mail:`), which is what
this session reads before it sends. After each send, post its record on the ticket, when there is
one, in the form "A record on the ticket for each Qk" gives, under its hop key, at `sent` with the
message id, or else at `failed` or `unclear` with the error and, as the form says, his mention: a
log of the send, posted again in a later turn if the post fails. With `chat reuse: on`, the record
names the send's route on its `Chat:` line, and this session fills its `Answered in:` line when his
answer to that send arrives ("Reuse a settled chat", step 4). No question card opens, and I
click nothing. Then write the note again (Step 3), so the newest copy marks those items `Re-sent:
yes`, and report "items mailed to the Head", with each item's message id, or that its send failed
and whether it goes once more.

**His answers** come by mail to this session (`orca orchestration check --json`), as a reply
under a record, or relayed by the Director (`Answer from the Head`). Each is advice ("His
answer" there), never a receipt: this session's mail goes under a hop key `Hk`, which the receipt
check refuses. Take its option only for a decision this session's own rules already give it
(`dv:manager-mode`, "'Ask David' becomes this"). Every other item stays open on its way forward,
and an item under "What no default decides" settles only as that bullet says (a Head-only one, by
a verified receipt that a closing record carries, as Step 3 says; a choice that can't be undone or a safety-boundary decline also by my own verified yes).

**The losses.** When a standing yes of mine covers every listed loss (Step 2, "A standing yes
for the losses"), its note not failed by Step 3's pairing check, there is no losses item: that yes is my answer, Step 4's gate lets it run, and a
case 1 note quotes it (Step 3). A losses item already open for those losses closes, while that standing yes covers them, once Step 4's last line is one of its two
success lines. Otherwise the item reads `Accept losing <the losses word for word as Step 2's
verdict lists them (Step 3, "The losses on the Worktree line"): each build-output line whole, as
Step 1 printed it, per-kind counts, fingerprint and kinds hash included, and the reflog-only
commits with their count, list id and list>?`, with the options `1. Accept losing them` and `2. Keep them`, this session's
recommendation, `Reversible: no`, `CEO's 1%: yes` and a request for an `Approved by:` field. Its
way forward is option 2: Step 4 doesn't run, and no removal command is named. It settles only on
my own yes to that exact list, which this session verifies itself as "An approval travels in its
own field" says: my ticket comment (its Linear author my own account), or my message in a chat
this session can read, this one included. Neither his answer nor a quoted yes is mine; the field
only points to the evidence. A verified yes stands in for my answer to Step 5's question
wherever a step waits on it (Step 4's gate, Step 3's case 3). Then recheck (Step 5, "Recheck in
every later turn"): only if every line matches the item word for word, run Step 4, write the
note again (Step 3), and close the item once Step 4's last line is one of its two success lines. A
recheck that differs voids that yes: close the item as superseded, and list any losses the new
verdict names as a new item. The Director's check on the note accepts only a standing yes for
losses (`dv:director-mode`, "End a finished worktree session", check 1), so after a yes verified
this way the removal stays mine, and the reply names the command.

**The reply.** In Step 5's reply, item 3 names the delivery outcome: one of those in "Deliver
the note", or note sent and waiting for the acknowledgement (until when), note sent and
acknowledged, or items mailed to the Head. It lists each open item by Qk, with where it is
(handed over or not; taken by the Director, mailed with its message id, a send that failed and
whether it goes once more, or not delivered and why) and whether its pickup note is on the
ticket.

Known limits: an item nothing has delivered when this session ends gets no mail; its pickup note,
if it landed, lets him pick it up, and the note's saved copies keep it. An item that only this
session's mail delivered, or that nothing delivered, is never handed over, so it keeps this
session from being closed or released through the Director's checks until it closes or an
acknowledgement takes it (with his answers to its mail advice only, that can be long). He can get one item more
than once (its pickup note, an earlier send of the question, a Director's forward, this session's
sends), each time as advice. A session that stops after a send but before the next saved copy
loses that send's result, so a later run can mail the item again, even under the same key. Two
earlier items that share a Qk (from two earlier sessions) are taken by no `Answer` or `Forwarded
to the Head` line, so unless a `Confirmed` line takes one by its record's link, they are mailed
and never handed over. Not yet tested live.

## Notes

- Closeout does not replace `/handoff`. If anything continues after this session, write a handoff
  too, before Step 4 moves it.
- The verdict is about what the worktree holds, not about whether the ticket is finished. Both
  are in the reply, and neither stands in for the other.
- When the handoff or the session's memory disagrees with what the commands returned, the
  commands win and the difference goes in the note.
