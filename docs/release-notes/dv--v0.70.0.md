# dv — v0.70.0

Minor release. `dv:director-mode` gains a third way to start a ticket's worktree session: David's
own answer on an Orca bot's item, to an ask in a fixed form that names one ticket and this repo,
checked from Orca's own record of the item and claimed once. Only `dv:director-mode` changes.
The other fifteen skills have no behaviour changes; their version moves to `0.70.0` only because
the suite is released as one plugin (and the `VERSION` in
`plugins/dv/skills/director-mode/scripts/head_wait.py` and
`plugins/dv/skills/director-mode/scripts/head_request_check.py` with it).

Numbering: 0.70.0 follows 0.68.0, the highest dv version on main when this branch was cut. Open
PR 150 claims 0.69.0, so this release skips it.

Why: a Director verified David's approval of a single start on a bot's item, but the rule then
required David to type `open worktree VIL-N` again in the Director's chat, or the Head to mail a
verified request. David approved adding the route on 2026-11-29 (Orca item 151, owner event
e2399 answering e2397). VIL-1321.

## Added

- **`dv:director-mode`, "Open a worktree on request", new block "An owner-approved start".**
  - **The ask's form**, which any bot (the Head or another) follows to ask David, one question
    alone in an `orca bot item set` command:
    question `Owner-approved start: may the Director of <owner>/<name> open worktree VIL-N?`,
    options `Open worktree VIL-N in <owner>/<name>` and `Do not start VIL-N`, in that order,
    with no detail, no third option and no `--multi`. The context is never read. An ask in any
    other words, item 151's included, authorizes no start; one written before this release
    counts only if it is in this form.
  - **The notice:** once David answers, the bot gives the Director one line,
    `Owner-approved start: item <item>, answer <event id>`, by Orca mail to the address in the
    Director's announcement (only the Head gets one, so another bot passes the line to the Head),
    or David types it in the Director's chat. The Director takes only the two ids from it,
    whoever sent it.
  - **No new reason to ask David:** a bot puts a start to him in this form only where it would
    ask him for that start anyway.
  - **The check, before step 1,** run from the main checkout:
    `python3 -I plugins/dv/skills/director-mode/scripts/owner_start_check.py --item <n> --answer "<event id>"`.
    Steps 1 to 3 then run as for David's own command, except that a failure in step 1 stops the
    start with no question to David, and a receipt takes step 4's place.
  - **A stricter fall back from 2a to 2b, for this route only:** 2b runs in a failed 2a's place
    only when every 2a reply (a retry's and a lost reply's error included) can be read and its
    `effects` and `residualResources` are empty lists, and `git worktree list` shows no new
    worktree for the ticket. Anything else, unreadable evidence included, is a `Partly started`
    receipt with no 2b, so a second session never starts beside something a failed 2a left.
  - **A receipt for every outcome,** one of three lines: `Started`, when step 2's start command
    succeeded (with what step 4 leaves to David, a session that may be a terminal included);
    `Partly started`, when a failed 2a doesn't pass that test, or a failed 2b's
    `git worktree list` shows a new worktree for the ticket (its session `unknown`) or can't run,
    naming what was left and the close or recovery it needs (a rerun of the approval is
    `REPLAYED`); and `Refused … nothing started`, written only when the start
    stopped before step 2's start command ran, or when 2b (alone, or after a 2a that passed the
    test) failed and `git worktree list` shows no new worktree for the ticket. The line goes
    to a Linear comment on the ticket (the durable receipt) only when the script named the ticket
    (`VERIFIED` or a `request:` line), to a status mail to the bot that asked, by its `bot:`
    address from Orca's record (never a reply to the notice), only when the script printed a
    `bot:` line, and always to David as a highlight. A run that stops before the script's bot
    check passed prints neither line, so its receipt goes to David alone.
