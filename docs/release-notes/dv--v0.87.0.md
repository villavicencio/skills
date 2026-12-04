# dv — v0.87.0

Minor release. Two sentences that sent an engineer to "Fix rounds" for the reviewer wait on a
stale PR now point to `dv:manager-mode`'s "Waiting for the reviewer" bullet, so that engineer
follows the bullet's wait and is not cut off at the 10-minute command limit.

Why: 0.86.0 fixed the reviewer wait in the "Waiting for the reviewer" bullet, but the stale-PR
path still said "under the "Fix rounds" rule on the reviewer wait", which gives no bounded call
and no reruns. A PR brought up to date waited the old way. The skills and these notes do not restate the
wait value or the rerun rule: the bullet stays their one copy (David,
2026-12-04).

## Changed

- **`dv:manager-mode`, "Update a stale PR" bullet.** The engineer waits for MergeWren's verdict
  as the "Waiting for the reviewer" bullet says, up to a deadline the manager sets in the brief.
- **`dv:director-mode`, the "No session is live" item under the merge rules.** The engineer
  waits for MergeWren's verdict on the new head as that bullet says, up to a deadline the
  Director sets in its brief; the reruns are the Director's instruction.
- **`README.md`, `plugin.json` and every skill's `metadata.version`**, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`, read `0.87.0`.

Not changed: dotfiles `docs/agents/code-review.md`, the "Waiting for the reviewer" bullet, and
the text of every other bullet and skill (their version lines are the only change).

Numbering: 0.87.0 is the next minor after 0.86.0, the highest dv version on main.
