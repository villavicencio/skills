---
title: Choose a handoff workflow for Skills
category: conventions
module: session continuity
problem_type: convention
tags: [handoff, pickup, closeout, compound-engineering, worktrees]
---

# Choose a handoff workflow for Skills

For routine repository and worktree continuity, use dv. Use Compound
Engineering's `ce-handoff` when the user selects a specific continuity source
or wants to carry work forward outside a repository.

## Routine repository and worktree continuity

When work will continue in a fresh session, use
[`dv:handoff`](../../../plugins/dv/skills/handoff/SKILL.md) in the current
checkout and [`dv:pickup`](../../../plugins/dv/skills/pickup/SKILL.md) in the
receiving checkout on the same branch. For example, invoke
`dv:handoff focus: Finish the draft documentation`, then invoke `dv:pickup`
when the next session opens that branch. Handoff writes the checkout's
`HANDOFF.md` and mirrors it to `<git-common-dir>/handoffs/<encoded-branch>.md`.
Pickup uses that branch's entry when available, with the local `HANDOFF.md`
as a fallback. Its Git commit anchor helps the next session check what changed
since the note was written.

When a linked worktree's work is finished, use
[`dv:closeout`](../../../plugins/dv/skills/closeout/SKILL.md) to brief the
parent session and check whether the worktree can be removed.

## A selected source or work outside a repository

For a non-repo session, explicitly ask for `ce-handoff create` with the
desired focus or destination. It creates a standalone handoff at the requested
destination or in Compound Engineering's host-local temporary store by
default. Managed handoffs use `ce-handoff/v1` metadata. For a different host,
choose a destination the receiving session can read.

If the user supplies a specific file, page, or pasted note, explicitly ask
for `ce-handoff resume <source>`, even from a repository. For example,
`ce-handoff resume ./research-notes.md` uses that selected file
regardless of its author or format. The skill reads the source, proposes how
to continue, and waits for the user's confirmation before acting. When only
keywords are supplied, it asks the user to choose a candidate before reading
its body.

Name the desired skill when both are available. Use `dv:pickup` for the
branch's dv handoff and `ce-handoff resume <source>` for an explicitly
selected note. Keep each writer in its own workflow. Leave the repo's
`HANDOFF.md` and branch store to dv, and give a Compound Engineering handoff
its own destination. Selecting a dv note as a source for CE resume only
authorizes reading that note.
