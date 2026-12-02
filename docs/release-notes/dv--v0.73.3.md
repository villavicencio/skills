# dv — v0.73.3

Patch release. `dv:director-mode`'s "Hiring" section now carries `dv:manager-mode`'s retro rule
to the Director's own hires. Only `dv:director-mode` changes. The other fifteen skills have no
behaviour changes; their version moves to `0.73.3` only because the suite is released as one
plugin (and the `VERSION` in `owner_start_check.py`, `head_request_check.py` and `head_wait.py`
with it).

Why: `dv:manager-mode` collects a retro from every engineer a Manager hires, but a Director's
hires (a survey, a repo check, the stale-PR update engineer) were not covered, so their lessons
died with their sessions. VIL-1387.

## Changed

- **`dv:director-mode`, "Hiring".** Two bullets. Every hire gets the retro rule ("Collect a retro
  from every engineer you hire"): the brief asks for it in the report, the Director reads it with
  the report, and an engineer that finished without one gets a message asking for it. The
  Director acts on each lesson in the same turn, unprompted, by where it belongs: a brief fix
  goes into the Director's next brief at once; a repeatable lesson about managing agents or a
  project's docs goes into the skill, `AGENTS.md` or docs through a hire and a pull request; a
  lesson that needs its own work becomes a ticket filed with `dv:ticket` after a duplicate search,
  or a comment on an existing ticket. A ticket is filed without David's yes only where "Filing
  without my confirmation" allows it (exception (b)); for any other the highlight stays one or two
  lines and says a draft is "pending David's yes", naming its title. The full draft, in
  `dv:ticket`'s draft form (step 6, with its filing question), goes in a separate message: to
  David when the project has no Head, and to the Head when it has one, as a question marked the
  CEO's 1% ("The Head and the CEO's 1%"). The ticket is filed only after David's own yes, verified
  as "An approval travels in its own field" says (the Head may relay it); until then the draft
  stays pending, and its id goes in a highlight once filed. The ids of filed tickets go in the
  highlight. A lesson that fits none of these is said so and dropped, never left unplaced.
- **`README.md`.** dv's version reads `0.73.3`.

Numbering: 0.73.3 is the next patch after 0.73.2.
