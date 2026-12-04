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

- **`dv:director-mode`, check 1 ("The note") under "End a finished worktree session".** The
  Director judges each covering standing yes in its own source by `dv:closeout`'s Where and What
  rules and its conditions, not by the note's quote. For Where, it shows from the source's own
  records that the yes's section read the same at the worktree's creation, at each first-parent
  commit since, and now. The rule, word for word as check 1 has it (its first part, about the
  note's Worktree verdict):

  > **The note.** Its closeout note reached you, and the header names this worktree's path. Its
  > Worktree verdict is `safe to delete`, or `safe once you accept losing: …` with every listed
  > loss covered by a standing yes of mine that you judge in its own source by `dv:closeout`'s
  > rule ("A standing yes for the losses"), not by the note's quote of it. For each covering
  > `Standing yes for` line, read in this turn the source file the line names (for this project's
  > `AGENTS.md` or `CLAUDE.md`, the copy Where names, whatever path the line gives), find the
  > line's quoted words there word for word (a line break and the indentation after it count as
  > one space), and read the whole passage they belong to, its paragraph or list item, and the
  > rest of its section. The section runs from the nearest heading of level 1 or 2 (`#` or `##`)
  > above the passage to the next heading of level 1 or 2; with no such heading above it, or in
  > a memory file, it is the whole file. Run every git command in this check as
  > `GIT_GRAFT_FILE=/dev/null git --no-replace-objects …`, so no graft or replace ref stands in
  > for a commit. The loss is covered only when all three of these hold for that passage, and
  > for each such passage when the words appear in more than one:
  >
  > - **Where.** It is in the global instructions, this project's `AGENTS.md` or `CLAUDE.md` as
  >   origin's default branch has them now (`git show <tip>:AGENTS.md`, `<tip>` the tip
  >   `git ls-remote --symref origin HEAD` names, fetched; not a checkout's copy), or memory, read
  >   from its file in this turn. Words that only the worktree's branch has, or that the session
  >   that wrote the note wrote or changed, are not one. The line's source file and date are that
  >   session's own claim, so show from the source itself that the passage's section, as it reads
  >   now, was already there when the worktree was created. Take the creation time from
  >   two records git writes when it creates a worktree: the time in the last line that
  >   `git -C "<worktree path>" log -g --date=iso-strict --format=%gd HEAD` prints (its oldest
  >   HEAD reflog entry), and the status change time (`ctime`) of the `commondir` file in the
  >   directory `git -C "<worktree path>" rev-parse --git-dir` prints. Use the earlier of the
  >   two, and only when they are less than a minute apart: git expires old reflog entries
  >   (`gc.reflogExpire`), so the oldest one left can come after the creation, and then the two
  >   differ. A yes you can't show all of the following for doesn't cover the loss, as a
  >   condition nothing you run shows does not hold:
  >   - In a file git tracks, `<c>` is the commit the ref you read it from pointed to at the
  >     creation time: the newest entry at or before then that
  >     `git log -g --date=iso-strict --format='%H %gd' <ref>` prints, with `<ref>`
  >     `refs/remotes/origin/<default branch>` in the main checkout for this project's file, or
  >     `HEAD` in the repo that holds any other tracked file. The file at `<c>` has the same
  >     section, word for word as above, with nothing added or taken out, and so does the file at
  >     each commit that `git log --first-parent --format=%H <c>..<tip> -- <file>` lists (with
  >     `HEAD` in place of `<tip>` for another repo's working copy); a list you can't read, or a
  >     listed commit whose file you can't read, fails this. And each line of the
  >     section, in `git blame --line-porcelain --first-parent --ignore-revs-file "" <tip> -- <file>`
  >     (with no `<tip>` for another repo's working copy, so a change not committed yet shows,
  >     blamed on no commit), is blamed on `<c>` or an ancestor of it
  >     (`git merge-base --is-ancestor <commit> <c>`), with its `filename` the same file.
  >   - In any other file, the file's `ctime` is before then; its modified time doesn't count,
  >     since a copy can keep an old one and `touch` can set it back.
  >   - Wherever it is, each symlink on the way to the file has a `ctime` before then.
  > - **What.** Its own words name that kind of loss, such as that build-output line's directory
  >   name, or commits reachable only from the reflog, and nothing in the rest of its section
  >   takes that kind of loss out. Words that leave it unclear whether they cover the loss don't
  >   cover it.
  > - **Conditions.** Every condition its words or the rest of its section state, or the line's
  >   `conditions:` part lists, holds now (for the reflog-only commits, for each commit), each
  >   shown by a read or command you run for it, not by the note's word for it; a condition
  >   nothing you run shows does not hold. Only the condition that the session that wrote the
  >   note has ended, which the line's `still to be met at removal:` part names, may wait: it
  >   can't hold while that session runs, so it doesn't fail this check; it is met only once that
  >   session has ended, and every removal waits for that (check 4 in its removal form runs
  >   before each).
  >
  > Quoted words that are gone or changed in their source, a yes that fails Where, What or a
  > condition, or a `still to be met at removal:` part that is neither `none` nor that one, fails
  > the check.

  Known limits (what the rule does not show):
  - **Records falsified on purpose.** The rule trusts reflogs, `ctime` and the clock; a
    hand-edited reflog or a changed clock is not detected.
  - **A branch rewound past a limit.** A commit that added a limit and was then taken off the
    branch by a reset or a force-push is not in the tip's first-parent history, so the rule
    doesn't list it and doesn't see the limit.
  - **A new default branch.** If origin's default branch is switched after the creation to a
    branch that already had the yes, the check reads the new branch.
  - **A file moved into memory with its folder.** It keeps its `ctime`, so an old file holding a
    yes, moved into memory inside a renamed folder after the creation, passes.
  - **A limit outside the yes's section.** A limit stated outside the yes's `#` or `##` section,
    such as in the file's opening or under another `##` heading, isn't read with the yes, and
    removing it isn't seen.

  It fails closed. Each of these keeps the worktree, and David then answers for its losses:
  - a change to the yes's section in any commit on the tip's first-parent history since `<c>`,
    including a whitespace-only change and a change made and undone again;
  - a yes recorded while the worktree is open;
  - an expired reflog entry;
  - a main checkout whose remote-tracking ref has no reflog entry from before the creation.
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
