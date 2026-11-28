# dv — v0.63.2

Minor release. An open decision that `dv:manager-mode` writes on a ticket now has a form, and a
closing form: a separate `Closed` comment that says who settled the decision, the answer, the
date, and the action carried out and how it was verified. `dv:closeout` leaves an open decision
with a closing record that counts out of its note's WAITING ON, and so out of REPLY NEEDED.
`dv:director-mode` posts that record for a decision it settles after the session has ended, and
confirms a closing record to a later session with a `Confirmed` line, so that session can close
the decision too. The other skills have no behaviour changes; their version moves to `0.63.2`
only because the suite is released as one plugin.

Numbering: 0.63.2 follows 0.63.1 (skills PR 143, merged), which follows 0.63.0 (skills PR 144, merged); the Director assigned 0.63.2 to this PR.

Why: nothing said how an open decision on a ticket is closed once the question is settled, so an
answered and acted-on question kept WAITING ON open, and the Director's check 1 under "End a
finished worktree session" failed on it. Seen in the VIL-1191 closeout note (skills PR 125),
2026-11-27. VIL-1242.

## Changed

- **`dv:manager-mode`, new bullet "An open decision on the ticket"** (in "Questions go to the
  Director first", after "With a Head").
  - The open decision is one Linear comment, `Open decision, VIL-N, Qk. Key: <original key>.
    Posted by: <session ID>. Question: … Options: … Recommended: … Reversible: … Reserved: … Way forward: …`,
    with `CEO's 1%: yes` on one of the five. Its key is the question's original key,
    `VIL-N/<session ID>/Qk`; with no Head, a question gets that key when it becomes an open
    decision. With a Head, `Reserved:` names the item of `dv:director-mode`'s "What no default
    decides" it falls under, and for a choice a written rule reserves for someone's explicit yes,
    that rule and that person. A held question moved to its own ticket keeps the key it was asked
    under, and the form's `VIL-N` and `Qk` are always the original key's. A second open decision
    for a key already on the ticket is not posted.
  - It closes only by a separate comment on the open decision's own ticket, never an edit of it:
    `Closed, VIL-N, Qk: <the action carried out>. Verified: <the check and its result>. Key: …
    Settled by: … Answer: … Date: … Posted by: …`. It starts the way `dv:director-mode`'s
    `Closed` reply for a closeout item does, and when the question is also a closeout item under
    the same key, one record closes both (posted under the item's pickup note too when that note
    is on another ticket).
  - It is posted only when someone authorized settled the decision and the action was carried
    out and verified in the system it changed. The authorized settlers are: the verified Director
    with an answer that counts, or with its `Confirmed` line for another closer's record of the
    same key, whose action and answer the new record then repeats; David's own explicit yes,
    verified in its original source; with a Head, for a choice a written rule reserves for
    someone else's explicit yes, the yes of the person the open decision's `Reserved:` names,
    verified the same way; the session's own call on a decision of a kind the skill makes its
    own; or a way forward that needs no one's yes and settled it. With a Head, an item under
    `dv:director-mode`'s "What no default decides" (`Reversible: no`, `CEO's 1%: yes`, or a
    `Reserved:` other than none) settles only as that bullet says. A yes is linked by its source:
    that person's own ticket comment, or their message in a chat by its id; a copy of their words
    in someone else's comment is never the source. The Head's advice (advisory until VIL-1193
    ships), a timeout, a send, an acknowledgement and a `Forwarded to the Head` never settle it.
  - Whoever holds the question when it settles posts it: the session, a later session after a
    handoff, or, once the session has ended, the Director for a decision it settled or whose
    action it carried out and verified. Each closer posts its own comment, so the session that
    wrote the open decision need not be its closer, and no one edits another session's record.
  - The lines that write an open decision ("Unanswered at the end", "With no Director that can be
    verified", "On 'held for David'") and the `worker_done` conditions in "A supervised session"
    now point to it: the decision waits until its closing record counts.
- **`dv:closeout`, Step 3, new paragraph "Open decisions on the ticket".** Before WAITING ON is
  written, closeout reads the comments of the ticket and of each other ticket this session or an
  earlier one on the ticket wrote an open decision on. An open decision whose closing record
  counts is left out of WAITING ON and REPLY NEEDED; every other one is listed (with a Head, as an
  item that keeps its key). A closing record counts only when it is in the form, on the open
  decision's own ticket, outside every excerpt, with the exact original key; its `Settled by:` is
  one the form allows for that decision, judged against the open decision's own fields (a yes,
  David's or that of the person `Reserved:` names, counts only in that person's own ticket
  comment or their message in a chat closeout can read itself); and, where closeout can run its
  `Verified:` check now, the action still stands (the result it names or a later one reached in
  the normal course, such as In Review now Done; not undone); and no other closing record for the
  key names another answer. A settlement by the Director, `own call` or `way forward` counts only
  in a record this session posted itself (its written state holds the comment id, the text and
  the answer it rests on, and the text on the ticket still matches); a yes counts in any record
  once closeout verifies it in its source. Any other closing record leaves the decision listed
  with that record's link, for the Director to check. A read that fails keeps every known open
  decision listed and adds the line `Open decisions on <ticket id>: not read (…)`, so WAITING ON
  is never `none` while they are unread.
- **`dv:closeout`, Step 3, new paragraph "A record the Director confirms".** A record another
  session or the Director posted, settled by the Director, `own call` or `way forward`, never
  counts for this session itself, but the verified Director can confirm it: a line
  `Confirmed, VIL-N, Qk: <the record's link>` in its acknowledgement of a copy of the note (with
  no Head, its reply to that copy). On it, the session reruns the record's `Verified:` check,
  posts its own closing record with the confirmed record's action and answer, reads it back, and
  writes and sends a new copy of the note that leaves the decision out (a new note, not a
  resend, with or without a Head). The line confirms only a record that meets every other
  condition for a closing record to count, its `Settled by:` included, so with a Head it confirms
  nothing for an item under "What no default decides". When the session's rerun of the check
  fails, the decision stays listed and the session still sends a new copy saying why; with a
  Head, that line takes nothing, and the item is mailed to the Head as any item no line took. With no Head, the note's message asks for any `Confirmed` line after
  the one-line receipt.
