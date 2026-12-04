# dv — v0.84.0

Minor release. `dv:closeout`'s Step 4 and `dv:director-mode`'s handoff check now accept an
inherited `HANDOFF.md` whose mode and bytes the default branch had at any commit on the
first-parent line of the tip origin names for it, not only at that tip. A worktree whose
`HANDOFF.md` the home session has since replaced or removed on the default branch is no longer
kept with `ARCHIVE INCOMPLETE` when nothing in it is at risk.

Why: in a repo whose home session commits `HANDOFF.md` after every merge, the default branch's tip
almost never holds the worktree's copy by closeout time, so closeout printed `ARCHIVE INCOMPLETE`
and the Director's recheck kept the worktree although the inherited bytes were still in the
default branch's history. David decided on 2026-12-04 to accept the bytes at any commit on the
default branch's first-parent line, also after the branch changed or removed the file, and not
bytes that only a side branch merged into it had. VIL-1335.

## Changed

- **`dv_inherited_handoff`, the function closeout's read-only block, its archive block and the
  Director's handoff check share word for word.** Its last test no longer compares the file with
  the tip of origin's default branch. `git rev-list --first-parent <tip> -- HANDOFF.md` lists the
  commits on the tip's first-parent line that changed `HANDOFF.md` (with `--first-parent`, git
  compares a merge with its first parent only, so the walk does not step onto a side branch),
  `git diff-tree --stdin --root -m` gives the file each of them left, and the newest one that
  left this file at mode `100644` is read once more with `git ls-tree`, so a pass rests on a
  direct read of the commit it names. Each read is checked, and a failed one keeps the worktree
  with its own reason. The process count does not grow with the history's length. Every other
  test in the function is unchanged: a regular file, no owner-execute bit, one plain index entry,
  the same blob at HEAD, origin's answer read, and the tip fetched.
- **The `left in place:` line and the `HANDOFF: pass` line** name the commit that had the file:
  `… is in the worktree, the index and HEAD, and was HANDOFF.md at <commit>, on the first-parent
  line of <branch> at origin's tip <tip>`.
- **A file no commit on that line had** keeps the worktree with `no commit on the first-parent
  line of <branch> at origin's tip <tip>, as far back as this repository holds that line, had
  this file (mode 100644, blob <blob>) as HANDOFF.md`. That covers bytes only this branch
  committed, bytes only a side branch merged into the default branch had, the same bytes there
  only at mode `100755` or as a symlink, and, in a shallow clone, bytes only a commit below the
  clone's boundary had. The `has no HANDOFF.md` and `holds a different HANDOFF.md` reasons are
  gone.
- **The not-proven lines** in closeout's two blocks and the handoff check say `an inherited file
  the default branch had` instead of `… keeps`.
- **`dv:closeout`, "An inherited `HANDOFF.md`"**, the comment above each copy of the function, the
  loop comments and the summary of failed outcomes state the new proof. **`dv:director-mode`'s
  recheck bullet and the paragraph before "The handoff check"** do too, and say a newer
  `HANDOFF.md` committed on the default branch since the note, or its removal there, does not fail
  the check.
- **Step 1's comment and the paragraph on Step 2's check** name the `awk` program Step 1 shares
  with the function as the one that reads origin's answer, since the function now holds a second
  `awk` program.
- **`README.md`'s `dv:closeout` entry** states the new proof.
- **`README.md`, `plugin.json`, every skill's `metadata.version`, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`** read `0.84.0`.

## Tests

- `tooling/evals/test_closeout_inherited_handoff.py` runs closeout's read-only block too, and
  checks the function is the same text in all three blocks. Main committing a newer
  `HANDOFF.md`, removing it, making it a symlink or mode `100755`, or changing it and going back,
  and bytes main got in a merge from a side branch, now pass in both Step 4 blocks and the handoff
  check, each naming the expected commit (the root commit, the commit going back, the merge, not
  the side branch's commit). New keep cases: bytes only this branch committed, bytes only a side
  branch merged into main had, the same bytes on main only at mode `100755` or only as a symlink,
  bytes only below a shallow boundary, and a failed `rev-list`, `diff-tree` or `ls-tree` of the
  commit found, or an `ls-tree` there that gives another file. Origin's "moved default" fixtures
  now use a branch with no history of the file, since a branch made from main now passes.
- `tooling/evals/test_closeout_step4_archive.py`: main dropping the file now passes; a keep case
  for bytes main never had replaces it.

Not changed: what Step 1 and Step 2 check before Step 4 runs (that this branch's work is merged
into the default branch at the tip origin names), and every other check in either Step 4 block.

Numbering: 0.84.0 is the next minor after 0.83.0, the highest dv version on main. Minor because
it changes a guard on a safety boundary (closeout and worktree removal checks).
