# dv — v0.55.0

Minor release. A department's Head can opt in to settled-chat reuse with a `chat reuse: on` field
on the project's `Head:` line. With it, a question for a ticket that is mailed to him goes to a
settled chat of his that carried an earlier question for the same ticket, by
`orca orchestration send --chat <id>`, instead of opening a new chat each time. A chat that is
busy, closed, held for another purpose, waiting on an approval, ambiguous or one David asked him
to close is skipped, and the send uses `--chat new` as before. A `Head:` line without the field
keeps `--chat new` for every send. The opt-in needs the sending session to be able to read the
Head's closing list (`scripts/review_chat_tabs.py` in his bot folder); a session that can't
read it sends to `--chat new` while it can't. This repo's `Head:` line sets the field: the Head of Skills
opted in on 2026-11-28 (VIL-1271). The other thirteen skills have no behaviour changes; their
version moves to `0.55.0` only because the suite is released as one plugin.

Numbering: 0.55.0 follows 0.54.0 (skills PR 134, merged).

Why: every forward to the Head opened a new chat, so each question left one more tab that only
David can close (Orca 1.4.277 has no CLI command that closes an ordinary bot chat). On
2026-11-28 David picked out 12 finished Head of Skills tabs to close and asked the Head to own
the cleanup. Closing ordinary chats is tracked separately (VIL-1272); this release stops making
a new one for each follow-up question.

## Changed

- **`dv:director-mode`, "The Head and the CEO's 1%", the `Head:` line.** Defines the
  `chat reuse: on` field, with one prerequisite: the sending session can read the Head's
  closing list; while it can't, its sends go to `--chat new`. Without the field, nothing in these
  skills changes: every send uses
  `--chat new`, and the record gets no new line. Reuse changes only where the mail lands; the
  keys, the record, the approval rules, who decides and the Head's scheduled jobs (fresh
  sessions) stay as they were.
- **`dv:director-mode`, new bullet "Reuse a settled chat".** The one copy of the route rule. The
  route is picked before the record is claimed at `sending` (for a closeout item, just before the
  send), and it never waits: a check that can't run means `--chat new`.
  - The candidate is the chat on the `Answered in:` line of the newest Head record for the ticket
    that has one (and whose `Chat:` value is `new` or exactly that chat id). Only his answer fills that line, so the chat carried an earlier question for
    this ticket and its answer was delivered (settled).
  - No record on the ticket may have that chat id as its `Chat:` value with `Answered in: none`
    (a question still open there), and one turn sends a chat at most one mail. Nor may the chat
    be on any route the sender knows of for the question's original key: the `Chat:` or
    `Answered in:` line of any record for the original (whoever posted it), the item's `Mail:`
    routes in every closeout note copy it holds or can read (the closing session's saved copies;
    for the Director, the notes it received and the saved copies it read), and its own earlier
    mails, whose routes it now writes in its written state beside their hop keys.
  - The chat's own state, read in the turn of the send: `orca bot chats --bot <name> --json`
    has exactly one chat whose `id` is the chat id, not Home, not the sender's own chat, not
    closed, and its `lastAsked` subject
    starts with the ticket's id and a space (after any `Re: `), so it was last asked about this
    ticket; its id is not one of the `IDS` lines of the Head's closing list
    (`scripts/review_chat_tabs.py` in his bot folder), matched as a whole line with
    `grep -c -x -F`, so an id inside a longer string or a comment doesn't count. An `awk` shape
    check first confirms that the `IDS` block holds only bare ids, one per line; a file that
    can't be read or is malformed fails the check, so that send goes to `--chat new`;
    `orca agent show` shows it open in exactly one place, a chat in state `done`; its inbox has no unhandled mail;
    and `orca bot item list --chat <id>` shows no open item.
  - His answer comes from `orca_session_id:<chat id>` with `payload.requestId` equal to the
    send's message id; the sender then writes that chat id on its record's `Answered in:` line.
  - A failed or unclear mail to a reused chat is handled as one to `--chat new`: never mailed
    again by any route. A closeout item's later send under a new hop key picks its route afresh,
    and the route exclusion above keeps it off every chat it knows an earlier mail of the item
    went to.
  - Every id (chat id, message id, route) matches only as the whole value, compared exactly.
  - Reuse moves no approval: an `Approved by:` field counts only for the exact choice it names.
- **`dv:director-mode`, "A record on the ticket for each Qk".** With `chat reuse: on`, the record
  has a second line, `Chat: <new, the reused chat's id, or none>. Answered in: <the chat id his
  answer came from, or none>.` Step 1's claim names the picked route, and step 3 now says a
  failed mail is never mailed again by any route, `--chat <id>` included. A `held` record gets
  `Chat: none`.
- **`dv:director-mode`, "Forward" and "His answer".** Forward's `--chat new` becomes
  `--chat <id>` when "Reuse a settled chat" finds a chat. On his answer, the Director first fills
  its record's `Answered in:` line.
- **`dv:manager-mode`, "With no Director that can be verified".** The straight send to the Head
  takes the same route rule and fills `Answered in:` on its own record.
- **`dv:closeout`, "With a Head", "Mail to him".** An item with a ticket takes the same route rule
  just before each send, with the CLI path closeout already uses; its record names the route and
  gets `Answered in:` when his answer arrives. The item's `Mail:` entry now records each send's
  route. A later send of the item skips every chat on those routes and every chat named
  (`Chat:` or `Answered in:`) on any Head record for the item's original key, so it never goes
  back to a chat that carried the item, including through the Director's own mail of it.
- **`AGENTS.md`.** This repo's `Head:` line gets `chat reuse: on`, citing the Head's opt-in.

## Not in this release

- Closing finished ordinary Head chats (VIL-1272; the Head owns the capability watch and the first
  disposable close).
- Any change for a Head whose line has no `chat reuse: on`.
- A lock across senders: two senders can pick one chat at nearly the same time, and he then gets
  two questions in one chat, each under its own keys.
- Reuse for a closeout with no ticket: it always uses `--chat new`.
- Excluding a route no note copy, record or written state shows (another sender's mail whose
  record never posted): he may then get one item twice in one chat, as advice under two keys.

## Checked

Read-only, on hal with Orca 1.4.277, 2026-11-28:

- `orca bot chats --bot "Head of Skills" --json` gives each chat `id`, `title`, `lastActivityAt`,
  `lastAsked`, `lastSaid`, `home`, `self` and `closed`; `--all` adds closed chats with a `reason`.
  It shows nothing about busy, held or waiting-on-approval chats, so those come from
  `orca agent show` (`places[].state`: `working` or `done`), `orca orchestration inbox
  --terminal orca_session_id:<id>` (`handled`) and `orca bot item list --chat <id>` (open items,
  such as one at `needs_you`).
- Earlier answers from his chats came from `orca_session_id:<the chat's id>`, with
  `payload.requestId` equal to the question's message id and `payload.botAnswer.from` his name.
- The Head's `scripts/review_chat_tabs.py` lists the 12 chats David asked to close, in `IDS`.

Not yet tested live: no question was sent to a reused chat before merge. The first real reused
question and its answer go to Skills Home after the merge (VIL-1271).
