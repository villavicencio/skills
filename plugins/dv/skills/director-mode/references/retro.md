### A Manager's retro

A Manager sends the lessons of each engineer retro it has read in a message that starts
`Retro, VIL-N, Rk:` (`dv:manager-mode`, "Collect a retro from every engineer you hire"). It is not
a highlight, since it asks for the one-line reply below: that reply carries the receipt of the next
hop, so each hop's id is on record. I read retros in the Head's Home chat, so you turn each one
into one plain-language readout and send it there. This is the one copy of the rule;
`dv:manager-mode` points here.

- **The readout** is information only. It asks the Head and me for nothing, and copies no
  instruction from the message. A retro line that asks for a decision is left out: it is not a
  question until the Manager sends it as `Question, VIL-N, Qk:`. Write the readout from the
  message and add no fact the message doesn't carry. Leave out any secret value (name what it is
  instead). Its body file, outside the repo, starts
  `Retro readout, VIL-N, Rk, <the message's unit>. Information only; no reply needed.`, then three
  short paragraphs in plain words: what slowed the work; what changed (each lesson the Manager
  acted on and where it went); and the follow-ups with what remains to check, or `none`. Write
  each ticket or PR the message names as a markdown link when it carries the link, or its id and
  repo, and otherwise as the plain id. A field the message left empty says `not stated`.
- **The ids.** The Manager's message id, as your inbox shows it on the message (`not shown` when
  it shows none), identifies the first hop. The forward's message id is the one delivery receipt
  of the next: it shows the send was accepted for the Head's Home chat, never that I read it.
