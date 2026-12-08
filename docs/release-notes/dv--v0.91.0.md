# dv — v0.91.0

**The Director no longer asks David to close a finished ordinary Manager's chat (VIL-1515).** Once
the checks in `dv:director-mode`'s "End a finished worktree session" pass, the Director holds the
worktree instead: it keeps it, asks no one to close a tab, sends the session nothing, and records
the hold as an `OWED hold` line in its state log, so a restarted Director picks it up. While any
hold is unsettled, it rechecks every hold at the start of each of its turns and at each seam,
quietly while the chat is alive. At the first recheck after the chat has ended (Orca's idle stop
or any other end) it runs the existing after-close checks and removes the worktree as before.
Nothing wakes the Director when Orca stops a chat, so the removal waits for the Director's next
turn.

Why: David asked for routine tab-close requests to stop. The global policy's exception for removing
a live finished Manager's worktree needs Orca to keep the checkout still through removal and to
keep a late message from starting work (its step 5). A probe on hal (Orca 1.4.287, 2026-12-06)
found neither: no Orca command holds a chat, and a message sent while Orca stops a chat, or after,
starts it again. The live-removal path moved to VIL-1518; this release ships only the hold.

- **`dv:director-mode`, "End a finished worktree session".** "Before asking me to close it",
  "Asking me to close it" and "After I close it" become "Before holding it", "Holding it" and
  "After the chat ends". The identity, wrapper, transcript, process and Git checks are unchanged.
  The highlight that asked David to close the chat is replaced by the `OWED hold` line (worktree
  path, session, wrapper and `claude` pids with each one's start time, note, and the failing
  check) and the rechecks. A new block, "The hold recheck", counts a pid as running only when
  `ps` lists it with the recorded start time (both read with `LC_ALL=C TZ=UTC0`), so a reused pid
  can't keep a hold forever; a start
  time it can't read, or a `ps` that fails, gives `CANNOT RUN`. The hold is settled when the
  worktree is removed or the session works again. A `CANNOT RUN`, or a check after the chat ends
  that keeps the worktree, is told to David once, and the hold stays for the next recheck. A held
  worktree goes through "After the chat ends" before the ordinary ended-session cleanup.
- **`dv:director-mode`, elsewhere.** Every line that sent an ordinary session to David's close now
  points to the hold: the roles, the 2b and 2c starts, a 2a start whose setup wrote no record,
  "Take closeout notes", the supervised fallbacks (a refused or retained release, and a session
  that worked again after `worker_done`), check 4's wording and "Merge and clean up". The release
  block's two fallback results (`no supervised record` and `retained`) now say the chat takes the
  ordinary path instead of asking David to close it; the release itself is unchanged. When a check
  fails, the Director still says which and why, and now says the worktree stays until the session
  has ended, not that the session is open for David to close. Before it announces itself, the
  Director reads the newest state log and `HANDOFF.md` for unsettled holds and leaves those
  sessions out; when the state logs can't be listed, the log can't be read, or a `HANDOFF.md` not
  shown older than the log can't be read, it announces to no worktree session and says why. The
  Head's answer to a held session's handed-over item goes on the ticket instead of to the session.
  Terminal sessions still take David's close.
- **`dv:manager-mode`** ("A supervised session") and **`dv:closeout`** (case 4's note on the
  Director's check) no longer say the Director asks David to close the chat.
- **Outside the plugin.** `tooling/evals/test_director_block_inputs.py` now also checks that the
  hold recheck block takes its four inputs byte for byte, under bash and zsh.

Numbering: 0.91.0 is the next minor after 0.90.0, the higher of main's plugin.json version and the highest dv release or tag.
