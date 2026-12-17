---
name: twitter
description: Fetch and summarize an X/Twitter post (and any long-form Article content) from a URL, using the public api.fxtwitter.com endpoint via curl and jq (no auth, API keys, or MCP). Use when the user shares an x.com or twitter.com status URL or asks to read, fetch, or summarize a tweet — WebFetch cannot access x.com, so this is the reliable path.
license: Apache-2.0
metadata:
  author: villavicencio
  version: "0.111.0"
---

# /twitter — Fetch X/Twitter Post and Replies

Fetch and summarize an X/Twitter post with replies. The post URL is the argument: `$ARGUMENTS`.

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

### Step 1 — Extract the tweet ID

Parse the tweet ID from the URL (`$ARGUMENTS`). It's the numeric string in the path:
- `https://x.com/user/status/1234567890` → `1234567890`
- `https://twitter.com/user/status/1234567890` → `1234567890`

Also extract the username from the URL.

### Step 2 — Fetch the post via fxtwitter API

```bash
curl -s "https://api.fxtwitter.com/<username>/status/<tweet_id>" \
  -H "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" \
  -H "Accept: application/json"
```

### Step 3 — Parse and present

Extract from the JSON response:
- **Tweet text**: `.tweet.text`
- **Author**: `.tweet.author.name` (`@.tweet.author.screen_name`)
- **Stats**: `.tweet.likes`, `.tweet.retweets`, `.tweet.replies`, `.tweet.views`
- **Article** (if present): `.tweet.article.content.blocks` — this contains long-form
  articles posted as Twitter Articles. Parse the blocks array for text content.
- **Media**: `.tweet.media` for any images/videos
- **Date**: `.tweet.created_at`

Present as:
1. **Author and stats** — who posted, engagement numbers
2. **Tweet text** — full content
3. **Article content** (if present) — formatted as markdown with headers
4. **Key takeaways** — summarize the actionable insights

### Step 4 — Fetch replies (if requested)

If the user asks for replies/comments, note that the fxtwitter API does not return
reply threads. Inform the user and suggest they paste key replies manually, or
try fetching the conversation via:

```bash
curl -s "https://api.fxtwitter.com/<username>/status/<tweet_id>" \
  -H "Accept: application/json" | jq '.tweet.replying_to_status'
```

## Notes
- fxtwitter API works without auth, API keys, or MCP servers
- Always use this for X/Twitter URLs — WebFetch cannot access x.com
- Supports Twitter Articles (long-form posts) via the `.article` field
- If the API returns an error, verify the tweet ID is correct and the post is public
