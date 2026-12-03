# dv — v0.80.0

Minor release. Before the Director removes a finished worktree whose closeout note says
`safe once you accept losing: …`, it now reads each covering `Standing yes for` line's
`conditions:` and `still to be met at removal:` parts and counts a loss as covered only when each
condition still holds, shown by its own run. A condition that no longer holds, or that nothing in
its run shows, keeps the worktree and is reported as before.

Why: until now the Director counted a loss as covered when a standing yes covered it, without
reading that yes's conditions. A quoted yes whose condition had stopped holding still passed, so a
worktree holding David's data could be removed on it. VIL-1383.

## Changed

- **`dv:director-mode`, check 1 ("The note") under "End a finished worktree session".** A listed
  loss is covered only by a standing yes whose conditions hold. The Director reads each covering
  `Standing yes for` line's quoted words, `conditions:` part and `still to be met at removal:`
  part. Every condition the quoted words state or the `conditions:` part lists must hold now (for
  the reflog-only commits, for each commit), each shown by a read or command the Director runs,
  not by the note's word for it; a condition nothing it runs shows does not hold, as `dv:closeout`
  ("A standing yes for the losses") already says. Only the condition that the session that wrote
  the note has ended may wait: it cannot hold while that session runs, so it does not fail check
  1, and it is met only once that session has ended (every removal runs check 4 in its removal
  form first). A `still to be met at removal:` part other than `none` or that one fails the check.
- **`dv:director-mode`, "Take closeout notes", the bullet "Run the cleanup the note names".** Its
  verdict rule, applied after the session has ended and before the removal, now requires each
  covering `Standing yes for` line's quoted words, `conditions:` and `still to be met at removal:`
  parts to pass check 1's reading in that turn, the session's end having then come. A covering
  line that fails that reading joins the reasons the worktree is kept and reported as a highlight.
- **`README.md`, `plugin.json`, every skill's `metadata.version`, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`** read `0.80.0`.

Not changed: `dv:closeout`, and the closeout recheck's word-for-word comparison of the verdict.

Numbering: 0.80.0 is the next minor after 0.79.0, the highest dv version on main. Minor, not
patch, because this changes a removal check (`AGENTS.md`, "Workflow").
