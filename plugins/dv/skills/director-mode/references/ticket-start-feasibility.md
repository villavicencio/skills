# Check whether the ticket can start

Read the ticket and its linked blockers. Identify the accounts, machines and access the
work needs, including any pairing or permission that the work assumes. Check the current
setup using existing read-only evidence. Search for blocked tickets that needed the same
access and check whether their blocker still applies.

Post one short Linear comment before any new Lead launches. Name the required accounts,
machines and access, what you checked, and whether work can proceed. If a requirement is
missing or cannot be confirmed, name the first blocker and what would unblock the work.
Reuse a check from the filer or Director only after confirming it still covers the current
scope and access.

Read the comment back with `list_comments` before relying on it. If it cannot be posted or
read back, stop: launch nothing, and make no state change.

When the check fails, the comment is the failure record, and the starter then does one more
write at most: moving this ticket to Blocked, and only after the comment is read back on it.
"Create nothing" means no worktree and no Lead; it does not stop this comment or the Blocked
move. If the Blocked state does not exist, or the state update fails or cannot be read back,
leave the confirmed comment as the record, stop without launching, and tell the requester
which write failed. Do not create a state or label to work around it.

A check covers one start attempt. Run it again before resuming a delayed setup or launch,
and stop if the access it needs has changed.

Keep both real pre-launch comments with their tickets and record what happened when those
Leads received a message from their Director. Collect those observations on authorized
starts as they occur.
