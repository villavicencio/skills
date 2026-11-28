# dv — v0.61.0

Release. `dv:closeout`'s "safe once you accept losing" verdict, the note's Worktree line,
Step 5's question and the Head's losses item now name each build-output line whole, as Step 1
printed it: its name, entry count, directory count, every per-kind count (same as the main
checkout, only here, different, not examined) and its fingerprint. Before, they gave a short form
that left out the per-kind counts. `dv:director-mode`'s closeout recheck, which compares the
verdict line Step 2 gives with the note's Worktree line word for word, therefore now catches a
change only to the main checkout's copy that moves a build-output entry between same, only here
and different, unless changes to two or more entries offset each other and left every per-kind
count as it was (known limits, below). Only `dv:closeout` and
`dv:director-mode` change. The other fourteen skills have no behaviour changes; their version
moves to `0.61.0` only because the suite is released as one plugin (and `head_wait.py`'s
`VERSION` with it).

Numbering: 0.61.0 was assigned by the Director. This branch merged origin/main at dv 0.58.0 (skills PR 141)
before taking it; it replaces the patch number this PR first claimed. The change closes a gap in an existing
check and adds no feature. If a version above 0.61.0 merges first, this version is picked again at
the merge, since a release can't go below the highest one.

Why: when only the main checkout's copy of a build-output entry changes or disappears after the
note, the entry can move between same, only here and different, and the worktree's fingerprint
does not change, because the fingerprint covers only the worktree's own entries. The old short form
then read the same in the note and in the recheck, so the Director's recheck passed, and removing
the worktree could delete the only copy of an entry that the note had counted as the same as the
main checkout's, with no fresh yes. `dv:closeout`'s own recheck already compared the per-kind
counts; the Director's did not, and its text said so ("is not caught here"). VIL-1204.

## Changed

- **`dv:closeout`, Step 2, "Safe once you accept losing".** The verdict names every build-output
  line whole and word for word as Step 1 printed it, per-kind counts included, with an example in
  Step 1's real format. The text says why the counts are there: a later word-for-word recheck sees
  a change only to the main checkout's copy that moves an entry between kinds only through them,
  and that an edit that leaves the entry's kind as it was shows in neither.
- **`dv:closeout`, Step 3, the note's `Worktree:` line format**, **Step 5's question and reply
  line**, and **"With a Head", "The losses"** (the item's `Accept losing …?` text) name each
  build-output line the same way: whole, as Step 1 printed it, per-kind counts and fingerprint
  included.
- **`dv:director-mode`, "End a finished worktree session", "The closeout recheck".** The closing
  paragraph says the word-for-word comparison now covers each build-output line's per-kind counts
  and fingerprint: an in-place edit changes the fingerprint, and a change only to the main
  checkout's copy that moves an entry between same, only here and different changes the per-kind
  counts, so either fails the check. The sentence that named
  the main-checkout case as not caught is gone, and the section names the known limits below.
- The fingerprint keeps its meaning: it still covers only the worktree's own entries, so a change
  to the main checkout's copy alone changes no fingerprint.

## Known limits

- A change to the main checkout's copy that leaves the entry's kind as it was (a copy already
  different from the worktree's, edited to another different value) changes neither the per-kind
  counts nor the fingerprint, so neither recheck sees it. The worktree's copy that removal would
  lose is the one the note already counts as different (the test's case m covers this edit).
- The per-kind counts are totals for each build-output name, so changes to the main checkout's
  copies of two or more entries can offset each other and leave every per-kind count and the
  fingerprint as they were: one entry moving from same to only here while another moves from
  only here to same, or three entries cycling from same to only here, only here to different and
  different to same. The recheck then passes, and removal can delete the only copy of an entry
  the note counted as the same. For example, the main checkout loses `s.py` and gains a copy of
  `w.py` identical to the worktree's (seen in a scratch run). Neither recheck, closeout's own or
  the Director's, catches this.

A note written by an earlier dv names its build-output lines without the per-kind counts, so it
does not match a recheck on this version word for word: the recheck fails closed and the worktree
is kept, as it does for any change.

## Tests

- `tooling/evals/test_closeout_build_output.py`, new case p: it runs the real Step 1 block, then
  deletes the main checkout's copy of a `.venv/` file that was the same in both, then puts it back
  with other contents. Each run's whole build-output line differs from the others (1 same and 1
  only here; 0 and 2; 0, 1 and 1 different) while its fingerprint stays the same, and the line
  with its per-kind counts cut off would not change, so the case is not vacuous. New case q: every
  backticked build-output line in the SKILL.md prose is a whole Step 1 line, there is at least
  one, and "without the per-kind counts" is gone. Pointing the test at 0.55.0's SKILL.md fails q;
  a copy of the test whose compared line drops the per-kind counts fails p on each shell and awk
combination it ran (bash and zsh, each with the system awk and gawk, on hal).
- A scratch reproduction (main repo and worktree, an ignored `.venv/` file the same in both,
  closeout's Step 1, then the main copy deleted and Step 1 again) printed
  `… 1 same as the main checkout, 1 only here …` and then `… 0 same as the main checkout, 2 only
  here …` with the same fingerprint: the new short form differs, the old one read the same. A full
  live Director run was not done.
