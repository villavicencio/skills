# dv — v0.88.0

Minor release. An engineer who brings a stale PR up to date now resolves conflicts hunk by hunk
and checks, before the push, that the PR's own changes survived the merge.

Why: on 2026-12-01 the engineer updating skills PR 150 resolved 19 conflicts by taking the
default branch's side of each file whole. That dropped the PR's three wording edits in
`README.md`; MergeWren found it (finding 9dd4554#1), the edits were restored in 7327165, and it
cost a fix round. The rule and the check have one copy, in `dv:manager-mode`; `dv:director-mode`
points to it (David, 2026-12-04).

## Changed

- **`dv:manager-mode`, "Update a stale PR" bullet.** The engineer resolves conflicts hunk by
  hunk, takes the default branch's side only for version lines (in the dv plugin: `plugin.json`'s
  `version`, each skill's `metadata.version`, the version number in the `dv` row of `README.md`,
  the `VERSION` constant in the director-mode scripts, and the PR's release-notes file, which is
  renamed when the bump moves), and never takes a whole file from either side. Before the push it records `<old PR head>`, merges `origin/<default branch>`, and
  compares `git diff origin/<default branch>...<old PR head>` with
  `git diff origin/<default branch>...HEAD` using the two commands the bullet gives. It reports
  the result with each exception and why.
- **`dv:director-mode`, the "No session is live" item under the merge rules.** It points to that
  bullet for the conflict rule and the check, and has the engineer report the check's result to
  the Director. The rule is not restated there.
- **`README.md`, `plugin.json` and every skill's `metadata.version`**, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`, read `0.88.0`.

Not changed: the version-bump sentences, and the text of every other bullet and skill (their
version lines are the only change).

Numbering: 0.88.0 is the next minor after 0.87.0, the highest dv version on main; skills PR 175
changes only `tooling/` and takes no version.
