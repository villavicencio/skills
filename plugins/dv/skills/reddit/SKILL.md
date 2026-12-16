---
name: reddit
description: Fetch and summarize a Reddit post with all its comments from a URL, using the public Reddit .json API via curl and jq (no auth, API keys, or MCP). Use when the user shares a Reddit URL or asks to read, fetch, or summarize a Reddit thread — WebFetch cannot access reddit.com, so this is the reliable path.
license: Apache-2.0
metadata:
  author: villavicencio
  version: "0.110.0"
---

# /reddit — Fetch Reddit Post and Comments

Fetch and summarize a Reddit post with all comments. The post URL is the argument: `$ARGUMENTS`.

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

### Step 1 — Resolve the URL

Start from the argument, and resolve short links (those containing `/s/`) by following
the redirect to their canonical form:

```bash
URL="$ARGUMENTS"
if [[ "$URL" == *"/s/"* ]]; then
  URL=$(curl -sI "$URL" -L -o /dev/null -w '%{url_effective}')
fi
echo "$URL"
```

### Step 2 — Fetch the post and comments

Append `.json` to the canonical URL and fetch:

```bash
curl -s "${URL}.json?limit=100&depth=5" \
  -H "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" \
  -H "Accept: application/json"
```

### Step 3 — Parse and present

Extract from the JSON:
- **Post**: `data[0].data.children[0].data.selftext` for body, `.title` for title, `.score` for votes
- **Comments**: `data[1].data.children` — recurse `.replies.data.children` for nested replies

Use `jq` to extract. Present as:

1. **Post title and body** — full content, formatted as markdown
2. **Top comments** — sorted by score, include author and score
3. **Key takeaways** — summarize the actionable insights at the end

## Notes
- This works without auth, API keys, or MCP servers
- Always use this approach for Reddit URLs — WebFetch cannot access Reddit
- If the URL returns an error, check that `.json` was appended correctly
