# dv — v0.96.0

Minor release. A PR that passed MergeWren now goes to the Director as a merge handoff that starts
with a record on the ticket. Only the Director that record names may merge it: a Director
announcement or a restart into another Orca session never moves it. With a Head, his independent
wake recovers a missed acknowledgement through that same Director, only while the PR is open at
the reviewed head, or records the PR as held with a named holder and a timed next check, which
arms even when the Director has no Orca address.
Before any merge the Director rechecks the PR's gates fresh, and after it sends the Manager one
report with the landed commit and plugin version, if any. `dv:director-mode` and `dv:manager-mode` change, with
`scripts/head_wait.py` and its tests, and a new read-only script, `scripts/required_checks.py`,
with its own tests; the other fourteen skills have no behaviour changes.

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
  the Manager's wait: it fixes what is named. A new reviewed head gets a new record. A fix that
  leaves the head as it was (a check re-run, a thread resolved) goes back to the record's Merger
  alone: the repeat send under the same record, and with a Head the mail again, once per
  hand-back; a second record at that head is not allowed.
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
  a failed or id-less mail edits the record to start with his `@Orca` mention for that attempt only, and a later hand-back at the same head still gets its one mail). He arms a wait on the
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
  head still the reviewed one (open, not a draft) and the base branch read with it, the verified
  base, which is compared again with the head in one last `gh pr view` just before the merge
  command (a mismatch or a failed read means no merge and the gates run again); CI, by running
  `scripts/required_checks.py` (below) with `--base <the verified base>`, one `--require` for
  each gate the repo declares (here `validate` and `dry-run`) and `--strict
  .github/workflows/release-notes-gate.yml=pr-check` for the release-notes gate, which gate 5
  needs to conclude exactly `success` from that workflow's trusted `pull_request_target` run for
  this PR. Gate 2 proves only those declared gates; any check requirement the base branch
  configures (classic `contexts` or `checks`, a `required_status_checks`, `workflows`,
  `code_scanning`, `merge_queue` or `required_deployments` rule, a rule it can't classify, an
  ambiguous answer) holds with `configured requirements: verify by hand`, which a person's look
  doesn't clear: only a later automated PASS does. Exit 0 passes (its line starts with `PASS` and
  lists every gate given, and `neutral` counts as skipped), exit 3 (a check still pending, or a
  declared gate's newest run with no job yet) is not yet and the PR stays the Director's, exit 4
  (a check failed, was cancelled, timed out or needed action) and exit 5 (a configured
  requirement, a declared gate missing, including one that has not registered yet, only from
  another app or of unverifiable identity, a run no PR evaluates (a manual one), a skipped or
  neutral release-notes job, a release-notes run without the trusted provenance, a head or base
  other than the given ones, or evidence that can't be established) hold the merge under the
  failed-gate rule, as does any other exit. `gh pr checks --required`
  is not the source, since it lists only checks already on the head. Then `mergewren_review`
  exiting 0 with a verdict for that head that "Merging on a
  MergeWren review" allows (mergeable, or every finding fixed or declined as allowed), where
  an explicitly queued review (exit 2) is not yet, held with the Director as holder; the
  unresolved-threads query printing nothing; and the release order: where each PR raises the
  version, the version at that head still free (above the default branch's and the highest
  release, read from every page of the releases API, with its notes); where dv PRs carry a
  fragment (this repo), a PR that changes `plugins/dv/` changing no version and carrying its
  fragment, as the `pr-check` check (workflow `release-notes-gate`) reads it. A gate that fails or can't be read leaves the PR unmerged, with a `Merge held` reply
  under the record naming it and its holder (the Manager, which gets it back, or David when no
  session is live). A timeout, `mergeStateStatus: CLEAN`, a send receipt or the PR's age never
  passes a gate. A Director that must make a handoff wait posts a `Merge held` reply with itself
  as holder and keeps the PR, and it acknowledges every merge handoff that is its own before it
  opens a question card.
- **`required_checks.py`,** new in this release and meant to be reviewed as code
  (`plugins/dv/skills/director-mode/scripts/required_checks.py`, stdlib Python, no version
  constant). It does gate 2's reads and nothing else: only `gh api <path>` calls, so no write.
  - It proves the repo's declared gates only (`--require`, and `--strict <workflow path>=<job>`
    for the release-notes job, which must conclude exactly `success`). It does not evaluate what
    the base branch configures: it reads classic protection (`Branch not protected`, HTTP 404,
    reads as none) and every page of `rules/branches/<base>` (the base encoded as one path
    segment, `release/1.0` is `release%2F1.0`), and passes only when that complete read shows no
    check requirement. Anything configured holds with exactly `configured requirements: verify
    by hand`: classic `contexts` or `checks` whatever the app, a `required_status_checks`,
    `workflows`, `code_scanning`, `merge_queue` or `required_deployments` rule, a rule type it
    can't classify, an untyped or non-object rule, or a classic answer of a shape it doesn't
    know. Looking by hand is a diagnostic; only a later automated PASS clears the hold. This
    replaces matching a rule's app id or integration id (the script no longer does), and is how it
    meets the question of whether GitHub requires configured checks on the head or on its test
    merge commit. A protection answer that can't be read (a 403, another 404, a 5xx, not JSON) or
    a rules page that can't be read holds with its own reason.
  - Evidence for a declared gate comes from GitHub Actions only (app 15368, `github-actions`; a
    same-name result from another app never counts, and one with no readable app holds). The head's
    workflow runs are read as a complete inventory (every page of `actions/runs?head_sha=`,
    independent of the check runs). A job counts only from a run whose event GitHub evaluates for a
    PR (`push`, `pull_request`, `pull_request_review`, `pull_request_target`, `deployment`,
    `deployment_status`; a manual `workflow_dispatch` run is not evidence). Of a workflow file's
    eligible runs only the newest decides, newest by creation (`created_at`, then run id: on 300
    runs of this repo id, run number and creation agree, and a rerun keeps its run id, suite id and
    creation and moves only `run_started_at`), judged on its current attempt: the script reads that
    attempt's jobs (`actions/runs/<id>/attempts/<attempt>/jobs`, every page) and a check run is
    evidence only as a job of it, so an old green check never passes once attempt 2 was queued (not
    yet) or failed (fail), and an unreadable, incomplete or ambiguous jobs list holds. A newest run with no
    such job yet (when an earlier run of that workflow at the head had it) is not yet while it is
    incomplete and a hold once finished, never a pass on an older suite; a gate no check run at the
    head carries at all is a hold, not registered. The `--strict` job must come from the trusted `pull_request_target` run: event
    exactly that, its head the reviewed head, and its `pull_requests` naming this PR with the
    verified base; without it, a hold.
  - `--base` makes it hold when the PR's base is not the verified base, even at the same head, and
    the PR's head must equal `--head`.
  - Exit codes: 0 pass, 3 not yet, 4 fail, 5 hold (a crash inside it prints `HOLD` and exits 5; a
    bad argument, `-h` included, exits 2; none of these is a pass). Order: fail, then hold, then
    not yet, then pass; the configured-requirement hold is a hold. With no `--require` and no
    `--strict` it proves nothing and says `0 required check(s)`. A declared gate that has not
    registered yet holds the merge, the accepted cost of an inventory that does not come from the
    checks already on the PR.
- **One merge report per key,** `Merged, VIL-N: <key> landed as <merge commit>, <plugin and
  version, or no version>.`, the way the Manager's latest handoff came: as a reply to its Orca
  mail after a repeat send, otherwise by SendMessage to its `from` address or the one ListAgents
  lists (under the record when none of these works). The Manager posts `Merge received, VIL-N.
  Key: … Landed: …` under the record, its
  receipt, and runs `dv:closeout` on one report per key.
- **`head_wait.py`,** for a PR key only (a question or message key keeps the old rules); each
  stop of the re-send below is `NOT SENT`, recorded `not settled` with the reason, and each
  refusal at `arm` is `REFUSED` before any Orca call:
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
heuristic over prose, not a proof. The round 3 checks fail against the skills text before them, and the owner-alias
checks against this branch's first draft of the script. The fake `orca` can now return send warnings, and a
fake `gh` answers `pr view` from the test's state. The once-per-key checks fail against the
0.54.0 script.

`tooling/evals/test_required_checks.py` (also run by CI's harness-test step) runs
`required_checks.py` against a stand-in `gh` that answers from recorded fixtures and refuses
anything but a plain `gh api <path>`. For the declared gates it covers all green, skipped by its
own condition, pending, failure, cancellation and timeout, missing, on page 2 of the check runs, a
same-name check from the wrong app, an identity that can't be verified, a commit status that never
satisfies a gate, a slash in the base name (the encoded path is what is read), a head or base that
isn't the given one, no result at all, the order fail, hold, not yet, a bad argument (`-h`
included) exiting 2, a crash exiting 5, the PASS line naming each gate and a name with a comma. For
configured requirements it covers classic contexts, classic `checks[]` (any app), a classic answer
of an unknown shape (or the JSON `null`), a `required_status_checks` rule (on page 2 too), a `workflows` rule,
`code_scanning`, `merge_queue` and `required_deployments` rules, an unknown rule type, an untyped
rule and a non-object rule, each holding with exactly `configured requirements: verify by hand`
with every declared gate green; and, passing, no protection and no rules (the skills case), an
empty classic answer and harmless rule types. Unreadable reads hold with their own reason: a
rules page (an error, not JSON, a wrong shape), a protection 403, another 404, a 5xx, non-JSON.
For the workflow runs it covers a required job from a manual run (not evidence) and from each
evaluated event, the newest run deciding (an older failure superseded, an older green run beaten
by a newer failure), a newer run with no job yet (not yet while incomplete, a hold once finished,
never an older green suite's pass), a rerun of an older suite (same suite and run id, new attempt)
that stays older and is judged on its current attempt, and an inventory that can't be read or
doesn't cover a check run. For `--strict` it covers the real job, skipped or neutral holding, a
same-name job from another workflow, an unexpected trigger (which doesn't hide a trusted run's
other jobs), a run linked to another PR, head or base, and a newest trusted run with no job yet. For reruns it covers an old green check with attempt 2 queued (not yet), with attempt 2 failed (fail), a green attempt 2 beside a stale failed attempt 1 (pass), and attempt jobs that can't be read, are incomplete, ambiguous or not tied to a check run (hold). Thirty-two mutants of the script (paging off,
encoding off, the app match off, the unreadable-rules hold off, the identity check off, protection
errors read as none, the declared gates dropped, classic requirements left out, an unknown classic
shape left out, each of the rule kinds left out, untyped rules left out, the event check off, the
run inventory taken from the check runs, the newest-run check off, the strict workflow ranking off, a boolean link number accepted, a JSON `null` classic answer read as none, runs of another commit accepted, creation order replaced by the
attempt's start, the base check off, the strict workflow identity off, strict success off, the
strict trigger check off, the strict PR linkage off, the attempt jobs not used, unreadable attempt jobs read as green, the jobs total not checked, job-to-check-run membership not required and older attempts' check runs counted) each make the case that covers them
fail. The text check on gate 2 in `test_head_wait.py` looks for the script call, the configured
requirements hold and its wording, each exit code, the base carried to the merge, gate 5's strict
check and its provenance, and the worked example, and fails on gate 2 as 468e5a6 and 3cacae8 had it
and on the recheck as 3045a7a and ad074ea had it.

## Not tested here

- The Director's recheck (gates 1, 3, 4 and 5), acknowledgement and report are procedure text
  with no script; gate 2 is `required_checks.py`, whose cases the Tests section covers, run against
  a stand-in `gh` and, read-only, once against this PR's own head. The disposable live exercise on an isolated target (VIL-1219's Done means) covers them, and has not
  run yet.
- That a `merge_ready` mail to a bot opens a chat as a `question` mail does (Orca 1.4.277 lists
  the type; not sent live).
- `head_wait.py`'s `gh pr view` against GitHub itself: the tests use a fake `gh`, and the JSON shape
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

Numbering: 0.96.0 is the next minor after 0.95.0, the higher of main's plugin.json version and the highest dv release or tag.
