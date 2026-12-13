# One fix round for a Skills Ticket Lead

Include this procedure in the brief for a supervised Skills Ticket Lead. The Lead owns
its pull request through review. The incumbent Skills Director owns the merge.

## First review

Read the completed MergeWren review and open findings for the current pull request
head. If it reports a high finding, start the fix in the same turn under David's
standing approval. Batch the high findings and any critical fixes allowed by the
existing critical-finding rules. Keep those rules for critical findings and any
independent hold. Put medium and low findings together in one linked follow-up and
record the disposition in the pull request and on the affected threads.

Keep the fix to the findings. Record the original reviewed head and the findings it
addresses. Run the affected checks and push the single fix batch as soon as the
authorized review route is available. Its scope is verification of these fixes.
Use the existing exact-head MergeWren verdict gate, including any required
confirmation. If the authorized review scope cannot be honored, keep the prepared
fix and record that review blocker. The findings-only reviewer is tracked in
VIL-1596.

## After the fix

Read the verdict and open findings at the pushed head. A critical finding or other
independent blocker keeps its existing hold. A missing verdict, stale head or
incomplete review cannot establish what remains.

If highs remain after a completed permitted review, file them together in one linked
follow-up and park the pull request. Record the reviewed head, findings, follow-up
and parked pull request on the Linear ticket, and move it to Blocked in the same
step. Send Skills Home the verified disposition and links in that turn so it can
verify whether the next already-approved ticket may start. The Lead makes no
second fix push and starts no successor. A critical finding or independent blocker
takes precedence over this high-only disposition.

When no critical or high finding remains, verify MergeWren says mergeable at the
current head, required CI passed at that head and the unresolved-thread check is
empty. Record the head and evidence on the ticket, keep it In Review, and hand that
exact head to the incumbent Skills Director through the existing merge handoff.
The Director rechecks those gates before merging.

Verify the procedure with disposable cases for a first high, a remaining high,
mixed severities, a critical or independent hold, and stale or missing review and
CI. For live acceptance, record a naturally occurring first-review high and the fix
push that the Lead made without a prompt. A fixture or a clean first review leaves
that acceptance open.
