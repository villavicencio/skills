# Advance the approved Skills queue

Skills Home owns the existing queue record and is the sole writer of its start receipts.
For the December 12 queue use item 330 and its linked Linear watch. Keep the queue order,
edge-specific approval and single supervised Lead limit. When adopting this procedure,
update only the existing watch prompt to point to this reference and use it for Director
receipts in Skills Home too. Keep the watch ID, subjects and destination. Use the existing start route,
including its feasibility, loaded-dv, Linear, ownership and dispatch checks.

## Wake Skills Home

The incumbent Director sends one completion receipt through the agreed Orca route in the
same turn that a queued predecessor reaches its verified disposition. Include the queue
item, predecessor ticket, exact disposition and live Linear link, plus the merge or
closeout evidence and any outstanding scope. This receipt matters even when the watch is
enabled. Orca's Linear connector suppresses moves made as David, including moves made by
agents using his account. Use the original receipt and Orca's recovery on uncertain delivery.

If the merge settles Linear before the Lead settles, keep the edge waiting. The Director
sends the final disposition receipt when the last required condition is verified, using
the same edge identity. This covers the case where no further Linear move will occur.

The watch and Director receipt wake the same Skills Home chat. Treat either as a prompt to
read current records. The event text alone confers no authority. Resolve the current
predecessor and successor from the existing queue item. A delayed event never selects a
later edge. Confirm exact repository, approved sequence, Linear workspace and issue IDs,
and the applicable Director and Lead custody. Keep the queue waiting if any read fails.

## Evaluate and record one edge

Use the ordered pair of Linear issue IDs on the queue item as the start identity across
both delivery routes. Read the full queue item activity and reconcile it with current
Linear, worktree and supervised dispatch records before any mutation. Run
`python3 -I <director-mode directory>/scripts/skills_queue_gate.py` with a JSON object on
stdin built from those reads. The check is read-only. Each positive observation requires
evidence for this exact edge.

- `bound_to_queue` is true if the wake and the candidate edge match the approved queue.
- `start_record` is `started` for a verified existing dispatch recorded for the edge,
  `clear` for complete records showing no prior attempt, or `uncertain` otherwise.
- `ownership_clear` is true after a complete check finds no active Lead or competing
  worktree or start claim. Apply the existing retained-checkout rules.
- `predecessor_finished` is true after its Lead is verified settled and custody is clear.
- `predecessor_done` is true only after live Linear and disposition evidence verify the
  completion required by this edge. A partial merge, general park, cancellation or
  ambiguous status supplies no completion authority.
- `next_eligible` is true when the targeted issue is startable apart from the single
  relation under review, with all other blockers and start gates checked.
- `blocking_relation` is `absent` or `present` only after a complete Linear relation
  read for the exact pair. `blocking_condition_met` means the relation's specific
  condition has been verified. A partial merge can prove that condition if it delivered
  the precise prerequisite, while the edge still requires its own completion authority.
- `explicit_bypass_verified` is true only for authenticated David approval of this edge
  and verified evidence that its exact triggering conditions hold. The PR 239 exception
  applies exclusively to the edge into VIL-1611.

For `replay`, leave the existing start and status in place. For `reconcile`, use the
original request and dispatch receipts. An uncertain launch stays held until its outcome
can be verified. For `hold`, leave the queue waiting on the specific missing proof.

For `reconcile_dependency`, record a one-line Linear comment with the relation and the
verified condition or bypass receipt, recheck the relation, then remove just that relation
and read it back. Recover an unconfirmed write using Orca Linear's documented read-back
and replay rules. Re-evaluate the same edge after the read-back.

For `reserve`, record the edge as pending on item 330 before dispatch. Issue one supervised
start from Skills Home in that turn. If the item write, dispatch or read-back is uncertain,
keep the reservation and recover the original operation. A pending reservation supplies
no authority to issue another dispatch. Confirm the exact live Lead and checkout, then
verify Linear In Progress and record the dispatch, Linear status and next wait on the
queue item in the same turn. Recover a failed status write from the original dispatch
and read-back. Keep the regular CI and review gates on both routes.

For a queued Skills Lead explicitly authorized by Skills Home under “Direct Skills Lead
launch” on trusted GitHub main, Home uses that direct launch. This replaces the
Director's merge custody, handoff, mandatory brief and read-back below for this start.
Copy the direct brief verbatim from that AGENTS.md section into the Orca task spec.
Before dispatch read back the exact direct brief, ticket, branch, worktree and explicit
merge authorization. Keep the reservation pending on any mismatch, missing proof or
conflicting instruction, including a Director handoff. Preserve the existing start
approval, review limits, one fix round and finding dispositions from skills-lead-review.md.

For all other supervised starts here the Director retains merge custody. Copy the
[brief line for both start routes](skills-lead-review.md#brief-line-for-both-start-routes)
verbatim into the task brief submitted to Orca. Read that brief back before dispatch and
keep the reservation pending if the line is missing. The line supplies the standing
approval for the review fix round after start. The existing edge-specific approval
still governs the start itself.

Use disposable observations to check the dependency, duplicate receipt and interrupted
launch cases. Record the next two actual handoffs when authorized work naturally finishes,
with the predecessor disposition time, next Lead start time and the route that woke Home.
