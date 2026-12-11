# dv — v0.101.0

Minor release. A VERIFIED result of `head_decision_check.py`, run by the session that asked, now
settles a Head-only question as the Head's decision. Every other answer of the Head's stays advice,
and a choice reserved to David still needs his own verified answer. `dv:director-mode`,
`dv:manager-mode`, `dv:groom`, `dv:closeout`, the `Head:` line in `AGENTS.md` and the dv rows of
`README.md` no longer say his answers are advisory until verified delivery ships.

Why: until a session could tell the Head's answer from a forged or quoted one, every question only
the Head can settle waited on David. The offline checker (dv 0.100.0) removed that obstacle, and
David approved letting its result carry live authority for Head-only decisions after the real reply
shapes were read from a real Head reply on disposable sessions. This is the rule text that does it.
It sits on a safety boundary (who may settle a question), so it is a minor release.

## Added

- **`dv:director-mode`, "A verified Head receipt"** (new). The one copy of the rule.
  - *What it settles:* the choices "What no default decides" already gives to "a verified decision
    of the Head's": a `dv:groom` target, split, split of a ticket pointed 13, pull condition and a
    new milestone fork's "No milestone" answer, a choice that can't be undone, and declining a high
    or critical finding on a safety boundary. It never settles one of the CEO's 1%, a choice a
    written rule reserves for someone's yes, keeping a 13 whole, creating a milestone, who merges a
    PR or a transfer of merge custody; a question with one of those among its options, or that
    needs an `Approved by:` field, keeps today's Forward form and gets no receipt. A choice that
    can't be undone and a safety-boundary decline also still settle on David's own verified words,
    as before; a receipt is the other way to settle them, and a `dv:groom` fork settles by receipt
    alone.
  - *Who asks:* every question still goes to the Director first. For a Head-only question the
    Director replies `Ask the Head, VIL-N, Qk: <the way forward>` in place of forwarding it; the
    session sends the Head the question under its own original key (the earlier send to the
    Director doesn't count as "sent before"; only a send to him does), keeps the record a straight
    send already has, and runs `head_decision_check.py` in its own session. The Director's own
    questions are asked by the Director under its own key. A closeout session's mail goes under a
    hop key the check refuses, so it never gets a receipt.
  - *The question:* a strict body (the header, the `Key:` line and numbered `label | scope:` lines
    that each start `Head-only: <kind>.`) and nothing else. The context goes in the Head record
    comment on the ticket; its reply-command line is added when the record moves to `sent`, since
    the command carries the question's message id. The subject cites `head_decision_check.py` at
    the installed release tag (`dv--v<version>`), the docstring lines of the form and the lines
    that define the hash, all read at send time from that tag with `git show` (never from a
    checkout ahead of the release), because the Head follows a form he can verify at a source he
    trusts and declines one that is only spelled out.
    The rule names one reply command, `"${ORCA_CLI_COMMAND:-orca}" orchestration reply --id ...
    --body-file ... --json`, with the file holding one `Decision ...` line. A receipt question
    always goes with `--chat new`.
  - *Recording:* after `VERIFIED` the asker posts a receipt comment on the ticket (key, option,
    label, scope copied word for word, answer message id, question hash, claim file name, poster).
    It is the one record: no call-line comment is posted for a receipt, and the PR-body line, a
    `dv:groom` Decisions line and a closing record cite its link. The claim file lives in the git
    common directory of the repository the check ran in, on this host, which every worktree of
    that repository shares and another clone does not. A later reader counts the receipt only from
    a worktree of that repository, after reading the claim file under
    `<git-common-dir>/head-decisions/` and matching every field, the claim file's name and the
    ticket and Qk in the comment against the key; a claim it can't read or match leaves the
    question pending. Removing a worktree doesn't touch that folder, and nobody deletes a file
    there by hand.
  - *Eligibility:* the claim doesn't show that the question was Head-only, so the Head record
    comment carries the body exactly as sent (a `Body sent:` line and a `text` code block), and the
    asker, before it applies a `VERIFIED` choice, and every later reader, before counting a receipt,
    check the body: it hashes (sha256 of its UTF-8 bytes) to the claim's `questionSha256`; every
    option's scope starts `Head-only: <kind>.` with a kind from the Head-only set; the question is
    not one of the CEO's 1%, has no option a written rule reserves (or a 13 kept whole, a milestone
    created, who merges, a custody transfer) and needs no `Approved by:` field. A failed check
    settles nothing and sends the Director a highlight, which brings it to David.
  - *Partial writes:* the body file is written before the send (it is the `--body-file`), so a
    session that stops after the send and before its question record file rebuilds that file from
    the body and the message id (the record's `Send result`, or, with the record still at `sending`,
    the `thread_id` or `payload.requestId` of a `Decision` mail) and never sends again; the check
    refuses a wrong message id. A session that finds a claim of its own with no receipt comment
    (`REPLAYED`) posts the receipt comment from the claim, then does what `VERIFIED` does, once, but only after the eligibility and one-settlement checks pass (a claim that lost to an earlier one posts and applies nothing).
  - *A re-ask's lineage:* the receipt comment of a wrong-form re-ask adds `Re-asks: <the original
    key>` after `Key:`. A later reader checks that the re-ask's Head record says `Re-sent: yes` and
    names the original Qk, that both keys have one ticket and one session ID, that both bodies
    have the same options and scopes. One settlement per original question applies to every path
    that would settle a receipt question (`VERIFIED`, the `REPLAYED` recovery, a later reader): the
    claim with the earliest `claimedAt` of the original and its re-ask settles it, equal times
    settle neither, and a claim that loses posts nothing, applies nothing and sends the Director a
    highlight.
  - *A failed check* fails closed. One re-ask under the next Qk, only after a wrong-form reply;
    `UNREADABLE` is checked again, up to 3 runs in all over at least 30 minutes; an answer from a chat that
    isn't the Head's, or a second, different `VERIFIED` claim for one original question, goes to
    the Director as a highlight, which brings it to David. The first `VERIFIED` claim settles.
- **`dv:manager-mode`, "On `Ask the Head`"** (new), the session's steps, and a Highlights entry for
  each receipt check.
- **Recording forms**, one new form each: the PR-body line and `dv:groom`'s Decisions line name
  "the Head, verified receipt <key>, answer <message id>, receipt comment <its link>", and a
  closing record's `Settled by:` and the `Unanswered` line name the same receipt. A receipt never
  counts through a `Confirmed` line.

## Changed

- **The advisory rule**, in `dv:director-mode` ("What no default decides", "His answer",
  "Unanswered at the end", the fallback record, the kickoff text a new Manager gets),
  `dv:manager-mode`, `dv:groom` ("From a worktree session", Targets), `dv:closeout` (its Head
  section and the `Settled by:` conditions), `AGENTS.md`'s `Head:` line and `README.md`'s dv rows:
  an answer that isn't a verified receipt is advice and settles nothing; a verified one settles a
  Head-only question.
- **Transfers of merge custody stay disabled,** and the text no longer says they wait for verified
  Head decision delivery: a transfer needs its own separate approval from David, and no Head
  receipt authorizes one. `transfer_authority.py`'s docstring and its `REASON` line say so;
  `decide()` and every exit code are unchanged.
- **`head_decision_check.py`: text, and one change of behavior.** Its docstring, and the
  `authority:` line it prints, no longer say live authority is off. Its behavior changed in
  b5ba58a: it reads the asker's mailbox in its own `read_mail`, which lists the inbox with `--full`
  (rows name the sender `from_handle` and the recipient `to_handle`), so it can verify a `Decision`
  line longer than the 200-character preview the earlier listing cut it to. Apart from that mailbox
  read and the `authority:` line, the checker's code is as before: the form, chat, record and claim
  checks, the first lines it prints and its exit codes. `tooling/evals/test_head_decision_check.py` lists the fake
  inbox as Orca does (whole with `--full`, a 200-character preview without it), adds cases for an
  answer line over 200 characters and for a row with no sender handle, and replaces its check that
  no skill names the script with a check that `dv:director-mode` names it and the one reply
  command, and that the command passes the script's own reply-form check.

Not changed: `head_request_check.py` and its tests, every other `AGENTS.md` line, and the
release notes of earlier versions (they keep the old wording as history).

## Limits

- Same-host, same-account trust, as for `head_request_check.py`: the Head's transcript and the
  claim file are files in one account on one host, so a process that writes into them could forge a
  record. The check stops a forged sender field or a quoted answer, not that. A reader on another
  host, or in another clone of the repository on this host, finds no claim file and counts
  nothing.
- The cited release tag lacks the mailbox fix until a release carries commit b5ba58a (the check
  lists the mailbox with `--full`): before that release, an answer line over 200 characters is cut and fails the form check. For a
  key like `VIL-1569/<session id>/Q1` that means an option label of 46 characters or more, and
  fewer for a longer key or number, so keep option labels under 40 characters until then.
- Until a release carries this text, the cited tag's docstring still says live authority is off and
  a Head's mailed answer stays advisory. In the live check on disposable sessions the Head followed
  the cited form anyway.
- Transfers of merge custody stay off. No Head receipt authorizes one.

Numbering: 0.101.0 is the next minor after 0.100.0, the higher of main's plugin.json version and the highest dv release or tag.
