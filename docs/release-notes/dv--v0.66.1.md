# dv — v0.66.1

Patch release. `dv:closeout`'s Step 1 now takes the default branch from origin itself, in one
answer to `git ls-remote --symref origin HEAD`, and fails closed when that answer can't be read,
names no single branch, or differs from the local guess (the local `origin/HEAD`, else a local
`main`, else a local `master`). Each of those adds a line under "Checks that did not run", so the
verdict is `not confirmed safe`. `dv:director-mode`'s closeout recheck runs closeout's Step 1
block, so it gets the same behaviour with no edit of its own. Only `dv:closeout` changes. The
other fifteen skills have no behaviour changes; their version moves to `0.66.1` only because the
suite is released as one plugin (and the `VERSION` in `head_wait.py` and `head_request_check.py`
with it).

Numbering: 0.66.1 follows 0.66.0 (skills PR 147), the highest dv version on main when main was
merged into this branch (the branch was cut at 0.65.0, skills PR 146).

Why: Step 1 took the default branch from the local `origin/HEAD`, else a local `main` or
`master`. A fetch need not update `origin/HEAD`, so after origin made another branch its default,
Step 1 still compared against the old one. Step 2 could then call the ticket's work merged while
origin's current default lacks it, and the Director's recheck, which reruns Step 1, could remove a
worktree that is not safe to delete. MergeWren raised it on PR 143 (finding `b764e20#1`). VIL-1302.

## Changed

- **`dv:closeout`, Step 1.**
  - The default branch is the one origin names in its answer to `git ls-remote --symref origin
    HEAD`, read with the `awk` program of Step 4's `dv_inherited_handoff` (dv 0.63.1, PR 143),
    word for word. `dv_inherited_handoff` itself is unchanged.
  - The local guess is now only a cross-check. Four new lines can appear under "Checks that did
    not run":
    - `origin's default branch is unknown (there is no origin): …`, when there is no remote named
      `origin` (Step 1 does not ask git to read `origin` as a path).
    - `asking origin for its default branch failed (git ls-remote --symref origin HEAD): …`.
    - `origin's answer does not name one default branch with one tip (git ls-remote --symref
      origin HEAD): …`, for a detached `HEAD` on origin, a `HEAD` that names a tag, or a `HEAD`
      that names a branch origin does not have (the answer then has no `HEAD` line).
    - `origin names <branch> as its default branch, but the local guess, from <where>, is
      <guess>: compared against <branch> (git remote set-head origin --auto brings the local
      origin/HEAD up to date)`, where `<where>` is the local `origin/HEAD`, or a local branch when
      there is no `origin/HEAD` here.
  - When origin's answer can't be used, Step 1's comparisons fall back to the local guess, so the
    reply still lists the commits that are not on it, and each of the first three lines says it
    did (or, with no local guess, that there is none to compare against, beside the existing `no
    default branch found` line). When the guess differs, the comparisons use origin's branch.
  - With no local guess at all (no `origin/HEAD` here and no local `main` or `master`), origin's
    answer stands alone and nothing is listed for it. Before, Step 1 found no default branch, and
    the verdict was `not confirmed safe`.
  - The `default branch:` line also shows what origin names and the local guess:
    `default branch: trunk (origin names: trunk; local guess: main); comparing against: origin/trunk`.
- **`dv:closeout`, "An inherited `HANDOFF.md`".** The paragraph on Step 2's merged check no longer
  says the gap is open. It says where Step 1 takes the default branch from, which failures it
  lists, and that Step 4 then does not run.
- **`dv:director-mode`.** No edit beyond the version. "The closeout recheck" runs closeout's Step 1 block in a
  subshell and holds no copy of its default-branch lines.
- **Tests.** New `tooling/evals/test_closeout_step1_default.py` runs the shipped Step 1 block under
  bash and zsh against a scratch origin, main checkout and linked worktree whose ticket work is
  squash-merged into `main`, with a `gh` stand-in that reports that merged PR, in 13 states. Each
  state also runs the Director's recheck (the block in a subshell started from the main checkout).
  It decides each verdict by Step 2's rules for the sections Step 1 prints.
  - Agree (origin and the local `origin/HEAD` both name `main`, or no `origin/HEAD` and a local
    `main`), and no local guess at all: every check ran, and the verdict is `safe to delete`.
  - The ticket's case: origin makes `trunk` its default, a branch that keeps the same `HANDOFF.md`
    but lacks the ticket's merge, while the local `origin/HEAD` still names `main`. Step 1 names
    `trunk`, lists the ticket's commit as not on `origin/trunk`, and lists the disagreement as the
    only check that did not run, so the verdict is `not confirmed safe` and the recheck keeps the
    worktree. The Director's handoff check passes on `trunk` in that state, so Step 1 is the check
    that keeps it.
  - The same switch with no `origin/HEAD` here, and a local `origin/HEAD` naming another branch:
    the disagreement is listed alone.
  - An unreachable origin, a `git ls-remote --symref` that fails on its own (its line is then the
    only one listed), the same with no local guess (its line says there is none to compare
    against, beside `no default branch found`), no remote named `origin`, and on origin a detached
    `HEAD`, a `HEAD` naming a tag and a `HEAD` naming a branch origin does not have: each line is
    listed.
  - Step 1's `awk` program is the same text as `dv_inherited_handoff`'s in both Step 4 blocks, so
    the two parses cannot drift apart.
  - Git 2.48 and later make a missing `origin/HEAD` on fetch (`remote.origin.followRemoteHEAD`
    defaults to `create`), so the states that need none set it to `never`, and the test checks that
    Step 1's own fetch made none.

## Known limits

- Step 1 compares against `origin/<name>` when that remote-tracking ref exists and against the
  local branch of that name otherwise, as before. It does not check that `origin/<name>` is at the
  tip origin's answer gives: a fetch refspec that leaves that branch out keeps it stale (a failed
  fetch is already listed), and so does origin moving that branch, or making another branch its
  default, between Step 1's fetch and its `git ls-remote --symref` (a branch never fetched here
  fails closed: `git rev-list` fails and is listed).
- Step 1 and Step 4's `dv_inherited_handoff` each ask origin on their own. If origin makes another
  branch its default between the two reads, they can name different branches.
- `dv:handoff` still takes the default branch from the local guess before it commits
  `HANDOFF.md`; VIL-1313 tracks it.
- Not live-checked in a headless Claude Code session.

## Checked

- `python3 tooling/evals/test_closeout_step1_default.py`: OK (bash, zsh). With Step 1's three old
  default-branch lines put back in this branch's `SKILL.md`, it fails 67 checks; pointed at main's
  `SKILL.md` (`2469323`), it fails the same 67. Among them, in the ticket's case, closeout's
  verdict and the recheck's are `safe to delete`.
- `python3 tooling/evals/test_closeout_build_output.py`, `test_closeout_inherited_handoff.py` and
  `test_closeout_step4_archive.py`: OK.
- Every other `tooling/evals/test_*.py`, `tooling/test_release_plugins.py`,
  `python3 tooling/check_skill_placeholders.py`, `agentskills validate` on every skill and both
  version-parity checks at `0.66.1`: OK. `python3 tooling/release_plugins.py --dry-run` would
  publish `dv--v0.66.1`.
