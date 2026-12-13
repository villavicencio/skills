### Head's wake for a waiting item

When the Head puts one of his Orca items in Waiting on an event another session owes him (an answer
under a question's key, a handoff, a merge at a recorded head), the wait gets an independent wake: a
one-time Orca automation that runs at a time he sets, needing no person and no notice (a `rewake`
gives it a new one if that wake is lost). This section is his procedure, which he follows without
turning Director Mode on; your own part is the last bullet. It gives no decision, merge or CEO's-1%
authority, and changes nothing in Orca.

- **The script.** Every Orca call that arms, checks, closes, retires, reconciles or rewakes a
  wait goes through `scripts/head_wait.py` in this skill's directory:
  `python3 -I "<this skill's directory>/scripts/head_wait.py" <command> …` (`--version` names
  the dv release). It runs `orca`, and `gh` for one read-only `pr view` before a merge handoff's
  re-send, from an argument list, never through a shell, and checks every value against a
  pattern before its first call; a value that fails prints `REFUSED` and nothing
  is sent. Free text (what the wait is for, the question as asked, evidence, a blocker) goes only
  in files you write with your file tool, never on a command line, each at an absolute path named
  `item-<n>-W<k>-<part>.txt`; with no file tool the step fails, and there is no fallback. The
  first printed line starts with the outcome: copy anything but the command's normal outcome
  (`ARMED`, `IDLE`, `OPEN`, `CLAIMED`, `RETIRED`, `GONE`, `NOTED`, `RECONCILED`, `REWOKEN`,
  `COVERED`, `RESTART`) into your reply's first line; `INCOMPLETE RESTART` and
  `RETIRE UNVERIFIED` are not normal. Give each command a tool timeout of 10 minutes: an Orca
  call stops after 60 s and starts only while those 60 s fit in the command's first 9 minutes,
  and a command's first read of the item is tried up to 3 times (15 s, then 45 s apart) when
  Orca's error can pass.
- **Markers.** Each wait W<k> on item n has two links on the item: `head-wait/item-<n>/W<k>`,
  its reservation, and `head-wait/item-<n>/W<k>-closed`, its claim. Orca adds a link only when the
  item lacks it, checked in one transaction, answers `unchanged` to every later caller, and never
  removes a link, so exactly one run ever gets each marker. Only the run whose claim returned an
  event id sends for W<k> and posts its closing record (a `Wake disposition` or `UNARMED` line),
  and it retires the wake as part of closing it (`retire` by hand stays yours). The exceptions,
  below, never send: `FULL`, a reconciliation's closing record for a wait whose winner stopped,
  and `rewake`, which links nothing. The open wait is the one with W<k> and no W<k>-closed; the
  Waiting note only shows it. The script trusts any marker it finds on the item.
- **Arm** when you set the item Waiting on an event you expect. `check --item <n>` names the next
  key (`IDLE … the next is W<k>`). Write the record file (what the wait is for, the question as
  asked, the first send's id), then run `arm --item <n> --wait W<k> --target <T> --deadline <D>
  --owner <the owner's Orca address> --owner-session <its session id> --waiting-session <the
  waiting session's id> --ticket <VIL-N> --key <key> --record-file <file>`. The key is the
  question's original key (`VIL-N/<session>/Qk`), a PR as `owner/repo#N@<head sha>`, or a
  message id. T is when the wake runs and D the deadline, both `YYYY-MM-DDTHH:MM:00±HH:MM` and
  yours to set for each wait, T at least 2 minutes ahead and D at least 5 minutes after T. An
  owner address `orca_session_id:<id>` must name the `--owner-session`. Under a PR key the owner
  must be exactly `orca_session_id:` and the `--owner-session`, or `none` (below): any other
  address (a ListAgents name, a `from` address, a bare id) is `REFUSED` before any Orca call, and a record already on
  the item with one is `NOT SENT` at its re-send. Under any other key the script can't check
  another kind of address against the session. Under a PR key only, `--owner none
  --owner-session none` or `--waiting-session none` arms a wait for a session with no Orca
  address, which never sends ("A merge handoff"). It arms only on a planned, in-progress or Waiting
  item with two free links, and only once every earlier wait on it has its closed marker and a
  closing record after it; otherwise `BLOCKED`, with nothing written. It reserves W<k> (`TAKEN`
  means another run is arming it: stop, and try no other key), posts the record, creates the
  wake (`orca automations create --once --by <T>`, no event trigger, no `--item`), checks the
  create's output (enabled, at T, as your bot), reads the item again, and only then sets Waiting
  with an `Armed` line that names the wake's full id, T and D. A Waiting write whose answer can't be
  read is read back first: when that read shows the write landed the arm goes on, and when it shows
  it didn't the wait closes unarmed (below). When that read fails too, the first line starts
  `ARM UNCLEAR`: the item may or may not be Waiting, so the script posts an `Arm unclear` line
  naming the wake and writes nothing more (no claim, no `UNARMED` line, no retire; with
  `--carried-from`, the old item's `Carried` line, below). Check, rewake, restart, retire and a
  notice's close count that line's wake as the wait's wake, as they do an `Armed` line's. The wake
  stays armed, and its own run's `check` and `close` handle the wait whichever way the write went:
  leave that wait to its wake. If the `Arm unclear` line didn't post, the first line says so. Any
  other failure after the reservation closes the wait unarmed: it claims W<k>-closed and, once it
  wins that claim, posts an `UNARMED` line naming the step and Orca's error, retires the wake when
  it knows its id, and writes no status. A claim it doesn't win posts no `UNARMED` line:
  `NOT CLAIMED` (the wake or another run holds W<k>) writes nothing more; `FULL` posts the
  `Wait blocked` line (FULL, below) and `CLOSED` (the item closed meanwhile) nothing, and each then
  retires a wake whose id it knows, as Retire does (one it can't confirm gets a `Retire unverified`
  line); any other answer prints its word and says to reconcile. A won claim whose `UNARMED` line
  doesn't post, or whose run is past its 5-minute window before that line, prints `UNCLEAR`:
  reconcile it. `OVERTAKEN` means W<k> was closed before the Waiting write (its wake ran first, or a
  reconciliation closed it): nothing more is written, and a wake this run made reads `CLOSED` when
  it runs. After a Waiting write that landed it reads the item once more: `UNCHECKED` means that
  read failed (run `check`), and `SPENT` means W<k>-closed was linked right after, so the item reads
  Waiting on a closed wait, which the restart list shows. Arm from the item's own chat when you can:
  the wake runs in the chat that made it.
- **The wake** runs at T. Its first command is `check --item <n> --wait W<k>`. On `UNREADABLE`,
  run `rewake` (below) and end. On `CLOSED … no closing record yet` a winner stopped: reconcile it
  (below) once 15 minutes have passed since its claim, and otherwise run `rewake`. On `OPEN …
  reserved with no record`, reconcile it (below) instead of closing it. Anything else but `OPEN`
  ends the run with that line and nothing written. Then read the W<k> record, the
  item's later lines, the ticket's comments or, for a PR key, the PR (`gh pr view <N> --repo
  <owner/repo> --json headRefOid,state`: it counts only when `headRefOid` equals the key's commit
  exactly), and both sessions (`orca agent read <id> --limit 100`, at most 100 entries). A
  session you can't read, or whose 100 entries all come after the first send without what a case
  needs, is an evidence gap, never evidence. Take the first case that fits and write the
  disposition file, with an `Evidence:` line and, for any case but `settled`, `Blocker:` and
  `Next check:` lines (W<k+1> and its target, or the person who decides):
  - `no-follow-up`: the item was closed after the record, is snoozed, reads Needs you, or the
    next step is a person's decision. Snoozed means Orca's snooze, or the latest `Snoozed until`
    comment on the item, by anyone and of any age, while its time is ahead, has no time zone or
    can't be read, and no `Unsnoozed` comment from you or the item's owner follows it. Nothing is
    sent.
  - `settled`: the reads show the owner's acknowledgement under the record's key (the answer, the
    handoff's acknowledgement, the PR merged with `headRefOid` equal to the key's commit) and the
    waiting session's own turn on it after that. A send receipt or an evidence gap never counts.
  - `re-sent`: the event hasn't happened, shown with no evidence gap; the owner and the key are
    unchanged; both sessions are open in Orca. Also write the body file: the question as first
    asked, with its original key and the asking session's id.
  - `not-settled`: anything else.

  Then run `close --item <n> --wait W<k> --trigger wake --case <case> --text-file <file>`, with
  `--body-file <file>` for `re-sent`. It claims W<k>-closed and goes on only on `CLAIMED`. For
  `re-sent`, the send happens only inside that run: it reads the item and both sessions again, and
  it sends nothing if the item reads Needs you, snoozed or closed, if a session is not open in Orca,
  or if an earlier wait under the same key (on this item, or on the items its record was carried
  from, up to 5) has a `Re-send` line and no `Sent: msg_` receipt. Under a PR key it also sends
  nothing if an earlier wait under that key has any `Re-send` line, receipt or not, or another
  owner session (a merge handoff is re-sent once, and only to its record's Merger), if the wait's
  owner or waiting session is `none` (no Orca address), or unless `gh pr view` reads the PR
  `OPEN` with `headRefOid` exactly the key's commit, read last, after the sessions. Then it
  records `no follow-up` or
  `not settled` with the reason as the blocker, and its first line starts `NOT SENT`. Otherwise it
  posts a `Re-send` line, then sends once, to the record's owner address, with the subject `Re-sent
  by the Head: item <n> W<k>`. An error or an unreadable answer from that send starts the first line
  `SEND UNCLEAR` and records `not settled`, blocker `re-send unclear`, with Orca's request id when
  it printed one and one read-only `request-show`. A wait gets at most one send. Last it posts the
  disposition. If the first line starts `UNREADABLE` or `UNCLEAR`, run `rewake` before you end. If
  the disposition names W<k+1>, arm it in the same run, after the disposition. Open in Orca means
  Orca on this host lists a place for the session (`orca agent show`); it doesn't show the session
  idle or reading its mail. A session on another host reads as not open, so nothing is re-sent
  across hosts (assumed: this host's Orca doesn't know it).
- **A merge handoff.** A Manager mails you a copy of each merge handoff record it posts on a
  ticket, as type `handoff` (`dv:manager-mode`, "Highlights", "The merge handoff"), and
  again when it hands one back to its Merger at the same head after a hand-back (arm the next
  wait under the same key; an earlier re-send under the key leaves that wait a recheck); when that
  mail fails, the record on the ticket starts with your mention instead. It needs no reply. Keep
  one open item per PR (`orca bot item list --link <the PR's URL>` first: the open item linked to
  that URL, the newest after a carry; add one linked to it when none is open) and arm a wait on
  it, as "Arm" says, with the record's key
  (`owner/repo#N@<reviewed head>`), `--owner` exactly the record's Merger address
  (`orca_session_id:` and its session ID, never a name or another alias), `--owner-session` that
  session ID, `--waiting-session` the record's Manager session ID, the record's ticket,
  T at its `Acknowledge by:` time written as `…T04:15:00+00:00` (or the first whole minute at
  least 2 minutes ahead, when that is later), and D at least 5 minutes after T. The record file
  holds the record, its comment's link and the mail's message id, if one came. A record whose
  Merger has no `orca_session_id:` address (it reads `unknown`) still gets its wait, as a timed
  recheck that needs no address: arm it with `--owner none --owner-session none` (for a Manager
  with none, `--waiting-session none`). The script takes `none` only under a PR key and never
  sends for that wait; no session sends that record's handoff again (`dv:manager-mode`, "The
  merge handoff", step 4). Post the hold (below) at once: Holder the record's Merger, by name, reason
  "no Orca address for the Merger" (or "for the Manager"), next check that wait at its target.
  Only a later record at a new reviewed head supersedes an earlier one. A record at the same
  reviewed head as an earlier one (another Merger, after an announcement or a restart)
  supersedes nothing and gets no wait: the first record's Merger keeps the PR, and the hold's
  reason names the later record. While the earlier record's wait is open, "Arm" refuses a
  second, so at its wake close it `not-settled`, blocker "superseded by the record of <its
  time>", and arm W<k+1> for the later record in the same run, after the disposition, with that
  record's key and Merger; with no wait open, arm the later record's now. A record the Director
  posted for its own stale-PR repair (`Manager: none`) needs no wait: the superseded wait's next
  check is none. At each wake,
  besides the reads above, read the PR (`gh pr view <N> --repo <owner/repo> --json
  state,headRefOid,mergeCommit`), every reply under the record and any later record for the PR,
  then take the first case that fits, after `no-follow-up`, which applies as above:
  - `settled`: the PR merged with `headRefOid` equal to the key's commit, and the Manager's own
    `Merge received` reply under the record after the merge (the waiting session's turn).
  - `re-sent`: the record is still the PR's deciding record ("Merge and clean up" defines it),
    the PR reads `OPEN` and its `headRefOid` is exactly the key's commit (both: open at another
    head is a stale handoff), no `Merge handoff taken` line under this key has come from the
    Merger and no `Merge held` reply but your own is under the record since the handoff this wait
    watches (the record, or the Manager's re-hand after a hand-back; acknowledgements in the
    Merger's session entries count too), the wait's owner is exactly `orca_session_id:` and the record's Merger session ID, both sessions
    are open in Orca, and no earlier wait under this key re-sent it. The body is the handoff line
    the Manager's mail carries, with the record's link. A merge handoff is re-sent once, and only
    to the record's Merger. The script reads the PR again just before the send, and refuses it
    (`NOT SENT`, recorded `not settled` with the reason): a second re-send under the key, an
    owner session other than an earlier wait's under the key, an owner address that isn't
    exactly `orca_session_id:` and the wait's owner session, `none` for either session, or a
    PR that doesn't read `OPEN` at the key's commit.
  - `not-settled` for anything else: acknowledged but not merged yet; re-sent and still not
    acknowledged (the Merger can't act: its chat is behind an open prompt, in a long turn or
    closed); a `Merge held` reply; merged with no receipt yet; the PR closed, merged at another
    head or open at another head (nothing is sent: a stale handoff is never re-sent; a transfer
    in progress, below, takes its own holder and next check); a later
    record at the same head; or no Orca address for the Merger or the Manager. The blocker says
    which, and the next check is W<k+1> at a time you set (about 15 minutes after a re-send; your
    call after that; for a superseded record, the later record's wait), or none once nothing more
    can come under this record: the PR closed, handed back to its Manager (the Merger's `Merge
    held` reply names the Manager as holder), or merged with the Manager no longer open in Orca
    or with no Orca address (`none`).

  In Skills, route the [15-minute Director check](skills-director-restart.md#check-a-silent-director)
  to Skills Home if the PR still waits on its Director. Keep the existing wait and merge custody rules.

  **A transfer in progress.** At a wake under a record's key, when the PR reads `OPEN` at
  another head, its commits after the key's commit (`gh pr view <N> --repo <owner/repo> --json
  commits`) include a custody commit for that key (its message starts `Custody transfer, VIL-N:
  <that key> to `: "An exceptional transfer of merge custody", step 2) backed by the Manager's
  `Custody transfer started` reply under the record (step 1 there: the same new Merger session
  ID; a commit without one is an ordinary moved head), and either no record stands at the PR's
  head or the PR's head is that custody commit and the Manager's transfer hold names it, a
  transfer stopped after its custody push and the Manager that pushed holds the PR (the transfer
  hold, there). Close the wait `not-settled`, blocker `transfer stopped after its custody push:
  <the custody commit>`, and post no holder of your own: your hold names the transfer's
  holder, the Manager that pushed (by name and `orca_session_id:` address, from its transfer
  hold or its `Custody transfer started` reply under the record) while Orca on this host lists
  it open, and David when it doesn't.
  It never names the record's Merger, which posts no `Merge held` for that head and gets nothing
  back. Hold the PR for David: the hold's next check is David, and the wait's next check is
  none. Send nothing and arm no further wait for the transfer: the old key can't carry a send
  (under a PR key the script sends only while the PR reads `OPEN` at the key's commit), and
  only David's word or a new transfer authorized from the start moves the PR.

  Nothing here merges, posts a record or names a Merger. With no Head, David is the next check
  (`dv:manager-mode`, "The merge handoff", step 1).

  A wait armed with `none` is a recheck only. When it fires it runs as any wake does: the reads
  above, then `settled` or `not-settled` (never `re-sent`), the hold edited, and the next recheck
  armed the same way until nothing more can come under this record. It never sends, merges or
  names another Merger. A re-send's `Sent: msg_…` receipt, and a `recipient_delivery_held`
  warning in it (Orca's "Queued behind an open prompt"), say only that the mail is queued in the
  Merger's chat; only the Merger's `Merge handoff taken` line is it taking the PR. **The hold** is
  one reply of yours under the record, edited each time a wait closes `not-settled`, so the
  ticket shows who holds the PR and when it is next checked: `Merge held, VIL-N. Key: <the key>.
  Holder: <in a transfer in progress, the transfer's holder (above); once a later record at a
  new reviewed head supersedes this one, that record's Merger by name and address; otherwise
  the holder the Merger's own newest Merge held reply names, or else the record's Merger by
  name and address, the only session that may merge it>. Reason: <the blocker>. Next check:
  <item n W<k+1> at its target, David, or none>.` A merge handoff gives you no merge authority, and no
  wake, recheck, timeout, re-send or hold lets any session but the record's Merger merge the PR:
  it stays held until that Merger takes it through "Merge and clean up" or a later record at a
  new reviewed head supersedes this one.
- **A notice** is any turn that brings evidence for the open wait: mail, an Orca event
  (`--trigger notice`), or your own look (`--trigger look`). Run `check`, then the reads. The
  script lets a notice or a look close only as `settled` or `not-settled`, and never send; it
  can't tell a wake's turn from a notice's, so pass `--trigger wake` only in the wake's own run.
  `settled` retires the wait's wake after the disposition (a retire it can't confirm starts the
  first line `RETIRE UNVERIFIED`). `not-settled`, blocker "wake gone", goes only when the wait's
  wake (its latest `Armed`, `Arm unclear` or `Rewake` line) reads disabled or gone; the script
  refuses it otherwise. With anything else, leave the wait to its wake.
- **The status after a disposition.** No wake or notice writes the item's status, so a Needs you
  or any other status set meanwhile stays. Arm's Waiting write is the only status write, and Orca
  refuses it on a Needs you or closed item. If your next step is another wait, its arm rewrites
  the note. If it needs another status, set it as ordinary work after a fresh read that still
  shows the item Waiting with this wait's note; if the read shows anything else, leave it.
- **Retire**: `retire --item <n> --wait W<k> --id <the wake's full id>`. It reads the item first
  and edits only a wake that one of W<k>'s own lines names (its `Armed`, `Arm unclear`, `Rewake`,
  `UNARMED` or `Retire unverified` line): any other id prints `REFUSED`, and an item it can't read
  `UNREADABLE`, with nothing edited. `RETIRED` only when Orca's answer shows the wake disabled;
  `GONE` only on exactly `Automation not found.` (Orca deletes a one-time wake after its run);
  anything else is `UNVERIFIED`: it posts a `Retire unverified` line, and you say it in your first
  line (a run past its 5-minute window posts no such line, and its printed line says so). It holds
  up no later wait: once W<k> has its closing record, its old wake can only read `CLOSED` or get
  `NOT CLAIMED`. A wake no line names (an arm cut off after its create) goes through
  `close-unarmed --wake-id` (Reconcile, below); left alone, it runs at its time like any wake of
  W<k>.
- **Rewake**: `rewake --item <n> --wait W<k>`, whenever a wait may have lost its wake: a wake's or
  your own command printed `UNREADABLE` or `UNCLEAR`, or the restart list shows an open wait whose
  wake is disabled or gone. For a wait with no closing record and no wake still due, it makes one
  one-time wake 16 minutes out (past the 15-minute reconcile rule), checks it as arm checks its
  wake, and posts a `Rewake` line naming it; it links nothing, and its run is a wake like any other.
  With no wake due, it makes nothing while the item holds the wait by the fresh check's item rules
  that end (Needs you, Orca's snooze, a `Snoozed until` line): `HELD` names why, and you rewake once
  that ends. An item closed and reopened after the record doesn't hold it: that never ends, and the
  wake closes the wait as `no follow-up`. A wait gets at most 8 rewakes, even when two runs overlap:
  each run first posts a `Rewake claim` line and creates only when fewer than 8 claims came before
  it in Orca's event order (Orca writes comments one at a time, in id order), and only when its read
  of the item after the claim shows no hold either: a hold seen there prints `HELD` (a closed item
  or a closing record, `CLOSED`), and the claim is spent and still counts. A run that loses prints
  `NOT CLAIMED` and makes nothing, and a claim counts even when its create went wrong. `COVERED`
  means the wait's latest wake is still due (its time ahead and Orca showing it enabled; one whose
  state Orca can't show counts as not due); `CLOSED`, `BLOCKED` and `NO WAIT` mean the wait needs
  none, and `REFUSED` sends a wait reserved with no record to `close-unarmed` (Reconcile, below). On
  `UNCOVERED` (no wake made) or `UNRECORDED` (a wake made, its line not posted), your first line
  says W<k> is uncovered. `ARM UNCLEAR` needs no rewake: its wake stays armed.
- **FULL**, Orca's permanent cap of 50 links on an item, is a blocker you show, never a reason to
  complete or cancel anything. When a claim answers `FULL`, the script posts a `Wait blocked`
  line (none when one is already there), retires the wake and sends nothing; that wait can't
  close on that item. An arm BLOCKED for want of two free links is the same blocker. Carry the
  work to a fresh item: add one, then `arm` W1 on it with `--carried-from <n>/W<k>`, the same
  owner, sessions, ticket and key, and the next check as its target. The script refuses the
  carry unless the old item is your bot's, the old wait has its `Wait blocked` line (or is the
  next wait of an item at the cap), and, when the old wait has a record, those values match it.
  A wait with no record (the next wait of an item at the cap, or one blocked before its record
  posted) is matched against nothing, so take those values from the old item's lines yourself
  before you arm. The new record names the old wait, and the old item
  gets a `Carried` line naming the new item and wake once the new item is set Waiting (`ARMED`,
  `UNCHECKED` or `SPENT`) or its arm ends `ARM UNCLEAR`. Keep the unresolved work and any owner
  decision visible on both items, and leave the old item's status as it is.
- **Restart list**: `restart --bot "<your name>"`, read-only, after a restart and whenever a first
  line says to reconcile. It reads every open item (planned, in progress, Waiting, Needs you) and
  each done or canceled item whose listed links show one of its markers. On an open item it names
  waits reserved with no record; open waits past their deadline or whose wake isn't enabled
  (disabled, gone, unreadable or none recorded); closed waits with no closing record; waits
  blocked at the cap, carried or not; a stray `W<k>-closed`; a Waiting note that names a spent,
  superseded or unmarked wait; and, on an item with waits, two or fewer free links. On a done or
  canceled item it names each wait with no closing record, claimed or not, and a stray
  `W<k>-closed`. An item it can't read, or an item list cut at its page limit, makes the first
  line `INCOMPLETE RESTART`. It repairs nothing.
- **Reconcile** an uncertain outcome from your reads, never by a send:
  - An open wait whose wake is disabled or gone: `rewake` it to keep waiting, or close it as a
    notice, `not-settled`, blocker "wake gone".
  - A reserved wait with no record (an unclear reservation, or an arm cut off after reserving):
    once the chat that reserved it (the `W<k>` link event names it) has ended that turn,
    `close-unarmed --item <n> --wait W<k> --step reservation-without-record`. An open wait with a
    record and no `Armed` line (an arm cut off before its Waiting write) the same way, with
    `--step manual`, unless it has an `Arm unclear` line: that wait stays with its wake (rewake it
    if that wake is disabled or gone). `close-unarmed` reads the item twice, 2 seconds apart, and
    acts on the second read; it refuses a wait that has an `Armed` or `Arm unclear` line, as
    `--final unarmed` does (below). Add `--wake-id <id>` when you know the id of the wake that arm
    made (its automation is named `Item <n> W<k>`): it retires that wake only when Orca shows it
    with your bot and W<k>'s wake prompt, and otherwise prints `REFUSED` (or `UNREADABLE` when Orca
    can't show it), with nothing written.
  - A closed wait with no closing record (an unclear claim, or a winner that stopped): the next wait
    stays blocked. Post the evidence with `reconcile --item <n> --wait W<k> --text-file <file>`;
    that note closes nothing. The run that claimed can still post until 5 minutes after its claim
    (the script stops a winner's writes then), so `reconcile … --final <case>` is refused until 15
    minutes after the claim; then it posts the wait's one closing record from your reads, marked
    `(reconciled)`, or, with `--final unarmed`, an `UNARMED` line for a wait never armed. Two
    `--final` runs at once can each post: the later prints `DUPLICATE`, and the first record is the
    one that counts. On `UNCHECKED` (posted, but the read after it failed), run `check`. It never
    sends: a `Re-send` line on the wait means a send may have happened, and uncertain delivery
    stops any later send under that key on this item, or from a wait whose record's Carried from
    chain reaches it (up to 5 items; Limits); under a PR key a `Re-send` line stops every later
    send under that key, receipt or not.
- **Limits.** The fresh check before a send and the send are separate calls, so a snooze, a Needs
  you, a session closing or a push to the PR between them isn't seen. A re-send can cross a late answer, so a Manager
  can get a repeat. A run stopped inside one Orca call (a stopped process, a sleeping machine) can
  land that call after its window. A run killed before it can rewake, or Orca's items unreadable for
  longer than both a command's three tries and the rewake's, leaves a wait with no wake; the restart
  list shows it, and so does a wait whose rewake was `HELD`, until you rewake it after the hold
  ends. A hold that arrives after rewake's read after its claim can still race the create, so a wake
  can be made just after Orca's snooze, a `Snoozed until` line or Needs you lands. Two
  reconciliations at once can leave a wait two closing records (the first counts). The per-key check
  sees only this item and its Carried from chain, not the same key armed again on an unrelated item.
  Arm's Waiting write can overwrite a status set in the instant after its last read; it starts only
  while T is at least a minute away, and the restart list flags a note left on a spent wait. A wake
  due while Orca is down should run when Orca returns (read in Orca's source, not tested). Markers
  don't survive restoring Orca's items database from a snapshot. The restart list reads every
  open item and every done or canceled item with a marker each time, so on a bot with many of them
  it can run out of its 9 minutes and print `INCOMPLETE RESTART`. The step commands (`reserve`,
  `claim`, and `close-unarmed` with another step) are for the live tests and reconciliation; `claim`
  alone leaves a winner that stopped, which only reconciliation closes. Two rewakes run at the same
  moment for one wait can each make a wake (each counts its own claim), and a settling notice
  retires only the latest wake. Once one wake's `close` has claimed W<k>-closed, the other's `close`
  gets `NOT CLAIMED` and writes nothing. If the other wake runs within 15 minutes of that claim and
  before its closing record, its `check` reads `CLOSED … no closing record yet` and the wake bullet
  above sends it to `rewake`, which can post a `Rewake claim` line, make one more one-time wake and
  post a `Rewake` line, within the limit of 8 rewakes per wait; it sends no message and posts no
  closing record.
- **Your part, the Director's.** A message with the subject `Re-sent by the Head` is a question
  already asked. Answer it as that question, under its original key, to the asking session it
  names. If you already answered that key, send the same answer again, unchanged. If it isn't
  yours to decide, tell the Head it stays his, with the way forward. For a question, mint no new
  key and post no record. One whose key is a PR key (`owner/repo#N@<sha>`) is a merge handoff
  already sent, not a question: take it as "Merge and clean up" says for a merge handoff.
