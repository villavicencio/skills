# dv — version to be assigned (VIL-1219)

Minor release. A PR that passed MergeWren now goes to the Director as a merge handoff that starts
with a record on the ticket. Only the Director that record names may merge it: a Director
announcement or a restart into another Orca session never moves it. With a Head, his independent
wake recovers a missed acknowledgement through that same Director, only while the PR is open at
the reviewed head, or records the PR as held with a named holder and a timed next check, which
arms even when the Director has no Orca address.
Before any merge the Director rechecks the PR's gates fresh, and after it sends the Manager one
report with the landed commit and version. `dv:director-mode` and `dv:manager-mode` change, with
`scripts/head_wait.py` and its tests; the other fourteen skills have no behaviour changes, and
their version moves to the number assigned at release only because the suite is released as one plugin.

Numbering: not chosen yet. This file is named `dv--pending-vil-1219.md`, not `dv--v<version>.md`,
so it does not collide with the notes of releases already on main (0.55.0 from skills PR 135,
0.55.2 from PR 140). The Director assigns the version; then this file is renamed to
`dv--v<version>.md` and the plugin, every skill, `head_wait.py`'s `VERSION`, the README row and the
notes path in `tooling/evals/test_head_wait.py` move to it. Open PRs claimed 0.56.0 (PRs 136 and
139) and 0.57.0 (PR 138) on 2026-11-28.

Why: on 2026-11-26 skills PR 111 passed review at 12:57 AM PT and merged at 8:40 AM PT. The home
Director was blocked by an open Orca prompt and never acknowledged the worktree session's
handoff, nothing noticed for 7 h 43 min, and the releases behind it waited (VIL-1219).

## Added

- **The merge handoff record** (`dv:manager-mode`, "Highlights", "The merge handoff"). Before it
  hands the PR over, the Manager posts one comment on the ticket per reviewed head:
  `Merge handoff, VIL-N. Key: <owner/repo>#<N>@<reviewed head>. Repo: … PR: … Reviewed head: …
  Manager: <name>, <Orca session address>. Merger: <the verified Director's name>, <its Orca
  session address, or unknown>. Acknowledge by: <15 minutes later, UTC>.` The Merger is the one
  session that may merge the PR at that head. Only a later record at a new reviewed head supersedes
  it; a second record at the same head moves nothing, and the Director reads the first. The handoff
  itself goes by SendMessage, names the record's link and asks for
  one line back, `Merge handoff taken, VIL-N: <key>.`; a send that went through, or silence, is not
  that line. A hand-back from the Merger (a `Merge held` reply naming the Manager as holder) ends
  the Manager's wait: it fixes what is named and posts a new record for the new head.
- **The Director's Orca session address.** It outlives a restart of the Director's ListAgents
  name and `from` address, and it is how the Head reaches it. The Director's announcement now
  carries it (`Orca session: orca_session_id:<id>`), and a Manager that verified the Director
  without an announcement asks for it once (`Director address, VIL-N:`), which the Director
  answers with one line. It is recorded with or without a Head: it is how a Director verified
  later is matched to a record's Merger.
