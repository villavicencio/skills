# Planned coordinator chat handoffs

Use the executable checkpoint for a planned Skills Director handoff only. A daily
check and a verified published dv release can both identify a due handoff.
Use the incumbent chat and the current work records as the source of truth. A
daily tick, a release event, or a side chat carries no start or merge authority.

## Before enabling a wake

An authorized daily wake targets the current incumbent or its existing coordinator
item. Record the wake ID, PT date and expected incumbent session. A release wake
carries the verified release tag and commit, expected incumbent and existing
reload instructions. Re-read the incumbent and checkpoint before acting on any
wake. Discard an event for an earlier incumbent or one already recorded for this
handoff. Coalesce a release and a daily wake when both apply to one incumbent.
Arrange the next wake through the existing, verified route. A fixed chat target
must be updated after a handoff or it continues targeting the previous chat.

The current Orca supports these routes:

- **Skills and Code Review Home.** A Head replaces its own Home Chat with
  `orca bot new-chat`, run from that Home Chat, per
  [unattended coordinator restarts](coordinator-restarts.md). David's
  2026-12-13 direction is the owner's request. `orchestration send --chat new`
  and a new automation conversation open side chats. They cannot take over Home
  routing. Both Homes can use the field list below for their state notes,
  without initializing or freezing the Director ledger. Code Review owns its
  Home, queue, state destination and schedules.
- **Skills Director.** Use the existing planned Director handoff and launch
  authority when it applies. This procedure supplies the state and acknowledgement
  around that route. It makes no change to the Director's release-reload route
  or recovery from an unresponsive Director. An incumbent that cannot write
  and fence its own work is outside this procedure.
- **Scheduled or post-release wakes** never act as an owner request. The daily
  and post-release Director rotation runs from Skills Home's own schedule, per
  [unattended coordinator restarts](coordinator-restarts.md), "Director
  rotation". A wake only says a rotation is due; this guide's checks still
  decide every step.

## Checkpoint and fence

Use one short durable Director JSON file on the owning host, outside transient
worktrees, in a private directory shared by incumbent, launcher and successor.
Keep the Director's existing state logs and `dv:handoff` anchor. This checkpoint
summarizes and links them. Before initializing, verify the exact incumbent via
Orca and the owning department. For each identity use the owning host, Orca
runtime ID, exact route (main worktree identity and branch for each Director,
and the launch coordinator’s own route) and the Orca chat session ID prefixed
with `orca_session_id:`. Resolve identities with `orca agent show` on the owning
runtime.

Run `python3 -I <director-mode directory>/scripts/coordinator_handoff.py <state-file>`
with a JSON request on stdin. Every successful call prints the record, its
`digest` and the `snapshot_digest` when a checkpoint exists. The tool serializes
writes on the owning host. It does not call Orca. The person or agent issuing a
request must verify identities, evidence and authorization before setting any
field. Do not place the file on a filesystem without working local advisory
locks and atomic rename. Keep the sibling lock file in place.

1. `initialize` takes `role: skills-director` and verified `owner`.
   `read` returns an existing record.
   For each identity use keys `host`, `runtime`, `route`, `session`.
   Every subsequent mutation takes `expected` equal to the digest of the
   exact state read before it. On a held or lost response read the file again.
2. At a quiescent seam the outgoing Director drains the current turn's work
   and reconciles Linear, items and inbox against durable sources. Before
   calling `freeze`, verify ownership for **every open PR**, including drafts:

   - Read all pages from GitHub for the repository
     (`gh api --paginate 'repos/<owner>/<repo>/pulls?state=open&per_page=100'`).
     Use the base repository, PR number and full `head.sha`. Reconcile this
     list with pending handoffs. Verify closure or merge before dropping a PR.
   - For each PR, read all comments on its Linear ticket and apply Director
     Mode's "A merge handoff" deciding-record rules, including the existing
     transfer checks where applicable. Read only for ownership here. Do not
     acknowledge or transfer a handoff. Verify the deciding key against the
     live head and copy the Merger and record link unchanged. Use `none` only
     when a complete read proves there is no handoff record for this PR.
     An unreadable record or one for an older head cannot establish absence.
   - Immediately before freezing, recheck the open list, heads and ownership
     against `pull_requests`. Require exactly one matching entry per PR, even
     if two entries name the same Merger. An empty list requires a verified
     empty inventory. On any omission, extra entry, duplicate, changed head,
     missing evidence, failed read, stale, ambiguous or conflicting result,
     **hold before freezing**. Report the affected PR or source and what
     needs reconciliation to the launcher. Repeat the checks after resolution.

   If the incumbent is still a PR's Merger, finish that obligation or use
   its existing authorized disposition, then repeat the checks. A stale
   incumbent may do so only as "A stale incumbent" in the restart guide
   allows. On any hold, keep the same owner, custody records and pending
   messages. Do not fence the owner or reserve a successor. The launcher
   can still abort.

   `freeze` checks only the supplied list. It rejects an entry naming the
   incumbent, an unreadable Merger or conflicting Mergers for one PR. It
   cannot detect an omitted PR or verify a full head, custody link or
   `none` against GitHub or Linear. After verification, use `freeze` with
   `owner`, `trigger` (stable date or
   release identity and originating event), and `snapshot`. Supply a list
   for each field, including an empty list after verifying none apply:

   | Field | Include |
   | --- | --- |
   | `in_flight` | Ticket/dispatch IDs, owner, exact checkout, current wait |
   | `queue` | Item or queue ID, next approved edge and prerequisite |
   | `decisions` | Exact open decision, owner, source and approval status |
   | `pull_requests` | One record per open PR: `key` (`<owner>/<repo>#<N>@<full head>`), `merger` (the Merger session its custody record names, or `none` after verified absence), `custody` (link to the record, or to the checked ticket for `none`) |
   | `messages` | Unsettled incoming and outgoing message IDs, item or task links, destination and delivery status |

   Keep message bodies in their existing durable records. If they cannot be
   retrieved later, preserve the authorized text in the private handoff or
   hold. For a Director finish the existing state-log write and record a
   verified relinquishment of ordinary coordination. The incumbent takes
   no ordinary work while frozen, including work delivered mid-handoff. It
   records new receipts in the existing inbox or item, outside the snapshot.
   Read that source again before accepting custody. If either chat could
   still act before the checkpoint is checked, hold the launch.
