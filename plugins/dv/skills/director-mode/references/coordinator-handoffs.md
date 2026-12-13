# Planned coordinator chat handoffs

Use this checkpoint for Skills Home, the Skills Director and Code Review Home. A
daily check and a verified published dv release can both identify a due handoff.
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

- **Skills and Code Review Home.** `orca bot new-chat --help` documents a Home
  replacement from that bot's Home Chat once its owner asks. Verify that request
  before using the manual route. `orchestration send --chat new` and a new
  automation conversation open side chats. They cannot take over Home routing.
  An unattended Home replacement needs a supported external replacement
  operation and separate approval with the owning department. Until then a wake
  can request a checkpoint and record the hold. Code Review owns its Home,
  queue, state destination and schedules.
- **Skills Director.** Use the existing planned Director handoff and launch
  authority when it applies. This procedure supplies the state and acknowledgement
  around that route. It makes no change to the Director's release-reload route
  or recovery from an unresponsive Director. An incumbent that cannot write
  and fence its own work is outside this procedure.
- **Scheduled or post-release wakes** never act as an owner request. Keep live
  triggers disabled until there is a verified route for the target role.

## Checkpoint and fence

Use one short durable JSON file per role on the owning host, outside transient
worktrees, in a private directory shared by incumbent, launcher and successor.
Keep the Director's existing state logs and `dv:handoff` anchor. This checkpoint
summarizes and links them. Before initializing, verify the exact incumbent via
Orca and the owning department. For each identity use the owning host, Orca
runtime ID, exact role route (bot UUID and Home route, or main worktree identity
and branch) and the Orca chat session ID prefixed with `orca_session_id:`.
Resolve `orca bot chats` and `orca agent show` on the owning runtime. Keep the
bot chat selector separately if Orca reports a different value.

Run `python3 -I <director-mode directory>/scripts/coordinator_handoff.py <state-file>`
with a JSON request on stdin. Every successful call prints the record, its
`digest` and the `snapshot_digest` when a checkpoint exists. The tool serializes
writes on the owning host. It does not call Orca. The person or agent issuing a
request must verify identities, evidence and authorization before setting any
field. Do not place the file on a filesystem without working local advisory
locks and atomic rename. Keep the sibling lock file in place.

1. `initialize` takes `role` (`skills-head`, `skills-director` or
   `code-review-head`) and verified `owner`. `read` returns an existing record.
   For each identity use keys `host`, `runtime`, `route`, `session`.
   Every subsequent mutation takes `expected` equal to the digest of the
   exact state read before it. On a held or lost response read the file again.
2. At a quiescent seam the incumbent drains its current turn's work and
   checks Linear, exact PR heads and custody records, items and inbox against
   durable sources. If a pending PR requires the incumbent as its Merger,
   finish that existing obligation or use its authorized disposition before
   freezing. Keep the daily or release wake held while it still needs the
   incumbent. Use `freeze` with `owner`, `trigger` (stable date or
   release identity and originating event), and `snapshot`. Supply a list
   for each field, including an empty list after verifying none apply:

   | Field | Include |
   | --- | --- |
   | `in_flight` | Ticket/dispatch IDs, owner, exact checkout, current wait |
   | `queue` | Item or queue ID, next approved edge and prerequisite |
   | `decisions` | Exact open decision, owner, source and approval status |
   | `pull_requests` | Repository, PR number, full head, existing Merger or Lead session, link to its custody record |
   | `messages` | Unsettled incoming and outgoing message IDs, item or task links, destination and delivery status |

   Keep message bodies in their existing durable records. If they cannot be
   retrieved later, preserve the authorized text in the private handoff or
   hold. For a Director finish the existing state-log write and record a
   verified relinquishment of ordinary coordination. The incumbent takes
   no ordinary work while frozen, including work delivered mid-handoff. It
   records new receipts in the existing inbox or item, outside the snapshot.
   Read that source again before accepting custody. If either chat could
   still act before the checkpoint is checked, hold the launch.
3. The authorized launcher records `reserve` with its `launcher` identity
   before sending a launch. Only the process that successfully wrote this
   reservation may issue the initial operation, once. A replayed wake sees
   `pending` and reconciles. Use Orca's supported request or launch operation
   ID for recovery. For `agent launch`, repeat the exact command with
   `--retry-launch` when Orca supplies the ID. If the ID is missing or the
   result could have landed, inspect the original operation and exact route.
   A missing receipt or silence cannot authorize a second initial launch.
   For a manual Home replacement, have the separately verified owner request
   on record and reconcile in `orca bot chats --all`. A manual replacement is
   performed by its incumbent under Orca's owner-request procedure, so it is
   outside this external launch workflow. Do not reserve a Home launch until
   Orca supports an external launcher.
4. Verify the candidate through Orca on the owning host and use `record`
   with `launcher`, `candidate` and a `receipt` tied to that launch. Include
   the checkpoint path and digest in the protected kickoff instructions.
   The successor loads the appropriate skill and verifies its loaded dv,
   then reads the checkpoint. It acknowledges its exact chat identity and
   snapshot digest by the existing trusted route. Check the acknowledgement
   against the live chat and reconcile new receipts from the original
   sources. Both chats remain fenced until the launcher writes `accept`
   with `launcher`, `candidate`, the successor's `snapshot_digest` and
   the verified booleans `old_owner_fenced`, `exclusive_owner_verified`,
   `loaded_version_current` and `sources_reconciled`. The successor reads
   the resulting active owner before its first ordinary action.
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
