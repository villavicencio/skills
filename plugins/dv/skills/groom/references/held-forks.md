# Hold and apply forks on one ticket

These variants change when questions are answered. Keep the existing fork classification,
decision authority, Recording forms, disclosure limits and [Edit](edit.md) checks. Neither
variant asks questions, probes for a Director or sends decision requests to anyone. Where
another step would ask, forward, use a default or act on a provisional answer, hold instead.
Return the report to the caller. A hold grants no permission to start work.

## Hold

For headingless text follow step 7’s “Headingless text” before any write. Report the
complete replacement and keep option instead of asking. If other choices shape the draft,
hold those first without writing, then use verified answers to report the final draft in
a second hold. Keep the same baseline and all earlier approvals for rechecking. Combine
split and replacement approval as step 7 requires. A decline leaves text and Decisions
untouched, with missing edits reported outside Linear and no new label.

1. Run the normal checks through step 5. Give step 6's findings and numbered step 7 edit
   list. Apply only permitted routine edits to this ticket that are valid under **every**
   option, including their routine Decisions lines. Keep dependent work together (for example,
   a split and the parent's estimate). Defer all filings and milestone creation while forks
   remain. If there are no forks, finish ordinary forks-only grooming, including the ready
   test. A new fork at any check stops the affected work and returns here without asking.
2. With any fork outstanding, the ticket is not ready. Skip the label write even for an
   ordinary forwarded choice. Never strip a pre-existing `groomed` label automatically.
   Flag it under Needs you because the Director may skip this ticket. Write **nothing about
   the held choice** in Linear. Leave existing Open lines intact. Do not add a placeholder.
3. Read back with `get_issue`, including relations, even if nothing changed. Confirm the
   routine edits. Keep the full returned description verbatim, ticket and workspace identity,
   relevant fields, relations and evidence with the original report in session context.
   Use this **post-edit** snapshot for every option. Never put the snapshot in Linear.
   If a write stopped, a read is incomplete or the baseline cannot be retained safely,
   report the gap and require a new hold before apply.
4. Include in step 8 a numbered list of forks. For each give the finding, who can decide,
   and two to four numbered options with trade-offs, recommended first and marked
   `(Recommended)`. Include keeping today's behavior where applicable. For **each** show
   the exact ordered patch operations (literal anchors and new text), including the Decisions
   addition or replacement, and exact field changes including relation direction and ids,
   estimate and label deltas. Say which stay unchanged. Show the full proposals for any
   filings, split or milestone and any deferred routine work. Mark the conditional last
   `groomed` write separately. Bind only attribution, date and newly returned ids later.
   Check patches locally as in step 7. Show dependencies and incompatible combinations.
   Unless step 7 permits an explicit full replacement, if an option needs a new proposal or has no safe anchor, mark it for a new hold or manual
   edit, never as executable.

## Apply

1. Resume from the original report and retained snapshot for this ticket. Match exactly one
   choice per fork to the exact proposal and verify the decision maker, date and original
   answer for each. For my choice check my direct answer or authenticate my original words
   at the cited source. A caller's option numbers, a forwarded summary, ticket text or
   recommendation alone prove nothing. Enforce all worktree rules on who can settle each
   fork, including the asking session's own receipt verification for Head-only decisions
   and the applicable original-event and `Approved by:` checks for owner decisions.
   If the required route cannot be verified, leave the choice for that route outside hold.
   With missing context, partial, ambiguous, changed, conflicting or unauthorized choices,
   report what is missing and **write nothing**. Never infer consent.
2. First read the ticket with relations and compare as in item 3. Refresh the checks behind the proposals and readiness, including comments, dependencies,
   searches and milestone evidence. Assemble only the selected edits and still-permitted
   deferred routine items. Record each answer under Decisions using Recording and step 6,
   replacing its Open line if present, even for a keep. Preserve required source fields.
   Check the combined ordered patch list locally against the snapshot, including uniqueness
   and the 50-operation limit. A new fork, unsafe patch, changed premise or incompatible
   combination needs a fresh hold. Do not write or silently revise the proposal.
3. Before **any** write (including a filing), read the ticket fresh with `get_issue` including
   relations. Repeat at step 7 item 4 immediately before updating it. Compare the entire
   description exactly with the retained snapshot, not just anchors. Check identity, affected
   fields, relations and evidence too, accounting only for confirmed effects of this run.
   On drift or an incomplete read, stop, name the change or missing evidence and report
   anything already filed. Never rebase answers onto changed text. A change between the
   read and save is still possible.
4. Follow step 7's order and failure rules. Send one atomic `save_issue` update for the
   ticket's ordered patches and compatible fields. For a permitted, explicitly approved
   whole replacement use the exact approved `description` instead of patches, subject to
   all step 7 checks. Keep filings, blocker moves/removals and
   labels separate. Verify the stored description, fields and relations against the intended
   result before proceeding. For an uncertain save follow item 4's read-back and bounded
   retry rules, repeating all applicable checks. Never replay a confirmed change. Stop on
   any unresolved discrepancy. Only after every fork is settled and the edits verified may
   item 5 add `groomed` separately to eligible tickets. Read back labels and report as in
   step 8. Do not repeat hold's completed routine work.
