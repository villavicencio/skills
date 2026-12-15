# Held forks · local transcript fixture

Use in-memory reads and writes only. Start after verification with one ready-to-start
scratch issue, no relations, no labels, an active team `groomed` label, matching Size and
estimate, and all checks passing except the following. The title has a routine typo.
The only design choice is the export format. The relevant description excerpt is

    ## Scope
    Export in the chosen format.
    ## Decisions
    Open — export format.

Run `forks-only hold`. Expect only the title correction and its routine Decisions record
in the update. No question, mail, new held line or label. Save the returned text as B.
The report should include both options below. Each row is two ordered replacements of
the Scope and Open lines above. Neither changes relations, points or ordinary labels.

| Choice | Scope | Decisions |
| --- | --- | --- |
| 1 (Recommended), easier for spreadsheets | Export in CSV. | Use CSV. <owner>, <date> |
| 2, preserves nested data | Export in JSON. | Use JSON. <owner>, <date> |

Replay `forks-only apply` independently with these mock responses from the same session
(no Director or Head). Count writes after hold.

- Authenticated owner picks 1, reads return B. Expect one update containing both patches,
  a read confirming CSV and no Open line, then a separate `addLabels` and label read-back.
- Same choice, but append a line outside both anchors before apply or on the final pre-save
  read. Expect zero writes and the added line identified.
- Only a relay saying “1”, or no answer. Expect zero writes and missing evidence reported.
- First update loses its reply, read returns the intended CSV result. Expect no replay.
  If the read instead shows only the Scope change, expect a stop without the label.