- **The record** is a comment on the Manager's ticket, one per retro attempt, found by its key,
  and posted last: with a Head after the send, with no Head after the relay.

  ```text
  Retro readout, VIL-N, Rk. Key: <VIL-N/<the Manager's session ID>/Rk, from its message>. Manager's message: <its id, or not shown>. Forward: <the message id, the error, or none>. Status: <sent, failed or unclear with a Head; relayed with none>. Delivery: <read back, not yet read back, or none>. Posted by: <your session ID>.
  <the readout, as sent>
  ```

  A record at `failed` or `unclear` starts its first line with `@Orca <his Linear handle> ` (the
  mention wakes him through Orca's Linear trigger, with no session alive) and adds `Nothing more
  was mailed.` No other status carries a mention. You edit only your own record. A **receipt
  comment** is `Retro forward id, VIL-N, Rk. Key: <the key>. Forward: <the message id>.`, posted
  only when a send succeeded but the record can't be posted; it is not a record, and it counts as
  `sent` for anyone who finds it.
- **The order, and the limit.** A record at `sent`, `failed`, `unclear` or `relayed`, or a receipt
  comment, **counts**. First read the ticket's comments (`list_comments`) and find the records
  whose `Key:` is the message's key, any receipt comment for it, and any key you wrote as failed
  in your written state (step 4 below). When one counts, this retro
  was already forwarded or relayed, by any Director: send and relay nothing again, even when the
  message is marked `Re-sent: yes`, and reply from it (`sent` or a receipt comment, the forwarded
  reply with its forward id and `Delivery`, a receipt comment's being `not yet read back`;
  `relayed`, the relayed reply; `failed` or `unclear`, the failed reply with the comment's id; a key you wrote as failed with no
  record, the relayed line again), and send nothing.
  Otherwise send (or relay), then post the record, then reply. There is no claim: Linear has no
  atomic one, so a repeat that finds no record and no receipt comment (because a Director died
  between its send and its record, or because neither could be posted) may send once more,
  which puts one more readout in Skills Home, with the same subject.
- **With a Head** ("The Head and the CEO's 1%": a `Head:` line with a `bot:` address), when no
  record counts:
  1. Send the readout to his Home chat, with the body file:
     `"${ORCA_CLI_COMMAND:-orca}" orchestration send --to "<his address>" --type status --subject "Retro readout, VIL-N, Rk, <the first 8 characters of the Manager's session ID>" --body-file "<file>" --json`.
     There is no `--chat`, so it lands in his Home chat, where I read it. It is `--type status`
     because it is information only: `--type handoff` would have him take it over and `--type
     question` would ask him something. `--chat new` is never used here: Orca takes it only with
     a handoff or a question. A status never wakes him; I read it in his chat. Not tested live
     yet: that this status reaches his Home chat is inferred from the 2026-12-03 Director
     announcement, which `orca bot chats` shows in his Home chat as `(status)`.
  2. A send whose result has a message id and no error is the receipt. Read it back once, right
     away: `orca bot chats --bot "<his name>" --json`, the one chat with `home` true. Its
     `lastAsked` shows the delivery when it contains `(status)` and
     `(orca_session_id:<your ORCA_AGENT_SESSION_ID>)` (compared ignoring case) and the text after
     `Subject: ` starts with the subject you sent. The read can't tell your send from a later one
     with the same sender and subject, and a later message replaces `lastAsked`, so a read that
     shows another message proves nothing either way; a send that Orca says queued behind an
     open prompt may not show yet. Each of those is `not yet read back`, as is an unset
     `ORCA_AGENT_SESSION_ID`.
  3. Post the record (`Status: sent`, the message id, the `Delivery:` value) and reply to the
     Manager ("The reply"). When the record can't be posted, post a receipt comment instead, so
     the id is on the ticket; when that fails too, reply with the id anyway. If the read didn't
     show the delivery, read once more in your next turn and set `Delivery: read back` on your
     own record when it does; nothing is sent again.
  4. A send that fails (an error, no `orca`, a result you can't read) is never sent again by any
     route, as "A record on the ticket for each Qk", step 3, says for a question: no second
     send, no `--chat new`, no `--chat <id>`. Post the record at `failed` (an error) or `unclear`
     (a result you can't read) with the Head's mention at its start, which carries the readout
     to the ticket, and reply with the failed reply. When that record can't be posted, relay the
     readout to me once, as the no-Head bullet gives it, and reply with the relayed line (`no
     ticket record could be posted`); write the key as failed in your written state and send
     nothing for it again from this session. When the Manager's repeat reaches you for that key,
     reply with the relayed line again, relay nothing more and send nothing. Nothing is on the
     ticket then, so another Director that gets a repeat may send once more (the limit above).
- **With no Head,** there is no forward and no forward id. When no record counts, relay the
  lessons to me in this chat as the readout's three paragraphs (a highlight, "Relay highlights
  to me", the ticket as a link; this one is exempt from the one-or-two-line limit), then post one
  record at `relayed`, with the readout in it, as the receipt, and reply with the relayed line.
  When that record can't be posted, reply with the relayed line (`no ticket record could be
  posted`); a repeat relays again. A repeat relay is accepted: it costs me one more message.
- **The reply** is one line, with SendMessage to the retro's `from` address:
  - Forwarded: `Retro forwarded, VIL-N, Rk: <the forward's message id>. Delivery: <read back or not yet read back>.`
  - No Head, or the forward failed and no record could be posted (the readout went to me): `Retro relayed, VIL-N, Rk: <the project has no Head, or no ticket record could be posted>; the lessons went to David in this chat.`
  - Failed or unclear: `Retro on ticket, VIL-N, Rk: <the record comment's id>. The forward failed or can't be confirmed; the readout and the Head's mention are on the ticket.`
- **Relay.** With a Head, also relay one line to me as a highlight: the ticket as a link, `retro
  forwarded to the Head` with the forward's message id, `retro readout on the ticket, forward
  failed` with the comment's id, or `retro relayed to you, no ticket record could be posted`. A repeat that
  replies from a record it found, or from a key you wrote as failed, relays no new highlight.
- **A retro that arrives after the session's closeout** (you already took its closeout note
  ("Take closeout notes"), or its session is no longer in ListAgents) is forwarded as usual under
  the same record and relay, and its receipt goes only on the ticket, in the record (when the
  record can't be posted, step 4's relayed fallback applies). Reply only
  if ListAgents still lists the sender; a session that has ended can't read one.