- **`dv:closeout`, "Deliver the note".** With no Head, a copy of the note whose WAITING ON names a
  closing record that doesn't count goes by the chat path (SendMessage), as a supervised
  session's does, even when the parent has exactly one qualifying agent terminal, and so does
  every later copy once one has gone by SendMessage: the Director confirms a record only on a
  note sent by SendMessage, and a copy typed into its terminal or pasted gets no `Confirmed`
  line. While no copy has gone by SendMessage, when that path can't run (Codex) or ends with
  the copy not sent, the terminal bullets route that copy and every later one after all (with no
  qualifying terminal, it stays not sent), except for a supervised session, and the decision
  stays listed.
- **`dv:closeout`, "With a Head".** An item that is also an open decision keeps its key and closes
  only by a closing record that counts; a `Closed` reply not in that form, or a close in the
  reply alone, leaves it open. "The acknowledgement" takes an item on a `Confirmed` line too,
  matched by the record its link names rather than by Qk alone, so two items that share a Qk can
  each be taken by a `Confirmed` line of its own, and the item stays open until the session's own
  closing record reads back; such an item is not handed over. The note's message asks for one
  `Confirmed` line for each open decision whose record the Director confirms, two that share a
  Qk included, and the rule that an acknowledgement leaves out the line of an item the Director
  didn't act on (skills PR 141) counts a confirmed item among those it acted on.
- **`dv:director-mode`, "A closeout item" and "Take closeout notes".**
  - For an item that is also an open decision, the Director's `Closed` reply is
    `dv:manager-mode`'s closing record, on the open decision's own ticket. With or without a Head,
    an open decision the Director settles, or whose action it carries out and verifies, after its
    session has ended gets that record from it, written in its written state. Without these
    lines, the Director's short `Closed` reply would close the closeout item but not the open
    decision, and with no Head nothing would tell the Director to close one.
  - The record doesn't stop a later closeout note from listing the decision. The ended session's
    last note still lists it, which holds nothing back once that session has ended (removal goes
    by the note's Worktree line). A later session's closeout lists it too, with the record's link.
  - New bullet "An open decision listed with a closing record": the Director checks the record
    (closing form, the open decision's own key, its `Verified:` check rerun now, no disagreeing
    record, and a settlement it stands behind: its own answer from its written state, a call it
    may make and makes the same way now, or a way forward that needed no one's yes; with a Head,
    never an item under "What no default decides"). When the record passes and the note came by
    SendMessage, the Director confirms it with `Confirmed, VIL-N, Qk: <the record's link>` in its
    reply to the note (with a Head, its acknowledgement) and brings it to no one; otherwise the
    entry is an item like any other. The reply carries one `Confirmed` line for each open
    decision whose record the Director confirms, even two that share a Qk (two earlier sessions'
    Q1), since the link tells them apart; `Answer` and `Forwarded to the Head` lines stay one per
    Qk.
- **`dv:director-mode`, "End a finished worktree session", check 1.** An open decision the
  Director's reply to a copy confirmed is not reported as failed yet: the session writes a new
  copy without it, and the Director waits up to 10 minutes for that copy and checks it instead.
- **`README.md`.** The plugin table names dv `0.63.2`.
- **`dv:director-mode`, `scripts/head_wait.py`.** `VERSION` moves to `0.63.2` with plugin.json, as
  `tooling/evals/test_head_wait.py` checks.

## Not in this release

- Verifiable Head decisions (VIL-1193): his advice still closes nothing.
- A Director that stays silent (VIL-1198) and a Director sweep of closeout notes (VIL-1241).
- A `superseded` close for an open decision: `dv:director-mode`'s `superseded by Qm` form stays
  for closeout items that are not open decisions.
- Proof of who sent an answer: a ticket comment can't show it, so a closing record that rests on
  the Director's answer, an own call or a way forward counts only for the session that posted it.
  A record the Director or another session posts leaves the decision listed in each later
  session's closeout note until the Director confirms it to that session, which then posts its
  own record. Each later session needs its own confirmation.
- Matching acknowledgement lines by the full original key: `Answer` and `Forwarded to the Head`
  lines still match by Qk alone, so two earlier sessions' items with the same Qk are taken by
  neither. A `Confirmed` line goes by its record's link, so each of them can be confirmed on a
  line of its own.
- A way out of two closing records that disagree: they keep the decision open, and nothing in
  these skills resolves it.
- A yes whose source a later reader can't read (a chat that isn't its own) keeps the decision
  open for that reader. The closer links the person's own ticket comment wherever there is one;
  with no Head, it may ask David to put his yes on the ticket.

## Checked

Not yet tested live: the scratch-ticket test (a question answered and acted on, closed on the
ticket, and a closeout note whose WAITING ON reads `none`) is one of VIL-1242's Done means and
did not run before this PR opened.
