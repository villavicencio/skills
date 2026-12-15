---
name: critique
description: Stress-test a plan before implementing it by running three parallel critique subagents (a Skeptic hunting for risks and edge cases, a Simplifier cutting unnecessary complexity, and a Historian checking prior art and conventions), then synthesizing their findings into a revised plan. Use before a non-trivial change when the user wants the approach pressure-tested, says "critique this plan", or describes what they're about to build and wants multiple perspectives first.
license: Apache-2.0
metadata:
  author: villavicencio
  version: "0.109.0"
---

# /critique — Multi-Agent Plan Critique

Before implementing a non-trivial change, get multiple perspectives to stress-test
the approach.

<change_to_critique>
#$ARGUMENTS
</change_to_critique>

Optionally scope it: `/dv:critique migrate from NVM to fnm` or `/dv:critique redesign the lazy loader pattern`.

Optionally set the model and effort of the three critique agents at the start of the arguments: `/dv:critique model: opus effort: high migrate from NVM to fnm`. `model` takes `haiku`, `sonnet` or `opus`; `effort` takes `low`, `medium`, `high`, `xhigh` or `max`. Either may be left out. The defaults are today's behaviour (default: Sonnet, no effort set). A leading `model:` or `effort:` is a setting, not part of the change to critique. Under Codex, `model:` and `effort:` are not applied yet: the three agents run as they do today.

## First step: dv-latest-check

Before anything else, check that the dv this skill was loaded from is the latest stable release
(a `--plugin-dir` development copy passes at or above it). Pass the base directory the client
gave when it loaded this skill (Claude Code: "Base directory for this skill"; Codex: the
directory of this SKILL.md), never a newer path found on disk now:

```bash
python3 -I "<base directory>/../../scripts/dv_latest_check.py" "<base directory>"
```

It calls `gh`, so it needs network access (in a Codex sandbox, run it with network allowed). If
the script is gone because an update removed the loaded copy, run the newest
`…/dv/<version>/scripts/dv_latest_check.py` in the same plugin cache, still passing this base
directory. Run this check alone, in a tool call of its own. Let it complete and read its first
line before sending any dv-dependent action, and start any dv-dependent write only in a later
tool call. Quote the first line; no `dv-latest-check:` line counts as `not verified`. After your
own villavicencio/skills PR merged (one this session merged, at the head it checked, or, in a
Manager session, its own PR), add `--pr <its number>`.

On `current`, go on. On `patch-behind` (only patch releases are newer) or `own-release` (the
newer release came from your `--pr` PR's merge, with no release between), go on up to your next
seam: `dv:handoff`, `dv:closeout`, a merge, or the end of the ticket; on `own-release`, the
Manager whose PR it is goes on until its `dv:closeout` completes. There, hold dv-dependent
actions until a fresh session loads the new dv (re-invoking a skill does not reload):
`dv:handoff` and `dv:closeout` run to completion on this copy first, and a merge waits for the
reload. On `stale` (any other newer release, such as a minor or major one from another merge)
or `not verified` (the check can't run or read a version), hold every dv-dependent action (each
step of this skill, and any commit, push, merge, hire, closeout, or Linear, GitHub or Orca write
that dv's rules govern) and say why in that line's words; work that doesn't depend on dv can
continue, and turning a mode `off` is never held. On `stale` only, two things are not held, so
that what only this session knows is saved before the reload: `dv:handoff` through writing
`HANDOFF.md` and its shared-store copy, with its commit and push of `HANDOFF.md` on the default
branch held; then, with a verified Director (`dv:manager-mode`, "Highlights"), one line to it:
that this session is held on stale dv, with the loaded and latest versions, the PR it owns (if
any), and the uncommitted `HANDOFF.md` and its shared-store path, so the successor or the
Director can commit it after a reload. While a dv mode stays on, run the check again before each
later dv-dependent action.

## Steps

### Step 1 — Draft the initial plan

Based on the change described above and the current codebase, draft a concrete
implementation plan. Include: what files change, what the changes are, and what the
expected outcome is.

### Step 2 — Launch three critique agents in parallel

Spin up three parallel subagents, each with a different lens. Run all three on the `model` given in the arguments (default: Sonnet). If the arguments set an `effort`, pass that same effort to each of the three agents; if they don't, set no effort. Give each agent:
- The implementation plan from Step 1
- The relevant CLAUDE.md and codebase context
- Their specific critique perspective

**Agent A — "The Skeptic"**
```
You are reviewing an implementation plan. Your job is to find flaws, risks, and
things that could go wrong. Consider: edge cases, breaking changes, cross-environment
compatibility (different machines or OSes), rollback difficulty, and
whether this is solving the right problem. Be specific — name the files and
scenarios. Don't rubber-stamp anything.
```

**Agent B — "The Simplifier"**
```
You are reviewing an implementation plan. Your job is to find unnecessary complexity.
Consider: can this be done with fewer changes? Are we introducing abstractions we
don't need yet? Is there a simpler approach that achieves 90% of the benefit with
10% of the work? Would a future maintainer understand this without explanation?
Be specific — suggest concrete simplifications.
```

**Agent C — "The Historian"**
```
You are reviewing an implementation plan. Your job is to check if we've tried
something similar before and what happened. Read the git log and any prior-art the
project keeps — CLAUDE.md, a HANDOFF.md, or docs/solutions/ if they exist. Consider:
does this conflict with existing conventions in CLAUDE.md? Does it undo work from a
previous session? Are there documented reasons why the current approach exists? Be
specific — cite commits, docs, or conventions.
```

### Step 3 — Synthesize

Collect all three critiques and present a summary:

1. **Consensus** — what all three agree on (green light or red flag)
2. **Concerns raised** — specific issues from each agent, grouped by severity
3. **Suggested modifications** — concrete changes to the original plan
4. **Revised plan** — the improved plan incorporating valid critiques

### Step 4 — Present to user

Show the revised plan and ask: "Ready to implement, or want to adjust?"

Do NOT implement anything until the user approves.

## Notes
- The critique agents run on Sonnet by default (cost-efficient, good enough for analysis). A `model` or `effort` in the arguments overrides this for all three agents; with no `effort` given, none is set.
- Each agent should read the relevant files, not just work from the plan text
- If all three agents approve with no concerns, say so — don't invent problems
- The goal is better decisions, not slower decisions
