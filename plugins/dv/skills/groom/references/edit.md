## 7. Edit

**The edit list.** Number every change, and say for each whether it adds text, or replaces or
removes existing text. It covers:

- corrected stale facts, in place, and settled `[assumed]` markers;
- a new title (set with the `title` field, not a patch) and section renames;
- new Scope steps and Done means lines from step 3, and in-ticket improvements from step 5;
- removed conditional steps and whatever hung on them;
- relations to add (`blockedBy`, `relatedTo`) and to remove (`removeBlockedBy`), with the evidence
  from step 3. Number a removal with any replacement blocker and any wanted `relatedTo` as one
  item. Say that the related link is added only if absent after removal. When the former blocker
  is an unwanted reference named by id or link in the description, include its text edit in that
  item too. Use its PR, repo or title in place of the id or link, as "Ticket ids in text" says;
- relations the text itself creates: an item whose text names a ticket id with no existing
  relation says so ("and relates VIL-N"), as the shared rules' "Ticket ids in text" explains;
- the ready-to-build fields from step 4: the files or area the ticket touches, its expected
  changed-line and file count beside Size, and its acceptance test in Done means. A missing field
  is an add item and a wrong one a replace item; never leave one only in the findings;
- exactly one routing label, chosen as step 4 says. Check `list_issue_labels` for active
  `dispatch-qwen` and `dispatch-not-small` labels, and set the labels from what is there: remove
  only the wrong one, keep a correct one, add the chosen one only when missing, preserving every
  unrelated label. Create neither label. A missing active label is a gap that keeps the ticket
  from being ready. Neither routing label is the `model` credit label set at Done;
- Size with its points (step 4; for a parent that becomes the first child, that child's size and
  points from the split), written in the Size section and set as the estimate with `save_issue`'s
  `estimate` field (a number), the Decisions lines from the interview, and the no-split line.
  Setting an estimate where there was none is an add item; changing one is a replace item. Linear
  can store a different number from the one sent, with no error: a team whose scale stops at 8
  stores 13 as 8. So compare the estimate each `save_issue` returns, for this
  ticket and for each child, with its points. When they differ, clear that estimate
  (`estimate: null`) so the wrong number is not counted, keep the points in the Size section, and
  say so under Needs you with both numbers: that ticket is not ready until its points are stored, by
  a change to the team's scale (mine) or a split. For a child just filed, clear it with one more
  `save_issue` on that child and read the reply; if the clear fails, stop before changing the
  parent, except item 5's independent stale-`groomed` removal under its own fresh read, as for a
  failed filing ("Order of writes", item 2);
- clearing a stale estimate (`estimate: null`) on an already split parent whose work and points
  sit on its children. Keep its historical Size text and the existing split. In the numbered item,
  record the parent's exact estimate, the full set of child ids and each child's points, and where
  the work sits. Just before saving or retrying, read the parent, its full list of children and
  the children again. Compare the estimate, split membership, and evidence that the children hold
  the work and points with the item as approved. If anything changed or the read is incomplete,
  leave the estimate intact, say what changed or what evidence is missing, and ask for fresh
  approval of any revised clear item once it can be verified. A change can still land between the
  read and the write. After the save, even after an error, confirm the empty estimate with
  `get_issue` before deciding whether to add `groomed`. Report an unconfirmed clear as a gap;
- links to comments that hold evidence a Scope step depends on;
- the milestone (step 3), set with `save_issue`'s `milestone` field: an add item when the ticket
  has none; a replace item when my answer moves it, or a remove item when it takes it out (which
  also adds the "No milestone" Decisions line); a keep that replaces a "No milestone" line; the
  "No milestone" Decisions line alone, an add item that leaves the field empty, when the project has
  open milestones but none fits and there is no concrete proposal (step 3); and a new milestone I said yes to, created just before
  the first save that sets it ("Order of writes");
- for a split, the children to file and the parent's change (its estimate included), exactly as
  approved;
