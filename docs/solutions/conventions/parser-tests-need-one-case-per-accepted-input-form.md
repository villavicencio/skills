---
title: A parser's test needs one explicit case per input form it accepts, each with its exact expected output
date: 2026-12-13
category: conventions
module: "parsers on a safety boundary (plugins/dv/scripts, tooling/evals)"
problem_type: convention
component: testing_framework
severity: medium
applies_when:
  - "Writing or changing a script that reads a free-text or semi-structured input and decides whether something is safe to delete, merge or skip"
  - "A parser accepts the same thing in more than one written form (a short name and a full name, with and without a trailing list, joined by different separators)"
  - "A test feeds every accepted form through one shared helper that asserts only the output's shape"
related_components: [tooling]
tags: [testing, parsers, input-forms, eval-fixtures, shared-test-helper, review-finding, standing-yes-pairs]
---

# A parser's test needs one explicit case per input form it accepts

## Context

`plugins/dv/scripts/standing_yes_pairs.py` pairs each loss on a closeout note's `Worktree:` line with a `Standing yes for` line. It prints `RESULT: all covered` (exit 0), `RESULT: uncovered: <losses>` (exit 1) or `RESULT: cannot run (<reason>)` (exit 2). On anything but all covered the Director leaves the worktree in place and tells the owner which check failed and why: the losses on the `UNCOVERED` lines, or the reason on the `cannot run` line (`plugins/dv/skills/director-mode/SKILL.md`, "End a finished worktree session", check 1 and its holding step). It was added in skills PR 169 (VIL-1419).

On the PR's first review round, MergeWren raised a medium finding on `bd44e8a` ([discussion 4795859004](https://github.com/villavicencio/skills/pull/169#discussion_r4795859004)): a note with more than 50 reflog-only commits writes the loss on the Worktree line as `reflog-only commits: 60 commit(s); list id 5f8cc1ecbd9a; the first 50: <list>`. Closeout tells the note writer to repeat the loss as the Worktree line names it. A `Standing yes for` line that did so got `RESULT: cannot run`, because pairing wanted `: ` right after the list id.

