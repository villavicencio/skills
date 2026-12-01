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
  Director acts on each lesson in the same turn, unprompted: a ticket filed with `dv:ticket`
  after a duplicate search (without a yes only where "Filing without my confirmation" allows
  it, exception (b); any other ticket is drafted for David's yes), or a comment on an existing
  ticket. The ids go in the highlight to David. A lesson that fits none of these is said so and
  dropped, never left unplaced.
- **`README.md`.** dv's version reads `0.73.3`.

Numbering: 0.73.3 is the next patch after 0.73.2.
