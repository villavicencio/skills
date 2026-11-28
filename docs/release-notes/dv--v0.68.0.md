# dv — v0.68.0

Minor release. Wording only. `dv:manager-mode`'s "How to write a brief" has a new bullet, "Stop
only what it owns". It tells a hired engineer how to stop its own background work on a shared
host: stop a background task or shell with the harness's own stop (TaskStop in Claude Code), by
the task id the harness returned; stop a subprocess only through a live handle it still holds
for it (a kept child handle, not a bare PID), or, right before stopping, after checking that the
PID still names the process it started (its start time and command match what it recorded at
start; the same user is not enough on a shared host), since a PID alone is not proof and the OS
can reuse the number after the process exits; never stop a process by name or pattern,
with `pkill`, `killall` or any other tool; and when it cannot show that it owns a process, leave
it running and report it. The other fifteen skills have no changes; their version moves to
`0.68.0` only because the suite is released as one plugin.

Numbering: 0.68.0 follows 0.61.0. The jump is deliberate; versions are assigned in merge order.

Why: on 2026-11-28 an engineer on hal, a shared host where parallel worktree sessions run the
same tests as the same OS user, stopped its own stale test with a machine-wide process-name
match, which can also stop a sibling session's run. The existing "No shell left behind" bullet
said to stop background shells but not how.

## Changed

- **`dv:manager-mode`, "How to write a brief".** One new bullet, "Stop only what it owns", after
  "No shell left behind", with the rules above, including that a PID alone is not proof
  of ownership (the OS can reuse a PID after its process exits). The clause "the same user is not
  enough on a shared host" is deliberate: on hal every session is the same OS user, so being that
  user does not show a process is the engineer's own.
- **README.** The plugin table reads `0.68.0`.

## Checked

Two background tasks ran side by side on hal. Stopping one with TaskStop by its own task id ended
only that task; the other ran its full 90 seconds and exited 0.

## Not in this release

- Any change to other skills' text.
