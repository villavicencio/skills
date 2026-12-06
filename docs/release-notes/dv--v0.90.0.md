# dv — v0.90.0

**dv PRs carry a release-notes fragment instead of a version bump (VIL-1463).** A PR that changes
`plugins/dv/` changes no version. It adds `docs/release-notes/unreleased/<VIL-N>.md`, whose first
line is `bump: patch`, `bump: minor` or `bump: major` and whose other lines are its notes. The
Director makes the release: `python3 tooling/release_plugins.py prepare` turns the fragments into
one release PR that sets the version, MergeWren reviews it, and merging it publishes the release.

Why: every dv PR bumped the version, so each merge made every other open dv PR merge main in, bump
again and pass another MergeWren round, and published a release that held other sessions as stale.
Now a feature merge changes no version, so it publishes nothing once the current version has its
release, and open PRs no longer compete for the next version.

- **`dv:manager-mode`, "Update a stale PR" bullet.** In the skills repo the engineer no longer
  bumps the version or renames a `dv--v<version>.md` notes file; the PR's fragment keeps its path
  and is compared like any other file. On a version line it still takes the default branch's
  number, and in another repo whose PRs each raise the version it still raises it above that. A
  stale release PR (`release/dv-v<version>`) is not merged up; the Director replaces it. The
  hunk-by-hunk rule, the before-and-after diff comparison and the MergeWren wait are unchanged.
- **`dv:director-mode`.** Its stale-PR update raises no version in the skills repo, and a stale
  release PR is replaced rather than updated. A new "Release dv" step under the merge rules:
  whenever main holds a fragment and no other dv PR is open, or when David asks, the Director runs
  `prepare`; before merging the release PR it runs `prepare --replace-release-pr` if anything
  merged since; after merging, it runs dv-latest-check with `--pr <release PR>`.
- **`plugin.json`.** `version` moved from beside `description` to after `author`, so a PR that
  edits the description no longer touches the line next to the version.
- **Outside the plugin.** A new `release-notes-gate` workflow runs `release_plugins.py pr-check`
  on each PR into main, which fails a PR that changes `plugins/dv/` without adding or changing a
  fragment, any PR with a fragment that does not parse, a PR other than a release PR that deletes
  a fragment or changes a version, and a release PR whose changes are not exactly what `prepare`
  would write from its merge base, that leaves a version place main has gained since at the old
  version, or that would leave a fragment. It runs on
  `pull_request_target` (opened, synchronize, reopened and edited, each run judging main as of its
  event), from the default branch's
  copy of the workflow and the script, with a read-only token, and reads the PR's head only as
  git objects, so a PR's edits to the gate take effect only once it merges. It is not yet a
  required status check. AGENTS.md and README.md list every file a release changes; they and the
  workflows' headers describe the new flow.

Not changed: dv-latest-check, and the text of every other skill.

Numbering: 0.90.0 is the next minor after 0.89.0, the higher of main's plugin.json version and the highest dv release or tag.