The test had a case for the over-50 form, and it passed. Its yes line named the loss short (`reflog-only commits: 60 commit(s); list id 5f8cc1ecbd9a`), which is one accepted form, not the full form the finding was about (the finding's own related line points at this fixture, `tooling/evals/test_standing_yes_pairs.py`, lines 276-279 as of `bd44e8a`; those line numbers are historical and have moved since). The test sent every accepted form through a helper, `expect_all_covered`, that checked only the output's shape: exit code 0, last line `RESULT: all covered`, one `COVERED` line per loss. The other accepted form was never fed in, so no case could fail on it.

The fix (31c0d9b, [reply 4795874019](https://github.com/villavicencio/skills/pull/169#discussion_r4795874019)) made the script accept the full form and added the missing case.

## Guidance

For each input form the parser accepts, write one case in the test that names the form, feeds exactly that form, and asserts the exact output, not just its shape. List the forms before writing the cases: ask what ways a real writer can write each part, then write one case per way.

For the over-50 reflog-only loss in `standing_yes_pairs.py` that is a case for each of these (the Worktree line is the same in all of them: `...; reflog-only commits: 60 commit(s); list id 5f8cc1ecbd9a; the first 50: <list>`):

A `COVERED` line is `COVERED <loss>: <the whole Standing yes line>`, so it differs between forms. With `<rest>` standing for the yes line's tail after its `: ` (here `"regenerable output" (memory x.md, 2026-11-21)`), and `<loss>` for `reflog-only commits: 60 commit(s); list id 5f8cc1ecbd9a`:

| Yes line starts | Output the script prints (reflog-only loss; the `.venv/` loss has its own `COVERED` line before it) |
| --- | --- |
| `Standing yes for <loss>: <rest>` (short) | `COVERED <loss>: Standing yes for <loss>: <rest>`, then `RESULT: all covered` |
| `Standing yes for <loss>; the first 50: <list>: <rest>` (full, as the Worktree line names it) | `COVERED <loss>: Standing yes for <loss>; the first 50: <list>: <rest>`, then `RESULT: all covered` |
| `Standing yes for <loss>; the first 50: 0000000 another commit: <rest>` (full, another list) | no `COVERED` line for the loss; the only output is `RESULT: cannot run (a Standing yes for line names no loss on the Worktree line word for word (line 6: Standing yes for reflog-only commits: 60 commit(s); list id 5f8cc1ecbd9a; the fi...))`, exit 2. The `...` is the script's own truncation of the line, and `line 6` is that yes line's place in the fixture's note (two header lines, the Worktree line, the `Not checked:` line, then the two yes lines) |

The third row matters as much as the first two. A form the parser must refuse needs its own case with its exact refusal text, or loosening the parser for the second row can quietly accept it.

What the fixture itself asserts is less than the table shows. For the first two rows, `expect_all_covered` in `tooling/evals/test_standing_yes_pairs.py` checks exit 0, a last line of `RESULT: all covered`, one `COVERED` line per loss, and that each `COVERED` line starts `COVERED <loss>: Standing yes for <loss>`. It does not compare the rest of the yes line. For the third row, `expect_cannot_run` checks exit 2, one stdout line that starts `RESULT: cannot run (` and ends `)`, that the line contains the reason prefix `a Standing yes for line names no loss on the Worktree line word for word (line `, and an empty stderr. It does not compare the line number or the truncated line text. A case that compared the complete output would be stricter than the fixture, and the guidance above asks for that stricter form.

The script also accepts a list written after the id (`...list id 5f8cc1ecbd9a: <list>`) when the Worktree line has it that way. That is another form and needs its own case.

## Why a shape-only helper hid it

The short and full forms differ only in the text after the list id. Before the fix, the short form returned `RESULT: all covered` and the full form returned `RESULT: cannot run (...)`. The test fed only the short form, so every assertion, however loose or strict, was about a form that worked. Sharing a helper is fine; the gap was a missing input, and a helper that checks only shape also lets a wrong result of the right shape through.

Check that each new case can fail: run it against the parser as it was before the fix. Here the pre-fix script printed `RESULT: cannot run (...)` on the full form, and the fixed script prints `RESULT: all covered`. A case that passes on both proves nothing.

The commits `bd44e8a` and `31c0d9b` are on skills PR 169's branch. PR 169 was squash-merged (`28b548d`), so a checkout of `main` does not have them, and `main` holds no version of the script from before the fix. GitHub keeps the PR's head at `refs/pull/169/head`; fetch it, and stop with a plain missing-source result if it or the commit is not there. The script lived at `plugins/dv/skills/director-mode/scripts/standing_yes_pairs.py` then (it is `plugins/dv/scripts/standing_yes_pairs.py` now). Run this from a disposable clone, with the closeout note saved to a file and its path as `$1` (the parser takes one note-file argument, not stdin). It writes the old script to a new `mktemp` file, never a fixed path, so it cannot truncate a file that was already there:

```bash
git fetch -q origin refs/pull/169/head || { echo "missing source: cannot fetch refs/pull/169/head"; exit 3; }
git cat-file -e 31c0d9b^{commit} 2>/dev/null || { echo "missing source: 31c0d9b is not in the fetched history"; exit 3; }
OLD=$(mktemp "${TMPDIR:-/tmp}/old_pairs.XXXXXX") || exit 3
git show 31c0d9b~1:plugins/dv/skills/director-mode/scripts/standing_yes_pairs.py > "$OLD" \
  || { rm -f "$OLD"; echo "missing source: the pre-fix script"; exit 3; }
python3 -I "$OLD" "$1" | tail -1
python3 -I plugins/dv/scripts/standing_yes_pairs.py "$1" | tail -1
rm -f "$OLD"
```

With the second row's note (the full form, `RESULT: all covered` today), the first command printed `RESULT: cannot run (a Standing yes for line names no loss on the Worktree line word for word (line 6: Standing yes for reflog-only commits: 60 commit(s); list id 5f8cc1ecbd9a; the fi...))` and the second printed `RESULT: all covered` (run from a fresh single-branch clone of `main` on 2026-12-14, VIL-1669). With the remote unreachable, the fetch line stopped it with `missing source: cannot fetch refs/pull/169/head` and exit 3. For a different parser, name its pre-fix source the same way: the commit, where to fetch it from, and what to print when it is missing.

## When this applies

Any parser that sits on a safety boundary and reads text people or agents write: closeout notes, handoffs, review summaries, settings. Related: [verification requires real execution](verification-requires-real-execution.md) (a green check proves shape, not behavior). Also VIL-1327 (briefs name the inputs to enumerate) and VIL-1380 (AGENTS.md rules on parser exceptions and CI's Python).
