# dv — v0.69.0

Minor release. Each build-output line `dv:closeout`'s Step 1 prints now ends with a kinds hash
after its fingerprint: the first 12 hex digits of a hash over each of the line's entries, its kind
(same as the main checkout, only here, different, not examined) with its path. Both rechecks that
compare that line word for word, closeout's own ("Recheck in every later turn") and
`dv:director-mode`'s ("The closeout recheck", against the note's Worktree line), therefore now catch
changes to the main checkout's copies that offset each other and leave every per-kind count as it
was. The fingerprint keeps its meaning: it still covers only the worktree's own paths, file
contents and symlink targets. Only `dv:closeout` and `dv:director-mode` change. The other fourteen
skills have no behaviour changes; their version moves to `0.69.0` only because the suite is
released as one plugin (and `head_wait.py`'s `VERSION` with it).

For example, test case r's `.venv/` line before and after the main checkout loses `a.py` (same
in both) and gains a copy of `b.py` (only in the worktree); only the kinds hash differs:

`.venv/ (any depth): 2 entries in 1 directory: 1 same as the main checkout, 1 only here, 0 different, 0 not examined; fingerprint ebf8627df5a7; kinds hash af106046cedf`

`.venv/ (any depth): 2 entries in 1 directory: 1 same as the main checkout, 1 only here, 0 different, 0 not examined; fingerprint ebf8627df5a7; kinds hash 5b730ca15e6d`

Numbering: 0.69.0 is the number the Director assigned this release; main is at 0.63.1 (skills PR
143, merged), and open PRs claim numbers up to 0.68.0. If a version above 0.69.0 merges first, this
version is picked again at the merge, since a release can't go below the highest one.

Why: the per-kind counts are totals for each build-output name, and the fingerprint reads only the
worktree. When the main checkout lost a copy that was the same as the worktree's (that entry now
only here) and gained a copy of another entry that was only here (that entry now the same), the
line read word for word as before, so both rechecks passed, and removing the worktree could delete
the only copy of an entry the note had counted as the same as the main checkout's, with no fresh
yes. dv 0.61.0 named this as a known limit. VIL-1290.

## Changed

- **`dv:closeout`, Step 1.** Each build-output line ends `; fingerprint <12 hex>; kinds hash <12
  hex>`. The awk step keeps one record per build-output entry, its kind with its path (and, for a
  path with a newline, shown with `?`, the same hex of its bytes the fingerprint adds), in the
  order git lists them, and hashes each line's records with `git hash-object --stdin` after that
  line's fingerprint. If any fingerprint or kinds hash cannot be worked out, every one reads
  `unknown` and "fingerprinting the build output failed" is listed among the checks that did not
  run, as before. The block's comments say what the kinds hash covers and why.
- **`dv:closeout`, Step 2, "Safe once you accept losing".** The verdict names each build-output
  line whole, its kinds hash included, with the example updated. The text says the kinds hash
  changes even when two moves between kinds offset each other.
- **`dv:closeout`, Step 3's `Worktree:` line format, Step 5's question and reply line, and "With
  a Head", "The losses".** Each says "per-kind counts, fingerprint and kinds hash included".
- **`dv:closeout`, "Recheck in every later turn".** The word-for-word comparison covers the kinds
  hash, and the text says what it covers. A kinds hash that reads `unknown`, like a fingerprint,
  means the verdict is not the same.
- **`dv:director-mode`, "End a finished worktree session", "The closeout recheck".** The closing
  paragraph says the comparison covers the kinds hash, and that a move between kinds changes it
  even when another entry's move the other way leaves the per-kind counts as they were. The known
  limit on offsetting changes to two or more entries is gone.
- **`README.md`.** dv's version reads `0.69.0`, and dv:closeout's entry names the kinds hash.

## Known limit (unchanged)

- A change to the main checkout's copy that leaves the entry's kind as it was (a copy already
  different from the worktree's, edited to another different value) changes no count, no
  fingerprint and no kinds hash, so neither recheck sees it. The worktree's copy that removal would
  lose is the one the note already counts as different.

A note written by an earlier dv names its build-output lines without a kinds hash, so it does not
match a recheck on this version word for word: the recheck fails closed and the worktree is kept,
as it does for any change.

## Tests

- `tooling/evals/test_closeout_build_output.py`, case r (added before this change, failing): the
  main checkout loses `.venv/lib/a.py` (same in both) and gains a copy of `.venv/lib/b.py` (only in
  the worktree). The whole `.venv/` line now differs between the two runs; new checks in r show the
  fingerprint stays the same, the kinds hash changes, and the line with its kinds hash cut off
  would not change, so the case is not vacuous. Case n now runs its later-hash failure twice, once
  failing the first line's kinds hash and once the second line's fingerprint, and checks that every
  fingerprint and kinds hash reads `unknown`. The line-format patterns (every build-output line
  ends with both hashes, the whole-line pattern case q checks the prose against) take the kinds
  hash, and case p's "not vacuous" check cuts the kinds hash off with the per-kind counts.
- On hal, the test passes under bash and zsh, each with the system awk (BSD awk 20200816) and
  gawk. Pointed at dv 0.63.1's SKILL.md (no kinds hash), it fails, r among the failures in every
  shell and awk combination. CI runs it with mawk too.
