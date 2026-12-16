# Handoff samples

Two focused examples for `dv:handoff`: one local-only handoff and one repository-backed,
pushed handoff. Both use the frontmatter schema from `SKILL.md`, label intent provenance in
`Decisions Made`, and redact secrets before either copy is written. Paths, hashes and names are
illustrative.

## Local-only handoff

A repository that gitignores `HANDOFF.md` on its default branch. The working file is written,
the shared-store copy is mirrored, and both stay on this host.

### `HANDOFF.md`

```markdown
---
created_at: "2026-12-15T18:20:00-08:00"
branch: "main"
head: "a432555"
worktree: "/Users/david/Projects/skills"
---
# HANDOFF — 2026-12-15, 18:20

Closed out the retry ticket and recorded the local release follow-up.

## What We Built
- `src/retry.py:88` — retries now classify 4xx separately from 5xx; the retry ceiling still needs a decision.

## Decisions Made
- `Owner decision:` David chose to keep `HANDOFF.md` gitignored in this repo so session state is not committed.
- `Agent call:` Used the existing `origin/main` anchor rather than tagging the local fix.
- `Agent inference:` Assumes the next session runs on this host; unconfirmed — confirm before relying on the shared-store path.

## What Didn't Work
- An in-place edit of the generated table would be overwritten on the next run; no change made.

## What's Next
- Finish the retry-ceiling decision in `src/retry.py`.

## Gotchas & Watch-outs
- The prod analytics Postgres password was rotated; the new value lives in 1Password under `analytics-prod` (value not recorded here).
```

### Completion report

```text
✅ HANDOFF.md written.
- `HANDOFF.md`: `/Users/david/Projects/skills/HANDOFF.md` — `local-only` (gitignored; commit and push skipped).
- Shared store: `/Users/david/Projects/skills/.git/handoffs/main.md` — `local-only`, never committed or pushed; every worktree of this clone on this host sees it and it survives a worktree removal. Only worktrees of this clone can read the mirror.
- Retention: a later handoff in this worktree overwrites the working file, and a successful mirror for `main` replaces the shared copy. Worktree removal loses the working copy. Deleting the shared Git directory loses the mirror.
The retry fix shipped and the local handoff records it; the retry-ceiling decision is still open. No blockers.
```

## Repository-backed handoff

A repository that tracks `HANDOFF.md` on its default branch `main`, with a clean tree and an
`origin` remote. The working file is committed and pushed; the shared-store copy stays local.

### `HANDOFF.md`

```markdown
---
created_at: "2026-12-15T16:05:00-08:00"
branch: "main"
head: "1f2e3d4"
worktree: "/Users/david/Projects/example"
---
# HANDOFF — 2026-12-15, 16:05

Landed the retry fix and documented what remains for the release.

## What We Built
- `src/retry.py:88` — retries now classify 4xx separately from 5xx; the retry ceiling is still undecided.

## Decisions Made
- `Owner decision:` David approved keeping the patch in `main` and deferring the retry ceiling to the next session (stated in the plan).
- `Agent call:` Split the retry fix into its own commit so the handoff commit contains only `HANDOFF.md`.
- `Agent inference:` Expects the staging deploy to pick up the fix automatically; unconfirmed pending a check of the staging deploy configuration.

## What Didn't Work
- Retrying every 4xx once hid the real 404 failures; reverted.

## What's Next
- Decide the retry ceiling in `src/retry.py`, then open the release PR.

## Gotchas & Watch-outs
- The API token in `.env` was rotated; the new value lives in the team vault (value not recorded here).
```

### Completion report

```text
✅ HANDOFF.md written.
- `HANDOFF.md`: `/Users/david/Projects/example/HANDOFF.md` — `pushed` to `origin/main` at `9a8b7c6` (`docs: update handoff`).
- Shared store: `/Users/david/Projects/example/.git/handoffs/main.md` — `local-only`, never committed or pushed; every worktree of this clone on this host sees it and it survives a worktree removal.
- Retention: a later handoff in this worktree overwrites the working file, and a successful mirror for `main` replaces the shared copy. Another clone can fetch the pushed commit while `origin` retains it.
The retry fix is on `main`; the retry-ceiling decision and release PR are still open. No blockers.
```
