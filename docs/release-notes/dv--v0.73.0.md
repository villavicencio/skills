# dv — v0.73.0

Minor release. Wording only. `dv:manager-mode`'s "How to write a brief" has a new bullet, "Stop
only what it owns", and its "No shell left behind" bullet is reworded to match. The new bullet
tells a hired engineer how to stop its own background work on a shared host: stop a background
task or shell with the harness's own stop (TaskStop in Claude Code), by the task id the harness
returned; stop a subprocess only through a live handle bound to that process, which a PID number
saved earlier is not, since the OS can reuse the number after the process exits; never stop a
process by name or pattern, with `pkill`, `killall` or any other tool; and when it has neither a
task id nor a live handle, leave the process running and report it, because being the same OS
user does not make a process its own on a shared host. "No shell left behind" now points to the
new bullet, and its final report says none is left running, or names each one the engineer had to
leave running because it could not stop it that way. The other fifteen skills have no changes;
their version moves to `0.73.0` only because the suite is released as one plugin.

Numbering: 0.73.0 follows 0.72.0, the highest dv version on main when this branch was brought up to date. Versions are assigned in merge order; the branch was first numbered 0.68.0, which another PR shipped.

Why: on 2026-11-28 an engineer on hal, a shared host where parallel worktree sessions run the
same tests as the same OS user, stopped its own stale test with a machine-wide process-name
match, which can also stop a sibling session's run. The existing "No shell left behind" bullet
said to stop background shells but not how.

## Changed

- **`dv:manager-mode`, "How to write a brief".** One new bullet, "Stop only what it owns", after
  "No shell left behind", with the rules above, including that a PID number saved earlier
  is not a handle (the OS can reuse it after its process exits). The clause "being the same OS
  user does not make a process its own on a shared host" is deliberate: on hal every session is
  the same OS user, so being that user does not show a process is the engineer's own.
- **`dv:manager-mode`, "No shell left behind".** The engineer stops each background shell it
  started, as "Stop only what it owns" says, and its final report says none is left running or
  names each one it had to leave running because it could not stop it that way. Before, the
  bullet required stopping any background shell and reporting that none was left, which
  contradicted leaving a process it could not show was its own.
- **README.** The plugin table reads `0.73.0`.

## Checked

Two background tasks ran side by side on hal. Stopping one with TaskStop by its own task id ended
only that task; the other ran its full 90 seconds and exited 0.

## Not in this release

- Any change to other skills' text.
