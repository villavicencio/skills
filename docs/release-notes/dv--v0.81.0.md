# dv — v0.81.0

Minor release. Before the Director removes a finished worktree whose closeout note says
`safe once you accept losing: …`, it now judges each covering standing yes in its own source,
by `dv:closeout`'s Where and What rules as well as its conditions, instead of trusting the note's
quote of it. A yes whose words are gone or changed in their source, that sits where a yes can't
live, whose section the source's own records don't show reading the same before the worktree
was created, or that doesn't name the loss keeps the worktree, and the Director reports it.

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
    passage's section (from the nearest `#` or `##` heading above it to the next one; the whole
    file in a memory file or with no such heading) read the same when the worktree was created,
    and counts the yes only when they show it. What and Conditions read that whole section too,
    so a limit stated next to the yes counts. The creation time is the earlier of
    the worktree's oldest HEAD reflog entry and the status change time (`ctime`) of its
    `commondir` file, used only when the two are less than a minute apart (an expired reflog
    entry makes them differ).
    - In a file git tracks, `<c>` is the commit the ref the file is read from pointed to at the
      creation time, from that ref's reflog (`refs/remotes/origin/<default branch>` in the main
      checkout for this project's file, `HEAD` in the repo for another file). What this shows:
      the section reads the same at `<c>`, and each of its lines, under
      `git blame --first-parent` with no ignored revisions, is blamed on `<c>` or an ancestor of
      it under the same file name. So every line has stayed unchanged on that ref's first-parent
      history since a commit the ref already had when the worktree was created. Every git
      command in check 1, the read of the file included, runs with grafts and replace refs
      switched off.
    - In any other file, the file's `ctime` is before the creation time, and so is each
      symlink's on the way to it, whatever the file.

    A yes the records don't show this for doesn't cover the loss. What it doesn't prove:
    - **Records falsified on purpose.** The check trusts reflog times and entries, `ctime` and
      the clock. A hand-edited reflog or a changed clock is not detected.
    - **A new default branch.** If origin's default branch is switched after the creation to a
      branch that already had the yes, the check reads the new branch.
    - **A file moved into memory with its folder.** It keeps its `ctime`, so an old file holding
      a yes, moved into memory inside a renamed folder after the creation, passes.
    - **A limit outside the yes's section.** A limit stated outside the yes's `#` or `##`
      section, such as in the file's opening or under another `##` heading, isn't read with the
      yes, and removing it isn't seen.

    It fails closed. Each of these keeps the worktree, and David then answers for its losses:
    - any change to the yes's section since the creation, including a whitespace-only change;
    - a yes recorded while the worktree is open;
    - an expired reflog entry;
    - a main checkout whose remote-tracking ref has no reflog entry from before the creation.
  - **What:** its own words name that kind of loss, and nothing in the rest of its section takes
    that kind of loss out.
  - **Conditions:** as in 0.80.0, now read from the passage and the rest of its section in their
    source, as well as the line's `conditions:` part.
- **`dv:director-mode`, "Take closeout notes", the bullet "Run the cleanup the note names".** Its
  verdict rule, applied after the session has ended and before the removal, points to check 1's
  reading: the yes re-read in its source and judged there by Where, What and its conditions, not
  by the note's quote. A covering yes that fails that reading keeps the worktree, reported as a
  highlight.
- **`README.md`, `plugin.json`, every skill's `metadata.version`, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`** read `0.81.0`.

Not changed: `dv:closeout`'s rules (its file changes only in its version line), and the
closeout recheck.

Numbering: 0.81.0 is the next minor after 0.80.0, the highest dv version on main and released.
Minor, not patch, because this changes a removal check (`AGENTS.md`, "Workflow").
