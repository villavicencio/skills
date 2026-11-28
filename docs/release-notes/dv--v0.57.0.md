# dv — v0.57.0

Minor release. `dv:manager-mode`'s brief rules now say what a brief asks of the engineer when the
change is rule text on a safety boundary (deletes, secrets, paths a session reads): add nothing
beyond the asked change, and report any further gap noticed in the report instead of writing a
fix for it. The other fifteen skills have no behaviour changes; their version moves to `0.57.0`
only because the suite is released as one plugin.

Numbering: 0.57.0 follows 0.55.0 (skills PR 135, merged). Open PRs 136 and 137 claim 0.56.0 and
0.55.1.

Why: on skills PR 127 the engineer added two things its brief didn't ask for while writing path-rule
text (a guarded multi-file search, then a nested-repository check). Each was the only source of new
MergeWren critical findings and was cut a round later, which cost two fix rounds.

## Changed

- **`dv:manager-mode`, "How to write a brief", the "Exact scope" bullet.** When the change is
  rule text on a safety boundary, the brief tells the engineer to add nothing beyond the asked
  change and to put any further gap it notices in its report instead of writing a fix for it.

## Unchanged

- The rest of "How to write a brief", "Before prose goes to review" and every other skill's text.
