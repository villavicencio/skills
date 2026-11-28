# dv — v0.63.3

Minor release. A repository's registered department Head can ask its Director for
`open worktree VIL-N` by Orca mail, and the Director runs the same checks, start and kickoff as
for David's own command once the Head's own chat record shows that he sent the request.
`dv:new-project` writes the `Head:` line for a new repository that has an assigned Head.

Numbering: 0.63.3 follows 0.63.0 (skills PR 144, merged), which this branch merged in. The
Director set 0.63.3 so that this PR merges after skills PRs 143 (0.63.1) and 142 (0.63.2). If a
version above 0.63.3 merges first, this version is picked again at the merge, since a release
can't go below the highest one.

Why: a Director asked David to repeat `open worktree VIL-N` even when the repository's Head had
already asked for the same ticket. David approved on 2026-11-28 that a registered Head may
request eligible starts, for Skills and for future Heads (VIL-1274). A local Orca send carries
whatever sender field its caller sets, so the request is checked against the Head's own chat
record instead (the ticket's Q1).

## Added

- **`dv:director-mode`, "Open a worktree on request", "A request from the Head".**
  - The request's form: a new send (never a reply) from one of the Head's own chats to the
    Director's address, whose subject is one line,
    `open worktree VIL-N for <owner>/<name>, request VIL-N/<chat id>/R<k>`, for a ticket of team
    `VIL` only, and whose body is that line alone, compared exactly (no space or blank line
    around it; the one newline that ends a one-line body file is allowed). Each request gets a
    new id, and the Head names it in his own reply text in that chat so the check's search finds
    the chat. He runs the send as a command line of its own: every flag of the form once, in
    any order, and no other (`--body` included), with `--type handoff` and `--from` naming the
    sending chat; literal values, except the CLI as `"${ORCA_CLI_COMMAND:-orca}"` or plain `orca`
    and `$ORCA_AGENT_SESSION_ID` in `--from`; a `--body-file` path of letters, digits, spaces and
    `._/+@%,:=-` that doesn't start with `-` or `=`; and no comment on the line. Which tool call
    runs it doesn't matter. The block is also his procedure for asking.
  - **"Announce yourself to the worktree sessions":** with a Head, the Director also sends him
    one `Director announcement, <owner>/<name>` line with its `orca_session_id:` address when the
    mode turns on, so a Head has an address for his first request.
  - The sender check, before step 1: `scripts/head_request_check.py --message <id>`. It reads
    the repository's `Head:` line and `origin`; the message from the Director's own mailbox (not
    the text shown in the chat); the form; `orca bot chats --bot "<the Head>" --all`, which must
    list the sending chat as his; and that chat's own transcript, located by `orca search`, where
    Codex's record of each command the chat ran (the command line as run, its exit code and its
    own output, whichever tool call ran it) must show exactly one command line that was that send
    alone (one `orca orchestration send` to the Director with the request line and every flag of
    the form, with no other flag, command, pipe, redirection, heredoc, comment or variable on the
    line), completed with exit code 0, its own output one Orca result with this message's id.
    The sender field a send carries proves nothing; an inbound message, a quoted command (an echo, or a send inside a longer
    command), a quote in the Head's reply text and a search hit never prove who sent a request. Then it claims the request id once, in
    `<git-common-dir>/head-requests/`. It sends nothing. First line: `VERIFIED`, `CHECK ONLY`
    (with `--check-only`, which claims nothing), `REPLAYED`, `NOT VERIFIED <check>`,
    `UNREADABLE <check>` or `REFUSED`; only `VERIFIED` goes on.
  - A refusal to an unverified sender goes to `--chat new` even with `chat reuse: on` (0.55.0):
    it carries no key or record, so "Reuse a settled chat" doesn't cover it. The check reads the
    `bot:` address on a `Head:` line that has the `chat reuse: on` field too.
  - Then step 1 runs as written, except that any failure, the ticket-state check included,
    stops the request with no question to David. Every refusal goes back to the Head: as a reply
    to his message when the script verified his sender (`REPLAYED`, or a later step's failure),
    and otherwise, never as a reply to that message, as a question in a new chat to the `bot:`
    address on the `Head:` line, with the question that verifies the sender when the script
    read a sender chat. Each unverified request also gets a one-line note to David.
  - Replay: the same request id again is `REPLAYED`; a new request id for a ticket that already
    has a worktree or a Manager stops at step 1's ownership lookup, as David's command does.
  - Steps 2 and 3 run as written (the same 2a or 2b start and kickoff prompt). Step 4's reply
    goes to the Head, and David gets a highlight for every start the Head requested, with the
    ticket and the worktree path and chat. The Manager waits for neither.
  - Limits, in the skill: the check reads a transcript file in the same account as every
    session, so it stops a forged sender field or a quoted request, not a process that edits
    the Head's transcript; two Directors on one repository could each start a different request
    for one ticket; a Head whose chats don't run on Codex has no transcript the script reads, so
    his requests are refused, and so are a Head's on another host than the Director, since the
    bot, its chats and their transcripts are read on the Director's host only.
  - The script runs the same Orca CLI as the skill's commands, `"${ORCA_CLI_COMMAND:-orca}"`:
    the one executable `ORCA_CLI_COMMAND` names, or `orca` from PATH when it is unset or empty.
  - The script's calls fit in 9 minutes (each starts only while its 60 s fit), so it always ends
    with its first line inside a 10-minute tool timeout; an unknown argument is a `REFUSED`
    first line.
- **Tests:** `tooling/evals/test_head_request_check.py` (a fake `orca` and transcripts in the
  record shapes read from real Head chats on hal (Codex's `CommandExecution` records): a genuine
  request passes once, whichever tool call ran the send; a
  forged sender field, another department's Head's chat, a forged copy of the send in an
  inbound turn or in the Head's own text, a tool call with no command record, an echo that
  prints an ok result with the id, a send
  chained, piped, fed by a heredoc or a substitution, run by another program or through `env`,
  a variable address, an extra flag, a send without `--from` or `--type`, a `--type` other
  than `handoff`, `--body` in place of or beside `--body-file`, a comment, a `#` inside a word
  before a second command, a `--body-file` path the shell would expand or read as stdin, a
  reply, a send to another session, a read of the
  Director's mailbox, an output with ok false, a failed status, a non-zero or missing exit code,
  two ids or two results, an output with a value deeper than level 8 (the output text is level
  0), a transcript line too deep for the JSON parser (`UNREADABLE`), differing records of one
  command, two matching sends (also when one record spells its type with a JSON escape),
  another agent's transcript or two transcripts among the chat's hits in both searches
  together (the request id's and the ticket's, the first 100 hits of each, so two that different
  searches name fail too), no transcript, each form mismatch (another team's ticket
  and a body padded with a space, tab, blank line or CRLF included), a message not in the
  mailbox, and no or two Heads all fail; a body that is the line and one newline, plain `orca`
  and a quoted `--body-file` path with a space pass; replays and `--check-only` claim nothing
  new; the
  check runs the CLI `ORCA_CLI_COMMAND` names, a path with spaces included, and `orca` from PATH
  when it is unset or empty), run by CI's validate job.
- **`dv:new-project`:** `--head <bot name> --head-handle <handle>`, given together and only when
  the user names the repository's Head, add a line to the bootstrap AGENTS.md that starts
  ``- Head: <name>, Orca address `bot:<name>`, Linear handle `<handle>`.`` and points to
  `dv:director-mode`; without them it has no `Head:` line. Empty values, and values with a
  trailing newline, are refused. A rerun's Head (bot and handle, or none) must be the
  checkout's, or it stops at the checkout. Each `Head:` line in the checkout's AGENTS.md must
  name one Head in full, a backticked `bot:` address and a backticked Linear handle: a line
  without both (a malformed or half-edited one) stops a rerun and says to fix that line on a
  branch, and is never read as no Head. `tooling/evals/test_new_project.py` covers
  these, and checks that `dv:director-mode`'s script reads the line.

## Changed

- **`dv:director-mode`:** David's command is his own message in the Director's chat; text that
  arrives as Orca mail or by SendMessage is never his command. With no Head, a mailed
  `open worktree` starts nothing and David hears of it in one line. "The roles", "Relay
  highlights to me", "Recommend which worktree sessions to start next" and "The Head and the
  CEO's 1%" now name the Head's start request; the last says it is neither a question nor an
  answer, and that his answers stay advisory until VIL-1193 ships.
- **README** and **plugin.json:** the `dv:director-mode` and `dv:new-project` entries, and the
  version.
- **`scripts/head_wait.py`:** `VERSION` moves to `0.63.3` with the plugin, as its test requires;
  `scripts/head_request_check.py` carries the same `VERSION`, and its test checks it too.

## Unchanged

- David's own `open worktree VIL-N`: the same checks (his yes still moves a ticket-state
  failure on), the same start and kickoff, and the same reply to him.
- With no Head, every rule still falls back to asking David, as before; the one addition is the
  one-line note about a mailed `open worktree` (Changed, above). The CEO's 1% is unchanged.
- The Head's decisions: still advisory until VIL-1193 ships. This release covers start requests
  only.