3. The authorized launcher writes `reserve` with its verified `launcher`
   identity. Before any launch, read back the exact file with `read`. Verify
   phase `pending`, the incumbent, launcher, route and trigger against the
   reservation, and exact equality of the write and read-back `digest` and
   `snapshot_digest`. Hold if any input is missing, unreadable or different.
   Prepare the protected initial kickoff as part of the launch operation.
   Include the literal marker `Planned Skills Director successor`, the exact
   checkpoint path on the owning host, the verified pending record's
   `digest` as `reservation_digest`, and its `snapshot_digest`. Tell the
   successor to keep Director Mode off until its own accepted record is
   verified. Inspect the prepared launch input for all four values and the
   startup hold before issuing it. If the route cannot include that kickoff
   in the initial launch, hold. Do not launch and send the kickoff afterward.

   Fill in this protected kickoff and pass it as the initial launch prompt:

   ```text
   Planned Skills Director successor
   Checkpoint path: <absolute path on the owning host>
   reservation_digest: <verified pending record digest>
   snapshot_digest: <verified pending snapshot digest>
   Verify loaded dv, then follow the planned handoff gate before entering Director Mode.
   Keep Director Mode off until read_successor returns active with your verified Orca identity as owner.
   ```

   Only the process that successfully wrote this reservation may issue the
   initial operation, once. A replayed wake sees `pending` and reconciles.
   Recover the original launch with Orca's operation ID. For `agent launch`,
   repeat the exact command, including its original kickoff, with
   `--retry-launch` when Orca supplies the ID. If the ID is missing or the
   result could have landed, inspect the original operation and exact route.
   A missing receipt or silence cannot authorize a second initial launch.

4. Verify the candidate through Orca on the owning host. The launcher uses
   `record` with `expected` equal to the verified `reservation_digest`,
   its `launcher` identity, `candidate` and a `receipt` tied to that launch.
   The candidate record carries that reservation digest and the same
   snapshot digest. Its own record `digest` is different.

   The successor checks its loaded dv and verifies its own chat identity
   through Orca. Run `read_successor` on the kickoff's checkpoint path with
   `candidate` set to that identity and both `reservation_digest` and
   `snapshot_digest` copied exactly from the initial kickoff. The command
   holds pending, mismatched and unreadable records. If it returns phase
   `candidate`, read the snapshot and acknowledge the exact chat identity,
   the returned candidate record `digest`, and the verified snapshot digest
   through the existing trusted route. This is acknowledgement only.

   The launcher checks that acknowledgement against Orca and a fresh read
   of the same candidate record and reconciles new receipts from the
   original sources. Use `accept` with `expected` equal to the acknowledged
   candidate record digest, `launcher`, `candidate`, the acknowledged
   `snapshot_digest`, and verified booleans `old_owner_fenced`,
   `exclusive_owner_verified`, `loaded_version_current` and
   `sources_reconciled`. The successor runs `read_successor` again with
   the original kickoff digests and proceeds only when the result is
   `active` and `owner` is its verified identity. The active record has its
   own new digest. Missing or inconsistent kickoff inputs, a pending or
   candidate record, or an unverifiable active record keep Director Mode off,
   including announcement, routing, owed work and the startup sweep.
5. Preserve every existing PR owner. For a PR waiting on the outgoing Merger,
   use the record's existing disposition and custody rules. A successor
   waiting on a prior session's same-head record may report the hold and
   track the PR. It has no authority to merge it. Check actual GitHub state,
   exact head and PR custody before acting on any delayed receipt. Match
   queued messages against original item, task or GitHub records and any
   recorded disposition. Route unresolved work using the original stable
   identity and message recovery procedure. An accepted send is not read-back.
   Never replay a side effect just because its response was delayed.

## Rollback

Before reservation, the original owner can `rollback` with its `owner`
identity after verifying that no launch or Home replacement was issued.
Read back the active owner and reconcile queued receipts before resuming.
After a reservation, reconcile under that attempt. If exclusivity, delivery
or rollback cannot be proved, keep it held and record the exact outstanding
evidence. Do not delete the checkpoint, start a fresh attempt or reactivate
the outgoing session to clear an uncertain launch.
