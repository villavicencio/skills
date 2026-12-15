- **A verified Head receipt** settles a Head-only question as the Head's decision. It is the only
  way an answer of his settles a Head-only question: every other answer of his, a mailed one that isn't
  verified and a reply under a record included, is advice ("His answer"). This is the one copy of
  the rule and of the set it covers; `dv:manager-mode`, `dv:groom` and `dv:closeout` point here.
  The receipt rests on `scripts/head_decision_check.py` (stdlib Python; it sends nothing and
  changes nothing in Orca). It reads the answer from the asking session's own mailbox, checks that
  `orca bot chats` lists the sending chat as the Head's and that the chat's own transcript shows
  one `orca orchestration reply` of an exact form to that question, and claims the question once.
  It trusts what one account on one host can write (its docstring's Limits).
  - **The Head-only set** is the one list of what a receipt settles. It settles a choice only when
    "What no default decides" gives that choice to "a verified decision of the Head's", and only
    these, each named by the kind its scope states: `target`, `split`, `13 split` (how to split a
    ticket pointed 13: every option splits it), `pull condition`, `no milestone` (a new milestone
    fork's "No milestone" answer, asked among options none of which creates a milestone),
    `irreversible choice` and `safety-boundary decline` (declining a high or critical finding on a
    safety boundary). It never settles one of the CEO's 1%, a choice a written rule
    reserves for someone's explicit yes, keeping a ticket pointed 13 whole, creating a milestone,
    who merges a PR or any transfer of merge custody: each stays exactly as its own text says. A
    question that has one of those among its options (a 13 kept whole, a milestone created), or
    that needs an `Approved by:` field, is not asked in the receipt form and never gets a receipt:
    it goes as "Forward" says. So a fork that offers a 13 kept whole or a milestone created goes
    as "Forward" says, and its Head-only part, how to split or "No milestone" against an existing
    milestone, can be asked as a receipt question of its own under its own Qk.
  - **Who asks.** The session that holds the question asks and runs the check itself, because
    the check works only in the session whose ID is in the key, on mail delivered to that
    session. Every session's question still comes to you first ("Answer a worktree session's
    question"). For one in the set you reply `Ask the Head, VIL-N, Qk: <the way forward>` in place
    of forwarding it, and mail and post nothing yourself. The session (a Manager, or a `dv:groom`
    run from its worktree session) then sends the Head the question below under its own original
    key, `VIL-N/<its session ID>/Qk`, keeps the record that "A record on the ticket for each Qk"
    gives a straight send (`dv:manager-mode`, "On `Ask the Head`"), and runs the check.
    In Skills, "Silent Director" replaces your instruction only after both silent waits.
    The same asker, exclusions, receipt checks and one-settlement rule apply. The
    question went to a Director first, and that earlier send doesn't stop this one: step 1's
    "never sent before" counts only a send to him for it. Your own
    question in the set is asked by you, as its own asker, under your own original key. A check run
    by another session, and a result pasted or quoted from one, settle nothing. A closeout
    session's mail goes under a hop key `Hk`, which the check refuses, so its questions get no
    receipt (`dv:closeout`, "Mail to him").
  - **The question** goes by the command "Forward" gives, with `--type question` and always
    `--chat new`: a receipt question never reuses a chat ("Reuse a settled chat" is for his other
    mail), and it is sent under the record's steps 1 to 4. Write its body file first, before you
    post the record at `sending` and before the send, since it is the `--body-file` and the record
    carries it; keep its path in your written state. The file, outside the repo, holds
    this and nothing else, every line ending with a newline:

    ```text
    Question, VIL-N, Qk
    Key: VIL-N/<session ID>/Qk
    1. <label> | scope: Head-only: <kind>. <what choosing this option settles, in one line>
    2. <label> | scope: Head-only: <kind>. <what choosing this option settles, in one line>
    ```

    The options are numbered 1, 2, ... in order, and each scope starts `Head-only: <kind>.` with a
    kind from the set. A label is unique, and no label or scope starts or ends with a space or
    holds a control character; a label also holds no double quote or `|`. The docstring of
    `head_decision_check.py` is the exact format, and the check refuses a body in any other format
    (it doesn't read the `Head-only: <kind>.` prefix: that is the asker's claim of class, which
    "Eligibility" below has the asker and a later reader check). The way
    forward, each option's reasons (`none` for an option that has none), every quote (as an
    excerpt, with the rules "Forward" gives) and the sources go in the Head record comment on the
    ticket, never in the body. That record is the one "A record on the ticket for each Qk" gives,
    with its `Question:` line holding them. A receipt question is never one of the CEO's 1%, so
    that line has no `CEO's 1%:` line ("Forward" writes it only as `yes`), and it never asks for
    an `Approved by:` field. The record also carries the body exactly as sent, so that a later
    reader can read the question itself: after the `Question:` line and its excerpts, a `Body
    sent:` line and then the body in a `text` code block (a fence of backticks longer than the
    longest run of backticks in the body, never fewer than three), every body line as it is. It is
    posted with the record at `sending` (the body file already exists then) and stays through every
    update. The record's last line
    is not the one an ordinary record ends with: it is `Receipt question: reply with the command
    below, not with "Answer from the Head".` followed by the one reply command, and it is added
    when the record moves to `sent` (step 2 of the record's procedure), because the command
    carries the question's message id, which doesn't exist while the record is at `sending`. The
    reply command goes on its own line, in a code block (a `text` fence, as "The one reply
    command" below shows it), under the `Receipt question:` line. At `sending` the record has no
    last line of that kind.
  - **The subject** is one line: `VIL-N Qk: <the question in one line>. Record: <the record
    comment's link>. Reply form: plugins/dv/skills/director-mode/scripts/head_decision_check.py at
    dv--v<version>, lines <a>-<b>; the hash: lines <c>-<d>.` The record comment's link is the URL
    of the comment as the call that posted it returned it, never one built by hand (when that call
    returns none, name the ticket and the comment's full id instead). The line numbers come from
    the script at the tag the subject cites, read with `git show`, never from a checkout or a
    plugin directory that may be ahead of the release, whose line numbers can differ from the
    tag's. At send time: `<version>` is what
    `python3 -I "<this skill's directory>/scripts/head_decision_check.py" --version` prints after
    `dv `; make sure the tag `dv--v<version>` is in a clone of the repository that publishes dv
    (`git fetch origin tag dv--v<version>` when it is missing); then run
    `git show dv--v<version>:plugins/dv/skills/director-mode/scripts/head_decision_check.py`, and
    take every number below from that output. Lines `<a>` to `<b>` are the docstring's items 3 to
    5 (the answer line, the chat and the record): `<a>` is the line number `grep -n -E '^  3\.
    form '` prints on that output, and `<b>` is the one `grep -n -E '^  6\. claim '` prints, minus
    1. Lines `<c>` to `<d>` are the docstring's definition of the hash (sha256 of the body's UTF-8
    bytes, with no normalization): `<c>` is the line number `grep -n -F 'sha256 of the body'`
    prints, and `<d>` is the one `grep -n -F 'own record shows.'` prints. Read all of it at send
    time, never from memory or an earlier send. When the tag can't be fetched or read, or a
    grep prints no line, mail nothing to him: send the Director a highlight that the question
    can't be cited, and leave it pending on its way forward. He follows the form when the subject
    points him to the checker itself at a release tag; a subject that only spells the form out
    was declined.
  - **The one reply command,** and nothing else, is:

    ```text
    "${ORCA_CLI_COMMAND:-orca}" orchestration reply --id '<the question's message id>' --body-file '<an absolute path of letters, digits and . _ / - only>' --json
    ```

    The file holds one line, `Decision VIL-N/<session ID>/Qk: option <n> "<label>"; question
    sha256 <hash>`. Not `"$ORCA_CLI_COMMAND"` (the check refuses that spelling), no inline
    `--body`, no `--from`, no pipe; any other form is not counted.
  - **The question record file.** Right after the send returns its message id, write a JSON file
    outside the repo with exactly these three keys, and keep its path in your written state:
    `{"question": "VIL-N/<session ID>/Qk", "messageId": "<the send's message id>", "body": "<the
    body exactly as sent>"}`, the body being the body file's content. The check takes the options,
    and the hash its answer must carry, from this body only. A send that fails or returns no
    message id leaves no such file, and step 3 of the record's procedure stands: never mail it
    again.
  - **A question record file that is missing after a send** (the session stopped between the send
    and the file, or the file is gone) is rebuilt, never sent again, from the body and the
    message id:
    - the body is the body file's content; when that file is gone, the `Body sent:` block of your
      Head record for the key, which is the same bytes (the check refuses it if it isn't: its
      hash must be the one the answer carries);
    - the message id is the record's `Send result` when the record is at `sent`. When the record
      is still at `sending` (the session stopped after the send, before the update), it is the
      `thread_id` or the `payload.requestId` of a mail in your own mailbox whose body is a
      `Decision` line for the key (`orca orchestration check --all --json`); when both fields are
      there and differ, or no such mail has come, no file is built, the record is handled as step
      3 of its procedure says (`unclear`, never mailed again), and the question stays pending.
    The check itself refuses a message id that isn't the one the Head's reply answers, so a
    rebuilt file can't settle another question. Write the rebuilt file as above, then run the
    check.
  - **Checking an answer.** Read your own mailbox (`orca orchestration check --json`) and run
    the check on each mail whose body is a `Decision` line for the key, whatever its sender, type
    or payload. Mail in the same batch that is not a `Decision` line for the key goes the way this
    session handles any mail. `orca orchestration check --all --json` lists recent mail without
    marking it, to find an answer read before. The check decides whether it is the Head's answer to this question, and a mail
    that is no answer gets a `NOT VERIFIED` line and settles nothing. In this session, from a
    worktree of the repository whose git common directory holds the claim ("A later reader"; use
    the same repository for every check of one question, since another clone doesn't see its
    claim), run `python3 -I "<this skill's directory>/scripts/head_decision_check.py"
    --question <the key> --question-file <the question record file> --message <the mail's
    message id>` and read its first line:
    - `VERIFIED <key>: <option>` means the run claimed the question: it settles it as the Head's
      decision, for that option and its scope, once "Eligibility" holds and "One settlement per
      original question" says this claim settles. Only this does. `CHECK ONLY` (`--check-only`)
      claims nothing and settles nothing, so never run the check that way to settle a question.
    - `REPLAYED <key>` means the question was claimed before, by the claim the line names: use
      that claim, read as "A later reader" says. The answer in hand settles nothing new. One case
      needs a step: the claim's `asker` is `orca_session_id:` followed by this session's ID, and
      the ticket (`list_comments`) has no receipt comment for the key. The earlier run stopped
      between the claim and the comment, and since it posts the comment before it applies
      anything, nothing was applied, unless the claim lost: a claim with no comment may be one
      that "One settlement per original question" says settles nothing, and replaying it would
      apply a second decision. So first make that check on this claim, and "Eligibility" below;
      when either fails, post nothing, apply nothing and send the highlight that section names.
      When both pass, post the receipt
      comment from the claim's fields, in the form "The receipt comment" gives (`option`, `label`,
      `scope` word for word, `answerMessage`, `questionSha256`, the claim file's name, this
      session's ID, and `Re-asks:` when the key's Head record says `Re-sent: yes`), and then do
      what "After `VERIFIED`" says, once, with the claim's `answerMessage` as the answer's
      message id. When a receipt comment for the key is already there, nothing new happens. When
      the claim's `asker` is another session, only a later reader may use it.
    - `NOT VERIFIED form` or `NOT VERIFIED record`: he replied in another form.
    - `NOT VERIFIED chat` or `NOT VERIFIED mail`, or any other `NOT VERIFIED`: the answer is not
      the Head's, or not an answer addressed to this session.
    - `UNREADABLE`: the check couldn't read something (a transcript, the mailbox, a claim write).
    - `REFUSED`: nothing was read; the key, the question file or the message id is wrong, or the
      key names another session's ID (a question asked before a restart under a new session ID
      can't be checked here, so it stays pending).
  - **Eligibility** is the one check of whether a receipt may settle its question. The asker makes
    it before it posts or applies anything for a claim (after `VERIFIED`, and after a `REPLAYED`
    that needs a receipt comment), together with "One settlement per original question", and
    every later reader makes both before counting a receipt. The
    claim doesn't show it: the check doesn't read the `Head-only: <kind>.` prefix, and field
    equality between a comment and a claim says nothing about the question. It is made on the
    question's own body: for the asker, its body file; for a reader, the `Body sent:` block of the
    Head record for the key, which counts only when the sha256 of its UTF-8 bytes (every line
    ending with a newline, as the check hashes the body) equals the claim's `questionSha256`.
    A record with no such block, or none that matches, leaves the receipt counting nothing. It
    holds only when all of these do:
    - every option's scope starts `Head-only: <kind>.` with a kind from the Head-only set, and the
      chosen option's number, label and scope are the claim's;
    - the question is not one of the CEO's 1%: the key's Head record has no `CEO's 1%:` line, and
      no option is one of the five;
    - no option is a choice a written rule reserves for someone's explicit yes, keeping a 13
      whole, creating a milestone, who merges a PR or a custody transfer: judge every option, not
      only the chosen one, since any one of them sends the whole question Forward, so a receipt
      question has none; and
    - the question needs no `Approved by:` field: the record's `Question:` line asks for none and
      no option needs one.
    A check that fails or can't be made means the receipt settles nothing: the asker applies
    nothing and posts no receipt comment, and a reader counts nothing. Either sends the Director a
    highlight with the key, the check that failed and the answer's message id, which brings it to
    me (a Director that finds it relays it to me as a highlight; a closeout session lists the
    decision as open in its note, with the same three).
  - **After `VERIFIED`,** in the same turn, when "Eligibility" holds and "One settlement per
    original question" says this claim settles: post the receipt comment,
    then apply the choice (undoing the way forward where it differs; the comment goes first, so a
    missing one means nothing was applied), and send the Director a highlight with the check's
    first line and the answer's message id (when the Director is the asker, relay it to me as a
    highlight instead). The record keeps `Answered in: none`, so a receipt
    question's chat is never picked by "Reuse a settled chat"; the fill rules for `Answered in:`
    elsewhere (step 4 of "Reuse a settled chat", "His answer") don't apply to it. The receipt comment is the one
    record of the decision on the ticket: post no call-line comment besides it
    (`dv:manager-mode`'s "Record each call the Director made for me" is for a call the Director
    made, and the Head decided this one). The PR-body line, a `dv:groom` Decisions line and a
    closing record that name the decision cite the receipt comment's link, as their forms say.
  - **The receipt comment** is a comment of the asker's own on the question's ticket, posted once:
    `Head receipt, VIL-N, Qk. Key: <the key>. Option: <n> "<label>". Scope: <its scope, copied
    word for word, with no period or other mark added after it> Answer: <the answer's message
    id>. Question sha256: <the hash>. Claim: <the claim file's name>. Posted by: <your session
    ID>.` The check's output names the hash and the claim file's path; the file's name is
    `<VIL-N>--<session ID>--Qk.json`. The scope in the comment is the text between `Scope: ` and
    the last ` Answer: ` of the comment, and a reader compares it with the claim's `scope` word
    for word. The receipt of a wrong-form re-ask (the one under the next Qk, below) adds `Re-asks:
    <the original key>.` right after `Key: <the key>.`; no other receipt has that field.
  - **Where a claim lives, and who can read it.** The check writes the claim into the git common
    directory of the repository it ran in, on this host: `<git-common-dir>/head-decisions/<the
    claim file's name>`. Every worktree of that repository shares that directory; another clone
    of it, even on this host, has its own and doesn't see this one.
  - **A later reader** (a successor session, you at a closeout, a closing record's author)
    counts a receipt only from a worktree of that same repository. It reads the claim file at
    `<git-common-dir>/head-decisions/<the claim file's name>` (`git rev-parse --path-format=absolute
    --git-common-dir`) and checks that: the comment's `Claim:` name is the one its `Key` gives,
    `<VIL-N>--<session ID>--Qk.json`; the ticket and Qk in the comment's first sentence are the
    `Key`'s; `question`, `option`, `label`, `scope`, `answerMessage` and `questionSha256` equal
    the comment's `Key`, `Option` (number and label), `Scope`, `Answer` and `Question sha256`;
    the claim's `asker` is `orca_session_id:` followed by the comment's `Posted by`; and the
    session ID in the key is the one `Posted by` names. It then makes the "Eligibility" check on
    the body in the key's Head record. When the comment has `Re-asks:`, it also checks the
    lineage: the Head record for the re-ask's key says `Re-sent: yes` and names the original's
    Qk; the original key and the re-ask's key have the same ticket and the same session ID; the
    re-ask's body has the same options and scopes, in the same order, as the original's body (both
    are in their Head records' `Body sent:` blocks). Every receipt, with `Re-asks:` or without,
    also passes "One settlement per original question": a re-ask's receipt counts only when the
    original key has no earlier claim, and an original's receipt only when no re-ask of it has an
    earlier one. A receipt without `Re-asks:` settles only its own key. A comment alone proves
    nothing, since a ticket comment can't show who wrote it. A claim the reader can't read (another host, another
    clone of the repository, a missing file), can't match, or whose question fails any check here
    leaves the question pending; a failed "Eligibility" check or a claim that loses under "One
    settlement per original question" also sends the highlight that section names. Removing
    a worktree doesn't touch `head-decisions/` under the git common directory, and nobody deletes
    a file there by hand.
  - **A failed check fails closed:** the question stays pending on its way forward ("The way
    forward"), and it never becomes `Ask David` or `Held for David`, since it is still the
    Head's. One exception per original question, for a wrong form (`NOT VERIFIED form`, or `NOT
    VERIFIED record` saying no reply answered the question with this message): ask once more,
    straight to him, under your next Qk: a new record whose `Question:` line
    says `Re-sent: yes` and names the old Qk, a body with the same options and scopes, in the same
    order, as the first ask's (only its `Key:` and header lines name the new Qk), a subject that
    cites the checker again, and a highlight to the Director; a second wrong-form reply leaves it
    pending. Its receipt comment, if it verifies, adds `Re-asks:` and the original key ("The
    receipt comment"), and a later reader checks that link ("A later reader"). For `UNREADABLE`, run
    the check again in a later turn, up to 3 runs in all over at least 30 minutes (stop the timer
    you start for it by its task id), and ask nothing again. An answer from a chat that isn't the
    Head's (`NOT VERIFIED chat` or `mail`), and a question he answered more than once (`NOT
    VERIFIED record` saying so), is never re-asked: send the Director a highlight naming it and
    the answer's message id, and it brings it to me. For `REFUSED`, fix the arguments and
    run again.
  - **One settlement per original question.** The first `VERIFIED` claim settles it. This is one
    check, made by every path that would settle a receipt question before it posts or applies
    anything: after `VERIFIED`, a `REPLAYED` recovery that would post a missing receipt comment,
    and a later reader. Read every claim for the original key and for its re-ask in the same
    `head-decisions/` folder: `<VIL-N>--<session ID>--Q<k>.json` for the original's Qk, and for
    each other Qm of that session on the ticket whose Head record says `Re-sent: yes` and names
    that Qk. The claim with the earliest `claimedAt` settles; equal times settle neither. Go on
    only when the claim in hand is the one that settles. A later,
    different `VERIFIED` claim for the same original question (a re-ask's, or a late answer to the
    first ask) settles nothing: post no receipt comment for it, apply nothing (a reader counts
    nothing), and send the Director a highlight, which brings it to me (a Director relays it to
    me; a closeout session lists the decision as open in its note). A late answer to a question
    already settled another way changes nothing already done.

See [The Head and the CEO's 1%](../SKILL.md#the-head-and-the-ceos-1) for routing and approval rules, and [Head routing](head-routing.md) for recording and forwarding.
