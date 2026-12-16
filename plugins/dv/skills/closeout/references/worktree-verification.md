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
      # .pytest_cache, .mypy_cache, .ruff_cache or .next, matched as a whole directory name at
      # any depth (myvenv/ and venv_notes/ are not build output, nor is a file named venv), or
      # an ignored regular file or symlink named exactly tsconfig.tsbuildinfo at any depth (not
      # a directory of that name, and not a near-miss like mytsconfig.tsbuildinfo). An entry
      # counts once, under the outermost matching directory on its path; a file named
      # tsconfig.tsbuildinfo inside such a directory counts under that directory. Build output
      # is grouped one line per name, with its entry count and how many directories hold the
      # entries (for a file name, its containing directories); everything else is grouped by
      # top-level path, and only it feeds the examples list. A nested-repo entry is never build
      # output: it goes on its top-level line even under a build-output name, and every one is
      # listed by path (the 10-example cap does not apply).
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
      BOL=".venv/venv/node_modules/__pycache__/.pytest_cache/.mypy_cache/.ruff_cache/.next"
      BOF="tsconfig.tsbuildinfo"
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
          if [ -z "$bo" ] && [ "$k" != nested-repo ]; then
            case "$p" in (*/*) fbn=${p##*/} ;; (*) fbn=$p ;; esac
            case "$t" in (f|l) case "/$BOF/" in (*"/$fbn/"*) bo=1 ;; esac ;; esac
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
        IGNOUT=$(BOL="$BOL" BOF="$BOF" FPD="$FPD" FPOK="$FPOK" LC_ALL=C awk '
        BEGIN { nb=split(ENVIRON["BOL"], bn, "/")
                for (i=1; i<=nb; i++) { isb[bn[i]]=1; gi[bn[i]]=i }
                nf=split(ENVIRON["BOF"], fn, "/")
                for (i=1; i<=nf; i++) if (fn[i] != "" && !(fn[i] in isb)) {
                  nb++; bn[nb]=fn[i]; gi[fn[i]]=nb; isf[fn[i]]=1 }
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
          if (g == "" && k != "nested-repo" && (part[np] in isf) && \
              (t ~ /^[fl] / || (t == "-" && k != "not-examined"))) g=part[np]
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
                printf "  %s (any depth): %d entr%s in %d director%s: %d same as the main checkout, %d only here, %d different, %d not examined; fingerprint %s; kinds hash %s\n",
                  (g in isf ? g : g "/"), bn_n[g], (bn_n[g] == 1 ? "y" : "ies"), bn_d[g], (bn_d[g] == 1 ? "y" : "ies"),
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