- Agent notes, which opens with the grooming line ("Groomed <date> <time> <zone> against
  <repo> `<commit>`") and may hold three short lists, each only when it has something in it:
  "Checked and current" (each fact with how it was checked), "For the engineer" (the repo rules
  that bite on this ticket, the branch name to use under the branch-name rule, what not to touch)
  and "After the merge" (follow-ups that are not the worker's: notes to update, a ticket to comment
  on, a re-measurement). When Agent notes already exist, the grooming line goes before their first
  line, and the lists go after their last line;
- the `groomed` label, as its own item, which counts as an item that adds. It is added with
  `addLabels` (never `labels`, which replaces the set) so other labels stay, and item 5 decides
  from what Linear shows after the other writes whether it is on or off. Leave the add item out
  when the ticket already has the label and still passes; if it already has `groomed` but is not
  ready (a ticket needing more than one PR included), list its removal as a separate
  `removeLabels` item, approved with the others (in forks-only mode, applied). Item 5 runs that
  removal independently of the routing label and other writes, after its own fresh `get_issue`
  check, and a declined, skipped or unconfirmed removal goes under Needs you. Check with
  `list_issue_labels` that the team has an active
  `groomed` label before proposing an addition; if missing or retired, do not create one and say
  so in the report. This item is the groomed ticket's label only: split children get theirs as
  part of the approved split, by the same test per child (item 5), whether or not it is listed.

The automatic Backlog-to-Todo move is not an edit-list item and is not part of the approval
question; item 5 applies it in both modes whenever an eligible ticket in Backlog waits on nothing.

If I decline a relation to a ticket, in the edit list or in the interview, no text you save may
name that ticket's id: name its PR, repo or title instead, and say so in the report.

Propose a rewrite of an activity line only when the result is clear from the ticket. Do not fill
in a who or a date by guessing. Mark anything you add that you could not check with `[assumed]`.

**Approval.** Ask one plain question that names every item number ("Apply items 1 to 9?"). A yes to
a question that names the numbers approves every named item, replacements and removals included.
I may answer with a subset of numbers instead. A bare yes to a question that names no numbers
approves only the items that add.

**Forks-only mode:** do not ask this question. Show the numbered edit list, then apply every item
under "Order of writes" and "Patches" below, which still hold in full; the `groomed` label item is
applied with the rest the same way, under item 5's ready test, also when it is the only item (last
Rules bullet). My answers to the fork questions approve only what they decide. Use patches
except for an approved split replacement or the following fork.

