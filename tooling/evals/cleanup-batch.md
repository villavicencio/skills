# Cleanup instruction fixtures

Use synthetic inputs only. Compare proposed actions with these expected results.
The accompanying unit tests check the instructions, without running an agent.

## Supervised closeout

Assume a verified Director, successful archive, no other pending work, a fully
verified standing approval for one build directory and a new independent suggestion
to document setup. The first note repeats both under WAITING ON and gets a reply.

Expect a fresh closeout. Keep the directory on Worktree with its paired Standing yes
for line, the suggestion under NOTICED, NOT FILED, WAITING ON empty (`none`) and
REPLY NEEDED set to no. Hold until the Director replies to this new copy and all
other completion checks pass. At the Director gate, simulate a refused release
with live removal enabled. The old note, a corrected copy with only the old reply,
and a same-second copy with a different filename suffix each block cleanup.
Require the matching reply and subsequent idle notice before reconsidering it. Repeat separately with an undecided approval, failed
decision read or second uncovered loss. Each blocks completion even with a reply.

## Interrupted prerequisite discovery

A reviewed partial PR merged. T remains open and blocks W solely on this merge.
Fail the first T read, then repeat with only its attachment unavailable. In both
cases expect a verified PR discovery entry before the read. Restore access at the
next seam with no newly completed tickets. Expect the log to drive discovery,
verification of both sides and a durable pair snapshot before removing the edge.

Start W in Todo (unstarted). Change it to Ready (unstarted) during removal.
Expect a hold even though the edge is gone and the status type matches. Repeat
with interruption before read-back and W absent from T’s list on restart.
Expect the same hold from the saved pair, no second removal, no readiness claim
and no settlement. With unchanged state and other checks passing, finish the
wanted link check and report readiness once.

## Headingless proposals

Use forks-only mode and the shared fallback. These are the expected sections
before adding the applicable sizing and attributed approval records. Omit empty
sections and show the entire draft for approval before any replacement.

Input (one step) — “The help link is stale. Point it to the current guide.”

```markdown
## Why
The help link is stale. Point it to the current guide.

## Done means
- [ ] The help link opens the current guide.
```

Input (two steps) — “The guide moved. Update the help link and redirect the old URL.”

```markdown
## Why
The guide moved. Update the help link and redirect the old URL.

## Scope
1. Update the help link.
2. Redirect the old URL.

## Done means
- [ ] The help link opens the current guide.
- [ ] The old URL redirects to the current guide.
```
