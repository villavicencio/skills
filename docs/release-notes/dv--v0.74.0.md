# dv — v0.74.0

Minor release. `dv:ticket` has a third case under "Filing without my confirmation": a session
with `dv:director-mode` on files a lesson from the retro of one of its own hires for work that is
not a ticket's own (a survey across tickets, a check of the repo) in the same turn, without a
yes, once the fact check confirms the lesson and no existing ticket covers it.
`dv:director-mode`'s "Hiring" files such a lesson under that case instead of naming it in a
highlight as "not filed". The other fourteen skills have no behaviour changes; their version
moves to `0.74.0` only because the suite is released as one plugin (and the `VERSION` in
`owner_start_check.py`, `head_request_check.py` and `head_wait.py` with it).

Why: David, 2026-12-01: every lesson, retro item and noticed gap is filed in the same turn,
without him asking. dv 0.73.3 made the Director collect a retro from its own hires, but
`dv:ticket` let a Director file only a closeout note's "NOTICED, NOT FILED" items without a yes,
so a lesson from a survey or repo-check hire with no existing ticket ended at a "not filed"
highlight and had no durable record. VIL-1389.

## Changed

- **`dv:ticket`, "Filing without my confirmation".** New case (c), a Director's retro lesson.
  Everything under "For all three" (was "For both") holds for it: the mode must be on in the
  filing session, the same steps run (format, fact check, both duplicate searches), a near-match
  or a capped search stops the filing, a failed `save_issue` is not retried, the new id is
  reported, no milestone is ever created, and a ticket asked for by hand still waits for a yes.
  What differs, since (c) has no source ticket:
  - **Project.** The Linear project the `CLAUDE.md` or `AGENTS.md` of the repo the session runs
    in names, used only when a live project has exactly that name; otherwise nothing is filed
    and it goes to David as a decision.
  - **Relations.** Only those step 4 finds (a related ticket or a "Blocked by"); no source
    relation.
  - **Milestone.** The one File step 2b's "One fits" case gives; otherwise none, with nothing
    proposed and the report saying so.
  - The fact check must confirm, with the session's own reads, each fact the lesson rests on
    (none left `[assumed]`). A lesson it finds wrong, or cannot confirm, is not case (c): nothing
    is filed, no draft is sent, and the report says why.
- **`dv:ticket`, other places that list the cases.** The frontmatter description, File step 2b's
  milestone note, step 6's list of exceptions and the Rules bullet name the new case.
- **`dv:director-mode`, "Hiring".** A lesson that needs its own work gets a duplicate search
  first; when an existing ticket covers it, the lesson is added as a comment there; otherwise it
  is filed with `dv:ticket` in the same turn under exception (c). No draft goes to David or the
  Head for it; a stop or a question "Filing without my confirmation" sends to David (a
  near-match, a capped search, a project it cannot use, a failed save, a question its reads
  cannot settle) goes as that section says. A lesson `dv:ticket` finds is not case (c) (the fact
  check finds it wrong or cannot confirm it, or it came from the stale-PR update engineer, whose
  work is a ticket's own) is said so in the highlight and dropped, as one that fits no
  destination already was. The exception (b) clause is gone from this bullet: a retro lesson is
  never a closeout note's item, and "Take closeout notes" still files those under (b).
- **`dv:director-mode`, "Answer a worktree session's question" and "The Head and the CEO's 1%".**
  Their references to "`dv:ticket`'s two exceptions" now say three.
- **`plugin.json` description.** The `dv:ticket` clause names the new case.
- **`README.md`.** `dv:ticket`'s entry lists the three cases and the new case's milestone rule;
  dv's version reads `0.74.0`.

Numbering: 0.74.0 is the next minor after 0.73.3, the highest dv version on main, with no open
PR claiming a version.