**Headingless text (forks-only mode).** For a nonempty description with no headings, including
just an Agent notes block, ask one step 6 fork before any writes, regardless of section count.
Show the complete proposed description using only the applicable nonempty sections in
[the shared format](../../ticket/references/ticket-format.md#the-format). Under its fallback,
always include Why and Done means. Omit Scope for one step and include Scope for multiple
steps. Include applicable type blocks and retain the required decision and sizing records. Keep every original sentence in its proper section or list exactly
what would be omitted. Say the old text stays in Linear's history. Ask whether to replace the
description as shown or keep it unchanged. Follow the usual fork routing and approval rules.
For a split, explicitly ask for both the split and the full proposed text of the original
ticket together, even when it becomes the first child. If the split is declined, offer the
unsplit draft as its own fork.

Only an explicit yes to that proposal permits replacement. A default or pending answer cannot
authorize it. On a no or without approval, leave the text intact, report the missing edits and
decision outside the ticket, and withhold `groomed`. Only independent edits may proceed.
On approval, send the approved text as `description` instead of `patch` with the other approved
fields in item 4. Show how the approval will be recorded in Decisions in the proposal, filling
in only the actual attribution and date and any item 3 ids as they become known.

Before the first write and again immediately before saving or retrying the replacement, use
`get_issue` with relations. Require a complete read and compare the entire description with
the original used for the proposal. On an incomplete read stop before any further write or label,
except item 5's independent stale-`groomed` removal under its own fresh read. On a change, save
nothing further, report any earlier writes and the difference, rebuild and ask again. Never reuse
a yes for revised text. After an uncertain save check what landed under item 4 first. Only item
5's fresh ready test can allow the separate label write.

**Whole-description replacement (default mode).** When the interview answers change three or more sections, you
may offer this instead of patches: show the complete new description, say that the old one stays
in Linear's history, and ask one plain question to replace the whole description. Relations, the
title, the `groomed` label and filings stay numbered items beside it. A no leaves the description
exactly as it was.
When an unwanted-link removal needs a text edit, use a patch if "Patches" gives it a safe anchor.
In default mode, when "Patches" allows a whole-description replacement, you may show the complete
replacement and say the old text stays in Linear's history. Put that replacement and the removals
that depend on it in one numbered item. A yes to a question naming that item approves both.
Just before saving, read the ticket again; if its description is no longer the one the
replacement was built from, do not save: say what changed and ask again.
Patches stay the default. For other descriptions with headings, three changed sections allow the
offer.

**Order of writes.**

A new milestone I said yes to is created as the shared rules' "Creating an approved milestone"
says: right before the first save below that sets it (the first child or spin-off filed with it in
item 2, or the groomed ticket's change in item 4), after the re-reads that come before that save
(item 1's re-read of the parent, the duplicate re-run before that filing, item 4's re-read, and the
milestone re-read below). If it cannot be created, or those rules send it back to me, stop: write
nothing more except item 5's independent stale-`groomed` removal under its own fresh read, list
under Needs you the tickets already filed and the items not applied, and leave the `groomed`
label off (item 5). If the save that sets it fails, follow those rules' "A failed
save after it" as well as item 2's report for a failed filing: no retry, which overrides item 4's
retry once for that save.

The milestone step 3 settled (the one the groomed ticket will have after the approved edit list:
kept, set or none) is checked again under the shared rules' "Re-read before the save": just before
the first save below that uses it, the first child or spin-off filed with it (item 2), and again
just before item 4's save, each time before any new milestone is created. Use `get_milestone` for
an existing milestone and re-read the groomed ticket as that rule says. If that rule stops the
run or sends it back to me, write nothing more except item 5's independent stale-`groomed`
removal under its own fresh read, list under Needs you the tickets already filed and the items not
applied, and leave the `groomed` label off (item 5).

1. **A split never loses work.** Linear cannot create several tickets and edit another in one
   step, so a split can fail part way. Order it so that a failure can only leave work in two
   places, never in none: file the children first, and change the parent last. Before filing the
   first child, read the parent again and compare its description with the one the split was
   approved on; if it changed, file nothing, say what changed and ask again.
2. **File approved children and spin-offs.** Read `dv:ticket`'s `SKILL.md` (`../ticket/SKILL.md`
   from this skill's directory), section "File", and create each with its rules: project found live
   (a child takes the parent's project), the milestone (a child takes the parent's, and a spin-off
   filed in the groomed ticket's project takes the groomed ticket's, as the approved edit list
   leaves it, a new one included, with none when that is none or finished; a spin-off filed in
   another project takes the existing milestone File step 2b picks there, or none; this item
   creates no milestone itself, and an approved new one is created as the paragraph above says;
   this overrides File step 2b), labels from the team (exactly one approved routing label on each
   split child), the format (with the shared rules' "What a session runs"), facts and Done means
   lines checked as File step 5 says or marked `[assumed]`, each child or spin-off in the state
   File step 4 gives it (Todo when it can start now, otherwise Backlog with its pull condition),
   the re-run of the duplicate searches just before creating, and `save_issue`. My interview answer stands in for File step 6's
   draft and question. Set each one's relations in the `save_issue` call that creates it:
   `parentId` for a child under a parent that stays, `blockedBy` for a child that waits on another
   child or for any ticket whose pull condition names an open ticket (unless File mode already sets
   it), and `relatedTo` the groomed ticket for a spin-off, unless the spin-off is blocked by it
   (shared rules, "Prerequisites": one relation per pair). Set each child's approved points with
   `estimate` in that same call, and write its size and points in its Size section (File step 4
   leaves Size for grooming, and this is its grooming); this overrides File's rule against setting
   an estimate unasked. A spin-off gets no estimate: it is pointed when it is groomed. Do not put
   `groomed` on any filing here: a split's child may get it in item 5, under its ready test, and a
   spin-off never does, since it is drafted, not groomed, and `dv:director-mode` skips grooming a
   ticket that has the label. If a filing fails or returns an error, stop: leave the parent as it
   is (it still holds all the work) and do not adopt any ticket id you did not get back from
   `save_issue`. The create may have landed, so search the project for the title and list what you
   find beside the tickets that exist and the draft of each that may not, under Needs you, for me
   to settle. Delete nothing.
   **Forks-only mode:** the routine call to file a spin-off stands in for my interview answer.
3. **Never write a ticket id that does not exist yet.** Write a child's or spin-off's id into the
   groomed ticket only after the `save_issue` call that created it, using the id it returned.
4. **Then change the groomed ticket.** Read it again with `get_issue`, including relations.
   For a split, compare the parent's description with the one the split was approved on. If it
   changed, stop before saving, except item 5's independent stale-`groomed` removal under its own
   fresh read. Report the change and the filed tickets with ids and relations under Needs you.
   Changes to them or a revised split need fresh approval. Otherwise save the
   approved reduction (Scope naming the children by id, or the first child's scope) and estimate
   together, following the same rule as for any ticket.

   Send all approved description patches for this ticket in one ordered `patch` list in one
   `save_issue` update, with its approved title, estimate, milestone and relation additions where
   applicable. Keep the separate writes below for moving or removing blockers and for labels.
   A separately approved whole description replaces the list. Omit both fields for a field-only
   update. Keep every approval and pre-save check above, including on a retry.

   Linear applies the list atomically. A failed operation aborts the whole save, but an error
   reply or interruption can also follow a successful save. Before any further write, read back
   an uncertain update with `get_issue`, including relations. If all intended changes landed,
   continue without replaying them. Apply the estimate check above to the stored value even
   when the reply was lost. Only if a complete read confirms the original description, affected
   fields and relations are unchanged and the approvals still hold, rebuild from that read and
   retry once (never after creating a new milestone as covered above). Verify the retry by
   reading back. On a partial, changed or unverifiable result or an unconfirmed retry, stop
   before item 5. Report confirmed and outstanding changes under Needs you, including any
   children already filed and whether the parent still carries their work.

   Apply the approved routing labels next, preserving unrelated labels: from no routing label,
   add the chosen one; from one correct label, keep it and add nothing; from one wrong label,
   remove it with `removeLabels` and add the chosen one with `addLabels`; from both, remove only
   the wrong one and keep the correct one. Never remove a correct label, never add one already
   present, and create no label. Read the labels back after the calls or an error.
5. **Decide readiness after the last read-back and write only what it requires.** If step 7 stopped before this item for any reason (items 1, 2 including a failed estimate clear, or 4, or a patch that
   could not be placed), leave every state and `groomed` label unchanged and say so in the report. The sole exception to those earlier stop rules is an approved removal of a stale `groomed` label
   (below): it still runs after a stop, with its own fresh `get_issue` read, and only if that read is complete, the label is still present and the approved reason for removing it still holds (for a
   multi-PR ticket, it still needs more than one PR); otherwise skip and report it. Otherwise read the groomed ticket again with `get_issue`, relations included, and each child this run filed the same
   way.

   A ticket is **eligible** for a ready-branch write only if all hold: it is in Backlog or Todo, has no `someday` label, has no open blocker and no unmet pull condition, is not a split parent that
   stays the parent with its work in its children, fits one PR, has exactly one correct routing label, has every required field (files or area, expected changed-line and file count, acceptance test,
   and points Linear stored), and has no gap grooming left (a needed fix I declined or that did not land, more than one PR still needed, an overlap or duplicate search that did not finish, a Done
   means line that cannot be proved or was found already passing and left as it is, or a target not confirmed).

   **Ready** means the final verified ticket is in Todo, has `groomed` on, exactly one correct routing label, every required field and no gap or wait. If an eligible ticket is in Backlog, move it to
   the team's ready-to-start state (Todo as `list_issue_statuses` names it) without asking in both modes, for the groomed ticket and every split child. Immediately before each state or label write,
   read that ticket again with `get_issue`, relations included, and recheck the whole eligibility test, its exact current state and labels, relevant prerequisites and pull condition; if that evidence
   changed, is incomplete or cannot be read, skip that write, report why and treat the ticket as not ready. Use a separate `save_issue` state write only from Backlog, read the state back with
   `get_issue` after it or an error, and only add `groomed` with `addLabels` (File step 2 allows it on a child) to a ticket that is now in Todo and still passes the eligibility test, when its team has
   an active `groomed` label and, for the groomed ticket, its edit-list item was approved (in forks-only mode, applied). A declined, failed or unconfirmed Todo move or `groomed` write is **Not
   ready**: leave any new `groomed` off, name the gap and the ticket under Needs you, and do not report the ticket Ready.

   **Not ready** means no new `groomed`, with the reason. A Backlog ticket stays in Backlog; a ticket already outside Backlog (a started, finished or canceled ticket, including In Progress, or one
   already in Todo) keeps its state; a `someday` ticket keeps its state and gets no `groomed`. A multi-PR ticket is not ready even when I chose not to split it, and it loses `groomed` in any state:
   remove it with `removeLabels` as its approved edit-list item (in forks-only mode, applied), never waiting on the routing label or another write, after its own fresh `get_issue` confirms the label
   is present and the ticket still needs more than one PR; skip and report if that read is incomplete, changed or the reason no longer holds, and name the ticket under Needs you if `groomed` remains
   after the read-back or its removal was declined. A ticket that fails the test keeps no new label, and the report names its gap and any `groomed` label whose removal was declined or did not land.

   After the label writes, or after an error during them, read back with `get_issue` the groomed ticket and every child this run filed, and report each one's labels and state as read (step 8),
   including whether each moved to Todo and if not, why. Name under Needs you each ticket this item meant to label that lacks `groomed` after the read-back: `dv:director-mode` skips grooming a ticket
   that has the label.

**Patches.** Edit with `patch` operations on `save_issue` (`replace`, `insert_before`,
`insert_after`, `replace_range`, and `append` for an empty description), not by sending the whole
description again, unless the whole-description replacement was approved. Check the list in order
against a local copy before saving. Each operation sees the result of earlier operations. If the
list exceeds Linear's 50 operations, stop and report the limit without sending a partial list.
`replace_range` includes `from` and leaves `to` in place. To remove a block up to the next heading,
use that heading as `to` and omit it from `new_string`.

To add a section, use `insert_after` on the last line of the section above it, so it lands before
the Agent notes; a missing first section goes in with `insert_before` on the first heading line.
Copy each anchor from the text `get_issue` just returned, from inside a section or a heading line
and not from the `>>>` lines. Require exactly one match at that step (`to` once after `from`).
If an anchor fails locally, repeat item 4's checks on a fresh read and rebuild the list. If a
patch cannot be placed, stop, say which items landed and which did not, and leave the rest.

An empty description takes the new sections with `append`. A description that has text but no
headings (plain text, or only an Agent notes block) has no safe place to anchor a patch.
In forks-only mode follow "Headingless text" above. In default mode leave it,
show me the sections you would add as text, and say I will edit it in Linear (or offer the
whole-description replacement). Other approved edits, such as the title, still apply.

**Blocked-by removals.** Finish approved text edits before these relation writes. Make each
write below a separate `save_issue` with only its relation change. Before applying a remove
item, read the groomed ticket's description and relations with `get_issue`. Check the affected
pairs and the evidence for removing the old blocker. Stop if the read is incomplete or the
evidence or relations have changed in a way the item does not cover. If the description still
links to an unwanted former blocker or names its id, hold that remove item and report it under
Needs you. Name that ticket by PR, repo or title in any subsequent edits. When moving a wait,
set the approved replacement `blockedBy` and confirm it before removing the old one. Use `removeBlockedBy`
only for a pair still blocked by the old issue. Re-read the pair and restore a wanted `relatedTo`
as the shared rules' "One relation per pair" says.

Read the affected pairs with relations after each of these `save_issue` calls, even after an
error. Start with the same read-back if resuming after an interrupted call. If the expected
change is confirmed, continue. Retry that call at most once, and only when
a complete read shows the affected pairs as they were before the call and the edit's evidence
still holds. If the read fails, is incomplete, or shows an unexpected relation, or the retry does
not confirm the expected change, stop before further writes or a `groomed` label, except item 5's
independent stale-`groomed` removal under its own fresh read. Report the pairs as last confirmed,
the unconfirmed items and any wanted link that still needs to be restored under Needs you.

Relations go on `save_issue` with `blockedBy`, `relatedTo` and `removeBlockedBy`. Do not change the
state, labels, project, milestone, priority or assignee unless I ask, or unless I chose that change
in an interview answer, with these exceptions: item 5 moves an eligible, unblocked Backlog ticket
to Todo without asking; the milestone changes as its approved edit-list item (in forks-only mode, the
routine call to put a ticket that has none in one that fits); the routing label changes as step 4
settles it; and `groomed` changes on the groomed ticket as its edit-list item, approved with the
others (in forks-only mode, applied with them), and on a split's children, in both cases only as
"Order of writes" item 5's ready test allows. Every other state or label change still needs my
request or an interview answer. Set the estimate only to the points in the edit list (step 4) or as
the approved split sets it. Clear it only as the split or the estimate rules in the edit list
direct. Change labels with `addLabels` and `removeLabels`, since `labels` replaces the whole set.