- **`plugins/dv/skills/director-mode/scripts/owner_start_check.py`.** It reads `origin`, `orca bot item show <n>` (up to 100
  pages of events, which is 5,000 events: Orca gives at most 50 a page, with `nextCursor`, and
  the pages must end at the item's `lastEventId`; a larger item reads as `UNREADABLE item`) and
  `orca bot list`. It passes only when the item's bot is one this host lists;
  the event is a comment whose actor is exactly `{kind: owner, device}`; it answers an earlier ask
  on the same item written by the item's own bot; the ask is in the form, for one `VIL` ticket
  and this repository; the answer's text is the start option exactly; and no other owner event
  answers that ask. Then it claims the answer once in `<git-common-dir>/owner-starts/item-<n>--<event id>.json`.
  First line: `VERIFIED`, `CHECK ONLY` (`--check-only`, claims nothing), `REPLAYED`,
  `NOT VERIFIED <check>` (`repo`, `bot`, `answer`, `ask`, `form`, `choice`),
  `UNREADABLE <check>` (`repo`, `item`, `bot`, `claim`) or `REFUSED`, with `request:` and `bot:`
  lines, once those checks passed, for the receipt to name.
  It sends nothing and changes nothing in Orca.
- **Tests:** `tooling/evals/test_owner_start_check.py`, with a fake `orca` serving items in the
  record shapes read from real items on hal (100 checks).

## Changed

- **`dv:director-mode`, "Open a worktree on request":** the paragraph that makes the command
  David's only as his own message in the chat now names both other starts, the Head's request
  and the owner-approved start, and the notice line is named beside step 2c as a request this
  section answers. Step 1's ticket-state check and step 4's reply say what an owner-approved
  start does instead.
- **`dv:director-mode`, "The Head and the CEO's 1%", "A start request from him":** a notice of an
  owner-approved start that the Head mails is not his request; only David's answer, checked, can
  start that one.
- **`dv:director-mode`, "The roles", "Relay highlights to me", "Announce yourself to the worktree
  sessions" and "Recommend which worktree sessions to start next":** each names the new route
  beside the Head's request.
- **README** and **plugin.json:** the version.

## Unchanged

- David's own `open worktree VIL-N` in the Director's chat and its checks.
- "A request from the Head" and `plugins/dv/skills/director-mode/scripts/head_request_check.py`
  (only its `VERSION` moves).
- `dv:manager-mode`, `dv:closeout`, `dv:groom` and every other skill's text.

## Known limits

- The check reads up to 100 pages of an item's events (5,000 events). A larger item reads as
  `UNREADABLE item` before the bot check, so the script prints no `bot:` line and the refusal
  reaches David alone, with no ticket comment and no bot mail. A new ask, on a new item, comes
  from David, or from the bot once he asks it for one.
- The check trusts Orca's `owner` actor to mean an answer made in David's app. A process in the
  same account that writes Orca's own store could forge one; the check stops a relayed or quoted
  approval, a bot's own words and a forged notice, not that.
- The ask's context and David's plain comments on the item are not read: a comment that takes an
  approval back is not seen (a second answer to the same ask is, and refuses). An answer has no
  expiry until it is claimed.
- Item numbers are per computer, and the item, its bot and the claim are read on this host only.
- No ask written so far is in the form (item 151's and Code Review item 115's included), so none
  authorizes a start; the Engine trial in Scope step 3 of VIL-1321 needs a new ask in the form,
  answered by David.
- Only the Head gets the Director's announcement, so another bot has no address to mail the
  notice to: it passes the line to the Head, or David types it.
- The stricter 2a-to-2b fall back is this route's only. Step 2's shared gate, which David's own
  command and the Head's request use, still checks only for a worktree; that gap is outside
  this release.

## Checked

- `python3 tooling/evals/test_owner_start_check.py` and
  `python3 tooling/evals/test_head_request_check.py` pass.
- On hal (Orca 1.4.277), read-only: `orca bot item show` returns `result.item` and
  `result.events`, at most 50 events a page with `nextCursor` equal to the page's last event id,
  `--after <id>` for the next page, and the last page ending at `item.lastEventId` (item 4: 153
  events over four pages); an owner answer is `{kind: owner, device}` with `data.text` and
  `data.answers`; a plain comment has `data.plain`; an ask of several questions is answered in
  one combined text. The script run with `--check-only` on item 151's e2399 prints
  `NOT VERIFIED form`, and on its plain comment e2408 `NOT VERIFIED answer`.
- `agentskills validate`, the placeholder check, the version-parity checks and the release dry-run
  pass locally.
