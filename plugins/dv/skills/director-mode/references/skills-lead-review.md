# One fix round for a Skills Ticket Lead

Include this procedure in the brief for a supervised Skills Ticket Lead. The Lead owns
its pull request through review. The incumbent Skills Director owns the merge.

## Brief line for both start routes

Copy this line into the supervised Skills Ticket Lead's dispatch brief.

```text
- Read dv:director-mode's "One fix round for a Skills Ticket Lead" (references/skills-lead-review.md). David's standing approval covers one same-turn fix round for highs from the completed exact-head review. Push one batch only when the supported MergeWren route can verify the intended fixes at that head. Keep critical holds, required CI, review threads and the Director's merge custody. Before pushing, post any authorized "Declined:" replies and resolve those threads so MergeWren can read them when the new review starts. Keep quoted anchors in place where practical and add the fix beside them. If the same kind of finding returns, simplify the rule instead of adding checks when preparing any separately authorized follow-up.
- For a parked draft with a tested fix, follow "Resume a parked draft" below. David's standing approval covers readiness and one normal full MergeWren review of the fixed head. A new commit on the same PR needs no new yes for that routine step.
- For work that needs no PR, apply dv:manager-mode's "Finishing without a PR" in this worktree. Keep the dispatch's reporting, custody and completion rules.
- At delivery handoff, follow "Close delivered work with a stretch target open" below when David has treated an unmet percentage target as stretch.
```

## Resume a parked draft

The Skills standing approval applies to this supervised route regardless of the
project's workflow-rules opt-in. Use the ready transition described in
[Authority-off shipping](../../manager-mode/references/workflow-rules.md#authority-off-shipping)
only for a fix the Lead is already authorized to push. A draft parked after its one
fix round needs separate authorization for any further fix push.

Merge current `main` into the draft dv branch before resuming work, as the release
rules require, and test the resulting fix commit. Before pushing, confirm a supported
route can review that commit within the existing review limit and that marking ready
will not duplicate a review already requested, running, or complete for it. If either
check is unclear, hold the push and readiness and coordinate with Skills Home and Code
Review. With those checks satisfied, push the tested fix, confirm the PR is still a
draft and its head matches the tested commit, and recheck that current `main` is merged
before marking ready. If `main` advanced, apply the existing merge requirement and
repeat the checks for the resulting head before readiness. Mark the verified head
ready for one normal full MergeWren review. Drafts stay unreviewed while in draft.

The Lead and Head apply David's standing approval across commits on the same PR.
It covers this readiness and review step, with the existing limits on fix rounds.
Required CI, exact-head verification, finding disposition, the Director's merge
ownership, and David's reserved decisions still apply.

## First review

Read the completed MergeWren review and open findings for the current pull request
head. If it reports a high finding, start the fix in the same turn under David's
standing approval. Batch the high findings and any critical fixes allowed by the
existing critical-finding rules. Keep those rules for critical findings and any
independent hold. Put medium and low findings together in one linked follow-up.
Apply the finding-disposition rules below to those findings too.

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

Add any new medium and low findings to the same follow-up. Before handoff, verify
that each finding from either review is fixed or declined under the existing
Director merge rules. Record each disposition on its thread and record declines
in the pull request body. A follow-up link alone leaves a finding open. If a
finding needs another fix push or an approval the Lead lacks, hold the handoff.

When no finding remains open, verify the current head passes the existing
MergeWren verdict gate, required CI passed at that head and the unresolved-thread
check is empty. Record the head and evidence on the ticket, keep it In Review, and
hand that exact head to the incumbent Skills Director through the existing merge
handoff. The Director rechecks those gates before merging.

Verify the procedure with disposable cases for a first high, a remaining high,
mixed severities, a critical or independent hold, and stale or missing review and
CI. For live acceptance, record a naturally occurring first-review high and the fix
push that the Lead made without a prompt. A fixture or a clean first review leaves
that acceptance open.

## Close delivered work with a stretch target open

This rule applies to Skills ticket closeout. If the concrete deliverables have
shipped and David has treated an unmet percentage target as stretch for that
ticket, use this order for both queued and non-queued Skills tickets.

1. The Lead records the delivery and measurement evidence and David’s ticket-specific
   decision on the ticket and gives the Director the link at handoff. The Director
   verifies those sources, adds the merged PR and commit after merge and sends the
   evidence link to Skills Home. Without a Lead, the Director collects the same
   evidence. Verify receipt by reading back Skills Home’s confirmation on the ticket.
2. Skills Home creates or updates a separate measurement follow-up, links both
   tickets to each other and cites the original evidence. Include the target,
   baseline, observed result and how to measure success. Skills Home reads back
   both links and the saved details, then confirms them on the delivery ticket.
3. The Director verifies that confirmation, both links and the evidence before
   marking the delivery Done. If Linear already marked it Done, run the same
   checks. While anything is missing, reopen it to In Progress, record the gap
   and follow through with Skills Home. Leave a verified Done in place.
   Keep the measurement ticket open until its own criteria are met.

Explicit hard acceptance criteria still apply. A percentage by itself gives no
authority to treat a criterion as stretch. Any unmet concrete deliverable or
other hard criterion keeps its existing hold. The existing safety checks,
zero open critical or high findings, required CI, exact-head MergeWren verdict,
and review-thread disposition all still apply. The incumbent Skills Director
still owns the merge.

For [VIL-1630](https://linear.app/villavicencio/issue/VIL-1630), pull requests
[#246](https://github.com/villavicencio/skills/pull/246) and
[#254](https://github.com/villavicencio/skills/pull/254) merged and the Closeout,
Manager Mode, and Groom entry files met their size targets on main. David
treated the remaining 50% first-turn reduction as stretch for this delivery.
Carry that measurable goal forward with the
[original measurement evidence](https://linear.app/villavicencio/issue/VIL-1630#comment-884dc46f-fa99-4502-b7e9-0c66a7218866).
