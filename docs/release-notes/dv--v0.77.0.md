# dv — v0.77.0

Minor release. `dv-latest-check` has two new results that let a session on an older dv go on up
to its next seam instead of holding at once: `patch-behind`, when only patch releases are newer,
and `own-release`, when the newer release came from the session's own PR, named with the new
`--pr <N>` argument. The shared first step of all sixteen skills says what each allows and who
may pass `--pr`; `dv:director-mode`'s merge step passes it after a merge, and both modes' rerun
lines hold at the seam where the first step says to reload. A minor or major release from
another PR, or a check that can't run, still holds every dv-dependent action as before. The
`VERSION` in `owner_start_check.py`, `head_request_check.py` and `head_wait.py` moves to `0.77.0`
with the suite.

Why: every dv release held every session that had loaded an older copy, whatever the release
was. On 2026-11-28 one worktree session hit five releases in a day, each a 10 to 25 minute hold,
and four Manager sessions in a row stopped on releases that changed nothing they used. On
2026-12-03 the Director that merged a PR was held by that PR's own release, including the
cleanup of the PR it had just merged, and on 2026-12-02 a held session could not run
`dv:handoff` or `dv:closeout` to save what only it knew. VIL-1334.

## Changed

- **`plugins/dv/scripts/dv_latest_check.py`.** Usage is now
  `dv_latest_check.py <skill base directory> [--pr <number>]`. When the loaded version is behind
  the latest stable release and is itself among the stable releases read:
  - **`own-release`, exit 4**, with `--pr <N>`, when no release lies between the loaded version
    and the latest, PR N in villavicencio/skills is merged, the latest release's tag is a plain
    tag on that PR's merge commit, and dv's version in `plugins/dv/.claude-plugin/plugin.json`
    at that commit's first parent (main just before the merge) is the loaded version. It reads
    `gh pr view <N> --json number,state,mergeCommit`, the tag
    (`gh api repos/villavicencio/skills/git/ref/tags/<tag>`), the merge commit
    (`.../commits/<sha>`) and plugin.json at its first parent (`.../contents/...?ref=<sha>`),
    and names the release, the PR and the commit.
  - **`patch-behind`, exit 3**, when the latest release has the loaded version's major and minor
    and a higher patch. It names the loaded, latest and installed versions.
  - **`stale`, exit 1**, otherwise, as before. With `--pr`, it adds why the release is not that
    PR's own (another commit, a release between, another version just before the merge, a read
    that failed); for a loaded version that is not among the releases read, it says so.
  Every read for `own-release` that fails or doesn't match falls back to `stale`, or
  `patch-behind` for a patch release. A malformed `--pr` or argument list is `not verified`
  (exit 2). `--pr` is read only when the loaded version is behind, so `current` and every
  `not verified` case are unchanged. A PR number is read up to 10 digits and each version part
  up to 9, so no input reaches Python's 4300-digit integer limit: a longer `--pr` is
  `not verified`, a dv tag with a longer part is ignored, and a base path with one is
  `not verified`.
- **All sixteen skills, "First step: dv-latest-check".** After its own villavicencio/skills PR
  merged (one the session merged, at the head it checked, or, in a Manager session, its own PR),
  the session adds `--pr <its number>`. On `patch-behind` or `own-release` the session goes on up
  to its next seam (`dv:handoff`, `dv:closeout`, a merge, or the end of the ticket); on
  `own-release` the Manager whose PR it is goes on until its `dv:closeout` completes. There it
  holds dv-dependent actions until a fresh session loads the new dv: `dv:handoff` and
  `dv:closeout` run to completion on the loaded copy first, and a merge waits for the reload.
  `stale` (any other newer release, such as a minor or major one from another merge) and
  `not verified` hold as before.
- **`dv:director-mode`, "Merge and clean up".** After a merge the Director adds `--pr <N>` to its
  later dv-latest-check runs until its next seam; that PR's cleanup is part of the merge, not a
  new seam.
- **`dv:director-mode`, "What you do", and `dv:manager-mode`, the rerun bullet.** A rerun holds
  the action on `stale` or `not verified` as before, and also on `patch-behind` or `own-release`
  at the seam where the first step says to reload.
- **`AGENTS.md`, "Releases publish themselves".** A fix to a guard on a safety boundary (deletes,
  secrets, closeout, cleanup and removal checks) bumps the minor version, never the patch, since
  a `patch-behind` session goes on past a patch release.
- **`README.md` and the plugin description** name the new results; dv's version reads `0.77.0`.
- **`tooling/evals/test_dv_latest_check.py`.** The stand-in `gh` answers `gh pr view` and the tag,
  commit and plugin.json reads. New cases: patch releases (one or several, both clients, a
  development copy); a minor, a major, and a major with the same minor still `stale`;
  `own-release` in the merging session's and the Manager's situations and from a development
  copy; a release from another merge `stale` (or `patch-behind` for a patch); a loaded version
  never released; each fail-closed read; malformed arguments; and checks that the shared first
  step names every result, `--pr` and the Manager's closeout limit, and that both modes' rerun
  lines hold at the reload seam.

Known limits: the check can't tell which session merged a PR or owns it; who may pass `--pr` is
the first step's rule, not something the script verifies. `own-release` lets the session finish
on its loaded copy even when its own PR changed the guard it then runs (the Manager's
`dv:closeout`, the Director's cleanup of that PR), as decided for this ticket. A release tag that
is annotated rather than plain gives `stale` (the release workflow's own tags are plain). The
release list is the newest 100 stable releases; a loaded version older than that gets `stale`.

Numbering: 0.77.0 is the next minor after 0.76.0, the highest dv version on main.
