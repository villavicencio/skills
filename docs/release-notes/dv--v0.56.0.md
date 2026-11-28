# dv — v0.56.0

Minor release. An open decision that `dv:manager-mode` writes on a ticket now has a form, and a
closing form: a separate `Closed` comment that says who settled the decision, the answer, the
date, and the action carried out and how it was verified. `dv:closeout` leaves an open decision
with a closing record that counts out of its note's WAITING ON, and so out of REPLY NEEDED. The
other skills have no behaviour changes apart from two cross-references in `dv:director-mode`;
their version moves to `0.56.0` only because the suite is released as one plugin.

Numbering: 0.56.0 follows 0.55.2 (skills PR 140, merged); open skills PR 136 also claims 0.56.0, so whichever merges second takes the next free version.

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
    decision. A held question moved to its own ticket keeps the key it was asked under, and the
    form's `VIL-N` and `Qk` are always the original key's. A second open decision for a key
    already on the ticket is not posted.
  - It closes only by a separate comment on the open decision's own ticket, never an edit of it:
    `Closed, VIL-N, Qk: <the action carried out>. Verified: <the check and its result>. Key: …
    Settled by: … Answer: … Date: … Posted by: …`. It starts the way `dv:director-mode`'s
    `Closed` reply for a closeout item does, and when the question is also a closeout item under
    the same key, one record closes both (posted under the item's pickup note too when that note
    is on another ticket).
  - It is posted only when someone authorized settled the decision (the verified Director with an
    answer that counts, David's own explicit yes verified in its original source, the session's
    own call on a decision of a kind the skill makes its own, or a way forward that needs no
    one's yes and settled it) and the action was carried out and verified in the system it
    changed. With a Head, an item under `dv:director-mode`'s "What no default decides"
    (`Reversible: no`, `CEO's 1%: yes`, or a `Reserved:` other than none) settles only as that
    bullet says. A yes of David's is linked by its source: his own ticket comment, or his message
    in a chat by its id; a copy of his words in someone else's comment is never the source. The Head's advice (advisory until VIL-1193 ships), a timeout, a send, an
    acknowledgement and a `Forwarded to the Head` never settle it.
  - Whoever holds the question when it settles posts it: the session, a later session after a
    handoff, or, once the session has ended, the Director for a decision it settled or whose
    action it carried out and verified. Each closer posts its own comment, so
    the session that wrote the open decision need not be its closer, and no one edits another
    session's record.
  - The lines that write an open decision ("Unanswered at the end", "With no Director that can be
    verified", "On 'held for David'") and the `worker_done` conditions in "A supervised session"
    now point to it: the decision waits until its closing record counts.
- **`dv:closeout`, Step 3, new paragraph "Open decisions on the ticket".** Before WAITING ON is
  written, closeout reads the comments of the ticket and of each other ticket this session or an
  earlier one on the ticket wrote an open decision on. An open decision whose closing record
  counts is left out of WAITING ON and REPLY NEEDED; every other one is listed (with a Head, as an
  item that keeps its key). A closing record counts only when it is in the form, on the open
  decision's own ticket, outside every excerpt, with the exact original key; its `Settled by:` is
  one the form allows for that decision, judged against the open decision's own fields (a yes of
  David's counts only in his own ticket comment or his message in a chat closeout can read
  itself); and, where closeout can run its `Verified:`
  check now, the action still stands (the result it names or a later one reached in the normal
  course, such as In Review now Done; not undone); and no other closing record for the key names
  another answer. A settlement by the Director, `own call` or `way forward` counts only in a
  record this session posted itself (its written state holds the comment id, the text and the
  answer it rests on, and the text on the ticket still matches); a yes of David's counts in any
  record once closeout verifies it in his own source. Any other closing record leaves the
  decision listed with that record's link, for the Director to check. A read that fails keeps
  every known open decision listed and adds the line `Open decisions on <ticket id>: not read
  (…)`, so WAITING ON is never `none` while they are unread.
- **`dv:closeout`, "With a Head".** An item that is also an open decision keeps its key and closes
  only by a closing record that counts; a `Closed` reply not in that form, or a close in the
  reply alone, leaves it open.
- **`dv:director-mode`, "A closeout item" and "Take closeout notes".** For an item that is also an
  open decision, the Director's `Closed` reply is `dv:manager-mode`'s closing record, on the open
  decision's own ticket; and with or without a Head, an open decision the Director settles, or
  whose action it carries out and verifies, after its session has ended gets that record from
  it. Without these lines, the Director's short `Closed` reply would close the closeout item but
  not the open decision, a later closeout note would list it again, and with no Head nothing
  would tell the Director to close one.
- **`README.md`.** The plugin table names dv `0.56.0`.
- **`dv:director-mode`, `scripts/head_wait.py`.** `VERSION` moves to `0.56.0` with plugin.json, as
  `tooling/evals/test_head_wait.py` checks.

## Not in this release

- Verifiable Head decisions (VIL-1193): his advice still closes nothing.
- A Director that stays silent (VIL-1198) and a Director sweep of closeout notes (VIL-1241).
- A `superseded` close for an open decision: `dv:director-mode`'s `superseded by Qm` form stays
  for closeout items that are not open decisions.
- Proof of who sent an answer: a ticket comment can't show it, so a closing record that rests on
  the Director's answer, an own call or a way forward counts only for the session that posted it.
  A record the Director or a later session posts leaves the decision listed in another session's
  closeout note until the Director checks it.
- A way out of two closing records that disagree: they keep the decision open, and nothing in
  these skills resolves it.
- A yes of David's whose source a later reader can't read (a chat that isn't its own) keeps the
  decision open for that reader. The closer links his own ticket comment wherever there is one;
  with no Head, it may ask him to put his yes on the ticket.

## Checked

Not yet tested live: the scratch-ticket test (a question answered and acted on, closed on the
ticket, and a closeout note whose WAITING ON reads `none`) is one of VIL-1242's Done means and
did not run before this PR opened.
