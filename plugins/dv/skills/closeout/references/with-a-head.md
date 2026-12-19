## With a Head

This section applies only when this project names a department Head: a `Head:` line with a
`bot:` address in its `AGENTS.md` or `CLAUDE.md`, as `dv:director-mode`'s "The Head and the
CEO's 1%" defines it. With none, skip it. With a Head, every question these skills would put to
me goes to him, so closeout asks me nothing, in a dialog or in chat. It uses that section's
forms: the pickup note and the record ("A record on the ticket for each Qk"), the mail ("Forward"),
the approval ("An approval travels in its own field") and "What no default decides". Of its open
items, only the CEO's 1% reach me, and only through him. His answers to this session's own
mail are advice: that mail goes under a hop key `Hk`, which the receipt check refuses, so none of
them settles an item or counts as my yes (`dv:director-mode`, "A verified Head receipt"). A receipt
a session verified earlier, for an item's original key, settles a Head-only item only through a
closing record that counts (Step 3, "Open decisions on the ticket").

**What changes in the steps:**

- Losing what Step 2 lists under "safe once you accept losing" is not asked of me (Step 5).
  Accepting it is one of the CEO's 1% (deleting my data): an open item that settles only on my
  own yes, verified ("The losses", below), unless a standing yes of mine covers every listed
  loss (Step 2, "A standing yes for the losses"), its pairing proven by the pairing check before
  Step 4 (the skill) and the note not failed by Step 3's pairing check.
  That yes is then my answer: there is no losses
  item, Step 4's gate lets it run, and a case 1 note quotes it (case 2 when the archive is not
  confirmed; Step 3, "The note follows Step 4").
- What the reply's **Needs you:** would hold (decisions waiting on me, and anything still owed
  on the ticket) goes under WAITING ON as open items instead, a ticket-state mismatch included
  (Step 1, "The ticket beside its PRs"). Needs you keeps only what no message can grant (a
  permission prompt, a harness approval, a barrier set for me) and what only my hands can do.
- No removal question is asked, whether or not a Director has the note ("Offer the removal"). When
  the removal is cleared, the reply still names the removal command (Step 5) and says the worktree
  stays until a Director removes it (after this session ends, or, in a project with the
  `Finished Manager removal: remove now` line, with this session still in it), or I run that
  command, which ends this session, so an item not yet delivered then gets no mail. With no Director verified, nothing
  else removes it.
- The note goes only by the chat path ("Delivery", below), so neither terminal bullet runs, and
  no question about which terminal is asked.

