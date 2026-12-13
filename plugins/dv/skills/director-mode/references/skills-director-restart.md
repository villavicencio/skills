# Replace the Skills Director

Use the existing Skills Home chat (the Home Chat of the Head named in Skills' `AGENTS.md`)
and the canonical Skills main checkout. Skills Home is the sole writer of replacement
reservations and launch receipts. Route checks from other Head chats there.

## Request a fresh chat

At a release reload hold, finish only the work the loaded skill still allows. Save and read
back the Director log in the main checkout's git common directory. Keep every unsettled
`OWED` line, including unfinished release and cleanup work. Record each pending PR's deciding
record, reviewed head and named Merger. Leave the log and `HANDOFF.md` in place.

Finish or reconcile any in-flight Director operation. When no work is in flight, retire
from Director work by appending this line to your own log, once, and reading it back:

```text
Director retired for release reload: orca_session_id:<your session ID>.
```

This line is permanent for this chat. Leave it in place and do no further Director work,
including after a queued message or a restart of the provider in the same Orca chat.
The marker retires authority to act as Director. It makes no claim about process exit.

Send one Orca handoff to Skills Home asking for a fresh Director chat. Give the repository,
host, main checkout, your exact Orca session, loaded and target dv versions and state log
path. Ask Skills Home to read back the retirement line before proceeding. Record the
attempt before sending and the receipt afterward. Use Orca's original request recovery
if delivery is uncertain. The retirement stays in effect during recovery. Never send
yourself a clear or restart command.

## Check a silent Director

In Skills Home, use the existing merge wait to check 15 minutes of silence while a PR waits
on its Director. Count from the recorded handoff time or the Director's latest response
about that handoff, whichever is later. At an earlier wake, retain the check at that deadline
if the PR still waits. Read GitHub, the deciding Linear record and Orca activity for the
exact Director session. Confirm the PR still waits for that Director at the recorded
reviewed head. Follow any response that changes the wait. If a read is incomplete, record
the missing proof and keep the wait. At 15 minutes of silence, check eligibility for
replacement below. Skills Home runs this check and an eligible replacement under David's
standing instruction.

## Verify ownership and start once

1. Verify the incumbent, repository, host and main checkout against live Orca records. For
   a request, match the actual Orca sender to that incumbent. For a silence check, use
   the incumbent named in the deciding record. Verify the installed
   release on that host and read the saved state and handoff under the skill's existing rules.
   Keep the replacement held if the required state cannot be read. Leave the saved files intact.
2. Reconcile the Skills Home item and Orca launch records for the outgoing session and
   checkout. A release request and a silence check for that session use the same
   replacement record. Reuse the receipt for a verified successor. Recover an uncertain
   attempt from the original request and receipt, keeping its reservation until resolved.
3. Verify that the incumbent cannot resume Director work and that no other Director or
   pending launch owns the checkout. Use the existing host, chat and process ownership
   checks. For a planned reload, read the retirement line directly from the incumbent's
   own state log and match it to the authenticated request. Read the incumbent's loaded-version
   check from that Orca chat, confirm the loaded release carries this retirement rule,
   and verify the incumbent has finished or reconciled its in-flight work. That verified
   retirement makes the chat ineligible for Director work
   even if Orca can still wake it. For a silent incumbent without verified retirement, require
   independently verified closure of the exact Orca chat and exit of its agent and wrappers.
   An already authorized operator can close that exact tab in Orca and verify both facts.
   This procedure grants no new permission to close an ordinary chat. Silence, a done turn,
   a queued request, a missing listing or process exit alone leaves ownership unresolved.
   Whenever retirement or closure is uncertain, read the authoritative records again and
   hold without launching until the same operation is resolved.
4. Record one pending replacement on the Skills Home item. Immediately recheck exclusive
   custody, then use the existing Orca launch route with the Director agent and setting
   to start one fresh chat in the canonical main checkout. Use `orca agent launch` with
   the exact checkout and `--surface chat --json`. Give the chat the reservation and outgoing
   log path in its brief. Require `result.outcome.kind == "structured"` and a nonempty
   string in `result.outcome.sessionId`. Separately run
   `orca agent show orca_session_id:<sessionId> --json` on the same Orca host. Require
   `result.kind == "chat"`, the exact `result.orcaSessionId` from the launch, and
   exactly one place whose session ID, chat kind, host ID and worktree ID match the
   launched session and the verified host and canonical checkout.
   For an invalid or uncertain launch or read-back, keep the original reservation
   pending, record `result.receipt.detail` when available and reconcile the same attempt.
   Recover a lost launch response with the original operation ID and `--retry-launch`
   from the same host and directory. In the verified successor, first run
   `dv-latest-check` using its client-provided loaded skill path. Once it reports current,
   verify the successor is the one chat launched under that reservation and check exclusive
   ownership before announcing or acting as Director.
   Keep the replacement pending until those checks pass and the loaded release is current.
5. Have the verified successor reconcile the named log with the newest state under “The
   previous Director's written state,” carry forward unsettled work and record the result
   on the same Skills Home item. Recheck the deciding
   record, reviewed head and permissions for each pending PR. A merge tied to the earlier
   session stays held under its original record, even after that session ends. Leave its
   head and record intact. A replacement grants only Director custody for eligible work,
   and all existing merge checks still apply.
