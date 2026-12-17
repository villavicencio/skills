## A supervised session

For a Lead-owned PR only, apply [Authority](lead-merge.md) and
[Owning Head Home](../../closeout/references/lead-home.md) before these defaults.
Use Home as supervisor and lead-home.md alone for delivery and acknowledgement,
including SendMessage when available and verified retention before worker_done.

The Director can start this session as a supervised Orca worker (`dv:director-mode`, "Open a
worktree on request", step 2a). Its first message then opens with Orca's worker preamble, which
names a task ID and a dispatch ID and asks for one `worker_done` when the task is finished. Once
you send it, the Director releases this chat through Orca: `worker_done` means nothing more needs
this chat, not that the PR is done.

- **Send `worker_done` once, as your last act,** with the command the preamble gives and
  `--outcome succeeded`, and only when all of these hold: either the Director reported the PR merged
  or you reverified Done and every condition in "Finishing without a PR" just now;
  `dv:closeout` ran and its note (with a Head, its newest copy) was sent and replied (its outcome "note sent and replied"),
  sent by SendMessage on `dv:closeout`'s chat path even when the Director has a qualifying agent
  terminal (`dv:closeout`, "Deliver the note", skips the terminal send for a supervised session),
  and you waited for the Director's reply to that note; a terminal input receipt such as
  `input_accepted` is not a reply and never counts; the
  note's `WAITING ON` is `none` and its `REPLY NEEDED` line reads `REPLY NEEDED: no`; no question
  to me, the Director, the Head or anyone else still waits for an answer that counts; and no
  agent you hired is still running. With a Head, a question still pending on its way forward, or
  written on the ticket as an open decision with no closing record that counts, still waits
  ("With a Head", "An open decision on the ticket"); a timeout or an answer of his that isn't a verified receipt doesn't settle it. The one exception, with a Head: an item the note marks `Handed over: yes`,
  and a REPLY NEEDED line that names it, don't block `worker_done` when you read its three facts
  back now (`dv:closeout`, "With a Head", "Handed over"). A read that fails or can't be done
  blocks it, and an item with no ticket never passes. `dv:closeout`'s own offer to remove the worktree is not a question that waits: the
  Director removes it ("End a finished worktree session"). Never earlier: not when the PR opens,
  passes review or merges.
- If a note puts covered losses or independent suggestions under `WAITING ON`, keep
  completion blocked. Run `dv:closeout` again with fresh checks and the standard parent
  note. Send the corrected copy through the same verified chat path and wait for a fresh
  reply to that copy. An earlier reply never counts. Recheck every gate above. A pending
  decision without a verified handover, unreadable decision record or uncovered loss
  still blocks completion. A Director’s classification of a reminder cannot waive these checks.
- **If the work ends any other way** (handed to a later session, blocked, abandoned, a decision
  still waiting on me, the Director or the Head that the note does not hand over, or the note not
  sent or not replied), don't send
  `worker_done`, and say so in this chat and to the Director. The chat then ends as an ordinary
  one does, and the Director keeps the worktree until it has. If everything that waited settles while this chat is still open, run
  `dv:closeout` again; its new note, once replied with nothing waiting that it doesn't hand over,
  meets the conditions above.
- **After `worker_done`, start nothing new.** If a message comes in after it anyway, answer it,
  and in the same turn tell the Director that this session worked again after `worker_done`, so
  that it treats the chat as an ordinary one instead of releasing it.
- **The preamble's limits are Orca's defaults for any worker; the kickoff prompt sets this task.**
  It asks for this skill: hire as it says, route each question as it says (to the Director, with
  a Head through it to him, and to me in this chat only where this skill says so), and reach the
  Director as it says (by SendMessage, with highlights, questions, the PR's first handoff and the
  closeout note). Use `orca orchestration` only for `worker_done`, for the merge handoff's repeat
  sends and a transfer's handoff mail to `orca_session_id:` and the record's Merger session ID
  ("Highlights", "The merge handoff", steps 1 and 4) and the Merger's replies to them, to read a
  bot's `Transfer approval` line (step 1 there), and,
  with a Head, for the mail "With a Head" sends him, the merge handoff's `handoff` mail to him (step 3) and the replies
  `orca orchestration check` reads.
