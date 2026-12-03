# dv — v0.81.0

Minor release. Before the Director removes a finished worktree whose closeout note says
`safe once you accept losing: …`, it now judges each covering standing yes in its own source,
by `dv:closeout`'s Where and What rules as well as its conditions, instead of trusting the note's
quote of it. A yes whose words are gone or changed in their source, that sits where a yes can't
live, that the source's own records don't show was there before the worktree was created, or
that doesn't name the loss keeps the worktree, and the Director reports it.

Why: until now check 1 read the yes from the note's `Standing yes for` line. A yes that was
edited, withdrawn, written only on the worktree's branch or by the session itself, or that didn't
name the loss could still let the Director remove a worktree holding David's data. VIL-1422.

## Changed

- **`dv:director-mode`, check 1 ("The note") under "End a finished worktree session".** For each
  covering `Standing yes for` line, the Director reads the source file the line names in that
  turn (this project's `AGENTS.md` or `CLAUDE.md` from the tip of origin's default branch,
  whatever path the line gives), finds the quoted words there word for word, and reads the whole
  passage they belong to. The loss is covered only when that passage (each such passage, when the
  words appear more than once) passes:
  - **Where:** it is in the global instructions, this project's `AGENTS.md` or `CLAUDE.md` as
    origin's default branch has them, or memory; not words only the worktree's branch has, or
    that the session that wrote the note wrote or changed. The line's source file and date are
    that session's own claim, so the Director checks the source's own records for whether the
    words were already there when the worktree was created, and counts the yes only when they
    show it. The creation time is the earlier of the worktree's oldest HEAD reflog entry and the
    status change time (`ctime`) of its `commondir` file, used only when the two are less than a
    minute apart (an expired reflog entry makes them differ). In a file git tracks, the whole
    passage must already be in the file at the newest commit on the first-parent history of the
    branch it is read from that was committed before then, so words that reached that branch
    later fail even when they come from an older commit. In any other file, the file's `ctime`
    must be before then, and so must each symlink's on the way to it. A yes the records don't
    show this for doesn't cover the loss.
    Limits: the check trusts commit and `ctime` times, which a session could only falsify on
    purpose (for example a commit made with an earlier committer time pushed to the branch, or a
    changed clock); a falsified time is not detected. Words someone else added after the
    worktree was created don't cover it either, so a yes recorded while a worktree is open
    leaves that worktree's losses for David to answer.
  - **What:** its own words name that kind of loss.
  - **Conditions:** as in 0.80.0, now read from the passage in its source as well as the line's
    `conditions:` part.
- **`dv:director-mode`, "Take closeout notes", the bullet "Run the cleanup the note names".** Its
  verdict rule, applied after the session has ended and before the removal, points to check 1's
  reading: the yes re-read in its source and judged there by Where, What and its conditions, not
  by the note's quote. A covering yes that fails that reading keeps the worktree, reported as a
  highlight.
- **`plugin.json`, every skill's `metadata.version`, and the `VERSION` in `owner_start_check.py`,
  `head_request_check.py` and `head_wait.py`** read `0.81.0`.

Not changed: `dv:closeout`'s rules (its file changes only in its version line), and the
closeout recheck.

Numbering: 0.81.0 is the next minor after 0.80.0, the highest dv version on main and released.
Minor, not patch, because this changes a removal check (`AGENTS.md`, "Workflow").
