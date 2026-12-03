# dv — v0.79.0

Minor release. On a `stale` result from `dv-latest-check`, a session may still save what only it
knows before the reload: it may run `dv:handoff` through writing `HANDOFF.md` and its shared-store
copy, with the handoff's commit and push of `HANDOFF.md` on the default branch still held, and it
may send a verified Director one line saying it is held. Every other dv-dependent action stays
held, and `not verified` keeps the full hold.

Why: until now a `stale` result held every dv-dependent action, `dv:handoff` included. Sessions
held this way stopped with nothing saved and left merge-ready PRs with no owner. VIL-1405.

## Changed

- **Every dv skill's first step (`## First step: dv-latest-check`, the same text in all 16
  skills).** After the `stale` / `not verified` hold, a new sentence says that on `stale` only,
  two things are not held:
  1. `dv:handoff` through writing `HANDOFF.md` and its shared-store copy; its commit and push of
     `HANDOFF.md` on the default branch stay held.
  2. Then, with a verified Director (`dv:manager-mode`, "Highlights"), one line to it: that
     the session is held on stale dv, with the loaded and latest versions, the PR it owns (if
     any), and the uncommitted `HANDOFF.md` and its shared-store path, so the successor or the
     Director can commit it after a reload.
- **`plugins/dv/scripts/dv_latest_check.py`.** The `stale` line still leads with "Hold every
  dv-dependent action." and now names the same two exceptions right after it. The `not verified`
  lines are unchanged. The module's outcome table says the same.
- **`tooling/evals/test_dv_latest_check.py`.** New checks: a `stale` line leads with the full hold
  and then names both exceptions in order; a `not verified` line names neither; the first step
  of every dv skill names both exceptions; and both modes' reruns leave them unheld. These fail
  at 0.78.0.
- **`README.md`, `plugin.json`, every skill's `metadata.version`, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`** read `0.79.0`.
- **`dv:manager-mode` ("Rerun dv-latest-check") and `dv:director-mode` ("What you do").** The
  rerun before each later dv-dependent action still holds that action on `stale`, and now says
  that what the first step leaves unheld (`dv:handoff` short of its default-branch commit and
  push, and the line to a verified Director) still goes ahead, so a Manager's or Director's
  rerun does not undo the exception.
- **`README.md`** describes the two `stale` exceptions beside the hold.

Not changed: the `patch-behind` and `own-release` results (dv 0.77.0).

Numbering: 0.79.0 is the next minor after 0.78.0, the highest dv version on main. Minor, not
patch, because this changes the hold gate every dv skill runs before it acts.
