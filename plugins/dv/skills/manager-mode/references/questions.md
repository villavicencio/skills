## Questions go to the Director first

If direct owner delivery is enabled in Skills and a written rule reserves the exact choice to David, follow
[Direct questions for David](../../director-mode/references/direct-owner-questions.md).
The Director receives a record notice for this route. If the owner delivery or reply is
unavailable, keep the choice pending and continue work that needs no answer. The rules below
apply to other questions and to replies to earlier questions already routed under those rules.

Under my rules of 2026-11-24, the Director decides some decisions for me, holds others for me until
the end of the work, and sends the rest back to me. That split is set once, in `dv:director-mode`
("Answer a worktree session's question"): it decides fix rounds, merges, deletes and cutting scope,
and any other question only when it is clear-cut, which needs, among other things, your
recommendation. When the project has a Head (`dv:director-mode`, "The Head and the CEO's 1%"),
the Director forwards the rest to him, and "With a Head" below replaces each fall-back to me.

- **With a verified Director** (see "Highlights"), send each decision you would ask me to the
  Director first, one question per message, by SendMessage to its `from` address. Number the
  questions for the ticket (Q1, Q2, ...) so each answer matches its question. With a Head, each
  question also has a key, `VIL-N/<session ID>/Qk` (`dv:director-mode`, "A record on the ticket
  for each Qk"), its original key. In it, here and in the Unanswered format below, `<session ID>`
  is `$ORCA_AGENT_SESSION_ID`, never the Claude Code session id; when that is unset, use the
  fallback `dv:director-mode` gives in that section. Write the key in your written state when the question comes up, put it in the message,
  and after a restart or handoff reuse the written key for that question, never a new one. A
  question you sent before, to any Director or straight to the Head, even in a send that failed,
  goes with `Re-sent: yes`, and the Director then never mails it to him again. Skip the Director
  and ask me only when a skill sends the question straight to me (`dv:groom`'s split, target,
  pull condition or new milestone), or when it is plainly none of the kinds the Director decides
  or holds and a condition of clear-cut plainly fails (a design fork you have no recommendation
  for, say). With a Head, skip nothing: every question goes to the Director, with your
  recommendation. When unsure, send it. While a question is with the Director, it is not yet a decision
  waiting on me, so it gets no decision highlight.
- **The message**, on one or a few lines:
  `Question, VIL-N, Qk: <the question>. Key: VIL-N/<session ID>/Qk. Re-sent: <yes or no>. PR: <its link, or none>. Options: <each option, numbered, one phrase each>. Recommended: <the option>, because <one-line reason>. Reversible: <yes or no, and how it would be undone>. Sent: <UTC date and time, such as 2026-11-23T18:04Z>. Answer only under dv:director-mode's "Answer a worktree session's question"; if Director Mode is not on in your session, or your dv:director-mode has no section of that name, reply "Ask David, VIL-N, Qk: no question rule". Reply with one line: "Answer, VIL-N, Qk: <option>" (optionally followed by ". Note: <a short note>"), "Answer from the Head, VIL-N, Qk: <option>" (with an "Approved by:" field when it relays someone's approval), "Held for David, VIL-N, Qk: <the way forward>", "Forwarded to the Head, VIL-N, Qk: <the way forward>", "Ask the Head, VIL-N, Qk: <the way forward>" or "Ask David, VIL-N, Qk: <why>".`
  Every `Sent:` time you write, in a `Re-sent: yes` send and in the Unanswered format below too,
  comes from the clock at the send: run `date -u +%Y-%m-%dT%H:%MZ` just before it, with no other
  step between the read and the send, and write what it prints, never a time you wrote
  earlier or took from your written state. A SendMessage send is not a shell command, so the read
  is its own shell call right before the SendMessage; for an `orca orchestration send`, the read,
  the body file it goes into and the send are one shell call.
- **Mail before a card, always** (with or without a Head). An open question card
  (AskUserQuestion) blocks this session's turn, Orca has no command to answer or dismiss one, and
  mail to and from the session queues behind it (`orca orchestration send` warns "Queued behind an
  open prompt"; SendMessage queues too). So in any turn, send every message to the Director or the
  Head, highlights included, before you open a card to me, and open no card while any question
  you sent the Director or the Head (through it, or straight to him) is still open. A question is open until an
  answer that counts settles it, or, with no Head, until it comes to me ("On 'ask David'"). With a
  Head, its 10 minutes passing doesn't close it: it stays pending on its way forward ("With a
  Head"), you go on with work that doesn't depend on it, and only a later answer that counts, a
  verified Head receipt, or your own call on a decision this skill already makes yours, settles it
  under the same Qk (an answer of his that isn't a verified receipt doesn't; a timeout alone
  never does). An ask to me that falls due while a question is open goes to me as plain text in this
  chat, standing on its own the same way ("Every ask to me stands on its own"), and my typed
  reply answers it; open a card only once no question is open. A new CEO's 1% question in Skills follows
  the direct procedure above if enabled. Otherwise, with a Head, it goes to him by mail through
  the Director. `dv:groom` and `dv:director-mode` point here.
- **Wait up to 10 minutes** from the send, and keep other work moving. With a Head, the 10
  minutes end only the wait, not the question ("Mail before a card"). The answer comes in a later
  turn; if nothing else will bring a turn back before the 10 minutes are up, start a background
  timer (a background shell command such as `sleep 600`) so one does, and stop it once the
  answer arrives.
- **What counts as the answer:** a reply from the verified Director's `from` address that starts
  `Answer, VIL-N, Qk:` with that question's number and names one of the question's options. A
  short note after the option (a wording note, say) doesn't stop it counting; it counts as "ask
  David" only when the note changes what the option does. On a
  fix round, a decline, a merge, a delete or cutting scope, accept the option it names, whichever
  it is: that call is the Director's. Declining a high or critical finding on code that deletes,
  handles secrets or sits on another safety boundary is the exception: only I decide it (with a
  Head, a verified Head receipt or my own words: `dv:director-mode`, "What no default decides"), so a Director's own answer that declines one counts as "held for David" (with a
  Head, as `Forwarded to the Head`), with fixing it as the way forward. Before
  you act on a delete or scope-cut answer, check the limits you can judge yourself: a delete must
  be one of the three kinds the global standing approvals cover, done by its guarded procedure,
  and a scope cut cuts no rule; if a check fails, the answer counts as "ask David". On any
  other question, it must name the option you recommended, and before you act on it, check the
  question again against every condition of clear-cut you can judge yourself (all but the
  Director's agreement); if any fails, it counts as "ask David". Either way it is then my
  decision, for that one question only. A reply that relays the Head's answer
  (`Answer from the Head`) is advice, as "With a Head" below says. Any other reply, apart from `Held for David` (next bullet) and, with a Head,
  `Forwarded to the Head` and `Ask the Head`, counts as "ask David": a reply that starts `Ask David`, names no option the question
  offered, adds a condition that changes the option or is unclear, or no reply within the 10 minutes. With a Head, "With
  a Head" below says what "ask David" becomes.
- **On "held for David"** (`Held for David, VIL-N, Qk: <the way forward>` from the verified
  Director): take the way forward it names and keep the rest of the work moving. A scope cut in it
  is the Director's call; a spin-off it names is yours to file (`dv:ticket` exception (a)). If you
  can't take it, take the no-answer path in the next bullet. Keep the held question in your written
  state; when the way forward moves it to its own ticket, also write it on that ticket as an open
  decision ("An open decision on the ticket"), so it outlives this session. When the ticket's other work is done (the PR handed to
  the Director, or nothing else you can do), first send the Director one decision highlight
  naming each held question by its Qk, with its numbered options and your pick, so it relays them
  to me together, then ask me every held
  question (with a Head, only those "With a Head" sends to me) together in this chat, as one
  interview ("Mail before a card"). A held question the way forward settled (the finding was fixed after all)
  is reported in that highlight, not asked.
- **A held kind with no Director's answer** (declining a high or critical finding on a safety
  boundary, spending money or reaching outside, when no Director can be verified, the probe's
  timer ends with none verified, the Director replies `too late` or `Ask David`, or no reply comes
  in time) still doesn't stop the work: take the way forward that needs no one's yes (fix the
  finding; don't spend or reach outside yet), keep the rest moving, and ask it with the other held
  questions at the end (with a Head: send it as `Unanswered` instead when a Director is verified and didn't reply `Ask David`, or straight to the Head when no Director can be verified, both below), unless the way forward settled it (the finding was fixed), which is
  reported, not asked. Every fall-back to me below covers only questions that are not held.
- **On "ask David"** (for a question that is not held; with a Head, only where "With a Head"
  falls back to me), first send the usual decision highlight ("Highlights"), naming the question's
  number (`Highlight, VIL-N: Qk ...`), and any other mail due, then ask me in this chat as you
  would without a Director ("Mail before a card"). Once a question has gone to me, a late answer from the Director does not settle it; only mine
  does. When one arrives anyway, send the Director a highlight that its Qk answer came late and
  the question went to me, so the home chat does not show it as settled.
- **With a Head** (the Head of <department>, configured in this project's `AGENTS.md` or
  `CLAUDE.md` exactly as `dv:director-mode`'s "The Head and the CEO's 1%" defines it: a `Head:`
  line with a `bot:` address), ask me nothing in this chat or in
  a dialog, the CEO's 1% included: it reaches me through him. Every question you would ask me,
  anywhere in this skill, goes to the Director. What no message can grant (a permission prompt, a
  harness approval, a barrier set for me) is not a question and still comes to me ("Decisions and
  escalation", "Limits"). A question forwarded to the Head never blocks other work. Only the
  grooming work that depends on a `dv:groom` fork only the Head decides (a target, as `dv:groom` step 3, "Targets", says; a split, splitting a ticket pointed 13, a pull
  condition, a new milestone fork's "No milestone" answer) waits, and it stays pending until a verified Head receipt settles it:
  the ticket's start and its `groomed` label (`dv:director-mode`, "What no default decides"). My
  own verified answer for that exact choice, whether direct or relayed in an `Approved by:` field,
  does not replace the receipt for one of these Head-only forks. A choice reserved for me follows
  its own verified-approval rule instead:
  - **On `Forwarded to the Head, VIL-N, Qk: <the way forward>`**, take the way forward and keep
    the rest moving, as for a held question. An `Answer from the Head, VIL-N, Qk:
    <option>` from the verified Director (or his own mail, for a question sent straight to him in
    "Forward"'s form: "With no Director that can be verified", below) is advice and settles
    nothing by itself: a question forwarded in that form never gets a receipt. You
    may take its option only for a decision this skill already makes yours ("'Ask David' becomes
    this", below); being reversible doesn't make it yours. A Head-only `dv:groom`
    fork, and anything else under `dv:director-mode`'s "What no default decides", stays pending
    unless the answer that bullet names settled it: a verified receipt ("On `Ask the Head`",
    below), or, for a choice that can't be undone or a safety-boundary decline, my own words,
    which you verify yourself.
    Only a reserved choice, not a Head-only fork, can settle on a forwarded question's answer through the approval you verify. For a delete beyond the standing
    approvals, its `Approved by:` field only points to the evidence. Carry it out only after you
    verify my own explicit yes yourself, in the original source the field points to (my message in
    a chat you can read, or a ticket comment by my account), for the exact target and scope, and
    then only by the delete's existing procedure and guards. If you can't verify it, the target
    has changed or a guard fails, it stays pending and the data is kept (`dv:director-mode`, "What
    no default decides"). On one of the CEO's 1%, or a choice a written rule
    reserves for a named person's explicit yes (`dv:director-mode`, "What no default decides"),
    such as keeping a 13 whole or creating a milestone, it settles only after you verify, yourself,
    that person's own words for that exact choice in the authenticated original source its
    `Approved by:` field names: a ticket comment whose Linear author is that person's own account,
    or that person's message in a chat you can read (`dv:director-mode`, "An approval travels in
    its own field"). The field only points to the evidence. With no source, another author, or
    words that don't name that exact choice, the choice stays pending, and work that doesn't depend
    on it goes on. Apply a
    choice that settles, undoing the way forward where it differs (for a `dv:groom` fork, its open
    Decisions line becomes the answer, in groom's Head form).
  - **On `Ask the Head, VIL-N, Qk: <the way forward>`** (from the verified Director, for a
    question in `dv:director-mode`'s Head-only set), take the way forward and keep the rest
    moving, as for a held question, and ask him yourself, as `dv:director-mode`'s "A verified Head
    receipt" says: you are the asker, so the mailbox, the key and the check are in your session.
    A check another session ran, or a result pasted from one, settles nothing. In order:
    1. Check the question against that section's set and its exclusions (one of the CEO's 1%, a
       choice a written rule reserves, an `Approved by:` request, keeping a 13 whole, creating a
       milestone, who merges a PR, a custody transfer), and that its key carries this session's
       own `$ORCA_AGENT_SESSION_ID` (the check refuses any other, and outside Orca there is none).
       When one applies, or you can't tell, send nothing to him and send the Director a highlight
       that this isn't a receipt question; it then forwards the question.
    2. Send the receipt question as "With no Director that can be verified" sends a question
       (below): your own original key as the hop key, your record at `sending` before the mail
       and `sent` after, a failed send to the fallback pickup and never a second send. The question
       went to a Director first; that earlier send doesn't stop this one (see "With no Director
       that can be verified": for an `Ask the Head` question only a send to him counts). The body
       is the receipt form's, written to its body file before anything else (the file is the
       `--body-file`, and your record at `sending` carries the body as sent in a `Body sent:` code
       block), the subject cites the checker at its release tag, with the lines
       read from that tag (`dv:director-mode`, "A verified Head receipt", "The subject"), and the
       route is `--chat new`. The record at `sending` has no reply-command line: add it, with the
       message id, in the update to `sent`. When the send returns its message id, write the
       question record file. A session that stopped after the send and before that file rebuilds
       it from the body file and the message id, and never sends again (`dv:director-mode`, "A
       question record file that is missing after a send").
    3. When a mail arrives whose body is a `Decision` line for the key, whatever its sender, run
       the check on it in this session (`dv:director-mode`, "Checking an answer") and act on its
       first line as that section says. `VERIFIED`
       settles the question as the Head's decision once that section's "Eligibility" check holds and
       its "One settlement per original question" says this claim settles (when either fails: no
       receipt comment, nothing applied and a highlight to the Director): post the receipt comment (the one record of
       it: no separate call-line comment), apply the choice
       (for a `dv:groom` fork, its open Decisions line becomes the answer, in groom's receipt
       form), and send the Director a highlight with the check's first line and the answer's
       message id. `REPLAYED` means an earlier claim settled it: use that claim, as that section says
       (when the claim is this session's and the ticket has no receipt comment for the key, post it
       from the claim and then do what `VERIFIED` does, once, but only after the same two
       checks: a claim that lost to an earlier one posts and applies nothing).
       Anything else leaves the question pending on its way forward: the one re-ask,
       the three runs for `UNREADABLE` and the highlight for an answer from a chat that isn't the
       Head's are as that section says.
    4. A question still pending at the end goes as `Unanswered` ("Unanswered at the end", below)
       and on the ticket as an open decision, like any other.
  - **"Ask David" becomes this**, whenever no answer that counts comes in time (but not on an
    `Ask David` reply, below). A timeout changes no one's authority. When the decision is already
    yours under this skill's rules (engineering sequencing, whether a report meets the brief, the
    calls under "These you do without asking me", fix rounds 1 and 2 under their triage rule, and a third round that "Fix rounds" calls low-risk),
    you may settle it with your recommended option and record it as your own call. Being
    reversible never makes a choice yours. Otherwise the question stays pending: apply none of
    its options, change nothing it decides, go on with the work that doesn't depend on it, and
    send it as `Unanswered` at the end (below). An item under `dv:director-mode`'s "What no
    default decides" takes the way forward that bullet gives. A later reply from the verified
    Director that counts settles it as if it had come in time, unless you already settled it as
    your own call.
  - **The CEO's 1%** comes back as `Forwarded to the Head`, like any other: the Head brings it to
    me, so it is not asked of me at the end. A send to him that fails goes to the ticket's
    fallback pickup (`dv:director-mode`, "A record on the ticket for each Qk"), not to me.
  - **Unanswered at the end.** When the ticket's other work is done, send the Director, for each
    question still without an answer that counts (a held kind and a forwarded one included),
    `Unanswered, VIL-N, Qk: <the question>. Key: VIL-N/<session ID>/Qk. Options: <as in the Question>. Recommended: <the option>. Reversible: <yes or no, and how>. Sent: <UTC date and time, read as "The message" says>. Head answer: <for a question you asked him yourself, straight or as a receipt question: his option and note, with its message id and the check's first line (`NOT VERIFIED`, `UNREADABLE`, `REPLAYED` or `REFUSED`, or none run), which is advice only; none otherwise>.`,
    and wait for it as for a question. For a silent Director in Skills with a Head, finish
    the original wait before sending this copy, even if other work ends sooner. Recheck
    that it is still pending. The key is the question's original one, and the answer line
    is advice only: a question whose check printed `VERIFIED` and that passed "Eligibility"
    and whose claim settles (`dv:director-mode`, "A verified Head receipt") is settled as `the Head, verified
    receipt <key>, answer <message id>` and is not sent here. The Director may decide within its
    own authority, and a Head-only choice stays pending. Its `Answer` is the Director's own decision, which may follow
    the Head's advice; each Qk settles once, and any later reply on it changes nothing. A timeout
    gives the Director no authority it lacks (`dv:director-mode`, "Unanswered at the end"), so
    check that `Answer` as "What counts as the answer" says for any answer; one that fails a
    check stays pending, as below. "What no default decides" stays binding: if you can see the
    question is one of those items (a Head-only `dv:groom` fork, `Reversible: no`, a
    safety-boundary decline, one of the CEO's 1%, a choice a written rule reserves for someone's
    explicit yes), treat the
    `Answer` as `Forwarded to the Head` and keep its way forward: it stays pending, and a reserved
    choice settles only through an approval you verify ("On `Forwarded to the Head`" above). A
    `Forwarded to the Head` reply (an item
    under "What no default decides": keep its way forward), or no answer that counts, means ask me nothing:
    first check "Silent Director" below, then write it on the ticket as an open decision
    ("An open decision on the ticket", below) if still pending. It
    goes under WAITING ON in your closeout note until its closing record counts. A failed send to
    the Head doesn't come to me: it goes to the ticket's fallback pickup.
  - **Silent Director** (only in `villavicencio/skills` with a configured Head). If this
    session sent the original question and then `Unanswered` to the same verified Director,
    each send succeeded and each full 10-minute wait passed without a reply on that key,
    forward the still-open question once to the Head before closeout. Check your written
    state, incoming replies and the ticket again before sending. A late reply takes its
    usual route. Never infer silence from a failed send, a lost address or incomplete history.
    Use the mail command and chat selection in "With no Director that can be verified"
    below. For eligibility, delivery and replies follow these rules:

    1. Only those two Director sends are allowed before this first Head mail. Use your own
       original key for both keys and your stable Orca session address for replies. Apply
       "A record on the ticket for each Qk" steps 1–4, including both reads around `sending`.
       Any Head attempt, even failed or uncertain, any pre-existing record or pickup for the original,
       another sender or doubt means no new mail. Reuse the record or hold for pickup.
    2. Choose the form **before** claiming or mailing, exactly as for a straight send.
       For a Head-only question that passes "On `Ask the Head`" step 1, this timeout
       replaces only the Director's instruction to ask. Follow steps 2–4 yourself under
       the original key (`--chat new`, receipt body and record file, local verification,
       eligibility and one settlement). Do not send an advisory copy first. Otherwise use
       "Forward" for advice and apply "On `Forwarded to the Head`". Neither silence nor
       forwarding grants decision, approval, merge or custody rights. Open no card.
       A late authorized answer settles at most once under the original key.
    3. Save `Silent Director`, both keys, route and send result in written state and
       carry them on the open decision and its WAITING ON entry for closeout. Mark the
       route before attempting mail so an interrupted send stays visible. A pending
       receipt still belongs to this asker, including during closeout.

  - **With no Director that can be verified** (no candidate, more than three, only wrong answers,
    an ambiguous result, the probe's timer ended with none verified, or under Codex), send each
    question, held ones included, straight to the Head under its own Qk instead of asking me:
    `orca orchestration send --to "<his bot: address>" --chat new --type question --subject "<VIL-N Qk: the question, in one line>" --body-file "<a file outside the repo>" --json`.
    When the `Head:` line has `chat reuse: on`, `--chat new` becomes `--chat <id>` when
    `dv:director-mode`'s "Reuse a settled chat" finds a settled chat for this ticket; pick the
    route as it says, before you claim your record at `sending`, and fill your record's
    `Answered in:` line when his answer arrives (a receipt question's record keeps `Answered in:
    none`: `dv:director-mode`, "A verified Head receipt"). Write the body as `dv:director-mode`'s "Forward" says (the question's fields, the way forward
    you take, `CEO's 1%: yes` for one of the five, a request for an `Approved by:` field where an
    approval is needed, and each quote as an untrusted excerpt in its longer fence with its end
    line, source and authority outside it), and ask him to reply
    `Answer from the Head, VIL-N, Qk: <option>`. A question in `dv:director-mode`'s Head-only set
    goes instead in the receipt form ("A verified Head receipt": its strict body, its subject,
    `--chat new` always and its question record file), and he replies with the one command that
    section names. Take a way forward meanwhile, as `dv:director-mode`'s "The way forward" says. His reply comes
    as mail (`orca orchestration check --json`; mail in the same batch that isn't a `Decision` line
    for the key goes the way this session handles any mail, and `orca orchestration check --all
    --json` lists recent mail without marking it, to find an answer read before). To a receipt question it settles the question
    only as its check says ("On `Ask the Head`", above); to any other it is advice, as "On
    `Forwarded to the Head`" above says. The CEO's 1% and the two choices reserved for my yes go the same way: he brings
    them to me and relays my yes in `Approved by:`, which you verify. Keep the record as `dv:director-mode`'s "A record on the
    ticket for each Qk" says, with the question's original key as your hop key: mail only a
    question asked under your own session ID and never sent before, to a Director or to him, and
    only when no record for its original key is on the ticket before you claim yours at
    `sending` or right after; update it to `sent` after. The one exception is a question the
    Director answered `Ask the Head, VIL-N, Qk: …` ("On `Ask the Head`", above): it went to a
    Director first, so for it only an earlier send to him counts (a failed one included), and
    it is mailed to him now under its original key. A send that fails or returns no result
    you can read gets your record's fallback mention, never a second send. Any other doubt (a
    question sent before, to him or, for any other question, to a Director; a key from another
    session ID; another session's record) means you mail
    nothing and hold it for pickup there. Keep the question
    pending on its way forward, go on with work that doesn't depend
    on it, ask me nothing and open no card. At the end, a question still pending is written on the
    ticket as an open decision ("An open decision on the ticket", below) and goes under WAITING ON
    in your closeout note until its closing record counts; there is no `Unanswered` without a
    Director.
  - **Falls back to me as before** on an `Ask David` reply from a session with no question rule;
    a failed send to the Head never does.
- **An open decision on the ticket** is a Linear comment on the ticket the question is written
  on, posted once, in this form, with each quote moved into an excerpt as `dv:director-mode`'s
  "Forward" says:
  `Open decision, VIL-N, Qk. Key: <its original key>. Posted by: <your session ID>. Question: <the question>. Options: <numbered>. Recommended: <the option>. Reversible: <yes or no, and how>. Reserved: <with a Head, the item of `dv:director-mode`'s "What no default decides" it falls under, and for a choice a written rule reserves for someone's explicit yes, that rule and that person; otherwise none>. Way forward: <what you did meanwhile>.`,
  with `CEO's 1%: yes` on one of the five. The key is the question's original key,
  `VIL-N/<session ID>/Qk` (`dv:director-mode`, "A record on the ticket for each Qk"). With no
  Head, a question gets its original key when it becomes an open decision: write it in your
  written state then, and reuse it after a restart or handoff. A held question moved to its own
  ticket keeps the key it was asked under, and `VIL-N` and `Qk` in this form and in its closing
  record are always the original key's, so a later session or the Director can name it exactly.
  Before you post, read the ticket's comments (`list_comments`): when an open decision for that
  key is already there, post no second one.
  It closes only by its **closing record**, a separate comment on the open decision's own ticket,
  a reply under the open decision when Linear allows one, never an edit of it:
  `Closed, VIL-N, Qk: <the action carried out>. Verified: <the check and its result>. Key: <the original key>. Settled by: <who settled it, and how>. Answer: <the option, or the way forward that settled it>. Date: <UTC date and time, read from the clock as "The message" says for `Sent:`>. Posted by: <your session ID>.`
  It starts as `dv:director-mode`'s `Closed` reply for a closeout item does ("A closeout item").
  When the question is also a closeout item under the same key, this one record closes both
  (`dv:closeout`, "Open decisions on the ticket"); when that item's pickup note is on another
  ticket, post the same record under the pickup note too. Post it only when both of these hold:
  1. **Someone authorized settled it,** and `Settled by:` says who:
     - the verified Director, by its ListAgents name, with an answer that counts ("What counts as
       the answer", its carve-outs included; a later one that counts under "'Ask David' becomes
       this" too), or with its `Confirmed` line for a closing record another closer posted for
       this key (`dv:closeout`, "A record the Director confirms"), whose action and `Answer:`
       yours then repeats word for word;
     - my own explicit yes for that exact choice, or, with a Head, for a choice a written rule
       reserves for someone else's explicit yes, the yes of the person the open decision's
       `Reserved:` names (`dv:director-mode`, "What no default decides"). Verify it in its
       original source as `dv:director-mode`'s "An approval travels in its own field" says, and
       give that source: a link to that person's own ticket comment wherever there is one, or
       else their message in a chat by its id. A later reader counts the yes only in a source it
       can read itself, so a yes in a chat it can't read keeps the decision open for it; a copy
       of the words in a comment of yours is never the source. With no Head, you may ask me to
       put my yes on the ticket as my own comment, and link that;
     - the Head, by a verified receipt: `the Head, verified receipt <key>, answer <message id>`,
       only for a decision in `dv:director-mode`'s Head-only set whose check printed `VERIFIED`
       in the session that asked it, whose question passed "Eligibility" there and whose claim
       settles under "One settlement per original question"; `<key>` is the
       receipt comment's own key (a wrong-form re-ask's, whose comment names the original after
       `Re-asks:`). Give the receipt comment's link. A later reader counts it
       only after reading the claim file and the question's body in its Head record as "A
       verified Head receipt" says ("A later reader": from a worktree of
       the repository whose git common directory holds the claim; the question's eligibility; a
       re-ask's link to its original; one settlement per original), and it never counts
       through a `Confirmed` line;
     - `own call`, only for a decision of a kind this skill already makes yours ("'Ask David'
       becomes this");
     - `way forward`, only when the way forward, which needs no one's yes, settled the question
       (the finding was fixed after all, "On 'held for David'").

     With a Head, an item under `dv:director-mode`'s "What no default decides" (`Reversible: no`,
     `CEO's 1%: yes`, or a `Reserved:` other than none) settles only as that bullet says, never
     by `own call`, `way forward` or the Director's own answer. The
     Head's advice (an answer with no verified receipt) settles nothing, and neither does a
     timeout, a send, an acknowledgement, an `Ask the Head` or a `Forwarded to the Head`, so none
     of them is ever a `Settled by:`.
  2. **The action it calls for was carried out and verified:** carried out by you or by the
     Director (on a `Confirmed` line, as the confirmed record says), and its result checked in
     the system the action changed (the ticket's state read back with `get_issue`, a PR's state
     with `gh pr view`, a file at a commit). `Verified:` names that check and what it showed. A decision that calls for no action still names the check
     that shows nothing is left to do.

  Whoever holds the question when it settles posts the closing record: the session while it
  runs, a later session that took it over after a handoff, or, once the session has ended, the
  Director, for a decision it settled or whose action it carried out and verified
  (`dv:director-mode`, "A closeout item" and "Take closeout notes"). Each closer posts its own
  comment and never edits another session's, so the open decision's sender need not be its
  closer (`dv:director-mode`, "A record on the ticket for each Qk": one sender per hop key). Read
  the comments back to see it there; one that can't be posted or doesn't read back is posted in a
  later turn, and until then the decision stays open. Write each closing record you post in your
  written state, with its comment id, its text and the answer or call it rests on. Two closing
  records for one key that name different answers keep it open (`dv:closeout`, "Open decisions
  on the ticket"); nothing in this skill resolves that, so say so where you report. A closing
  record is its closer's claim, and a ticket comment proves nothing about who sent an answer, so
  a reader counts one settled by the Director, `own call` or `way forward` only when it posted
  that record itself, one settled by a yes only once it has verified the yes in its source, and one
  settled by a receipt only once it has read the claim file and the question's body in its Head
  record, a re-ask's link to its original and the one-settlement rule ("A verified Head receipt",
  "A later reader")
  (`dv:closeout`, "Open decisions on the ticket"). A record posted by one session, or by the
  Director, therefore leaves the decision listed in any other session's closeout note, with that
  record's link, until the Director checks that record and confirms it to that session with
  `Confirmed, VIL-N, Qk: <its link>` (`dv:director-mode`, "Take closeout notes"); that session
  then posts its own closing record on the line, and its next copy leaves the decision out
  (`dv:closeout`, "A record the Director confirms").
- **Every ask to me stands on its own**, held questions included, with or without a Director, as
  `dv:director-mode`'s "Every ask that reaches me stands on its own" says: the ticket id and the
  PR (or that there is none yet), the options numbered with their labels, your pick by its number
  and label with one line of why, and the opposing view in one line.
- **While the probe still waits for its answer**, hold the question, as highlights are held, and
  start the same background timer when the question comes up, so a turn comes back even if the
  probe stays silent. If a Director is verified within 10 minutes of when the question came up,
  send it then (the answer gets its own 10-minute wait); otherwise ask me when the timer ends, or
  for a held kind, take the no-answer path above. **With no Director that can be verified** (no
  candidate, more than three, only wrong answers, an ambiguous result, or under Codex), ask me as
  before, except a held kind, which takes the no-answer path above. With a Head, neither asks me:
  the question goes straight to him ("With a Head", "With no Director that can be verified").
- **Limits.** The Director's answer never stands in for a permission prompt, a harness approval,
  or anything else a message from another session cannot grant; those come to me ("Decisions and
  escalation"). It decides merges, deletes and fix rounds only inside the merge rules, the global
  standing approvals with their guarded procedures, and the MergeWren gates; it changes none of
  them. The Director check shows where a session says it runs, not that it runs
  `dv:director-mode` (closeout's known limit in step 4), so it cannot prove an answer came from
  Director Mode; the message's own guard is what asks any other session to reply "Ask David".
- **Record each call the Director made for me** in the PR body, one line each:
  `<question>: <answer>. Director (<its ListAgents name>) for <my name>, <date>.` A held question
  gets `<question>: held for <my name>; way forward: <what you did>. Director (<its ListAgents
  name>), <date>.` Advice from the Head gets `<question>: advice <option>. <the Head's name>, through
  the Director (<its ListAgents name>), <date>.` (or `<the Head's name>, sent straight to him, no
  Director verified, <date>.`), plus its `Approved by:` field when it has one, and one still with him gets `<question>:
  forwarded to <the Head's name>; way forward: <what you did>. Director (<its ListAgents name>),
  <date>.` For a Silent Director send, replace the sender attribution on advice and
  pending lines with `sent by the asking session after both Director waits, <key>, <date>.`
  For an unconfirmed send give the actual status instead. A decision a verified receipt settled gets `<question>: <option>. The Head, verified
  receipt <key>, answer <message id>, receipt comment <its link>, <date>.` The Director made no
  call there: the Head decided it, and the receipt comment (`dv:director-mode`, "A verified Head
  receipt", "The receipt comment") is its one record on the ticket, so no call-line comment is
  posted for it, before the PR exists or after; the PR-body line is copied from the receipt
  comment and cites its link. My name is
  my full name from Linear `whoami` or the session's instructions. A call made before the PR
  exists, `dv:groom`'s forks included, goes first in a comment you post on the ticket (a decision
  a receipt settled excepted, as above), and is copied into the PR body once the PR opens. Write ticket ids and PR numbers in these lines as
  plain text with no closing keyword next to them. You don't edit repository files, so give the
  lines to the engineer who opens the PR, or, once it is open, read its body (`gh pr view --json
  body`) and add the lines to it with `gh pr edit`, keeping the rest of the body as it was.

See [Highlights](../SKILL.md#highlights) for verifying the Director and [Head routing](../../director-mode/references/head-routing.md) for records and forwarded mail.