**Open items** are the decisions under WAITING ON and the REPLY NEEDED question. In the note,
the heading reads `WAITING ON <the Head's name>`, the REPLY NEEDED question is listed there too,
and the REPLY NEEDED line names its Qk (`REPLY NEEDED: yes: Qk`). Each item is one entry in the
fields of `dv:manager-mode`'s question message: `Qk: <the item>. Key: <its original key>.
Re-sent: <yes or no>. Handed over: <yes or no> ("Handed over"). PR: <its link, or none>. Options: <numbered>. Recommended: <the option>,
because <why>. Reversible: <yes or no, and how>.`, with `CEO's 1%: yes` on one of the five, and `Mail: <each send's hop key, route and result>` (the route is `new` or the reused chat's id) once this session has mailed it ("Mail to him"). The
message's `Sent:`, guard and reply lines are left out: the note's time is in its saved copy's
name, and its message's last line ("Delivery") asks for the reply. With no ticket, every key and
line form in this section that names `VIL-N` takes the branch in its place, apart from the mail's
subject ("Mail to him").

- An item that already has a key keeps it: a question asked earlier on this ticket that is
  still open (`dv:manager-mode`, "With a Head"), by this session or by one before it, such as an
  open decision on the ticket with no closing record that counts (Step 3, "Open decisions on the
  ticket").
- A new item takes the next Qk this session has not used: above every Qk in its written state, in
  the ticket's records under its session ID and in the note. Its original key is `VIL-N/<session
  ID>/Qk` (`dv:director-mode`, "A record on the ticket for each Qk"), and every later copy of the
  note keeps it.
- `Re-sent:` is yes for an item already sent, as a question or in a copy of the note, to a
  Director (a send that failed included) or to him, as `dv:manager-mode` marks a question.

**Silent Director** (Skills only). Keep each such open question in WAITING ON with its
original key, route and result from the asking session. This exception overrides the
automatic mail and retry instructions below for that item only. Neither you nor the Director
re-mails it, even after a missed acknowledgement. Reconcile the full key with the existing
Head record and use its fallback pickup for any uncertainty. A record or earlier question
mail alone gives no closeout credit. Keep it open and `Handed over: no` until its closing
record counts. The original asker still processes receipt replies and any permitted receipt
re-ask under `dv:manager-mode`'s "On `Ask the Head`", separately from closeout mail.

**Delivered.** Each item is this session's until one of two things delivers it, each read back:
the verified Director's acknowledgement takes it ("The acknowledgement"), or this session's own
mail to him ("Mail to him"), under a hop key of its own, returns a message id with no error.
Nothing else delivers an item: no record or pickup note on the ticket, no mention, and no mail
another session sent. A delivered item stays open until it closes ("The ticket log").

**The ticket log.** The ticket's comments are a log, kept for people and for his pickup: no
delivery waits on one, and none stops a send. After Step 3 saves each copy of the note, before any
probe or send of it, read the ticket's comments (`list_comments`). For each item the copy lists
that has no pickup note posted by this session, post one (its form is in "A record on the ticket
for each Qk"), with the reason `it is a closeout item; any mail of it has its own record` and
`Resumes: this session while it runs, then the Director that takes the note`, and read the
comments back to see it there. Its mention wakes him through Orca's Linear trigger, so he can pick
the item up if this session ends before anything delivers it. A read or a post that fails or
doesn't read back is tried again in a later turn; the note still goes meanwhile, and until the
pickup note reads back, the reply says so and the item is not handed over. With no ticket there is
no log.

An item stays open until a `Closed` reply under its pickup note closes it (`dv:director-mode`, "A
closeout item"): a send, an acknowledgement, an answer, a receipt or advice closes nothing by itself. An item that is
also an open decision on the ticket closes only by a closing record that counts (Step 3, "Open
decisions on the ticket"), on the open decision's own ticket, and posted under its pickup note
too when that note is on another ticket; a `Closed` reply not in that form leaves it open. While this
session runs, it closes its items: only after the action an item calls for has been carried out,
by it or by the Director, and it has verified the result in the system that action changed, such
as the ticket's state read back with `get_issue`, or for the losses Step 4's success line. Before
each later copy, check again any action an answer called for. Until it closes, every copy of the
note lists it; a `Closed` reply that can't be posted or doesn't read back is posted in a later
turn, and until then the item stays open. An item with no pickup note closes by a `Closed` comment
on the ticket, or, when none can be posted, in the reply, with what was done and the check; an
item that is also an open decision stays open until its closing record reads back. Once
this session has ended, its open items are the Director's to resume (`dv:director-mode`, "Take
closeout notes"). When an item closes, write the note again (Step 3) and send that copy as
"Delivery" says, so the Director's check on the note reads the new WAITING ON.

**Delivery.** The note goes only to a Director its probe verified: the chat path in "Deliver the
note" (the "None" case, steps 1 to 5), as for a supervised session, even with exactly one
qualifying terminal. In the note's message (step 5), the last line reads instead:

```
Reply with "Closeout note received, <ticket id, or the branch>: <note path>", then one line only for each Qk under WAITING ON that you decided or forwarded to the Head by your own mail, and one Confirmed line for each open decision whose closing record you confirm (two that share a Qk get one each), as dv:director-mode's "Take closeout notes" says.
```

A later copy is a new note, not a resend: it goes the same way, to the Director already
verified, and a send that fails is handled as step 5 says.

**The acknowledgement.** Once the note's send succeeds, start the background timer step 2 uses
and wait up to 10 minutes from the send. The acknowledgement is a message whose `from-name` is
the Director's, as step 3 checks the probe's answer, and whose first line is `Closeout note
received, <ticket id, or the branch>: <the path on the sent message's Saved at: line>`, compared
as text. Any other reply is not one, and the wait goes on. The sender check (the `from-name` and
the address are the verified Director's) applies to the whole acknowledgement. It takes an item
when a line for it is one of these (an `Answer` or `Forwarded to the Head` line names the item by
its Qk, a `Confirmed` line by its closing record's link):

- `Answer, VIL-N, Qk: <option>`, when that line passes `dv:manager-mode`'s "What counts as the
  answer" checks other than the one that the reply starts with `Answer`: it names one of that
  item's options, and the decision is one the Director may make, with the same carve-outs,
  `dv:manager-mode`'s recommended-option check among them (on a question that is not a fix round,
  a decline, a merge, a delete or cutting scope, it names the item's `Recommended:` option). With
  no ticket, the branch takes the place of `VIL-N`.
  Carry out what it calls for when that is this session's to do; the item stays open until that is
  verified.
- `Forwarded to the Head, VIL-N, Qk: <the way forward>`, except in a note with no ticket. The
  Director sends it only once its own mail of the item has read back (`dv:director-mode`, "A
  closeout item"). Take the way forward.
- `Confirmed, VIL-N, Qk: <a closing record's link>`, for an open decision this copy lists with
  that record's link, when it confirms that record and your rerun of the record's `Verified:`
  check shows the action still standing (Step 3, "A record the Director confirms"); otherwise it
  takes nothing, and the item is mailed like any other the acknowledgement doesn't take. Post
  your own closing record on it; the item stays open until that record reads back.

A line whose Qk fits more than one item the copy lists takes none of them, except a `Confirmed`
line, which goes by the record its link names: that record's `Key:` is one item's whole key, so
two items that share a Qk can each be taken by a `Confirmed` line of its own.

An acknowledgement leaves out the line of an item the Director neither decided, delivered by its
own mail nor confirmed; it is still a valid acknowledgement, and this session then mails that item to the
Head, as the next paragraph says.

When the acknowledgement arrives, stop the timer and report "note sent and acknowledged", quoting
it; that is the outcome "note sent and replied". Each item not yet delivered that it doesn't take
goes to him by mail ("Mail to him") at once, and every such item does when the timer ends with no
acknowledgement, so the wait for a later copy covers only items not yet delivered. An
acknowledgement that comes after its timer ended still takes its items, and no mail already sent
is undone.

**Handed over.** An item's entry reads `Handed over: yes` only when all three of these read back
as the copy is written: an acknowledgement from the Director took it with `Forwarded to the
Head` (an `Answer` or a `Confirmed` line leaves an action to carry out, and this session's own
mail gives the item to no Director, so none of them counts); `list_comments` on its ticket shows its pickup note; and nothing more is owed by this session (it is not the losses item, which needs Step 4; the way forward its `Forwarded` line names asks nothing of this session that is still undone; and no answer that counts, and no reply from him under its records or by mail, calls for an action of this session's still undone). Every other entry reads `Handed over: no`,
and so does every item with no ticket; a read that fails or can't be done gives
no. A handed-over item stays open, and every copy still lists it, but it no longer holds this
session: the Director's check on the note, and `dv:manager-mode`'s `worker_done`, let it pass
once they read the same three facts back themselves (`dv:director-mode`, "End a finished
worktree session", check 1); any other item still holds it. Every copy works each value out afresh. When an acknowledgement, an answer, his reply or a read of its pickup note changes an item's `Handed over:` value, write the note again (Step 3) and send that copy ("Delivery"); a later acknowledgement that changes no value needs no new copy.

**Mail to him.** Delivery fails for every item when the note can't reach a verified Director (the
outcomes "not sent" and "answered but not verified" in "Deliver the note", the probe's timer
ending with none verified, a second note send that failed, or Codex, where the chat path can't
run). It fails for one item when no acknowledgement takes it within the 10 minutes. Then send him
each item not yet delivered, by agent mail, one message per item, with this command, run with the
CLI path the block in "Optional: Orca delivery and removal" printed in place of `<orca CLI>` (if
it printed none, the send can't run and counts as one that returned an error):
`"<orca CLI>" orchestration send --to "<his bot: address>" --chat new --type question --subject "<VIL-N> <Qk>: closeout item" --body-file "<a file outside the repo>" --json`.
When the `Head:` line has `chat reuse: on` and the item has a ticket, `--chat new` becomes
`--chat <id>` when `dv:director-mode`'s "Reuse a settled chat" finds a settled chat for that
ticket; pick the route as it says just before each send, run its `orca` commands with the same CLI
path, and treat a check that can't run as a failed one (`--chat new`). Step 2 there keeps every
send of an item off each chat an earlier mail of the item is known to have gone to: the item's
`Mail:` routes in this session's saved copies and the routes on any record for the item's
original, the Director's included, each route matched only as the exact chat id. The subject holds none of the item's text: only the ticket id, the item's Qk and the words
`closeout item`. Before the send, check that the whole ticket id is ASCII letters, one hyphen and
ASCII digits, in that order, and the whole Qk is `Q` followed only by ASCII digits, with nothing
else in either. With no ticket, or when either check fails, the subject is `closeout item`.
The body is the item as "Forward" gives it, its keys on the first line, the CEO's 1% marked, an
`Approved by:` field asked for where an approval is needed, quotes in excerpts, and it asks him to
reply `Answer from the Head, VIL-N, Qk: <option>`. Each send takes a hop key of this session's own
that no send has used: `VIL-N/<session ID>/Hk`, where `<session ID>` is the one `dv:director-mode`
defines ("A record on the ticket for each Qk"), with k above every k this session has sent under
(the `Mail:` lines of its saved copies, and this turn's sends), even for an item whose key is this
session's, rather than its original key, which an earlier send may have used. Only the session
whose ID is in a hop key mails under it, so two sessions never mail under one key. Nothing on the
ticket is claimed first and no record there stops a send: steps 1 to 4 of "A record on the ticket
for each Qk" don't apply. So he can get one item more than once, each time under its own key (an
earlier send of the question, a Director's forward, this session's own): each is advice (these mails go under a hop key `Hk`, which the receipt check
refuses), the keys show it, and a second one changes nothing ("The limit" there).

A send whose result shows a message id and no error delivers the item. One that returns an error,
or whose result can't be read, doesn't: unless something delivers the item first, send it once
more in a later turn, under a new hop key (start the background timer step 2 uses, so that one
comes), and after a second such send mail it no more; it stays this session's, undelivered. Each
send's hop key and result go on the item's entry in the next saved copy (`Mail:`), which is what
this session reads before it sends. After each send, post its record on the ticket, when there is
one, in the form "A record on the ticket for each Qk" gives, under its hop key, at `sent` with the
message id, or else at `failed` or `unclear` with the error and, as the form says, his mention: a
log of the send, posted again in a later turn if the post fails. With `chat reuse: on`, the record
names the send's route on its `Chat:` line, and this session fills its `Answered in:` line when his
answer to that send arrives ("Reuse a settled chat", step 4). No question card opens, and I
click nothing. Then write the note again (Step 3), so the newest copy marks those items `Re-sent:
yes`, and report "items mailed to the Head", with each item's message id, or that its send failed
and whether it goes once more.

**His answers** come by mail to this session (`orca orchestration check --json`), as a reply
under a record, or relayed by the Director (`Answer from the Head`). Each is advice ("His
answer" there), never a receipt: this session's mail goes under a hop key `Hk`, which the receipt
check refuses. Take its option only for a decision this session's own rules already give it
(`dv:manager-mode`, "'Ask David' becomes this"). Every other item stays open on its way forward,
and an item under "What no default decides" settles only as that bullet says (a Head-only one, by
a verified receipt that a closing record carries, as Step 3 says; a choice that can't be undone or a safety-boundary decline also by my own verified yes).

**The losses.** When a standing yes of mine covers every listed loss (Step 2, "A standing yes
for the losses"), its pairing proven by the pairing check before Step 4 (the skill) and the note
not failed by Step 3's pairing check, there is no losses item: that yes is my answer, Step 4's gate lets it run, and a
case 1 note quotes it (Step 3). A losses item already open for those losses closes, while that standing yes covers them, once Step 4's last line is one of its two
success lines. Otherwise the item reads `Accept losing <the losses word for word as Step 2's
verdict lists them (Step 3, "The losses on the Worktree line"): each build-output line whole, as
Step 1 printed it, per-kind counts, fingerprint and kinds hash included, and the reflog-only
commits with their count, list id and list>?`, with the options `1. Accept losing them` and `2. Keep them`, this session's
recommendation, `Reversible: no`, `CEO's 1%: yes` and a request for an `Approved by:` field. Its
way forward is option 2: Step 4 doesn't run, and no removal command is named. It settles only on
my own yes to that exact list, which this session verifies itself as "An approval travels in its
own field" says: my ticket comment (its Linear author my own account), or my message in a chat
this session can read, this one included. Neither his answer nor a quoted yes is mine; the field
only points to the evidence. A verified yes stands in for my answer to Step 5's question
wherever a step waits on it (Step 4's gate, Step 3's case 3). Then recheck (Step 5, "Recheck in
every later turn"): only if every line matches the item word for word, run Step 4, write the
note again (Step 3), and close the item once Step 4's last line is one of its two success lines. A
recheck that differs voids that yes: close the item as superseded, and list any losses the new
verdict names as a new item. The Director's check on the note accepts only a standing yes for
losses (`dv:director-mode`, "End a finished worktree session", check 1), so after a yes verified
this way the removal stays mine, and the reply names the command.

**The reply.** In Step 5's reply, item 3 names the delivery outcome: one of those in "Deliver
the note", or note sent and waiting for the acknowledgement (until when), note sent and
acknowledged, or items mailed to the Head. It lists each open item by Qk, with where it is
(handed over or not; taken by the Director, mailed with its message id, a send that failed and
whether it goes once more, or not delivered and why) and whether its pickup note is on the
ticket.

Known limits: an item nothing has delivered when this session ends gets no mail; its pickup note,
if it landed, lets him pick it up, and the note's saved copies keep it. An item that only this
session's mail delivered, or that nothing delivered, is never handed over, so it keeps this
session from being closed or released through the Director's checks until it closes or an
acknowledgement takes it (with his answers to its mail advice only, that can be long). He can get one item more
than once (its pickup note, an earlier send of the question, a Director's forward, this session's
sends), each time as advice. A session that stops after a send but before the next saved copy
loses that send's result, so a later run can mail the item again, even under the same key. Two
earlier items that share a Qk (from two earlier sessions) are taken by no `Answer` or `Forwarded
to the Head` line, so unless a `Confirmed` line takes one by its record's link, they are mailed
and never handed over. Not yet tested live.

Use [Step 3](parent-note.md) for the note format and [Step 5](reply.md) for the final reply and removal gates.