- **An announcement never moves a merge handoff** (`dv:manager-mode`, "A Director announcement"
  and "The merge handoff", step 4). An announcement whose probe passes still makes its sender the
  Director for the session's highlights and questions, as before: held highlights go to it, and
  each waiting question is re-sent to it. A merge handoff with no acknowledgement yet goes
  again, by the repeat send below, only when the announcer's Orca session address is the
  record's Merger address (the same Orca chat, restarted), under the same record. Otherwise, or
  when either address is unknown, the PR stays
  held by the record's Merger: the Manager posts no new record, sends the handoff line to no
  other session, and says `Merge handoff held, VIL-N: <key>. Holder: … Reason: … Next
  check: …` in its chat and as a highlight, which the Director relays as information. The same
  holds after a failed send and a new verification, judged once the new Director's `Director
  address` reply has come (or 10 minutes passed without one). A ListAgents name, a `from`
  address or any other alias never identifies the Merger. A record whose Merger address reads
  `unknown` gets its
  first handoff and is never sent again, to anyone (not after a failed send, a restart, an
  announcement or a hand-back): it stays held, under the Head's timed recheck (with no Head,
  David's), until a new record at a new reviewed head. The Manager posts the record only once the
  Director's Orca session address is known or can't be (its announcement, its `Director address`
  reply, or 10 minutes after the request with none), so a reply still on its way doesn't leave
  the record `unknown`. The record's Merger's acknowledgement,
  hand-back and merge report still count after the switch.
- **The repeat send** (`dv:manager-mode`, "The merge handoff", step 4). Only the first handoff
  (step 2) goes by SendMessage, to the verified Director's `from` address. Every later send of it
  is Orca mail straight to the recorded session: one before an acknowledgement, at the first of
  a failed step 2 send, an announcement or a later verification that gives the record's Merger
  address, and one more per hand-back at the same head: `orca orchestration send --to "orca_session_id:<the record's Merger session ID>" --type
  merge_ready --subject "Merge handoff again, VIL-N: <key>" --body-file <file> --json`, the body
  the handoff line, the record's link and the sender. It never goes by SendMessage, to a `from`
  address or uds socket, or to a ListAgents name: the first draft checked the recorded session ID
  and then sent to the Director's `from` address, a socket that can vanish, or answer for another
  session, after the check. A repeat send that fails, prints no message id or can't be made is
  never retried and nothing else is tried, and a later announcement or verification makes none
  in its place: the PR stays held by the record's Merger, with the failure as the held line's
  reason and, with a Head, his wake as the timed recheck. The Merger's Orca reply to the mail,
  matched by its message id, counts as its acknowledgement, as SendMessage and a reply under the
  record do.
- **A hand-back at the same head** (a check re-run, a thread resolved) goes back to the record's
  Merger alone: the Manager makes the repeat send under the same record and, with a Head,
  mails him again, once per hand-back. Under a record whose Merger reads `unknown` nothing goes
  again, and the PR is held; the Director takes a repeat under such a record as no new handoff. The Director takes a handoff line under a key it already
  acknowledged as a new handoff only after its own hand-back, and acknowledges it again; the
  Head's wake reads acknowledgements and holds since the handoff its wait watches.
- **With a Head, the record is mailed to him** (`--type merge_ready`, once, with the handoff line;
  a failed mail edits the record to start with his `@Orca` mention instead). He arms a wait on the
  PR's open item with `head_wait.py`: key the PR key, owner the record's Merger, waiting session
  the Manager, the wake at the acknowledgement deadline (`dv:director-mode`, "Head's wake for a
  waiting item", "A merge handoff"). At the wake he reads the PR and the replies under the record
  and, after `no-follow-up` as before, takes:
  - `settled`: merged at the reviewed head, and the Manager's `Merge received` reply after it;
  - `re-sent`: the record still the PR's deciding record, the PR `OPEN` with `headRefOid` exactly
    the reviewed head (both, not just open), no acknowledgement from the Merger, no `Merge held`
    reply but his own, the wait's owner exactly `orca_session_id:` and the record's Merger
    session ID, both sessions open, and no earlier re-send under the key. The re-send goes once per key, only to the
    record's Merger;
  - `not-settled` otherwise (acknowledged but not merged, re-sent and still not acknowledged, a
    hold, merged with no receipt yet, closed, merged or open at another head, a second record at
    the same head, no Orca address), with no send and the next wait armed as the bounded recheck, and his one `Merge held` reply under the record, edited each time, naming the
    holder (the one the Merger's own newest `Merge held` reply names, or else the record's Merger,
    the only session that may merge it), the reason and the next check.

  A record whose Merger (or Manager) has no Orca address still gets its wait, armed with `--owner
  none --owner-session none` (or `--waiting-session none`): a timed recheck that runs at its time
  with no address, reads the PR and the replies, closes `settled` or `not-settled` with the hold
  edited and the next recheck armed, and never sends, merges or names another Merger. The hold
  names the record's Merger as holder from the start, with that recheck as its next check, so it
  doesn't wait on a later record that may never come.

  Only a later record at a new reviewed head supersedes an earlier one. "Arm" allows one open wait per item,
  so the earlier wait closes `not-settled` ("superseded") at its own wake and the later record's
  wait arms in the same run; with no wait open, it arms at once.

  A re-send's receipt, and Orca's `recipient_delivery_held` warning in it ("Queued behind an open
  prompt"), mean only that the mail is queued in the Merger's chat. No wake, recheck, timeout,
  re-send or hold gives any other session the merge.
- **The Director's side** (`dv:director-mode`, "Merge and clean up"). On a handoff (the
  Manager's first one by SendMessage, or its repeat send, `merge_ready` Orca mail with the subject
  `Merge handoff again, VIL-N: <key>`, read with `orca orchestration check --json`), or a
  `Re-sent by the Head` mail with a PR key, it reads the ticket first: the deciding record is the
  first one
  posted at the newest record's reviewed head (a later record at that head moves nothing), and
  the PR is its to merge only when that record has the handoff's key and names its own
  `$ORCA_AGENT_SESSION_ID` as Merger (or reads `unknown`, and the Manager's own handoff naming
  that record's link reached this session; when it can't tell, the PR isn't its). A PR whose
  deciding record isn't its own it neither merges nor updates. It reads the records again just before the merge command. It acknowledges
  once per key, under the record and to the Manager (as an `orca orchestration reply` to the
  Manager's Orca mail when that is the handoff in hand; otherwise at the `from` address of the
  Manager's own handoff, or the one ListAgents lists for the worktree session when only the
  Head's re-send reached it). A record that isn't its gets no merge and no acknowledgement. With
  no record (a PR
  it had updated with no live session, a pilot PR, a session on an older dv), it goes on as
  before, with the recheck; after a stale-PR repair of a PR whose deciding record is its own, it
  posts the new head's record itself, as Merger, with `Manager: none`.
- **The recheck before every merge,** each gate read fresh just before the merge command: the
  head still the reviewed one (open, not a draft); every CI check `pass` or `skipping` (a pending
  one means not yet); `mergewren_review` exiting 0 with a verdict for that head that "Merging on a
  MergeWren review" allows (mergeable, or every finding fixed or declined as allowed); the
  unresolved-threads query printing nothing; and, in a repo that versions its releases, the
  version at that head still free (above the default branch's and the highest release, with its
  notes file). A gate that fails or can't be read leaves the PR unmerged, with a `Merge held` reply
  under the record naming it and its holder (the Manager, which gets it back, or David when no
  session is live). A timeout, `mergeStateStatus: CLEAN`, a send receipt or the PR's age never
  passes a gate. A Director that must make a handoff wait posts a `Merge held` reply with itself
  as holder and keeps the PR, and it acknowledges every merge handoff that is its own before it
  opens a question card.
- **One merge report per key,** `Merged, VIL-N: <key> landed as <merge commit>, <plugin and
  version, or no version>.`, the way the Manager's latest handoff came: as a reply to its Orca
  mail after a repeat send, otherwise by SendMessage to its `from` address or the one ListAgents
  lists (under the record when none of these works). The Manager posts `Merge received, VIL-N.
  Key: … Landed: …` under the record, its
  receipt, and runs `dv:closeout` on one report per key.
- **`head_wait.py`,** for a PR key only (a question or message key keeps the old rules); each
  stop below is `NOT SENT`, recorded `not settled` with the reason:
  - Every wait under the key must name the same owner session, the record's Merger: an earlier
    wait under the key (on the item, or along its `Carried from` chain) with another owner
    session stops the re-send, with or without a re-send of its own, and so does any earlier
    `Re-send` line under the key, receipt or not. A merge handoff is re-sent once, and never to
    another session.
  - Last before the send, after the session checks, it runs one read-only `gh pr view <N>
    --repo=<owner/repo> --json state,headRefOid` and sends only when the PR reads `OPEN` with
    `headRefOid` exactly the key's commit. A changed head, a merged or closed PR, or a read that
    fails stops it, and the reason names what it read. This is the script's only `gh` call.
  - `arm` takes `--owner none --owner-session none` (both or neither) and `--waiting-session
    none` under a PR key, refused under any other key before any Orca call. The record reads
    `session none`, the wake is armed as usual, and `close` never sends for that wait.
  - Under a PR key the wait's owner address must be exactly `orca_session_id:<owner session>`,
    the Merger's recorded Orca session id. `arm` refuses any other `--owner` (a ListAgents name,
    a `from` address, a bare id) before any Orca call, and `close` holds a record already on the
    item with one (`NOT SENT`, not settled, before any Orca read for the send, and sends from the
    wait as freshly read). Before this, the
    script checked only an `orca_session_id:` owner against its session, and sent to any other
    owner address as given.
  - `unclear_send` is renamed `earlier_send`.

- **The merge handoff's mail stays on `--chat new`** (`dv:director-mode`, "Reuse a settled chat").
  With 0.55.0's `chat reuse: on` in this repo, the route rule now says it covers only the
  question and closeout mails to the Head; the `merge_ready` mail of the merge handoff always
  uses `--chat new`, as `dv:manager-mode`, "The merge handoff", step 3 already says.

## Tests

`tooling/evals/test_head_wait.py` gains `test_merge_handoff`, run by CI's harness-test step: a
missed acknowledgement re-sent once to the record's Merger under the PR key; no second re-send
under that key after a receipt, on the item or along a carry, while a new reviewed head's key
still gets its own one re-send; another Merger at the same reviewed head never re-sent to, with
or without an earlier re-send to the first; the re-send stopped, with one `gh pr view` call and
no `Re-send` line, when the PR reads at another head, merged, closed or unreadable; a Merger or a
Manager with `none` arming a timed recheck whose re-send is `NOT SENT` and whose next recheck
arms, and `none` refused under a question key or half given; a re-send Orca queued behind an
open prompt, its `recipient_delivery_held` warning in the first line and the
disposition (the warning's shape read from Orca 1.4.277's `orcad-server.js`); a hold closing `not
settled` and the next wait arming; either session closed stopping the send; two overlapping wakes
sending once; no merge in the script, and `gh` called once, as that read-only `pr view`; the
handoff's lines named alike in both skills; under a PR key, an `--owner` that is a ListAgents
name, a `from` address or a bare session id refused at arm with zero sends, a record already on
the item with such an owner `NOT SENT` with zero sends and no `Re-send` line, and a question
key's alias owner still arming; and both skills saying a record whose Merger reads `unknown` is
never sent again, with no fallback to a ListAgents name or `from` address left in the skills or
these notes; and (Q3 round 3) a sentence check on `dv:manager-mode`: each sentence that sends a
merge handoff again (a repeat word no never, nothing or no governs, naming a handoff or in "The
merge handoff") names the repeat send or `orca_session_id:` and names SendMessage, a `from`
address, a uds socket or a ListAgents name only after a never or no, with the exact repeat
command in step 4 and `dv:director-mode` taking the same `merge_ready` type and `Merge handoff
again, VIL-N:` subject as a handoff and answering it with `orca orchestration reply`. It is a
heuristic over prose, not a proof. The round 3 checks fail against 4854549. The owner-alias
checks fail against this branch's first draft of the script (a98d7ea). The fake `orca` can now return send warnings, and a
fake `gh` answers `pr view` from the test's state. The once-per-key checks fail against the
0.54.0 script.

## Not tested here

- The Director's recheck, acknowledgement and report are procedure text with no script; the
  disposable live exercise on an isolated target (VIL-1219's Done means) covers them, and has not
  run yet.
- That a `merge_ready` mail to a bot opens a chat as a `question` mail does (Orca 1.4.277 lists
  the type; not sent live).
- The script's `gh pr view` against GitHub itself: the tests use a fake `gh`, and the JSON shape
  (`state`, `headRefOid`) is the one the Director's own head gate already reads.
- The Manager's repeat send against a real Orca: `--to orca_session_id:<id>` is the address form
  `head_wait.py` already sends to, but no message was sent live from a Manager to a Director chat,
  and a Director on another host is assumed unreachable from this host (the repeat then fails and
  the PR is held). The Manager's repeat is procedure text with no script; the Head's re-send, the
  one scripted recovery send, is tested to go only to `orca_session_id:<owner session>`.
- That an Orca re-send wakes a Director whose SendMessage handoff went unread: mail to a chat
  behind an open prompt queues until the prompt is answered, so that case stays held.

## Not in this release

- Any way for a session other than the record's Merger to merge a PR: this release allows none.
  A PR whose Merger is gone stays held, with its holder named and its recheck armed, until that
  Merger acts, the PR closes or a new reviewed head gets a new record; an acting or alternate
  Director is VIL-1269.
- The general wake cases for a PR key whose PR closed unmerged or merged at another head, and
  concurrent rewakes (VIL-1265); the merge handoff's own cases above say what a merge handoff's
  wait does with a closed or moved PR.
- Changes to Orca, the Head's SOUL.md or dotfiles.
