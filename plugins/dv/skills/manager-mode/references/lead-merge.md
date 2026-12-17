## Lead-owned merge and closeout

### Authority

Use the [Workflow rules](workflow-rules.md) two-file lookup regardless of that feature's
setting. Pin the verified owner/repo's live GitHub default branch name and full tip SHA.
Inspect the complete root tree at that SHA for both `AGENTS.md` and `CLAUDE.md`. Only
a missing entry proves absence. Read every present file in full by its blob ID from
that tree before deciding. Hold on a failed or incomplete lookup, non-regular file,
unreadable content, conflicting merge authority or conflicting Home identity. Never
prefer one file over the other. Require explicit approval there for the assigned Ticket
Lead to merge only its own PR and a named owning Head Home for closeout. For example,
"Assigned Ticket Lead merges only its own PR. Closeout to Code Review Home." Engine uses
Code Review Home only under that policy. A Head line alone leaves the Director path unchanged.
Neither the PR's own edits nor a kickoff can opt in. No opt-in means the ordinary Director
rules throughout. On an incomplete, conflicting or unreadable policy or assignment, hold
the requested exception. Never choose a merger by fallback.

Match the configured Home to the current authenticated Orca coordinator session through
the owning Head's live Home record. Check the original assignment and live dispatch
against each other and this session (repository, ticket, Lead session, task, dispatch,
workspace instance, worktree and branch). Require exclusive custody from that assignment
through the Lead's recorded PR creation and last push. Record the policy revision, dispatch
and PR evidence on the ticket as each becomes available. Verify those records on the ticket
against GitHub's PR number, head repository, branch, full SHA and intended default base,
and this worktree's HEAD. A shared author, ticket mention or branch name cannot prove
ownership. A fork, another writer, outstanding handoff, transfer or uncertain identity holds.

Only for that verified assignment, replace "The merge handoff", including the no-Director
wait and never-merge rule, with the steps below. Do not issue a competing handoff.
Report holds with the precise blocker to the owning Home. Keep existing decision,
approval and freshness rules. This grants no release, deployment or deletion authority.

### Merge

1. Use the repository's normal merge procedure and serialization. Keep every extra gate
   (including Engine's secret scan and suite). Within the serialized operation where required,
   apply the five checks in dv:director-mode, "The recheck before every merge",
   to this PR without assuming the Director role. Require OPEN, non-draft, mergeable,
   current with its base, no conflict or blocking review. Run gate 2's required_checks.py
   from the sibling director-mode/scripts with `--success-only` and all gate 2 arguments
   including applicable `--strict` bindings. Require exit 0 and PASS naming the complete
   nonempty inventory. Require exact success for every required check on the reviewed head,
   both the current attempt's job and its matching check run. A mandated repository
   equivalent must prove the same conclusions and provenance for all declared and
   configured requirements. Missing, skipped, neutral or unknown holds.
2. Tighten gate 3. Require `mergewren_review <N> <owner/repo>` exit 0, the latest complete
   MergeWren passing verdict marked with that full head and zero critical and zero high
   findings. Inspect the findings too. A decline, partial run, queued confirmation or stale
   evidence cannot satisfy this. Require the paginated unresolved-threads query to succeed
   through the last page with no errors and no unresolved threads.
3. Record the evidence on the ticket. Immediately before merging recheck authority, ownership,
   gates and GitHub head and base (including base tip). Repeat the full two-file lookup
   at the freshly verified default tip. Require the same branch and SHA as at entry
   and confirm the tip still matches after both reads. Any failure, drift or uncertainty
   stops the merge. Restart verification from scratch after repair, including fresh review
   for a changed head or retarget. Merge only through the repository's approved command
   pinned to the reviewed SHA (`--match-head-commit` or equivalent). Never bypass a hold.
4. Verify MERGED on GitHub for that exact PR, head and base and the merge commit on the
   intended branch. On uncertain outcome hold and reconcile before any retry. Record the
   result, check ticket state and verify applicable deployment and smoke evidence. Run
   dv:closeout with the assignment and merge evidence. Keep the worktree for its owner.
