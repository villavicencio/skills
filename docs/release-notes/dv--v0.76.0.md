# dv — v0.76.0

Minor release. A Manager's engineer retro now travels from the Manager through the Director to
the Head of Skills and David, with a message id recorded at each hop. `dv:manager-mode` sends
each retro's lessons to the Director in a message of its own that asks for a one-line reply, and
`dv:director-mode` forwards them as one plain-language readout to the Head's Home chat, where
David reads it, and answers with the forward's message id. The other fourteen skills have no
behaviour changes; their version moves to `0.76.0` only because the suite is released as one
plugin (and the `VERSION` in `owner_start_check.py`, `head_request_check.py` and `head_wait.py`
with it).

Why: until now `dv:manager-mode` sent the Director a "no reply needed" retro highlight and
`dv:director-mode` had no rule for it, so a retro's lessons stopped at the Director and nothing
recorded the later hops. David asked for a short readout each time a retro comes through. MergeWren
raised the same gap on skills PR 155 (a retro receipt that conflicted with the Director's "don't
reply to a highlight"). VIL-1319.

## Changed

- **`dv:director-mode`, new "A Manager's retro"** (after "Relay highlights to me"). On a message
  that starts `Retro, VIL-N, Rk:` the Director:
  - writes one readout (what slowed the work; what changed; the follow-ups and what remains to
    check), information only, adding no fact the message doesn't carry, no instruction and no
    secret value, and leaving out any line that asks for a decision (the Manager sends that as a
    `Question`);
  - first looks on the Manager's ticket for a record with the message's key. The earliest
    counting record controls: when one exists it sends and relays nothing again, so a
    re-sent message never forwards twice, and it replies from that record. Which records count,
    and what each status means, is one list ("The statuses"). With a Head, it posts its own
    record at `sending` before anything is sent and holds, mailing nothing, if it finds an
    earlier counting record than its own (it replies from that record, or to no one while it is
    still at `sending`); a record left at `sending` by an interrupted forward
    is never sent again, and the Head's mention goes on the ticket once (an own record is
    edited to `unclear`, another session's gets one pickup note); a send that succeeded but
    whose update to `sent` failed leaves a `Retro forward id` receipt comment, which counts as
    `sent`; when the claim post fails, nothing is sent to the Head and the readout goes to
    David once;
  - with a Head, sends the readout with
    `orca orchestration send --to "<his address>" --type status --subject "Retro readout, VIL-N, Rk, <8 characters of the Manager's session ID>" --body-file "<file>"`
    (no `--chat`, so it lands in his Home chat; `--type status` because it is information only,
    and `--chat new` takes only a handoff or a question), reads the Home chat back with
    `orca bot chats` right away and once more in its next turn when the first read doesn't show
    it, and updates the record to `sent` with the forward's message id and the delivery state;
  - replies to the Manager with one line naming that id (`Retro forwarded, VIL-N, Rk: <id>.
    Delivery: <read back or not yet read back>.`). The record holds the forward's id, and the
    Manager's message id when the Director's inbox shows one (`not shown` otherwise). The id
    proves the send was accepted for the Home chat, not that David read it;
  - with no Head, relays the lessons to David in its own chat first, then posts one `relayed`
    record as the receipt and replies that the project has no Head. There is no `sending`
    claim and no `held` with no Head; a repeat relays again, which costs David one more message
    and is accepted. If that record can't be posted, the reply says so (`Retro relayed ... the
    ticket record couldn't be posted`);
  - on a forward that fails, can't be read or was interrupted, never sends it again by any route
    (the failed-mail rule of "A record on the ticket for each Qk", step 3): the readout is
    already in the record, which gets the Head's fallback mention, and the reply gives the
    record comment's id (`Retro on ticket, VIL-N, Rk: <comment id>.`);
  - on a retro that arrives after the session's closeout, forwards as usual and leaves the
    receipt on the ticket's record, replying only if the sender is still listed.
- **`dv:director-mode`, "Relay highlights to me".** A message that starts `Retro, VIL-N,` is not a
  highlight, since it asks for a reply, and points to the new section.
- **`dv:manager-mode`, "Collect a retro from every engineer you hire", the retro-to-the-Director
  bullet.** The retro now goes as its own message (`Retro, VIL-N, Rk:` with a key
  `VIL-N/<session ID>/Rk`, `Re-sent:`, what slowed the work, what changed, follow-ups and what
  remains to check, a `Sent:` time and the reply it asks for), not as a "no reply needed"
  highlight. The Manager records its own `msg_id` and, from the Director's reply, the next hop's
  receipt (the forward's id, the ticket comment's id, or "no Head"), and puts each in its report.
  With no reply it starts no new wait: it checks the ticket for the record with its key before it
  closes out or reports, ignores `held` records, takes the receipt from a finished record
  (`sent`, `relayed`, `failed`, `unclear`, or a receipt comment), and sends the message once more with `Re-sent: yes`
  when there is none or only `sending` remains. A repeat never sends the readout to the Head
  twice.
  Held-while-no-Director and Codex behave as for a highlight. The sentence that left the later
  hops "to VIL-1319" is gone.
- **`dv:manager-mode`, "Highlights".** The list of highlight moments no longer includes a
  retro; a new line says a retro is its own message.
- **`README.md`.** The two entries name the retro message and the Director's forward; dv's
  version reads `0.76.0`.

Known limits: that a `--type status` send from the Director's session lands in the Head's Home
chat is inferred from the 2026-12-03 Director announcement, which `orca bot chats` shows there as
`(status)`. The read-back of that chat matches the latest message's sender, type and subject
(`lastAsked`), so a later message can hide a delivered one (`not yet read back`) and it can't
tell two sends with the same sender and subject apart. With a Head, two Directors that post a
record at the same moment are settled by the earliest record; with no Head both relay, which
costs David one more message. VIL-1319's live check after release reads both
ids.

Numbering: 0.76.0 is the next minor after 0.75.0, the highest dv version on main.
