# dv — v0.63.1

Patch release. `dv:closeout`'s Step 4 (the handoff archive) no longer refuses a finished
worktree only because it inherited the default branch's tracked `HANDOFF.md`. When that file names
another branch or worktree, Step 4 now leaves it in place, untouched, and confirms the archive of
this session's own handoff (or reports that there is none) only on proof, made on reads in that
run, that the branch origin names as its default holds the same file at the tip origin names for
it. Every case it cannot prove still ends in `ARCHIVE INCOMPLETE`, now with the first thing the
proof could not show. `dv:director-mode`'s closeout recheck makes the same proof again on its own
reads, in a new runnable handoff check, instead of requiring a byte-identical copy in
`handoffs/_done/` for that file. Only `dv:closeout` and `dv:director-mode` change. The other
fourteen skills have no behaviour changes; their version moves to `0.63.1` only because the suite
is released as one plugin (and `head_wait.py`'s `VERSION` with it).

Numbering: 0.63.1 follows 0.63.0 (skills PR 144, merged).

Why: in a repo that tracks `HANDOFF.md`, `/handoff` commits it only on the default branch, so a
new worktree checks out the default branch's copy, which names the default branch and the main
checkout. Step 4 refused any `HANDOFF.md` that did not name this branch and worktree ("does not
name this branch and worktree, so it was not archived"), so such a worktree's note was always
`not confirmed safe` and the Director kept it, though the file it would lose is on the default
branch byte for byte. Code Review's finished VIL-247 worktree was kept this way. VIL-1276.

## Changed

- **`dv:closeout`, Step 4, the archive block.** A new function, `dv_inherited_handoff`, proves
  that a `HANDOFF.md` naming another branch or worktree is the tracked file this worktree
  inherited and that the default branch keeps it: one regular file at the path `HANDOFF.md`, mode
  `100644`, with the same bytes (hashed with `git hash-object --no-filters`) in the worktree, in a
  single plain index entry (`git ls-files -s -v`: stage 0, tag `H`, so no assume-unchanged or
  skip-worktree flag), at HEAD, and at the tip of origin's default branch, a commit that must
  already be in the repository. Origin names that branch and its tip itself, in one answer to
  `git ls-remote --symref origin HEAD`, which must hold exactly one `ref: refs/heads/<name>` line
  and one tip line for `HEAD`. The local `origin/HEAD`, which a fetch need not update, and local
  branches are not read. Each read is checked. When the proof holds, the block prints
  `left in place: <worktree>/HANDOFF.md names another branch or worktree, and it is inherited: the
  same file (mode 100644, blob <id>) is in the worktree, the index, HEAD and <branch> at origin's
  tip <commit>`, leaves the file alone and goes on: this session's store handoff is moved into
  `_done` as before, and the block ends with one of its two success lines, `archive complete: …`
  or `(no handoff for this session — nothing to archive)`. A rerun moves nothing more and ends the
  same way. When the proof fails, the block ends `!! ARCHIVE INCOMPLETE: <worktree>/HANDOFF.md
  does not name this branch and worktree, and it is not proven to be an inherited file the default
  branch keeps: <reason>; so it was not archived — offer no removal until this is fixed` (with
  any other failure of that run joined in by `; `). A `HANDOFF.md` that is a symlink or not a
  regular file is refused before anything moves, as before, and never reaches the proof. Every
  other check in the block is as it was.
- **`dv:closeout`, Step 4, the prose.** A new paragraph, "An inherited `HANDOFF.md`", says when
  the file is left in place and what keeps the refusal: a staged or unstaged change, a file the
  branch origin names as its default lacks or holds with other bytes, mode or type at the tip
  origin names, the owner-execute bit set in the worktree, a conflicted, flagged or missing index
  entry, an answer from origin that does not name one default branch with one tip (a detached
  `HEAD` on origin, say), a repo with no reachable origin, that tip not yet fetched, or a read
  that fails. The proof is about the branch origin named as its default at that read and says
  nothing about the branch after it. That this branch's work is merged stays Step 2's check,
  which Step 4 needs before it runs. Step 2 compares against the default branch as Step 1 names
  it, from the local `origin/HEAD` or else a local `main` or `master` (as `origin/<name>` when
  that remote-tracking ref exists, else the local branch). That branch can differ from the one
  origin names as its default now, and Step 2 does not check that they are the same; that gap is
  tracked in VIL-1302. The `left in place:` line alone confirms nothing, like the `archived:`
  lines, and the reply's line on where the handoff went names it.
- **`dv:closeout`, Step 4, a comment on the clean-tree check.** The `??` in its case pattern is any
  two characters, so `HANDOFF.md` is set aside there in any status (untracked, modified, staged or
  conflicted), as Step 1 sets it aside; the archive loop decides about it. The code is unchanged.
  (The ticket read it as skipping only an untracked `HANDOFF.md`; it never did.)
- **`dv:closeout`, Step 3.** The sentence on the Director's recheck says a worktree's
  `HANDOFF.md` passes it when it matches an archived copy byte for byte or is proven, on the
  Director's own reads, the inherited file the default branch keeps.
- **`dv:director-mode`, "End a finished worktree session", "The closeout recheck".** The
  `HANDOFF.md` bullet now points to a new runnable block, "The handoff check", which ends with a
  `HANDOFF: pass` or `HANDOFF: KEEP:` line. It passes with no `HANDOFF.md`, with one that `cmp`
  finds byte-identical to a correctly named archived copy in `handoffs/_done/` (the rule as it
  was), or, with no such copy, when its own `dv_inherited_handoff` proves the file inherited. That
  function is closeout's word for word, so it too asks origin for its default branch and tip and
  reads no local `origin/HEAD`. The check reads the worktree, its index, HEAD and origin now and
  takes nothing from the note or from closeout's run, so a change after closeout to the file, its
  mode, the index or HEAD's copy, a different file or none at the tip origin then names for its
  default branch (also after origin makes another branch its default), that tip not yet fetched,
  or an origin that can't be read or doesn't name one default branch with one tip keeps the
  worktree. A symlinked or wrong-kind `handoffs` or `_done`, a failed listing or `cmp`, any other
  mismatch, any other last line, or no output also keeps it. The recheck's other bullets (the
  verdict, the branch, HEAD unchanged since the note, no stash) and every later removal gate still
  apply.

## Known limits

- Only mode `100644` passes. An inherited `HANDOFF.md` with the owner-execute bit set in the
  worktree (even where `core.fileMode=false` would have git record 100644), mode `100755` anywhere,
  or bytes git cannot match without filters (a CRLF conversion, say) is still refused.
- The proof needs an `origin` that answers `git ls-remote --symref origin HEAD` with one default
  branch and one tip, and that tip already fetched. A repo with no remote, an unreachable origin,
  an origin with a detached `HEAD`, or a tip that moved since the last fetch is refused; a fetch
  that brings the new tip, such as closeout's Step 1 on a rerun, clears the last.
- The proof compares with the tip of origin's default branch, not its history. If the default
  branch changes or drops `HANDOFF.md` after the worktree branched, the worktree is kept even
  though its copy is still in the default branch's history.
- When the proof fails, this session's store handoff has still been moved into `_done` (the loop
  takes the store's entries first), as it was before for a refused `HANDOFF.md`. Nothing is lost:
  only the archive is not confirmed.

## Checked

- New `tooling/evals/test_closeout_inherited_handoff.py` runs the real Step 4 block and the real
  handoff check, under bash and under zsh when it is installed, against a scratch origin, main
  checkout and linked worktree whose ticket work is squash-merged into main and pushed, with a
  tracked `HANDOFF.md` that names main:
  1. the passing case: `left in place:`, the file, its mode and its index entry untouched, the
     branch's store handoff archived exactly once, `archive complete`, a rerun that archives
     nothing more, and the handoff check passing on its own proof;
  2. the same proof with no branch handoff: `(no handoff for this session — nothing to archive)`
     on the first run and a rerun, no `_done` copy, and the handoff check passing;
  3. a worktree's own branch-named `HANDOFF.md`, with and without its store copy, archived once
     as before, with the handoff check passing on the archived copy;
  4. eighteen keep cases (an unstaged change, a staged change, the file gone from main, other
     bytes, a symlink or mode 100755 on main, origin's tip not fetched, the owner-execute bit, a
     conflicted index, a skip-worktree flag, no index entry, an unreadable origin, origin making
     `trunk`, which has no `HANDOFF.md`, its default while main keeps the file, once with
     `origin/HEAD` here stale and still naming main and once with no `origin/HEAD` here, a
     detached `HEAD` on origin, and a failed `ls-files`, `hash-object` or `ls-remote` through a
     git shim), each ending Step 4 in `ARCHIVE INCOMPLETE` with the reason and the handoff check
     in `HANDOFF: KEEP:` with the same reason, the file untouched; and a symlink in the worktree,
     refused before anything moves;
  5. the other checks still apply: an untracked file elsewhere still ends Step 4 with
     `uncommitted changes` and moves nothing, and a symlinked `_done` still fails both blocks;
  6. nine drift cases: after Step 4 and the handoff check both passed, a change to the file, its
     staging, its mode, a symlink in its place, main's copy changed or removed, origin moved past
     what is fetched, an unreadable origin, or origin making `trunk` its default with
     `origin/HEAD` here stale makes the handoff check keep the worktree and a Step 4 rerun
     `ARCHIVE INCOMPLETE`; an unrelated commit on main, fetched, keeps the proof, and the pass
     line names the new tip it read;
  7. no `HANDOFF.md` passes the handoff check;
  8. `dv_inherited_handoff` is the same text in both skills, and the recheck's other bullets are
     still there;
  9. no run leaves a file in TMPDIR;
  10. with `origin/HEAD` here naming a branch on origin that has no `HANDOFF.md`, or with no
      `origin/HEAD` here, while origin's default is main, which keeps the file, both blocks pass
      and name main at origin's tip.

  With only the default-branch lines of both copies of `dv_inherited_handoff` put back to read
  the local `origin/HEAD` (then a local `main` or `master`), the test fails 40 checks, 20 per
  shell: both blocks print a pass for the stale and absent `origin/HEAD` cases and for a detached
  `HEAD` on origin (the drift case too), the first pass case in 10 keeps the worktree, and the
  unreadable-origin and failed-`ls-remote` cases give the old reason.
  Pointed at 0.61.0's closeout `SKILL.md`, it fails 96 checks; pointed at 0.61.0's director-mode
  `SKILL.md`, it stops because there is no handoff check.
- No live run on Code Review's kept VIL-247 worktree: that recheck belongs to its own Director
  after release.
