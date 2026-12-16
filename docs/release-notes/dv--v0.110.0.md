# dv — v0.110.0

`dv:linear-milestone plan` keeps one Linear project document per milestone, with
parallel work, blockers and evidence for each goal. `close` checks the tickets,
outside dependencies and proof before summarizing what shipped. David approves
plan changes and separately decides whether to post the project update.

`dv:director-mode` can cancel only the verified disposable scratch tickets a merged PR
links to itself, either by naming their ids in its body or through their `[scratch VIL-N]`
titles. It keeps their records, reports them in the merge highlight, and leaves ambiguous,
unrelated, or not-clearly-disposable tickets and every other approval alone.

`dv:groom` reads the grooming line's time from the system clock with an explicit zone when the run starts and writes that output, never an estimate.

dv:groom now sends a ticket's description edits together so Linear returns the full text
only once per save. It checks what landed before retrying an uncertain update and still
adds the groomed label separately after checking readiness.

dv:pickup's Step 1b no longer lists a worktree Orca is still preparing as a session with
no handoff, and does not count it in the session total. Only a worktree whose path has a
`/.orca-preparing/` component and that is both locked and detached is skipped; locked or
detached worktrees elsewhere, and ambiguous entries under that path, are still listed.

- `dv:groom` flags shallow clones and checks a file's last change at the verified public
  GitHub commit. It leaves incomplete history unchecked so a shallow clone's cutoff cannot
  make an older change look recent.

dv:orca-setup and dv:mnemosyne-ops now have trigger-selection fixtures. The validate workflow
also rejects any plugin skill missing evals/triggers.json, so a new or renamed skill cannot
silently lose trigger coverage.

`dv:groom` now says how to cite a comment in a ticket description: build a link from the issue
url and the comment id that `list_comments` returns, since that tool has no url field. When no
link can be built, it cites the comment's author and UTC time, and marks a reference unverified
when its identity does not check out, without copying the comment's text out of its thread.

In forks-only mode, dv:groom now shows a full draft with applicable nonempty sections for text with no
headings and flags anything it would drop. It asks for explicit approval and asks again if
the original changed before the save. The groomed label still depends on the
final readiness check.

A worktree session that finishes a ticket requiring no pull request checks the results and
reads back Done, reports locally and alerts only a verified Director. It runs
`dv:closeout` even when verification fails. A local report alone never authorizes
delivery, chat release or deletion. For sessions never supervised, the Director can recognize reminders of verified approvals and separate future
work without waiving a pending decision, reply or removal check.

In Skills, when the Director stays silent through the original question and the final
Unanswered wait, the asking session forwards the question to the Head.
Head-only decisions still require verification. Other forwards request advice.
It keeps the original key and checks for prior delivery. Decision and merge authority
stay unchanged, as does the route for projects without a Head.

`dv:manager-mode`'s brief Report format now has a named item for gaps the engineer noticed and did not fix. Under a safety-boundary brief, a gap the "Before prose goes to review" consistency check finds outside the asked change is reported in that item, not fixed; an inconsistency within the changed files is still fixed before pushing.

Closeout can deliver its note to a Director already verified by a Director announcement and
probe, even when more than three main-checkout candidates remain listed. It uses only the
recorded name and reply address and requires a fresh probe from that exact identity. Without
that record the existing candidate limit still applies; a failed or mismatched fresh probe
sends nothing, and the note's privacy, authority and removal protections stay unchanged.

`dv:manager-mode`'s brief guidance now carries six engineer-retro lessons: push only
after every local check exits 0 and paste each exit code in the report; a mutant must
change the test's exit code, not only its message; reread the lines around a test
insertion; state the PR's current draft or ready state in a follow-up brief; check that
the verdict comment's leading `review-stack:head=` marker matches both the new commit
and the PR's current head before reporting a verdict; and check the real API output
read-only before fixing a finding about an external system's behavior.

Move Closeout's worktree verification procedure into a reference read at Step 1 and on rechecks. The commands and safety checks are unchanged, and the Closeout entry file is now under 60 KB.

Let a supervised Skills Ticket Lead mark a parked draft ready after testing its fix and obtain one normal full MergeWren review of that head under David's standing approval. Keep the existing review limits and merge gates.

When David treats an unmet percentage target as stretch and concrete work has shipped, Skills Home records the goal and evidence in a linked measurement follow-up. The Director verifies the handoff and reconciles the delivery ticket. Hard acceptance criteria and merge gates still apply.

Manager briefs now identify the records and pages behind format claims, require engineers to trace broad claims before pushing, and warn that a resumed agent can run in the background.

For queued and non-queued Skills deliveries with an owner-approved stretch target, the Director verifies Skills Home’s linked measurement follow-up before confirming Done, even when Linear closed the ticket first.

The Director records a known merge before remote checks so interrupted dependency
discovery resumes at the next seam. A change in the waiting ticket’s state holds
confirmation even after a restart.

Supervised workers keep covered losses and separate suggestions out of the decision
list and wait for a new reply after correcting a note. The Director verifies that
reply before release and again before any fallback to ordinary cleanup. For headingless tickets,
the fallback grooming format includes Scope only for multiple steps.

Handoffs label each decision as an owner decision, agent call or unconfirmed agent inference, and the completion report names the actual `HANDOFF.md` and shared-store destinations, whether each copy is local-only or pushed, and the retention limits. Worked local-only and repository-backed samples cover the report and provenance labels.

`dv:director-mode` now clears a Linear blocker when the specific PR a ticket was waiting for merges, even if the PR finishes only part of its own ticket. The Director checks the change before naming the waiting ticket and keeps other blockers and the written condition intact.

Manager Mode now asks engineers to save commands and long text in their own
scratchpad outside the repository. If that location is unavailable or a write
fails, engineers report inline so a blocked write need not delay the report.

Numbering: 0.110.0 is the next minor after 0.109.0, the higher of main's plugin.json version and the highest dv release or tag.
