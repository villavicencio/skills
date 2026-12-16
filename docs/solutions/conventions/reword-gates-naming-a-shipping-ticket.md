---
title: Reword every gate that names a shipping ticket in the PR that ships it
date: 2026-12-16
category: conventions
module: skills text and docs (plugins/dv/skills, AGENTS.md, README.md)
problem_type: convention
applies_when:
  - "Opening or updating a PR whose ticket closes or fulfills another ticket's gate text"
  - "A ticket names a gate like 'until <ticket> ships' or 'until <ticket> lands'"
tags: [tickets, gates, release-notes, search, wording, pr-body]
---

# Reword every gate that names a shipping ticket in the PR that ships it

When a PR ships a ticket that a gate names, reword every such gate in the same
PR. A gate is any tracked text that holds behavior back until that ticket
ships or lands: skill instructions and references, `AGENTS.md` and `README.md`
lines, script docstrings and printed messages. After the ticket's PR merges,
the condition is false or the sentence reads as if the behavior is already on.

Reword only the text the shipping change actually makes false or turns on.
Leave explicit activation gates that still wait on a separate release or
approval, existing approvals (including lines that carry David's word-for-word
yes), and historical release notes unchanged.

## Search the PR head

Run the search on tracked text at the PR's head commit (what will land), not
from memory or only on the base branch. Search all tracked files, including
scripts, not only `SKILL.md` files.

By the ticket's id (the boundary avoids matching a longer id):

```sh
git grep -n -E 'VIL-<N>([^0-9]|$)' <pr-head> -- . ':(exclude)docs/release-notes/*'
```

By the gate's actual wording. Start from the exact phrase and also search a
shorter distinctive fragment, because copies differ in the words around it
(some say "his answers are advisory", some say "advisory until ... ships",
and a script can carry the same phrase):

```sh
git grep -n -E '<the exact phrase>|<a shorter distinctive fragment>' \
  <pr-head> -- . ':(exclude)docs/release-notes/*'
```

For a generic sweep of the usual wording:

```sh
git grep -n -E 'until .*(ships|lands)' <pr-head> -- . \
  ':(exclude)docs/release-notes/*'
```

Run the searches without the exclusion too, and classify every hit by reading
its context:

- a live gate: the text waits on this ticket; reword it in this PR;
- a historical note under `docs/release-notes/`: leave it unchanged;
- a documentation example that quotes the wording (this entry included), or
  an unrelated phrase such as a test comment: leave it unchanged;
- an explicit activation gate or approval that this PR does not satisfy:
  leave it unchanged.

Do not broaden the rewrite: change only the gate wording needed for this
ticket. Scan again at the new head after editing.

## Observation: VIL-1193 and VIL-1569

VIL-1569's PR #224 (squash commit `fb280ff`, 2026-12-11) shipped VIL-1193 and
reworded the live gates in six files: the `dv:director-mode`,
`dv:manager-mode`, `dv:groom` and `dv:closeout` skills, `AGENTS.md`'s `Head:`
line, and `README.md`'s dv rows. At the ticket's base `3d9c2a6`:

- `git grep -l -E 'VIL-1193([^0-9]|$)' 3d9c2a6 -- .` matched 12 files: those
  six plus six historical release notes.
- `git grep -l -E 'advisory until verified Head decision delivery ships|answers are advisory|answers advisory' 3d9c2a6 -- .`
  matched 8 files: the same six live files plus `dv--v0.39.0.md` and
  `dv--v0.56.0.md`.
- The shorter fragment `verified Head decision delivery` also matched
  `plugins/dv/skills/director-mode/scripts/transfer_authority.py`. Its
  `REASON` text said transfers of merge custody were disabled until that
  delivery ships, which would have read as switching transfers on once VIL-1193
  merged. PR #224 reworded it too, and left the historical release notes
  untouched.

At `main` commit `a3dcaf3` (2026-12-16), those searches with
`:(exclude)docs/release-notes/*` return exit 1 and no matches. Including
history, the ticket-id search matches six historical release notes, and the
wording search matches three (`dv--v0.39.0.md`, `dv--v0.56.0.md`,
`dv--v0.101.0.md`). The generic `until .*(ships|lands)` search excluding
history matches only two comments in `tooling/evals/test_head_wait.py`, which
are not gates. This entry quotes both the ticket id and the wording, so at its
own PR head it appears in the results as documentation, not a gate.
