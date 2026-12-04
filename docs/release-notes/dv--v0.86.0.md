# dv — v0.86.0

Minor release. `dv:manager-mode`'s "Waiting for the reviewer" bullet now agrees with dotfiles
`docs/agents/code-review.md`, "Fix rounds", on reruns of a MergeWren wait that ends without a
verdict, and each call of the wait now fits the 10-minute command limit.

Why: the bullet told an engineer to run `mergewren_review <pr>` again after a timeout, while
"Fix rounds" says an engineer whose wait ends without a verdict reports it and "doesn't start it
again on its own". A brief that followed one rule broke the other, and engineers stopped to weigh
the conflict. The helper's default wait is 1200 seconds, longer than the 10-minute command limit,
so a call could be cut off instead of ending in the helper's own `PENDING`. David decided on
2026-12-04 that the brief's reruns win, made explicit in `dv:manager-mode`, with a
shorter `MERGEWREN_WAIT_S`; dotfiles is unchanged. VIL-1406. The decision named 560, but the helper
polls every 60 seconds and returns `PENDING` at the first poll at or after the wait, so 560 ends
near 600 seconds plus the time of each `gh` call, past the limit (a stand-in run with a 6-second
poll and a 56-second wait ended at 60 seconds). The bullet uses 480, which ends near 510 seconds.

## Changed

- **`dv:manager-mode`, "How to write a brief", the "Waiting for the reviewer" bullet.** The wait
  runs as `MERGEWREN_WAIT_S=480 mergewren_review <pr>` in the foreground with a 600000 ms timeout,
  so each call ends inside the 10-minute command limit with the helper's own `PENDING` (exit 2)
  instead of being cut off. The engineer runs it again after a `PENDING` or a timeout, until it
  returns a verdict or the deadline the brief sets passes; at the deadline it reports. The bullet
  now says these reruns are the manager's instruction, so they are not a rerun "on its own" under
  "Fix rounds". Its other sentences (the 180-second background note, "start no second copy") are
  unchanged.
- **`README.md`, `plugin.json` and every skill's `metadata.version`**, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`, read `0.86.0`.

Not changed: dotfiles `docs/agents/code-review.md` and `bin/lib/mergewren-review.sh`, and the
text of every other bullet and skill (their version lines are the only change).

Numbering: 0.86.0 is the next minor after 0.85.0, the highest dv version on main.
