#!/usr/bin/env python3
"""Publish a GitHub release for each plugin whose version has none yet.

`.github/workflows/release.yml` runs this after `validate` passes on a push to
`main` (VIL-809), checked out at that push's commit, which it passes in as
RELEASE_SHA. For each `plugins/<dir>/.claude-plugin/plugin.json` it checks whether a GitHub
release exists for the tag `<name>--v<version>`. If none does, it publishes one
with

    gh release create <tag> --title "<name> v<version>" \\
        --notes-file docs/release-notes/<tag>.md --latest=<true|false> \\
        (--target <sha> | --verify-tag)

and then starts `validate` on the tag with `gh workflow run validate.yml --ref
<tag>`, because a tag made with the workflow's GITHUB_TOKEN does not start other
workflows on its own (`workflow_dispatch` is the exception).

Rules:

- A version that already has a published release: nothing happens.
- A tag with no release: the release is published on the existing tag
  (`--verify-tag`, no `--target`), so the tag stays where it is.
- No tag and no release: the tag is created at the checked-out commit
  (`--target <sha>`).
- A version lower than the plugin's highest release, with no tag of its own,
  is refused, wherever its commit sits on main (a revert of plugin.json, or two
  merges whose `validate` runs finished out of order so the newer version
  released first). The error prints the one-line `gh release create ...
  --latest=false` command to release it by hand at its commit.
- A later run releases only the version in its own checkout's plugin.json, so
  a version that a later push replaces before a commit carrying it passes
  `validate` gets no automatic release.
- All checks run before anything is created. A plugin directory without a
  readable plugin.json, a missing or empty notes file, a draft release on the
  tag, a malformed name or version, or an untagged lower version (above) all
  exit 1, naming the problem, with nothing tagged or released.
- "Latest" goes only to a version higher than every release the plugin already
  has, so it ends on the plugin's highest version. GitHub keeps one Latest per
  repo, so with several plugins it ends on the last plugin to publish a new
  high; this repo has one plugin (`dv`).
- If starting `validate` fails after a release is published, the run still
  publishes the other due releases, then exits 1 naming the command to run by
  hand (a re-run won't retry it: the release exists by then).

`--dry-run` makes the same checks (it reads releases and tags from GitHub) and
prints what it would publish; it creates nothing. Publishing for real only
runs inside GitHub Actions on `refs/heads/main` with RELEASE_SHA set, so a local
run cannot tag a branch.

The repository (`--repo`, else GITHUB_REPOSITORY, else the gh default) must pass the
same OWNER/NAME check as `prepare`'s (below), and one that fails is reported without
being echoed. Every message it prints that holds text from git, gh or the environment
has the `user:password@` of any URL in it masked.

Stdlib only; needs `git` and an authenticated `gh` (GH_TOKEN in Actions).

    python3 tooling/release_plugins.py [--dry-run] [--repo OWNER/NAME] [--root DIR]

`prepare` (VIL-1462) makes the release PR for dv. Feature PRs carry a fragment,
`docs/release-notes/unreleased/<name>.md`, whose first line is `bump: patch`,
`bump: minor` or `bump: major` and whose remaining lines are the notes text.
`prepare` reads every fragment, takes the higher of the checkout's plugin.json
version (main's in a real run, which needs HEAD at main) and dv's highest release
(published or draft) or `dv--v*` git tag on GitHub in `--repo` as the base, raises it by the
largest bump, writes the new version to every place a bump changes (plugin.json,
each skill's `metadata.version`, the `VERSION` of each director-mode
script in DIRECTOR_SCRIPTS, the dv row of README.md's plugin table), joins the fragments
into `docs/release-notes/dv--v<next>.md`, deletes them, commits that on the branch
`release/dv-v<next>`, pushes it to GitHub and opens the PR with `gh pr create`. The
commit message and the PR body name main's commit, the one the checks found HEAD at (a real
run refuses, changing nothing, if HEAD moved after the checks and before its first change).
Because a tag with no release raises the base too, `dv--v<next>` is above every
`dv--v<MAJOR.MINOR.PATCH>` tag GitHub listed at the check, so at that point no `dv--v<next>`
tag exists for the publisher to find (`--verify-tag`) and publish on an older commit.

Where it goes. `--repo OWNER/NAME` (default: GITHUB_REPOSITORY, else the gh default) names
the repository, and the owner and the name are checked against GitHub's allowed characters
before any git or gh command uses them. Every network git call goes to
`https://github.com/OWNER/NAME.git`,
built from that pair: the `git ls-remote` reads (the `dv--v*` tags; main's tip; whether the
branch name is taken; with `--replace-release-pr`, where the open release PR's branch is) and
the pushes, each one explicit refspec (the new `release/dv-v<next>`; with
`--replace-release-pr`, first the delete of the old release branch). prepare gives the
release branch no upstream: it is made with `git switch --no-track -c` (so a
`branch.autoSetupMerge` setting gives it none) and pushed without `-u`, because it is pushed
once and then changes only through its PR (merged, or closed by a later
`--replace-release-pr`), so nothing ever pulls into it or pushes it again. Settings left by an
earlier local branch of that name (`branch.<name>.remote` and `.merge` with no branch) would
still apply to it; prepare removes those only for the branch `--replace-release-pr` deletes.
`prepare`
never names or reads origin or any remote's configured URLs itself, so origin can be
anything, including a URL that holds a credential. The one exception is the default
repository (no `--repo` and no GITHUB_REPOSITORY): `gh repo view` runs in the checkout and
reads its remotes to find it, and the name it returns is checked like any other. git would
still rewrite `https://github.com/OWNER/NAME.git` under a `url.<base>.insteadOf` setting
(and the push under a `url.<base>.pushInsteadOf` one) whose value is a prefix of it, so
`prepare` refuses, in a real
run and in `--dry-run`, before any network git call, while such a setting from any scope
applies to it, whatever it rewrites to (another host, a local path, the same repository over
SSH). Its message names only the kind of setting and a read-only `git config` command that
lists them, never the key or the value: the `<base>` of the key is where a token can sit. A
real run checks again just before `--replace-release-pr` closes a PR, and on the new branch
just before the push. The GitHub reads, `gh pr close` and `gh pr create` use `--repo`.

`gh pr create --repo OWNER/NAME --head <branch>` reads the checkout's remotes, origin
included, but they decide neither the repository the PR opens in nor its head. In gh
2.102.0's `pkg/cmd/pr/create/create.go`, `NewCreateContext` reads the remotes (`getRemotes`,
which ignores a failed read when `--repo` is given) and hands `--repo` to
`ResolveRemotesToRepos` (`context/context.go`); `ResolvedRemotes.BaseRepo` returns that
override before it looks at any remote. A `--head` without `owner:` then gives
`skipPushRefs`: no push, and the PR's head is `<branch>` in that same repository
(`submitPR` sends the branch name alone). The remotes only name `BaseTrackingBranch`
(`<remote>/main` when a remote points at the base repository, else `main`), which only
`--fill` reads to list the commits. Checked by reading that source at the v2.102.0 tag, and
in part by an offline run of gh 2.102.0 in a throwaway clone whose origin named another
repository (a fake token, every request sent to a dead local proxy, outbound network
blocked): gh ran `git remote -v` and `git config --get-regexp ^remote\\..*\\.gh-resolved$`,
and its first request asked for the `--repo` repository, not origin's; it stopped there.

What it prints. Apart from the text of a failed git or gh command or of an OSError, nothing
it prints comes from git or gh config or an environment variable except the checked
OWNER/NAME; a repository name that fails the check is reported without being echoed. The
text of a failed git or gh command, or of an OSError, is printed with the `user:password@`
of any URL in it masked (its host and path stay).

Preflight, before the first write. It refuses, changing nothing, when: a git URL
rewrite setting applies to the GitHub URL, GIT_CONFIG is set so that `git config`
cannot show them, or they cannot be read (checked first, before any network git call); a symlink
sits on any input it reads or acts on (checked next, before any file is opened, and
a directory is listed only when it and its parents are not symlinks: every entry
under plugins/ and its manifest, dv's skills, the DIRECTOR_SCRIPTS scripts, README.md, the
release-notes directory, the fragments); a fragment is bad or none
exists; a PR from a `release/dv-v*` branch is open in `--repo` (with
`--replace-release-pr`, when two or more are open, or the one open is not one it replaces,
below); a version place does
not read the current version exactly once; or the notes file already exists. A real
run also refuses when the working tree is not clean, HEAD is not main on GitHub in
`--repo`, `release/dv-v<next>` already exists locally or on GitHub in `--repo` (unless it is
the branch `--replace-release-pr` deletes), a file it
would write is ignored by git and not tracked, a fragment it would delete is not
tracked (`git add` could not stage either, so a delete would lose the only copy), or
`--replace-release-pr` could not delete the local branch (below);
`--dry-run` prints those as notes instead.

Replacing a stale release PR (VIL-1470). Code that merges to main after a release PR opens is
not in that PR's notes. `prepare` with `--replace-release-pr` closes the open release PR,
deletes its branch on GitHub and locally, and then makes the new release PR as above. It
replaces one PR only: one whose head is in `--repo` itself (a PR from a fork can carry a
`release/dv-v*` head name, and that name in `--repo` is another branch), is named
`release/dv-v<version>` and has a head SHA GitHub gave. It
refuses, changing nothing, when two or more release PRs are open, when the one open is not
such a PR, when that PR's branch on GitHub is not at the PR's head commit, and in a real run
when a local branch of that name is at another commit, is checked out in a worktree, or is
named by a rebase or bisect in progress. These checks and the preflight checks above all run
before it closes anything.
Then, in order: `gh pr close` (without `--delete-branch`, whose deletes are not tied to a
commit); the GitHub branch's delete, a push with `--force-with-lease` at the PR's head commit,
so it fails if the branch moved; the local branch's delete with `git update-ref -d` at that
commit, after checking the worktrees again, and its `branch.<name>` settings, as
`git branch -d` removes them (with no local branch, any settings left are removed on their own,
so the new branch takes over no old upstream). With no release PR open it
closes and deletes nothing, says so, and runs as `prepare` does without the flag. If a step
fails, it stops there, before any new branch, and prints what it closed and deleted and what
it did not, with no command.

A few checks run later. Before its first change a real run compares HEAD with the commit the
checks saw; `--replace-release-pr` checks the URL rewrite settings again just before it closes
the PR, and reads the local branch and the worktrees again just before it deletes the local
branch (above); before it commits, it compares the staged diff (renames off) with the planned
files; and before it pushes, it checks the URL rewrite settings again.

Where the checkout ends. The checks let a real run start on a branch or on a detached HEAD at
main's commit on GitHub (a HEAD on a ref outside refs/heads/ fails them). Before its first
change it records which; it then makes `release/dv-v<next>` (above). When the run ends, after
the PR opens or after a step fails, it switches back with
`git switch --no-guess --no-overwrite-ignore --end-of-options <branch>` (for a detached start,
`git switch --detach --no-overwrite-ignore <commit>`), but only when the switch can neither
carry over nor lose a change: no release change is left uncommitted (the commit is made, or
making the branch failed before any write), HEAD is on the release branch, and
`git status --porcelain --untracked-files=normal` lists nothing. Before the commit the release
changes sit uncommitted on a branch still at the start commit, where a switch would carry them
over, so a failure there leaves the checkout on the release branch. `--no-guess`: if the start
branch is gone, git makes no new one from a remote-tracking branch of that name;
`--no-overwrite-ignore`: git refuses rather than overwrite an ignored file, which
`git status` does not list; `--end-of-options`: a name that starts with `-` is read as a name.
The switch back never uses `--force`, `--discard-changes` or `--merge`, and prepare never
resets, stashes or cleans the checkout. Where the checkout ends is read from git before and
after the switch, not assumed (a failing post-checkout hook fails `git switch` after HEAD has
moved), and printed: on standard output when the PR opened and the checkout is back where it
started with no error from the switch (exit 0), else on standard error with the reason (exit
1, also when the PR opened, and also when a switch git reported as failed still moved HEAD
back).

When a step fails, prepare prints the error, then one line of facts for the last step the run
finished, with no command that changes the checkout, ending with where the checkout is:
making the branch failed (whether the branch exists, read from git, since a failing hook can
fail `git switch -c` after it is made; no file written, no release commit made or pushed); a
write or
delete failed (a full disk, say: the branch, the commit it started from and the planned files,
no release commit made or pushed); `git add`, the staged-diff check or the commit failed
(every planned file written or deleted, no release commit made or pushed); the URL rewrite
check before the push or the push failed (the release commit is on the local branch, no PR
opened); `gh pr create` failed or could not start (the branch is on GitHub, and gh reported
no PR; the line gives the `gh pr create` command that opens the PR if none is open, which
changes GitHub, not the checkout); printing
failed after the PR opened (a closed standard output, say: the PR is open). A failure before
the first change prints `prepare changed nothing.`

`--dry-run` prints the version and the files it would change, and with `--replace-release-pr`
what it would close and delete, and changes nothing. Run it from a checkout of `--repo`'s main:

    python3 tooling/release_plugins.py prepare [--dry-run] [--replace-release-pr] \\
        [--repo OWNER/NAME] [--root DIR]

`pr-check` (VIL-1463) is the release-notes gate: a dv PR carries a fragment and changes no
version; only the release PR `prepare` makes sets a version.
`.github/workflows/release-notes-gate.yml` runs it on `pull_request_target`, for which GitHub takes
the workflow file and the checkout from the default branch, whatever the PR changes and whatever
its base branch is ("Events that trigger workflows" on docs.github.com, and GitHub's changelog of
2025-11-07 for the base branch, from 2025-12-08). So this file runs as the default branch has it,
and a PR that edits it, or the workflow, changes the gate only once it merges. The job's token
can only read the repository contents (for a release PR pr-check lists the published releases
with it, through `gh`), and the job gets no secret.

The PR's head is data. pr-check fetches the event's head commit (PR_HEAD_SHA) by SHA from
`https://github.com/OWNER/NAME.git` into `refs/pr-check/head`, objects only, with nothing checked
out, and reads it with `git merge-base`, `git diff --raw --no-textconv --no-ext-diff`,
`git cat-file blob` and `git ls-tree`, which run no text conversion or external diff driver the
PR's `.gitattributes` could name; it runs no file from the PR. It compares the head with its one
merge base with GITHUB_SHA, the default branch commit the job runs from (the checkout must be at
it): what the PR itself changes, as GitHub's "Files changed" shows it. It does not read GitHub's
test merge commit (`refs/pull/<N>/merge`, or the event's `merge_commit_sha`), which a
`pull_request_target` run cannot count on being current, nor the event's
`pull_request.base.sha`, which GitHub does not move when the base branch moves (skills PR 182's
base SHA read efed192 after main moved to 0cb1b24). It refuses, failing the gate, when an input is
malformed, the checkout is not at GITHUB_SHA, the fetch fails or gives another commit, or the head
and GITHUB_SHA do not have exactly one merge base. Then:

- A PR whose head is `release/dv-v<version>` in this repository (PR_HEAD_REF, with PR_HEAD_REPO
  equal to GITHUB_REPOSITORY, compared without regard to case, as `--replace-release-pr` does) is
  a release PR. It must leave no fragment after it merges: none of the default branch's fragments
  that it does not delete, and none that it adds or changes. And its changes must be exactly what
  `prepare` would write from its merge base (release_plan, which makes the same calls as
  prepare_checks: read_plugins, read_fragments, base_version, largest_bump, next_version,
  rewrite_versions, release_notes_text): the branch's version is the one `prepare` would choose;
  every version place `rewrite_versions` changes is changed to that exact text with its mode kept,
  and no other file; the notes file `docs/release-notes/dv--v<version>.md` is added, mode 100644,
  with exactly `release_notes_text`'s text; and every fragment at the merge base is deleted. Where
  `prepare` would refuse at the merge base (no fragment, one that does not parse, a version place
  that does not read the version once, a notes file that exists, a symlink on a path it reads or
  writes, a plugin directory with no plugin.json), the release PR fails. To see the merge base as
  `prepare` sees a checkout of it, release_inputs rebuilds plugins/, README.md and docs/ in a
  temporary directory: each directory, each submodule as an empty directory (as a fresh clone
  leaves it), each symlink as a symlink that points nowhere, the stored bytes of each file
  `prepare` reads and an empty file for each other file; release_plan then runs prepare_checks's
  symlink checks before and after its reads. A merge base with a `.gitattributes` anywhere (a
  checkout could then differ from the stored bytes), or with a path a checkout would not write
  (an empty, `.`, `..` or `.git` part), fails the release PR. Each version place on the default
  branch now (GITHUB_SHA) must be one the plan changes, so a skill that merged after the merge
  base fails it. The base version comes as `prepare` gets it: the higher of the merge base's
  plugin.json version and the highest `dv--v*` release or tag, read from the published releases
  (`gh api`, with the job's read-only token) and `git ls-remote --tags`. The rules below do not
  apply to a release PR. A PR from a fork can carry such a head name, and gets the rules below.
- Any other PR: it deletes no fragment (`prepare` releases the fragments on main, so a deleted
  one's notes and bump would be lost); every fragment it adds or changes
  (`docs/release-notes/unreleased/*.md`, the files `prepare` reads) is a regular file whose text
  `prepare` would take; a PR that changes anything under `plugins/dv/` adds or changes at least
  one; and every version place it changes (the files `prepare` writes: plugin.json's top-level
  `version`, each skill's `metadata.version`, the `VERSION` of each director-mode script in
  `DIRECTOR_SCRIPTS`, the version cell of README.md's dv row) reads the same values as at the merge base, and carries
  the version no other way than it did there (a second top-level `version` key in plugin.json,
  an escaped one, a `version` key or `metadata:` mapping added to a SKILL.md's frontmatter, or a
  second `VERSION` line in a script fails). A place the PR adds or deletes is not compared. A file
  in the fragments directory's place, inside a `<name>.md` directory there, or at a path that
  differs from the directory only in letter case fails too: `prepare` would trip on it, and a
  checkout on a case-insensitive file system merges the two. A change under `plugins/dv/` counts
  in any letter case. A change of a fragment's mode alone does not count as changing it. The
  fragment's file name is not checked.

The PR fields come in through the environment (never spliced into the workflow's shell) and are
only compared here; the head's repository is never printed, and the head branch is printed only
when it is a `release/dv-v<version>` name. Text from the PR in a message (a path, a version, a
fragment's first line) is quoted onto one line.

Known limits. The gate is not yet a required status check (main has no branch protection; VIL-1494
makes it one), so a failing gate does not block the merge button. The workflow runs on the
`pull_request_target` types opened, synchronize (a push), reopened and edited (a base changed to
main included), and each run judges main as of the event that started it (GITHUB_SHA); re-running
a run checks that same commit of main again. A release PR that passed before another fragment
merged to main stays green until a new event runs it, and the Director running
`prepare --replace-release-pr` before merging a release PR, when anything merged since `prepare`
ran, is what covers that. A draft release counts for `prepare` but the read-only token does not
see it (listing drafts needs push access), so with a draft above every published release and tag
the gate expects a lower version than `prepare` makes: it fails `prepare`'s release PR, and passes
a release PR made by hand for that lower version (the publisher's `plan` also leaves drafts out
when it finds the highest release, so it would publish it). The publisher does not make drafts;
only a person does. `prepare` runs on a Mac, whose file system ignores letter case, and the gate
on Linux, so a merge base holding a case variant of a name `prepare` looks up (`skill.md`,
`DV--v<version>.md`) can make them differ. The gate cannot see what only the person's checkout
has: their git config, `.git/info/attributes`, or an initialized submodule. A PR that edits the
gate is judged by the gate as main has it; its edit takes effect once it merges. The workflow runs
only for a PR into main. The fetch is anonymous, which works while the repository is public.

    GITHUB_REPOSITORY=OWNER/NAME GITHUB_SHA=<default branch commit> PR_HEAD_SHA=<head> \\
        PR_HEAD_REF=<branch> PR_HEAD_REPO=OWNER/NAME python3 tooling/release_plugins.py pr-check \\
        [--root DIR]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

# Strict MAJOR.MINOR.PATCH, no leading zeros, no pre-release or build suffix.
SEMVER_RE = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
# Lowercase words joined by single hyphens, so `--v` in a tag is unambiguous.
NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SHA_RE = re.compile(r"[0-9a-f]{40}")

NOTES_DIR = "docs/release-notes"
FRAGMENTS_DIR = f"{NOTES_DIR}/unreleased"
RELEASE_PLUGIN = "dv"  # the plugin `prepare` releases
RELEASE_BRANCH_PREFIX = f"release/{RELEASE_PLUGIN}-v"
# the only branch name --replace-release-pr deletes: release/dv-v<semver>
RELEASE_BRANCH_RE = re.compile(re.escape(RELEASE_BRANCH_PREFIX) + SEMVER_RE.pattern)
REPLACE_FLAG = "--replace-release-pr"
BUMP_ORDER = {"patch": 0, "minor": 1, "major": 2}
FRAGMENT_BUMP_RE = re.compile(r"bump:[ \t]*(patch|minor|major)[ \t]*")
# the director-mode scripts whose `VERSION` constant carries the release plugin's version
DIRECTOR_SCRIPTS = ("head_wait.py", "head_request_check.py", "head_decision_check.py",
                    "owner_start_check.py")


class ReleaseError(Exception):
    """One or more problems that stop the run before anything is created."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Plugin:
    name: str
    version: str
    manifest: str  # repo-relative path to plugin.json


@dataclass(frozen=True)
class Release:
    plugin: str
    version: str
    tag: str
    title: str
    notes: str  # repo-relative path
    tag_exists: bool
    latest: bool


def tag_for(name: str, version: str) -> str:
    return f"{name}--v{version}"


def parse_version(version: str) -> tuple[int, int, int] | None:
    m = SEMVER_RE.fullmatch(version)
    return (int(m[1]), int(m[2]), int(m[3])) if m else None


def read_plugins(root: Path) -> list[Plugin]:
    """Read and validate the manifest of each directory under plugins/.

    A plugin directory without `.claude-plugin/plugin.json`, or no plugin
    directory at all, is a problem, so a missing manifest can't make the run
    report "nothing to publish".
    """
    plugins: list[Plugin] = []
    problems: list[str] = []
    plugins_root = root / "plugins"
    dirs = sorted(d for d in plugins_root.iterdir() if d.is_dir()) if plugins_root.is_dir() else []
    if not dirs:
        raise ReleaseError(["no plugin directories under plugins/"])
    for plugin_dir in dirs:
        dir_name = plugin_dir.name
        manifest = plugin_dir / ".claude-plugin" / "plugin.json"
        rel = manifest.relative_to(root).as_posix()
        if not manifest.is_file():
            problems.append(f"plugins/{dir_name}/ has no .claude-plugin/plugin.json")
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{rel}: cannot read JSON ({exc})")
            continue
        name = data.get("name") if isinstance(data, dict) else None
        version = data.get("version") if isinstance(data, dict) else None
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            problems.append(
                f"{rel}: name {name!r} must be lowercase letters and digits "
                "joined by single hyphens"
            )
            continue
        if name != dir_name:
            problems.append(f"{rel}: name {name!r} does not match its directory {dir_name!r}")
            continue
        if not isinstance(version, str) or not SEMVER_RE.fullmatch(version):
            problems.append(
                f"{rel}: version {version!r} must be MAJOR.MINOR.PATCH "
                "(digits only, no leading zeros, no suffix)"
            )
            continue
        plugins.append(Plugin(name=name, version=version, manifest=rel))
    if problems:
        raise ReleaseError(problems)
    return plugins


def notes_problem(root: Path, notes: str) -> str | None:
    """Return why the notes file can't be used, or None if it can."""
    path = root / notes
    if not path.is_file():
        return f"release notes file missing: {notes}"
    if not path.read_text(encoding="utf-8").strip():
        return f"release notes file is empty: {notes}"
    return None


def plan(
    plugins: Iterable[Plugin],
    published_tags: set[str],
    draft_tags: set[str],
    existing_tags: set[str],
    notes_check: Callable[[str], str | None],
    repo: str = "OWNER/NAME",
    sha: str = "SHA",
) -> list[Release]:
    """Decide what to publish. Pure: all GitHub state comes in as arguments.

    published_tags: tags of every non-draft release (prereleases included).
    draft_tags: tags named by draft releases.
    existing_tags: which of the candidate tags already exist on the remote.
    notes_check: notes path -> problem string, or None when the file is usable.
    repo, sha: used only to print the by-hand command in a refusal.

    Raises ReleaseError listing every problem; returns [] when nothing is due.
    """
    releases: list[Release] = []
    problems: list[str] = []
    for p in plugins:
        tag = tag_for(p.name, p.version)
        if tag in published_tags:
            continue
        where = f"{p.name} {p.version} ({p.manifest}) has no release yet"
        if tag in draft_tags:
            problems.append(
                f"{where}, and a draft release already uses tag {tag}; "
                "publish or delete that draft by hand"
            )
            continue
        prefix = f"{p.name}--v"
        released = [
            v
            for v in (parse_version(t[len(prefix):]) for t in published_tags if t.startswith(prefix))
            if v is not None
        ]
        highest = max(released, default=None)
        mine = parse_version(p.version)
        tag_exists = tag in existing_tags
        notes = f"{NOTES_DIR}/{tag}.md"
        if highest is not None and mine is not None and mine < highest and not tag_exists:
            problems.append(
                f"{where}, but it is lower than the released "
                f"{p.name} {'.'.join(map(str, highest))}, so it is not released "
                "automatically. If this commit should carry that release, run: "
                f"gh release create {tag} --repo {repo} --target {sha} "
                f'--title "{p.name} v{p.version}" --notes-file {notes} --latest=false'
            )
            continue
        problem = notes_check(notes)
        if problem:
            problems.append(f"{problem} ({where}). Write it and merge it to main")
            continue
        releases.append(
            Release(
                plugin=p.name,
                version=p.version,
                tag=tag,
                title=f"{p.name} v{p.version}",
                notes=notes,
                tag_exists=tag_exists,
                latest=highest is None or (mine is not None and mine > highest),
            )
        )
    if problems:
        raise ReleaseError(problems)
    return releases


def create_command(release: Release, repo: str, sha: str) -> list[str]:
    cmd = [
        "gh", "release", "create", release.tag,
        "--repo", repo,
        "--title", release.title,
        "--notes-file", release.notes,
        f"--latest={'true' if release.latest else 'false'}",
    ]
    if release.tag_exists:
        # Publish on the tag as it is; abort if it vanished since we looked.
        cmd.append("--verify-tag")
    else:
        cmd += ["--target", sha]
    return cmd


def dispatch_command(release: Release, repo: str) -> list[str]:
    return ["gh", "workflow", "run", "validate.yml", "--repo", repo, "--ref", release.tag]


# --- GitHub and git access (not unit-tested; kept thin) ----------------------


def run(cmd: list[str], cwd: Path | None = None) -> str:
    out = subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)
    return out.stdout


def fetch_releases(repo: str) -> tuple[set[str], set[str]]:
    """Return (published tags, draft tags) across every page of releases."""
    out = run([
        "gh", "api", "--paginate", f"repos/{repo}/releases?per_page=100",
        "--jq", ".[] | {tag_name, draft}",
    ])
    published: set[str] = set()
    drafts: set[str] = set()
    for line in out.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        (drafts if item["draft"] else published).add(item["tag_name"])
    return published, drafts


def tag_exists(repo: str, tag: str) -> bool:
    out = run(["gh", "api", f"repos/{repo}/git/matching-refs/tags/{tag}"])
    return any(ref.get("ref") == f"refs/tags/{tag}" for ref in json.loads(out))


def detect_repo(root: Path) -> str:
    repo = os.environ.get("GITHUB_REPOSITORY") or run(
        ["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"], cwd=root
    ).strip()
    return repo


def say_error(message: str) -> None:
    prefix = "::error::" if os.environ.get("GITHUB_ACTIONS") == "true" else "error: "
    print(f"{prefix}{message}", file=sys.stderr)


# --- prepare: fragments -> release PR (VIL-1462) -------------------------------


def symlink_problem(root: Path, rel: str) -> str | None:
    """Why `rel` (repo-relative) can't be read, written or deleted safely, or None.

    A symlink anywhere on the path could point outside the checkout, so prepare
    refuses it before it creates a branch.
    """
    current = root
    for part in Path(rel).parts:
        current = current / part
        if current.is_symlink():
            return f"{rel}: {part} is a symlink; prepare reads and writes regular files in the checkout only"
    return None


def input_symlink_problems(root: Path, plugin: str = RELEASE_PLUGIN) -> list[str]:
    """Symlink problems on every input prepare reads or acts on, found without reading a file.

    Checked: plugins/ and every entry under it, each plugin's `.claude-plugin/plugin.json`,
    the release plugin's skills/ directory, each skill directory and its SKILL.md, the
    DIRECTOR_SCRIPTS director-mode scripts, README.md, and the release-notes directory with its
    `unreleased/` fragments directory and each fragment. It lists directories but opens no file, and it
    lists a directory only when neither that directory nor any parent of it is a symlink
    (that symlink is reported instead), so `read_plugins` and the rewrite never follow one.
    """

    def entries(rel: str, suffix: str = "") -> list[str]:
        directory = root / rel
        if symlink_problem(root, rel) or not directory.is_dir():
            return []
        return sorted(e.name for e in directory.iterdir() if e.name.endswith(suffix))

    skills_rel = f"plugins/{plugin}/skills"
    rels: list[str] = ["plugins"]
    for name in entries("plugins"):
        rels += [f"plugins/{name}", f"plugins/{name}/.claude-plugin/plugin.json"]
    rels.append(skills_rel)
    for name in entries(skills_rel):
        rels += [f"{skills_rel}/{name}", f"{skills_rel}/{name}/SKILL.md"]
    rels += [f"{skills_rel}/director-mode/scripts/{name}"
             for name in DIRECTOR_SCRIPTS]
    rels += ["README.md", NOTES_DIR, FRAGMENTS_DIR]
    rels += [f"{FRAGMENTS_DIR}/{name}" for name in entries(FRAGMENTS_DIR, ".md")]
    seen: set[str] = set()
    problems = []
    for rel in rels:
        problem = symlink_problem(root, rel)
        if problem and problem not in seen:
            seen.add(problem)
            problems.append(problem)
    return problems


# GitHub's own rules for the two halves of OWNER/NAME: an owner is 1-39 letters, digits,
# hyphens or underscores starting with a letter or digit; a name is 1-100 letters, digits,
# hyphens, underscores or dots, is not `.` or `..` and does not end in `.git`. Strict on
# purpose: the pair is spliced into the URL that git pushes to, so nothing outside these sets
# (no `@`, `:`, `/`, `%`, `?`, `#`, whitespace) can reach it.
GITHUB_OWNER_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}")
GITHUB_NAME_RE = re.compile(r"[A-Za-z0-9_.-]{1,100}")
INVALID_REPO = ("the repository is not a valid OWNER/NAME (it comes from --repo, else "
                "GITHUB_REPOSITORY, else the gh default)")
USERINFO_RE = re.compile(r"(?<=://)[^/\s]*@")


def check_repo(repo: str) -> str:
    """`repo` when it is an OWNER/NAME under GitHub's rules above, for both commands.

    A bad `repo` raises ReleaseError without being echoed, since it can come from the
    environment or gh's config.
    """
    owner, _, name = repo.partition("/")
    if not (GITHUB_OWNER_RE.fullmatch(owner) and GITHUB_NAME_RE.fullmatch(name)
            and name not in (".", "..") and not name.endswith(".git")):
        raise ReleaseError([INVALID_REPO])
    return repo


def github_url(repo: str) -> str:
    """The one URL prepare's network git calls go to: https://github.com/OWNER/NAME.git.

    Built from the validated `--repo` alone, so prepare's own git commands never read origin's
    URLs, which can hold a credential or name another repository (only the default-repository
    lookup, `gh repo view`, reads the checkout's remotes).
    """
    return f"https://github.com/{check_repo(repo)}.git"


def redact(text: str) -> str:
    """`text` with the `user:password@` of any URL in it replaced by `***@`."""
    return USERINFO_RE.sub("***@", text)


# The variable names git gives the two URL rewrite settings (lower case, as `git config` lists
# them), and how the refusal spells them.
URL_REWRITE_KINDS = {"insteadof": "insteadOf", "pushinsteadof": "pushInsteadOf"}
GIT_CONFIG_SET = ("GIT_CONFIG is set in the environment, so `git config` reads only that file "
                  "and prepare cannot check git's url.<base>.insteadOf and "
                  "url.<base>.pushInsteadOf settings; prepare does not run while it is set")
URL_REWRITES_UNREADABLE = ("`git config` could not list git's url.<base>.insteadOf and "
                           "url.<base>.pushInsteadOf settings, so prepare could not check that "
                           "git sends its GitHub URL where it says; prepare does not run without "
                           "that check")


def url_rewrite_problems(root: Path, url: str, runner: Callable[..., str] = run) -> list[str]:
    """One problem for each kind of git URL rewrite setting that applies to `url`, or [].

    git rewrites a URL that starts with the value of a `url.<base>.insteadOf` setting (for a
    push, also `url.<base>.pushInsteadOf`) to start with `<base>` instead: a plain prefix test,
    longest value first (`alias_url` in git's remote.c), so a setting applies when its value is
    a prefix of `url`, whatever `<base>` is (another host, a local path, the same repository
    over SSH). An empty value is a prefix of every URL, and so is a key with no value, which
    lists with an empty one (git itself stops on such a key). The settings come from
    `git config -z --get-regexp`, which reads every scope git does (system, global, local,
    worktree, include files, GIT_CONFIG_COUNT and GIT_CONFIG_PARAMETERS), except when
    GIT_CONFIG is set: then it reads only that file while git push does not, so that refuses
    too. A problem names only the kind of setting, never a
    key or a value, since `<base>` is where a token can sit, and a failed read is reported
    without git's text.
    """
    if "GIT_CONFIG" in os.environ:
        return [GIT_CONFIG_SET]
    try:
        listed = runner(["git", "config", "-z", "--get-regexp", r"^url\."], cwd=root)
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 1:  # 1 means no url.* setting at all
            return [URL_REWRITES_UNREADABLE]
        listed = ""
    except ValueError:  # output that does not decode as text
        return [URL_REWRITES_UNREADABLE]
    kinds = set()
    for record in listed.split("\0"):  # each record is `key`, or `key` LF `value`
        key, _, value = record.partition("\n")
        _, dot, variable = key.removeprefix("url.").rpartition(".")
        # `url.insteadOf` (no <base>) is a key git ignores
        if key.startswith("url.") and dot and variable in URL_REWRITE_KINDS and url.startswith(value):
            kinds.add(URL_REWRITE_KINDS[variable])
    listing = (f"git -C {shlex.quote(str(root))} config --show-origin "
               "--get-regexp '^url\\..*insteadof$'")
    uses = {"insteadOf": "reads main from and pushes the release branch to",
            "pushInsteadOf": "pushes the release branch to"}
    return [f"a git url.<base>.{kind} setting applies to the GitHub URL prepare {uses[kind]}, "
            "so git would rewrite that URL to start with <base> instead; prepare does not run "
            f"while one applies. `{listing}` lists these settings and the file each is set in"
            for kind in sorted(kinds)]


@dataclass(frozen=True)
class Fragment:
    name: str  # file name under docs/release-notes/unreleased/
    bump: str  # "patch", "minor" or "major"
    text: str  # the notes text, without the bump line


def read_fragments(root: Path) -> list[Fragment]:
    """Read docs/release-notes/unreleased/*.md in file-name order.

    Each file's first line is `bump: patch|minor|major`; the rest is the notes
    text, which must not be blank. Every bad fragment is named in one
    ReleaseError, as does a symlink on the directory or a fragment. No directory,
    or no `.md` file in it, gives [].
    """
    directory = root / FRAGMENTS_DIR
    fragments: list[Fragment] = []
    problems: list[str] = []
    dir_problem = symlink_problem(root, FRAGMENTS_DIR)
    if dir_problem:
        raise ReleaseError([dir_problem])
    files = sorted(directory.glob("*.md")) if directory.is_dir() else []
    for path in files:
        rel = f"{FRAGMENTS_DIR}/{path.name}"
        link_problem = symlink_problem(root, rel)
        if link_problem:
            problems.append(link_problem)
            continue
        try:
            raw = path.read_text(encoding="utf-8")
        except (OSError, ValueError) as exc:
            problems.append(f"{rel}: cannot read ({exc})")
            continue
        parsed, why = parse_fragment(path.name, raw)
        if parsed is None:
            problems.append(f"{rel}: {why}")
            continue
        fragments.append(parsed)
    if problems:
        raise ReleaseError(problems)
    return fragments


def parse_fragment(name: str, raw: str) -> tuple[Fragment | None, str]:
    """(the fragment, "") from a fragment file's text, or (None, why it is not one).

    The first line is `bump: patch|minor|major` (trailing spaces and a CRLF allowed); the rest
    is the notes text, which must not be blank. `why` names no path; the caller adds it.
    """
    first, _, rest = raw.replace("\r\n", "\n").partition("\n")
    m = FRAGMENT_BUMP_RE.fullmatch(first)
    if not m:
        return None, (f"first line must be `bump: patch`, `bump: minor` or `bump: major`, "
                      f"got {first!r}")
    # Drop blank lines before the text and trailing whitespace, but keep the first
    # line's indentation: a Markdown code block starts with it.
    text = re.sub(r"\A(?:[ \t]*\n)+", "", rest).rstrip()
    if not text.strip():
        return None, "no notes text after the bump line"
    return Fragment(name=name, bump=m[1], text=text), ""


def largest_bump(fragments: Iterable[Fragment]) -> str:
    return max((f.bump for f in fragments), key=BUMP_ORDER.__getitem__)


def base_version(main_version: str, tags: Iterable[str], plugin: str) -> str:
    """The higher of main's plugin.json version and the plugin's highest release or tag.

    tags is every release tag (published and draft) together with the `<plugin>--v*` git tags
    on GitHub, so a `<plugin>--v<x>` tag with no release raises the base to at least `<x>`. Only
    `<plugin>--v<semver>` names count, so another plugin's tags and malformed ones do not.
    """
    prefix = f"{plugin}--v"
    versions = [parse_version(main_version)] + [
        parse_version(t[len(prefix):]) for t in tags if t.startswith(prefix)
    ]
    best = max(v for v in versions if v is not None)
    return ".".join(map(str, best))


def next_version(base: str, bump: str) -> str:
    parsed = parse_version(base)
    if parsed is None or bump not in BUMP_ORDER:
        raise ValueError(f"cannot bump {base!r} by {bump!r}")
    major, minor, patch = parsed
    if bump == "major":
        return f"{major + 1}.0.0"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def release_notes_text(plugin: str, version: str, base: str, bump: str,
                       fragments: list[Fragment]) -> str:
    body = "\n\n".join(f.text for f in fragments)
    return (
        f"# {plugin} \u2014 v{version}\n\n{body}\n\n"
        f"Numbering: {version} is the next {bump} after {base}, the higher of main's "
        f"plugin.json version and the highest {plugin} release or tag.\n"
    )


def _metadata_span(text: str) -> tuple[int, int, str] | None:
    """(start, end, child indent) of the `metadata:` mapping in a SKILL.md's frontmatter.

    The indent is that of the mapping's first key (blank and comment-only lines
    don't count, and a comment line doesn't end the mapping), so a version key
    nested deeper (`metadata.compat.version`) is not taken for `metadata.version`.
    """
    front = re.match(r"---[ \t]*\r?\n(.*?\n)---[ \t]*(?:\r?\n|$)", text, re.DOTALL)
    if not front:
        return None
    meta = re.search(r"^metadata:[ \t]*(?:#[^\n]*)?\r?\n((?:[ \t]+[^\n]*\n|[ \t]*\r?\n|#[^\n]*\n)*)", front[1], re.MULTILINE)
    if not meta:
        return None
    first_key = re.search(r"^([ \t]+)[^\s#]", meta[1], re.MULTILINE)
    if not first_key:
        return None
    return front.start(1) + meta.start(1), front.start(1) + meta.end(1), first_key[1]


def _top_level_strings(text: str) -> set[int]:
    """Offsets of the opening quote of every string directly inside JSON `text`'s top-level object.

    A string is skipped whole, escapes included, so a brace, bracket or quote inside one does
    not change the depth; a key nested in another object or array opens deeper and is left out.
    """
    starts: set[int] = set()
    depth, in_string, escaped = 0, False, False
    for i, ch in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
            if depth == 1:
                starts.add(i)
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
    return starts


def rewrite_versions(root: Path, plugin: str, old: str, new: str) -> dict[str, str]:
    """New text for every file that carries the plugin's version `old`.

    Returns {repo-relative path: new text} and writes nothing. Each place must
    hold `old` exactly once, or the whole call raises ReleaseError naming every
    place that does not, so no file is changed on a half-matching tree. Only the
    version itself changes: plugin.json and README.md are not re-serialised, and
    each file keeps its own line endings. A skill's version is the one under its
    `metadata:` mapping; plugin.json's is its top-level `"version"` key, not one nested in
    another object or array.
    """
    esc = re.escape(old)
    # end of line: optional trailing YAML/Python comment, then LF or CRLF
    eol = r"(?=[ \t]*(?:#[^\n]*)?\r?$)"
    problems: list[str] = []
    out: dict[str, str] = {}

    def sub_once(rel: str, pattern: str, what: str,
                 span_of: Callable[[str], tuple[int, int, str] | None] | None = None,
                 keep: Callable[[str, re.Match[str]], bool] | None = None) -> None:
        link_problem = symlink_problem(root, rel)
        if link_problem:
            problems.append(link_problem)
            return
        try:
            # newline="": read the file's own line endings so the write puts them back
            with open(root / rel, encoding="utf-8", newline="") as fh:
                text = fh.read()
        except (OSError, ValueError) as exc:
            problems.append(f"{rel}: cannot read ({exc})")
            return
        span = span_of(text) if span_of else (0, len(text), "")
        if span is None:
            problems.append(f"{rel}: cannot find where {what} lives (no frontmatter `metadata:` mapping)")
            return
        lo, hi, indent = span
        region = text[lo:hi]
        matches = [m for m in re.finditer(pattern.replace("@INDENT@", re.escape(indent)), region,
                                          re.MULTILINE)
                   if keep is None or keep(region, m)]
        if len(matches) != 1:
            problems.append(f"{rel}: expected {what} to read {old} once, found {len(matches)}")
            return
        m = matches[0]
        out[rel] = text[:lo] + region[:m.start(2)] + new + region[m.end(2):] + text[hi:]

    # group 1 opens at the key's quote, which must be a string of the top-level object
    sub_once(f"plugins/{plugin}/.claude-plugin/plugin.json",
             rf'^\s*("version":\s*")({esc})(")', 'the top-level "version"',
             keep=lambda text, m: m.start(1) in _top_level_strings(text))
    skills_root = root / "plugins" / plugin / "skills"
    skill_files = sorted(skills_root.glob("*/SKILL.md")) if skills_root.is_dir() else []
    if not skill_files:
        problems.append(f"plugins/{plugin}/skills/ has no SKILL.md")
    for skill in skill_files:
        sub_once(skill.relative_to(root).as_posix(),
                 rf'^(@INDENT@version:[ \t]*["\']?)({esc})(["\']?[ \t]*){eol}',
                 "metadata.version", span_of=_metadata_span)
    for script in DIRECTOR_SCRIPTS:
        sub_once(f"plugins/{plugin}/skills/director-mode/scripts/{script}",
                 rf'^(VERSION = ")({esc})(")' + eol, "VERSION")
    sub_once("README.md", rf"^(\| \[`{re.escape(plugin)}`\]\(plugins/{re.escape(plugin)}/\) \| `)({esc})(` \|)",
             f"the {plugin} row's version cell")
    if problems:
        raise ReleaseError(problems)
    return out


@dataclass(frozen=True)
class ReleasePr:
    number: int
    branch: str  # head.ref
    head_repo: str | None  # head.repo.full_name; None when GitHub names none (a deleted fork)
    head_sha: str  # head.sha


def open_release_prs(repo: str) -> list[ReleasePr]:
    """Every open PR in `repo` whose head branch name starts with `release/dv-v`.

    The name alone decides what is listed, so a PR from a fork whose branch has such a name is
    listed too; its head repository and head commit are read for --replace-release-pr.
    """
    # --paginate reads every page, as fetch_releases does for releases
    out = run([
        "gh", "api", "--paginate", f"repos/{repo}/pulls?state=open&per_page=100",
        "--jq", ".[] | {number, head: .head.ref, head_repo: .head.repo.full_name, "
                "head_sha: .head.sha}",
    ])
    prs = [json.loads(line) for line in out.splitlines() if line.strip()]
    return [ReleasePr(pr["number"], pr["head"], pr["head_repo"], pr["head_sha"])
            for pr in prs if pr["head"].startswith(RELEASE_BRANCH_PREFIX)]


def ls_remote_tags(output: str) -> set[str]:
    """The tag names in `git ls-remote --tags` output.

    An annotated tag is listed twice, the second time as `<tag>^{}` (the commit it points at);
    both lines give the one name. Only a ref column that starts with `refs/tags/` counts, and the
    name is the rest of it whole, so `refs/tags/x/refs/tags/dv--v9.0.0` (which ls-remote's
    pattern `refs/tags/dv--v*` also lists, matching at a slash) gives `x/refs/tags/dv--v9.0.0`,
    which base_version ignores.
    """
    tags = set()
    for line in output.splitlines():
        _sha, tab, ref = line.partition("\t")
        if tab and ref.startswith("refs/tags/"):
            name = ref[len("refs/tags/"):]
            tags.add(name[:-3] if name.endswith("^{}") else name)
    return tags


def release_pr_problems(pr: ReleasePr, repo: str) -> list[str]:
    """Why --replace-release-pr will not close `pr` or delete its branch, or [] if it will.

    Its head must be in `repo` itself: a PR from a fork can carry a `release/dv-v*` head name,
    and deleting that name in `repo` would delete another branch. GitHub compares repository
    names without regard to case, so this does too.
    """
    problems = []
    where = f"release PR #{pr.number} (head {pr.branch})"
    if pr.head_repo is None or pr.head_repo.lower() != repo.lower():
        problems.append(
            f"{where} comes from {pr.head_repo or 'a repository GitHub does not name'}, not from "
            f"{repo}; {REPLACE_FLAG} deletes a branch only in {repo}, so it closes and deletes "
            "nothing")
    if not RELEASE_BRANCH_RE.fullmatch(pr.branch):
        problems.append(f"{where}: {REPLACE_FLAG} deletes only a branch named "
                        f"{RELEASE_BRANCH_PREFIX}<version>, so it closes and deletes nothing")
    if not SHA_RE.fullmatch(pr.head_sha or ""):
        problems.append(f"{where}: GitHub gave no commit SHA for its head, so {REPLACE_FLAG} "
                        "closes and deletes nothing")
    return problems


def local_branch_sha(root: Path, branch: str, runner: Callable[..., str] = run) -> str | None:
    """The commit `refs/heads/<branch>` points at here, or None when there is no such branch.

    for-each-ref also matches a pattern up to a slash, so the ref name is compared whole.
    """
    ref = f"refs/heads/{branch}"
    out = runner(["git", "for-each-ref", "--format=%(objectname) %(refname)", ref], cwd=root)
    shas = [sha for sha, _, name in (line.partition(" ") for line in out.splitlines())
            if name == ref]
    return shas[0] if shas else None


def local_branch_busy(root: Path, branch: str, runner: Callable[..., str] = run) -> str | None:
    """Why the local branch must not be deleted now, or None.

    `git update-ref -d` would delete a branch that a worktree has checked out, or that a rebase
    or bisect in progress in any worktree names (git worktree list shows those as detached), so
    each of those is a reason. A git directory it cannot look inside counts as busy.
    """
    listing = runner(["git", "worktree", "list", "--porcelain"], cwd=root)
    if f"branch refs/heads/{branch}" in listing.splitlines():
        return f"a worktree has {branch} checked out"
    common = Path(runner(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         cwd=root).strip())
    gitdirs = [common]
    worktrees = common / "worktrees"
    try:
        if worktrees.is_dir():
            gitdirs += sorted(worktrees.iterdir())
        for gitdir in gitdirs:
            for name, value in (("rebase-merge/head-name", f"refs/heads/{branch}"),
                                ("rebase-apply/head-name", f"refs/heads/{branch}"),
                                ("BISECT_START", branch)):
                path = gitdir / name
                if path.exists() and path.read_text(encoding="utf-8").strip() == value:
                    return f"a rebase or bisect in progress names {branch}"
    except (OSError, ValueError) as exc:
        return f"its worktrees' rebase and bisect state could not be read ({exc})"
    return None


def remove_branch_config(root: Path, branch: str, runner: Callable[..., str] = run) -> bool:
    """Remove the `branch.<branch>.*` settings, as `git branch -d` does; True if there were any.

    Without this a branch made again with the same name, as a replacing run usually makes it,
    would take over the old branch's upstream.
    """
    try:
        names = runner(["git", "config", "--local", "--name-only", "--get-regexp", r"^branch\."],
                       cwd=root)
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 1:  # 1: no branch settings at all
            raise
        return False
    if not any(name.rpartition(".")[0] == f"branch.{branch}" for name in names.splitlines()):
        return False
    runner(["git", "config", "--local", "--remove-section", f"branch.{branch}"], cwd=root)
    return True


def one_line_quote(text: str) -> str:
    """`text` shell-quoted as shlex.quote does it, or, when it holds a character Python does not
    print as itself (a newline in a file name would split the one line of facts, and so would
    U+2028), in the `$'...'` form bash and zsh read, with each such character written as its
    UTF-8 bytes in `\\xHH` form (bash 3.2 has no `\\u`; a file name's undecodable bytes come back
    as they were)."""
    def escaped(c: str) -> str:
        if c.isprintable():
            return "\\" + c if c in "\\'" else c
        try:
            data = c.encode("utf-8", "surrogateescape")
        except UnicodeEncodeError:  # a surrogate that is not an undecodable byte
            data = c.encode("utf-8", "surrogatepass")
        return "".join(f"\\x{b:02x}" for b in data)

    if all(c.isprintable() for c in text):
        return shlex.quote(text)
    return "$'" + "".join(escaped(c) for c in text) + "'"


def recovery_text(root: Path, repo: str, branch: str) -> str:
    """What to run when the branch is pushed but `gh pr create` failed. Shell-safe as printed.

    gh can fail after GitHub opened the PR (a dropped connection, say), so it does not say no PR
    is open; the command it gives fails, changing nothing, when one is.
    """
    return (
        f"prepare pushed {branch}, but gh pr create reported no PR. If none is open for "
        f"{branch}, open it with `cd {one_line_quote(str(root))} && gh pr create --repo {repo} "
        f"--base main --head {branch} --fill` (the commit message carries the planned PR body). "
        f"A new prepare run refuses while {branch} exists on GitHub."
    )


@dataclass
class Progress:
    """How far a real run got after its checks, for the facts prepare prints when it ends.

    `done` is the last step finished, in order: "checks", "branch" (the release branch made and
    checked out), "files" (every planned file written and deleted), "commit", "push", "pr" (the
    PR opened).
    """

    start: str  # the commit HEAD was at before the new branch was made
    start_ref: str  # the ref HEAD was on then (refs/heads/<name>), or `start` for a detached HEAD
    done: str = "checks"
    pr: str = ""  # what `gh pr create` printed (the PR's URL), once it opened the PR


def failure_text(exc: Exception) -> str:
    """A failed command's first words, exit status and stderr, or another error's type and
    text, as prepare_main prints them (only the first words: `gh pr create` carries the whole
    PR body as an argument)."""
    if isinstance(exc, subprocess.CalledProcessError):
        return f"{' '.join(exc.cmd[:3])} failed ({exc.returncode}): {(exc.stderr or '').strip()}"
    return f"{type(exc).__name__}: {exc}"


def symbolic_head(root: Path, runner: Callable[..., str] = run) -> str | None:
    """The ref HEAD is on (`refs/heads/<name>` on a branch), or None for a detached HEAD.

    Only git's closing newline is taken off: a branch name can end in Unicode whitespace (a
    no-break space, say), which strip() would drop, naming another branch.
    """
    try:
        return runner(["git", "symbolic-ref", "-q", "HEAD"], cwd=root).removesuffix("\n")
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 1:  # 1 means HEAD is detached
            raise
        return None


def head_now(root: Path, runner: Callable[..., str] = run) -> str:
    """Where HEAD is: the ref it is on, or for a detached HEAD the commit it is at."""
    ref = symbolic_head(root, runner)
    if ref is not None:
        return ref
    sha = runner(["git", "rev-parse", "HEAD"], cwd=root).strip()
    if not SHA_RE.fullmatch(sha):
        raise ValueError(f"git rev-parse HEAD gave {sha!r}, not a commit SHA")
    return sha


def checkout_target(ref: str) -> str:
    """A head_now() value as the facts name it: the branch (one_line_quote: a branch name can
    hold U+2028), or `commit <sha>`."""
    if SHA_RE.fullmatch(ref):
        return f"commit {ref}"
    return one_line_quote(ref.removeprefix("refs/heads/"))


def checkout_place(ref: str) -> str:
    """Where a head_now() value leaves the checkout: `on <branch>`, or at a commit."""
    if SHA_RE.fullmatch(ref):
        return f"at commit {ref} with no branch checked out"
    return f"on {checkout_target(ref)}"


def switch_back_refusal(root: Path, branch: str, progress: Progress, now: str,
                        runner: Callable[..., str] = run) -> str | None:
    """Why the checkout, now at `now`, must not be switched back to where the run started, or
    None when the switch can neither carry over nor lose a change.

    Until the commit, the release changes are in the working tree and index, and a plain switch
    would carry them over: the release branch is still at the start commit, so git finds
    nothing in the way. After the commit, the switch goes ahead only from the release branch
    itself, with `git status --porcelain --untracked-files=normal` listing nothing
    (`--untracked-files=normal` so a status.showUntrackedFiles setting cannot hide a file).
    """
    target = checkout_target(progress.start_ref)
    if progress.done in ("branch", "files"):
        return (f"the release changes are not committed, and switching would carry them over "
                f"to {target}")
    if now != f"refs/heads/{branch}":
        return f"it is not on the release branch {branch}, so prepare left it where it is"
    try:
        changes = runner(["git", "status", "--porcelain", "--untracked-files=normal"],
                         cwd=root).strip()
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        say_error(redact(f"could not read whether the working tree is clean: {failure_text(exc)}"))
        return "prepare could not read whether the working tree is clean (the error is above)"
    if changes:
        return (f"the working tree or index has changes, and switching could carry them over "
                f"to {target}")
    return None


def return_to_start(root: Path, branch: str, progress: Progress,
                    runner: Callable[..., str] = run) -> tuple[bool, str]:
    """Put the checkout back where the run started when that is safe; say where it is.

    The switch is `git switch --no-guess --no-overwrite-ignore --end-of-options <branch>`, or
    for a detached start `git switch --detach --no-overwrite-ignore <commit>`. `--no-guess`: if
    the start branch is gone, no new branch is made from a remote-tracking one of that name.
    `--no-overwrite-ignore`: git refuses, as it does for any other untracked file, instead of
    overwriting an ignored file (`git status` does not list those). `--end-of-options`: a name
    that starts with `-` is read as a name. None of them discards or merges a change: git
    refuses a switch that would overwrite one. It runs only when switch_back_refusal finds no
    reason not to. Where the checkout is comes from reading HEAD, before the switch and again
    after it, whether it failed or not: a failing post-checkout hook fails `git switch` after
    HEAD has moved. A failed read or switch is printed as an error line, which the sentence
    points to.

    Returns whether the checkout is where the run started with no error from the switch, and
    one sentence saying where it is and, if not there, why. A switch git reported as failed
    returns False even when HEAD did move back.
    """
    start = progress.start_ref
    try:
        now = head_now(root, runner)
        if now != start:
            why = switch_back_refusal(root, branch, progress, now, runner)
            if why is None:
                name = start.removeprefix("refs/heads/")
                switch = (["git", "switch", "--detach", "--no-overwrite-ignore", start]
                          if start == progress.start else
                          ["git", "switch", "--no-guess", "--no-overwrite-ignore",
                           "--end-of-options", name])
                failed = False
                try:
                    runner(switch, cwd=root)
                    why = "the switch back reported success, but HEAD is not there"
                except (subprocess.CalledProcessError, OSError) as exc:
                    say_error(redact(f"switching the checkout back to {checkout_target(start)}: "
                                     f"{failure_text(exc)}"))
                    why, failed = "switching back failed (the error is above)", True
                now = head_now(root, runner)
                if failed and now == start:  # moved, but git reported a failure: not a pass
                    return False, (f"The checkout is {checkout_place(start)}, where prepare "
                                   "started, but switching back reported an error (the error is "
                                   "above).")
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        say_error(redact(f"could not read where the checkout is: {failure_text(exc)}"))
        return False, (f"prepare could not read where the checkout is now (the error is above); "
                       f"it started {checkout_place(start)}.")
    if now == start:
        return True, f"The checkout is {checkout_place(start)}, where prepare started."
    return False, (f"The checkout is {checkout_place(now)}, but prepare started "
                   f"{checkout_place(start)}: {why}.")


def stop_text(root: Path, repo: str, p: Prepared, progress: Progress,
              made: str | None = "") -> str:
    """The facts for a real run that stopped after its checks, by the last step it finished.

    They name the checkout and the release branch; before the push, the commit it started from;
    and before the commit, the planned files, every path shell-quoted on one line
    (one_line_quote). They hold no command that changes the checkout: what is safe to discard
    depends on its state, which the text cannot know. After the push they give the
    `gh pr create` command that opens the PR (recovery_text), which changes GitHub, not the
    checkout. "No release commit" because a --replace-release-pr run has already pushed the old
    branch's delete by then. `made`, for a stop while making the branch: the commit the release
    branch is at now ("" for no such branch, None when that could not be read), since a failing
    post-checkout hook fails `git switch -c` after the branch is made; the text says only what
    was read.
    """
    r, b, s = one_line_quote(str(root)), p.branch, progress.start
    files = ", ".join(one_line_quote(rel) for rel in sorted([*p.files, *p.delete]))
    branch_state = (f"there is no branch {b}" if made == "" else
                    f"whether branch {b} exists could not be read (the error is above)"
                    if made is None else f"branch {b} exists, at {made}")
    return {
        "checks": f"prepare stopped while creating branch {b} from commit {s} in {r}: "
                  f"{branch_state}. No file was written, and no release commit was made or "
                  "pushed.",
        "branch": f"prepare stopped while changing files in {r}. It created branch {b} from "
                  f"commit {s}, and was writing or deleting: {files}. No release commit was "
                  "made or pushed.",
        "files": f"prepare stopped before committing in {r}. It created branch {b} from commit "
                 f"{s}, and wrote or deleted every planned file: {files}. No release commit was "
                 "made or pushed.",
        "commit": f"prepare committed the release on branch {b} in {r}, on top of commit {s}, "
                  f"and stopped before or while pushing it to GitHub in {repo}, so it opened no "
                  "PR.",
        "push": recovery_text(root, repo, b),
        # only printing the result can fail after the PR opens (a closed stdout, say)
        "pr": f"prepare pushed {b} from {r} to GitHub in {repo} and opened its PR "
              f"({' '.join(progress.pr.split())}), then stopped.",
    }[progress.done]


class WritePhaseError(Exception):
    """An OSError from writing or deleting a planned file; `.cause` is the original."""

    def __init__(self, cause: OSError):
        super().__init__(str(cause))
        self.cause = cause


class ReplaceError(Exception):
    """A step of --replace-release-pr failed. `.error` says why, `.facts` what had happened."""

    def __init__(self, error: str, facts: str):
        super().__init__(error)
        self.error, self.facts = error, facts


def replace_release_pr(root: Path, repo: str, pr: ReleasePr,
                       runner: Callable[..., str] = run) -> None:
    """Close `pr`, then delete its branch on GitHub, then the local branch, printing each step.

    It first checks git's URL rewrite settings for the GitHub URL again (`url_rewrite_problems`)
    and stops, having changed nothing, if one applies. Each delete is tied to `pr.head_sha`: the
    push deletes the GitHub branch only while it still
    points there (`--force-with-lease`), and `git update-ref -d` deletes the local branch only
    while it points there, after checking again that no worktree has it checked out or is
    rebasing or bisecting it. No local branch is not a failure. The `branch.<name>` settings are
    removed with the local branch, or on their own when there is no local branch. Each step's
    line is printed as soon as it is done. The first step that fails stops it with ReplaceError, whose facts say what
    was closed and deleted and what was not; they hold no command.
    """
    url = github_url(repo)
    branch, sha = pr.branch, pr.head_sha
    # what each step's fact reads before it is done; each step replaces its own once done
    state = {"pr": f"did not close PR #{pr.number}",
             "remote": f"did not delete {branch} on GitHub in {repo}",
             "local": f"did not delete the local branch {branch}"}

    def done(line: str) -> None:
        print(line, flush=True)

    def fail(error: str) -> ReplaceError:
        return ReplaceError(redact(error), redact(
            f"prepare stopped while replacing release PR #{pr.number} in {repo} (head {branch} "
            f"at {sha}). It {'; it '.join(state.values())}. It made no new branch and wrote "
            "no file."))

    try:
        # git's URL rewrite settings again, just before the first change, as before the push
        rewrites = url_rewrite_problems(root, url, runner)
        if rewrites:
            raise fail("; ".join(rewrites))
        runner(["gh", "pr", "close", str(pr.number), "--repo", repo], cwd=root)
        state["pr"] = f"closed PR #{pr.number}"
        done(f"Closed release PR #{pr.number} in {repo}.")
        runner(["git", "push", f"--force-with-lease=refs/heads/{branch}:{sha}", url,
                f":refs/heads/{branch}"], cwd=root)
        state["remote"] = f"deleted {branch} on GitHub in {repo} (it was at {sha})"
        done(f"Deleted {branch} on GitHub in {repo} (it was at {sha}).")
        local = local_branch_sha(root, branch, runner)
        if local is None:
            # settings left by a branch deleted another way would pass to the new branch
            state["local"] = (f"found no local branch {branch} but did not remove its "
                              f"branch.{branch} settings")
            removed = remove_branch_config(root, branch, runner)
            state["local"] = f"found no local branch {branch}"
            done(f"There is no local branch {branch}, so none was deleted"
                 + (f"; removed its leftover branch.{branch} settings." if removed else "."))
            return
        if local != sha:
            raise fail(f"the local branch {branch} is at {local}, not at {sha}, so it was kept")
        busy = local_branch_busy(root, branch, runner)
        if busy:
            raise fail(f"{busy}, so the local branch {branch} was kept")
        runner(["git", "update-ref", "-d", f"refs/heads/{branch}", sha], cwd=root)
        state["local"] = (f"deleted the local branch {branch} (it was at {sha}) but did not "
                          f"remove its branch.{branch} settings")
        removed = remove_branch_config(root, branch, runner)
        state["local"] = f"deleted the local branch {branch} (it was at {sha})"
        done(f"Deleted the local branch {branch} (it was at {sha})"
             + (f" and its branch.{branch} settings." if removed else "."))
    except subprocess.CalledProcessError as exc:
        # first words only, as prepare_main prints a failed command
        raise fail(f"{' '.join(exc.cmd[:3])} failed ({exc.returncode}): "
                   f"{(exc.stderr or '').strip()}") from exc
    except OSError as exc:
        raise fail(f"{type(exc).__name__}: {exc}") from exc


@dataclass(frozen=True)
class Prepared:
    base: str
    main_version: str
    bump: str
    version: str
    branch: str
    fragments: list[Fragment]
    files: dict[str, str]  # path -> new text (version rewrites and the notes file)
    delete: list[str]  # fragment paths to remove
    main_sha: str  # HEAD at the checks; a real run refuses unless it is main on GitHub
    stale: ReleasePr | None = None  # the open release PR --replace-release-pr closes
    stale_local: bool = False  # whether the stale PR's branch exists locally at the checks


def pr_body(p: Prepared, plugin: str) -> str:
    frags = "\n".join(f"- `{f.name}` ({f.bump})" for f in p.fragments)
    replaces = (
        f"It replaces release PR #{p.stale.number}: the run that made it closed that PR and "
        f"deleted its branch `{p.stale.branch}` (at `{p.stale.head_sha}`).\n\n"
        if p.stale else "")
    return (
        f"Release {plugin} v{p.version} ({p.bump}), made by "
        f"`tooling/release_plugins.py prepare` from main at commit `{p.main_sha}` and "
        f"{len(p.fragments)} release-notes fragment(s):\n\n{frags}\n\n{replaces}"
        f"Base version {p.base}: the higher of main's plugin.json version "
        f"({p.main_version}) and the highest {plugin} release or `{plugin}--v*` tag on GitHub. "
        f"The PR sets the version "
        f"in plugin.json, every skill's `metadata.version`, the `VERSION` of each "
        f"director-mode script in `DIRECTOR_SCRIPTS` and the {plugin} row of README.md; adds "
        f"`{NOTES_DIR}/{tag_for(plugin, p.version)}.md`; deletes the fragments.\n\n"
        "Merging it publishes the release through `release.yml`. Code that merged to main "
        "after this PR opened ships under this version but is not in its notes: if anything "
        "has merged since, run `python3 tooling/release_plugins.py prepare "
        f"{REPLACE_FLAG}` from a checkout of main before merging, which closes this PR, "
        "deletes its branch and opens a new release PR.\n"
    )


def ls_remote_shas(output: str, ref: str) -> list[str]:
    """The SHA column of each `git ls-remote` line whose ref column is exactly `ref`.

    ls-remote takes its ref arguments as patterns that also match at a slash boundary
    (`refs/heads/main` matches `refs/heads/x/refs/heads/main`), so the ref is compared whole.
    """
    shas = []
    for line in output.splitlines():
        sha, tab, name = line.partition("\t")
        if tab and name == ref:
            shas.append(sha)
    return shas


def staging_problems(root: Path, files: list[str], delete: list[str],
                     runner: Callable[..., str] = run) -> list[str]:
    """Paths `git add` could not stage, found before anything is written or deleted.

    A file prepare would write must not be untracked and ignored (`git check-ignore` says
    nothing about a tracked path, so exit 1 there means "git will take it"). A file it would
    delete must be tracked: an untracked one, ignored or not, would be removed with no way
    for `git add` to record it, losing the only copy. Any other exit status is an error.
    """
    problems = []
    for rel in files:
        try:
            runner(["git", "check-ignore", "-q", "--", rel], cwd=root)
        except subprocess.CalledProcessError as exc:
            if exc.returncode != 1:
                raise
            continue
        problems.append(f"{redact(shlex.quote(rel))} would be written, but git ignores it and "
                        "does not track it, so it could not be staged")
    for rel in delete:
        try:
            runner(["git", "ls-files", "--error-unmatch", "--", rel], cwd=root)
        except subprocess.CalledProcessError as exc:
            if exc.returncode != 1:
                raise
            problems.append(f"{redact(shlex.quote(rel))} would be deleted, but git does not "
                            "track it, so the deletion could not be staged and the only copy "
                            "would be lost")
    return problems


def prepare_checks(root: Path, repo: str, runner: Callable[..., str] = run,
                   replace: bool = False) -> tuple[Prepared | None, list[str], list[str]]:
    """Read everything, change nothing.

    Returns (prepared, problems, checkout_problems). `problems` hold in any mode;
    `checkout_problems` (dirty tree, HEAD not at main on GitHub, branch name taken, a file
    `git add` could not stage, a local branch --replace-release-pr could not delete) stop a
    real run but only get printed by --dry-run. prepared is None when a problem leaves the
    version unknown. `runner` covers the git calls; the GitHub reads (fetch_releases,
    open_release_prs) call `run` directly. Every git read of GitHub (the `dv--v*` tags, main's
    tip, the branch name, with `replace` the open release PR's branch) goes to
    `github_url(repo)`; origin is never named or read. First of all, a git URL
    rewrite setting that applies to that URL stops it, in any mode, as does a check that
    cannot read those settings (`url_rewrite_problems`).

    With `replace`, one open release PR whose head is in `repo`, is named
    `release/dv-v<version>` and has a head SHA becomes `prepared.stale`. Its branch on GitHub
    not at the PR's head commit is a problem; its local branch at another commit, or in a
    worktree's use, is a checkout problem. Two or more open release PRs are a problem.
    """
    url = github_url(repo)
    problems: list[str] = []
    checkout: list[str] = []
    rewrites = url_rewrite_problems(root, url, runner)
    if rewrites:  # before any network git call: git would send them somewhere else
        return None, rewrites, checkout
    link_problems = input_symlink_problems(root)
    if link_problems:  # before any read that could follow a symlink
        return None, link_problems, checkout
    try:
        plugin = next((p for p in read_plugins(root) if p.name == RELEASE_PLUGIN), None)
    except ReleaseError as exc:
        return None, exc.problems, checkout
    if plugin is None:
        return None, [f"no plugins/{RELEASE_PLUGIN}/ directory"], checkout

    try:
        fragments = read_fragments(root)
        if not fragments:
            problems.append(f"no release-notes fragments in {FRAGMENTS_DIR}/ (nothing to release)")
    except ReleaseError as exc:
        fragments = []
        problems += exc.problems

    prs = open_release_prs(repo)
    stale = None
    if not replace:
        # name the flag only where it would go ahead: one PR, which it can replace
        hint = (f", or run this command again with {REPLACE_FLAG} to close it and delete its "
                "branch"
                if len(prs) == 1 and not release_pr_problems(prs[0], repo) else "")
        for pr in prs:
            problems.append(f"a release PR is already open: #{pr.number} from {pr.branch}; "
                            f"merge or close it first{hint}")
    elif len(prs) > 1:
        listed = ", ".join(f"#{pr.number} from {pr.branch}" for pr in prs)
        problems.append(f"{len(prs)} release PRs are open ({listed}); {REPLACE_FLAG} replaces "
                        "one, so it closes and deletes nothing")
    elif prs:
        pr_problems = release_pr_problems(prs[0], repo)
        problems += pr_problems
        stale = None if pr_problems else prs[0]
    if not fragments:
        return None, problems, checkout
    published, drafts = fetch_releases(repo)
    # a `dv--v<x>` tag with no release counts too, so the next version is above each listed one
    tags = ls_remote_tags(runner(["git", "ls-remote", "--tags", url,
                                  f"refs/tags/{plugin.name}--v*"], cwd=root))
    base = base_version(plugin.version, published | drafts | tags, plugin.name)
    bump = largest_bump(fragments)
    version = next_version(base, bump)
    branch = f"{RELEASE_BRANCH_PREFIX}{version}"

    stale_local = False
    if stale is not None:
        ref = f"refs/heads/{stale.branch}"
        on_github = ls_remote_shas(runner(["git", "ls-remote", "--heads", url, stale.branch],
                                          cwd=root), ref)
        if on_github != [stale.head_sha]:
            problems.append(
                f"release PR #{stale.number}'s branch {stale.branch} on GitHub in {repo} is "
                f"{'at ' + ', '.join(on_github) if on_github else 'not there'}, not at the PR's "
                f"head {stale.head_sha}; {REPLACE_FLAG} deletes it only at that commit, so it "
                "closes and deletes nothing")
        local = local_branch_sha(root, stale.branch, runner)
        stale_local = local is not None
        if local is not None and local != stale.head_sha:
            checkout.append(
                f"the local branch {stale.branch} is at {local}, not at release PR "
                f"#{stale.number}'s head {stale.head_sha}; {REPLACE_FLAG} deletes it only at "
                "that commit")
        elif local is not None:
            busy = local_branch_busy(root, stale.branch, runner)
            if busy:
                checkout.append(f"{busy}; {REPLACE_FLAG} deletes the local branch "
                                f"{stale.branch} only when no worktree uses it")
    # the branch --replace-release-pr deletes is not a taken name: the checks above cover it
    replacing = stale is not None and stale.branch == branch

    # checkout state: a real run builds the PR from HEAD, so HEAD must be main on GitHub
    if runner(["git", "status", "--porcelain"], cwd=root).strip():
        checkout.append("the working tree is not clean")
    head = runner(["git", "rev-parse", "HEAD"], cwd=root).strip()
    remote_main = ls_remote_shas(
        runner(["git", "ls-remote", url, "refs/heads/main"], cwd=root), "refs/heads/main")
    if len(remote_main) > 1:
        checkout.append(f"main on GitHub in {repo} is ambiguous (ls-remote listed it "
                        f"{len(remote_main)} times), so HEAD ({head[:12]}) was not compared")
    elif not remote_main or not SHA_RE.fullmatch(remote_main[0]):
        checkout.append(f"main on GitHub in {repo} is unreadable, so HEAD ({head[:12]}) "
                        "was not compared")
    elif remote_main[0] != head:
        checkout.append(
            f"HEAD ({head[:12]}) is not main on GitHub in {repo} ({remote_main[0][:12]}); "
            f"run it from a checkout of {repo}'s main"
        )
    if runner(["git", "branch", "--list", branch], cwd=root).strip() and not replacing:
        checkout.append(f"local branch {branch} already exists")
    if ls_remote_shas(runner(["git", "ls-remote", "--heads", url, branch], cwd=root),
                      f"refs/heads/{branch}") and not replacing:
        checkout.append(f"branch {branch} already exists on GitHub in {repo}")

    if problems:
        return None, problems, checkout
    try:
        files = rewrite_versions(root, plugin.name, plugin.version, version)
    except ReleaseError as exc:
        return None, exc.problems, checkout
    notes_rel = f"{NOTES_DIR}/{tag_for(plugin.name, version)}.md"
    if (root / notes_rel).exists():
        problems.append(f"{notes_rel} already exists")
        return None, problems, checkout
    files[notes_rel] = release_notes_text(plugin.name, version, base, bump, fragments)
    delete = [f"{FRAGMENTS_DIR}/{f.name}" for f in fragments]
    # every path a real run would write or delete, checked before it creates a branch
    link_problems = [x for x in (symlink_problem(root, rel) for rel in [*files, *delete]) if x]
    if link_problems:
        return None, link_problems, checkout
    checkout += staging_problems(root, [*files], delete, runner)
    return Prepared(base, plugin.version, bump, version, branch, fragments, files, delete,
                    main_sha=head, stale=stale, stale_local=stale_local), problems, checkout


def apply_prepared(root: Path, repo: str, p: Prepared, progress: Progress,
                   runner: Callable[..., str] = run) -> str:
    """Branch, write, commit, push, open the PR. Returns the PR's URL line.

    Each step it finishes goes into `progress.done`, so a failure can be reported by how far
    the run got. It leaves the checkout on the release branch; prepare_main switches back. The
    push goes to `github_url(repo)` as one explicit refspec, without `-u`, so no remote's
    settings (several push URLs, a pushurl, another repository) decide where the branch lands
    and the push gives the branch no upstream (nor does `--no-track`; the module docstring says
    what neither covers). Just before it, the URL rewrite check runs again on the new
    branch, since an `includeIf "onbranch:..."` file can apply a rewrite there that the check on
    main did not see.
    """
    url = github_url(repo)
    # --no-track: a branch.autoSetupMerge setting would give the branch an upstream
    runner(["git", "switch", "--no-track", "-c", p.branch], cwd=root)
    progress.done = "branch"
    try:
        for rel, text in p.files.items():
            # newline="" so the text's own line endings are kept as they are
            with open(root / rel, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
        for rel in p.delete:
            (root / rel).unlink()
    except OSError as exc:
        # tells prepare_main this is the write phase: the branch exists, nothing is committed
        raise WritePhaseError(exc) from exc
    progress.done = "files"
    runner(["git", "add", "--", *p.files, *p.delete], cwd=root)
    # -z: git quotes unusual file names otherwise, and the sets would differ for no reason.
    # --no-renames: a long lone fragment and the notes file can pair as a rename, which
    # lists only the new name, and the planned set holds both.
    staged = set(runner(["git", "diff", "--cached", "--name-only", "--no-renames", "-z"],
                        cwd=root).split("\0")) - {""}
    expected = set(p.files) | set(p.delete)
    if staged != expected:
        raise ReleaseError([
            "the staged diff is not the planned set of files (extra: "
            f"{sorted(staged - expected)}, missing: {sorted(expected - staged)}); "
            f"nothing was pushed. The branch {p.branch} holds the changes."
        ])
    title = f"Release {RELEASE_PLUGIN} v{p.version}"
    # the body goes in the commit message too, so `gh pr create --fill` can rebuild the PR
    runner(["git", "commit", "-q", "-m", f"{title}\n\n{pr_body(p, RELEASE_PLUGIN)}"], cwd=root)
    progress.done = "commit"
    rewrites = url_rewrite_problems(root, url, runner)
    if rewrites:
        raise ReleaseError([*rewrites, f"nothing was pushed; the commit is on the local branch "
                                       f"{p.branch}"])
    runner(["git", "push", url, f"refs/heads/{p.branch}:refs/heads/{p.branch}"], cwd=root)
    progress.done = "push"
    opened = runner([
        "gh", "pr", "create", "--repo", repo, "--base", "main", "--head", p.branch,
        "--title", title, "--body", pr_body(p, RELEASE_PLUGIN),
    ], cwd=root).strip()
    progress.pr, progress.done = opened, "pr"
    return opened


def prepare_main(argv: list[str], runner: Callable[..., str] = run) -> int:
    ap = argparse.ArgumentParser(
        prog="release_plugins.py prepare",
        description="Turn docs/release-notes/unreleased/*.md into a dv release PR "
                    "(branch release/dv-v<next>, pushed to https://github.com/OWNER/NAME.git, "
                    "opened with gh pr create). Apart from the default repository lookup "
                    "(no --repo and no GITHUB_REPOSITORY: gh repo view reads the checkout's "
                    "remotes), origin is not read.",
    )
    ap.add_argument("--dry-run", action="store_true",
                    help="print the next version and the files it would change; close, delete, "
                         "write and push nothing")
    ap.add_argument("--repo", help="OWNER/NAME of the repository to release, which is where the "
                                   "branch is pushed and the PR opened (default: GITHUB_REPOSITORY, "
                                   "else the gh default)")
    ap.add_argument("--root", default=".", help="checkout of that repository's main to read and "
                                                "change (default: .)")
    ap.add_argument(REPLACE_FLAG, action="store_true",
                    help="first close the one open release PR in --repo and delete its "
                         "release/dv-v<version> branch on GitHub and locally, each only at the "
                         "PR's head commit, then make the new one; refuses, changing nothing, "
                         "when two or more are open or the one open cannot be replaced safely "
                         "(the module docstring lists when); with none open it runs as usual")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    progress = None  # set once a real run is about to make its branch
    prepared = None
    repo = args.repo

    def stopped() -> str:
        """The line to print after the error lines: whether anything changed, and if so the
        facts for the last step done and where the checkout is (switched back when safe)."""
        if progress is None:
            return "prepare changed nothing."
        _, where = return_to_start(root, prepared.branch, progress, runner)
        made: str | None = ""
        if progress.done == "checks":  # did git make the branch before `git switch -c` failed?
            try:
                made = local_branch_sha(root, prepared.branch, runner) or ""
            except (subprocess.CalledProcessError, OSError, ValueError) as exc:
                say_error(redact(f"could not read whether {prepared.branch} exists: "
                                 f"{failure_text(exc)}"))
                made = None
        return redact(f"{stop_text(root, repo, prepared, progress, made)} {where}")

    try:
        repo = args.repo or detect_repo(root)
        prepared, problems, checkout = prepare_checks(root, repo, runner,
                                                      replace=args.replace_release_pr)
        if prepared is None or problems:
            raise ReleaseError(problems or ["could not work out the release"])
        if checkout and not args.dry_run:
            raise ReleaseError(checkout)
        stale = prepared.stale
        if args.replace_release_pr and stale is None:
            print(f"note: no release PR is open in {repo}, so {REPLACE_FLAG} closes and deletes "
                  "nothing; this run makes a release PR as it does without the flag.")
        if args.dry_run:
            print(f"{RELEASE_PLUGIN}: main {prepared.main_version}, base {prepared.base}, "
                  f"largest bump {prepared.bump} -> {prepared.version}")
            for f in prepared.fragments:
                print(f"fragment {f.name}: {f.bump}")
            for note in checkout:
                print(f"note: a real run would refuse: {note}")
            if stale is not None:
                local = (f", then delete the local branch {stale.branch} and its "
                         f"branch.{stale.branch} settings if it points at that commit and no "
                         "worktree uses it." if prepared.stale_local else
                         f". There is no local branch {stale.branch} to delete; any "
                         f"branch.{stale.branch} settings left would be removed.")
                print(f"Would close release PR #{stale.number} in {repo}, then delete "
                      f"{stale.branch} on GitHub in {repo} if it still points at "
                      f"{stale.head_sha}{local}")
            print(f"Would create branch {prepared.branch}, push it to {repo} on GitHub and open "
                  f"a PR titled \"Release {RELEASE_PLUGIN} v{prepared.version}\".")
            print(f"Would change {len(prepared.files) + len(prepared.delete)} files:")
            for rel in sorted(prepared.files):
                print(f"  {'A' if rel.startswith(NOTES_DIR + '/' + RELEASE_PLUGIN + '--v') else 'M'} {rel}")
            for rel in prepared.delete:
                print(f"  D {rel}")
            print("Dry run: nothing was closed, deleted, written or pushed.")
            return 0
        # the commit the new branch starts from, recorded before anything changes
        start = runner(["git", "rev-parse", "HEAD"], cwd=root).strip()
        if not SHA_RE.fullmatch(start):
            raise ReleaseError([f"git rev-parse HEAD gave {start!r}, not a commit SHA"])
        if start != prepared.main_sha:  # the PR body names the commit the checks saw
            raise ReleaseError([f"HEAD moved from {prepared.main_sha} to {start} after the "
                                "checks"])
        # where the run ends: the branch HEAD is on, or this commit for a detached HEAD
        start_ref = symbolic_head(root, runner) or start
        if stale is not None:
            try:
                replace_release_pr(root, repo, stale, runner)
            except ReplaceError as exc:
                say_error(exc.error)
                print(exc.facts, file=sys.stderr)
                return 1
        progress = Progress(start, start_ref)
        print(apply_prepared(root, repo, prepared, progress, runner), flush=True)
        back, where = return_to_start(root, prepared.branch, progress, runner)
        if back:
            print(redact(where))
            return 0
        print(redact(f"The release PR for {prepared.branch} is open. {where}"), file=sys.stderr)
        return 1
    except ReleaseError as exc:
        for problem in exc.problems:
            say_error(problem)
        print(stopped(), file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        say_error(redact(failure_text(exc)))
        print(stopped(), file=sys.stderr)
        return 1
    except WritePhaseError as exc:
        say_error(redact(f"could not write or delete a file: {exc.cause}"))
        print(stopped(), file=sys.stderr)
        return 1
    except OSError as exc:
        # the runner itself failed to start (git or gh missing, say), or a file operation
        # outside the write phase; `progress` says which step it reached
        say_error(redact(failure_text(exc)))
        print(stopped(), file=sys.stderr)
        return 1


# --- pr-check: the release-notes rules for a pull request (VIL-1463) ------------


REGULAR_FILE_MODES = ("100644", "100755")
# end of a version line: an optional trailing YAML/Python comment, then LF or CRLF (as in
# rewrite_versions)
VERSION_EOL = r"(?=[ \t]*(?:#[^\n]*)?\r?$)"


@dataclass(frozen=True)
class Change:
    """One file in `git diff --raw -z --no-renames --no-abbrev <merge base> <head>`."""

    status: str  # A, M, D or T (renames are off, so there is no R or C)
    path: str  # repo-relative; bytes that are not UTF-8 are kept as surrogates
    new_mode: str  # 000000 when deleted
    old_blob: str  # 40 zeros when added
    new_blob: str  # 40 zeros when deleted
    old_mode: str = ""  # 000000 when added


def parse_raw_diff(out: bytes) -> list[Change]:
    """The changes in `git diff --raw -z --no-renames --no-abbrev` output.

    Each record is `:<old mode> <new mode> <old blob> <new blob> <status>`, NUL, the path, NUL.
    A record it cannot read, or a status other than A, M, D or T, raises ValueError, so the
    check fails rather than skip a file.
    """
    fields = out.split(b"\0")
    if fields[-1] == b"":
        fields.pop()
    if len(fields) % 2:
        raise ValueError("git diff --raw -z output ends with a record that has no path")
    changes = []
    for meta, path in zip(fields[0::2], fields[1::2]):
        parts = meta.decode("ascii").split(" ")
        if (len(parts) != 5 or not parts[0].startswith(":") or parts[4] not in ("A", "M", "D", "T")
                or not all(SHA_RE.fullmatch(p) for p in parts[2:4])):
            raise ValueError(f"cannot read the git diff --raw record {meta!r}")
        changes.append(Change(status=parts[4], path=path.decode("utf-8", "surrogateescape"),
                              new_mode=parts[1], old_blob=parts[2], new_blob=parts[3],
                              old_mode=parts[0][1:]))
    return changes


def fragment_name(rel: str) -> str | None:
    """The file name when `rel` is a fragment `prepare` reads (`<FRAGMENTS_DIR>/<name>.md`, not
    in a subdirectory), else None."""
    name = rel.removeprefix(FRAGMENTS_DIR + "/")
    return name if name != rel and "/" not in name and name.endswith(".md") else None


def odd_fragment_entry(rel: str) -> str | None:
    """Why a file at `rel` would stop `prepare` reading the fragments, or None: a file where it
    reads the fragments directory (or a directory above it), or a file inside a directory
    `<FRAGMENTS_DIR>/<name>.md`, which `prepare`'s `*.md` glob takes for a fragment and cannot
    read as text. git records files only, so a file at either place means no directory there."""
    if FRAGMENTS_DIR == rel or FRAGMENTS_DIR.startswith(rel + "/"):
        return "a file where the release-notes fragments directory should be"
    folded, home = rel.casefold(), FRAGMENTS_DIR.casefold()
    if not rel.startswith(FRAGMENTS_DIR + "/") and (
            folded == home or folded.startswith(home + "/") or home.startswith(folded + "/")):
        # a checkout on a case-insensitive file system, as on macOS, merges the two
        return f"differs from {FRAGMENTS_DIR} only in letter case"
    name, slash, _ = rel.removeprefix(FRAGMENTS_DIR + "/").partition("/")
    if rel.startswith(FRAGMENTS_DIR + "/") and slash and name.endswith(".md"):
        return f"inside a directory named {one_line_quote(name)}, which `prepare` reads as a fragment"
    return None


def version_place(rel: str, plugin: str = RELEASE_PLUGIN) -> str | None:
    """The kind of version place `rel` is, or None: "manifest" (the plugin's plugin.json),
    "skill" (a skill's SKILL.md), "script" (a director-mode script with a `VERSION` constant) or
    "readme" (README.md, for the plugin's row). These are the files rewrite_versions changes."""
    parts = rel.split("/")
    if rel == f"plugins/{plugin}/.claude-plugin/plugin.json":
        return "manifest"
    if len(parts) == 5 and parts[:3] == ["plugins", plugin, "skills"] and parts[4] == "SKILL.md":
        return "skill"
    if rel in {f"plugins/{plugin}/skills/director-mode/scripts/{s}" for s in DIRECTOR_SCRIPTS}:
        return "script"
    if rel == "README.md":
        return "readme"
    return None


def version_readings(kind: str, text: str, plugin: str = RELEASE_PLUGIN) -> tuple[str, ...] | None:
    """Every version value a place of `kind` holds, in order, read where rewrite_versions writes
    it: plugin.json's top-level `"version"`, `version` under a SKILL.md's frontmatter
    `metadata:` mapping, a script's `VERSION = "..."` line, the version cell of the plugin's
    README.md row. Any value is read, not only MAJOR.MINOR.PATCH, so a change to any value
    shows. None for a SKILL.md with no frontmatter `metadata:` mapping to read.
    """
    def values(pattern: str, region: str, group: int = 1, keep=lambda m: True) -> tuple[str, ...]:
        return tuple(m[group] for m in re.finditer(pattern, region, re.MULTILINE) if keep(m))

    if kind == "manifest":
        top = _top_level_strings(text)
        return values(r'^\s*("version":\s*")([^"\\\n]*)(")', text, 2, lambda m: m.start(1) in top)
    if kind == "skill":
        span = _metadata_span(text)
        if span is None:
            return None
        lo, hi, indent = span
        return values(rf'^{re.escape(indent)}version:[ \t]*["\']?([^"\'\s#]*)["\']?[ \t]*'
                      + VERSION_EOL, text[lo:hi])
    if kind == "script":
        return values(r'^VERSION = "([^"\n]*)"' + VERSION_EOL, text)
    if kind == "readme":
        p = re.escape(plugin)
        return values(rf"^\| \[`{p}`\]\(plugins/{p}/\) \| `([^`\n]*)` \|", text)
    raise ValueError(f"no version place kind {kind!r}")


def version_shape(kind: str, text: str) -> tuple[str, ...]:
    """What else in a version place can carry a version that version_readings does not read:
    for plugin.json, the number of top-level `version` keys and the value a JSON parser takes
    (the last one, an escaped key included); for a SKILL.md, every frontmatter line that sets a
    `version` key at any depth, and the number of `metadata:` keys; for a script, every line that
    starts `VERSION`. Compared before and after, so a second key or line shows as a change."""
    if kind == "manifest":
        tops: list[list] = []
        try:
            json.loads(text, object_pairs_hook=lambda pairs: tops.append(pairs) or dict(pairs))
        except ValueError:
            return ("JSON that does not parse",)
        pairs = tops[-1] if tops and text.lstrip().startswith("{") else []
        values = [v for k, v in pairs if k == "version"]
        return (f"{len(values)} top-level version key(s)",
                f"parsed {json.dumps(values[-1]) if values else 'none'}")
    if kind == "skill":
        front = re.match(r"---[ \t]*\r?\n(.*?\n)---[ \t]*(?:\r?\n|$)", text, re.DOTALL)
        body = front[1] if front else ""
        lines = re.findall(r"""^[ \t]*["']?version["']?[ \t]*:.*?(?=\r?$)""", body, re.MULTILINE)
        metadata = len(re.findall(r"^metadata[ \t]*:", body, re.MULTILINE))
        return (*(line.strip() for line in lines), f"{metadata} metadata key(s)")
    if kind == "script":
        return tuple(line.strip() for line in re.findall(r"^[ \t]*VERSION\b.*?(?=\r?$)", text,
                                                          re.MULTILINE))
    return ()


def _readings_text(readings: tuple[str, ...] | None) -> str:
    if readings is None:
        return "no frontmatter metadata mapping"
    return ", ".join(one_line_quote(v) for v in readings) or "no version"


def is_release_pr(head_ref: str, head_repo: str, repo: str) -> bool:
    """Whether a PR is a release PR: its head is `release/dv-v<version>` in `repo` itself. A PR
    from a fork can carry that head name, and gets the ordinary rules. GitHub compares repository
    names without regard to case, so this does too (as release_pr_problems does)."""
    return (bool(RELEASE_BRANCH_RE.fullmatch(head_ref)) and head_repo != ""
            and head_repo.lower() == repo.lower())


@dataclass(frozen=True)
class ReleasePlan:
    """What `prepare` would write for a release PR made at a commit (release_plan)."""

    version: str
    base: str
    bump: str
    files: dict[str, str]  # path -> text: every version place rewrite_versions changes, the notes
    delete: list[str]  # the fragments it releases
    notes: str  # the notes file's path, the one file it adds


def release_plan(tree: Path, tags: Iterable[str],
                 plugin: str = RELEASE_PLUGIN) -> tuple[ReleasePlan | None, list[str]]:
    """(the plan, []) `prepare` makes from the files in `tree`, or (None, why it would refuse).

    `tree` holds the files `prepare` reads, as they were at the commit (release_inputs writes
    them); `tags` is every `<plugin>--v*` release and tag name it would see. The same calls in
    the same order as prepare_checks: read_plugins, read_fragments, base_version, largest_bump,
    next_version, rewrite_versions and release_notes_text, and its refusal of a notes file that
    already exists, with its symlink checks before and after (input_symlink_problems, then
    symlink_problem on every path it would write or delete).
    """
    link_problems = input_symlink_problems(tree, plugin)
    if link_problems:  # before any read that could follow a symlink, as prepare_checks
        return None, link_problems
    try:
        found = next((p for p in read_plugins(tree) if p.name == plugin), None)
        if found is None:
            return None, [f"no plugins/{plugin}/ directory"]
        fragments = read_fragments(tree)
        if not fragments:
            return None, [f"no release-notes fragments in {FRAGMENTS_DIR}/ (nothing to release)"]
        base = base_version(found.version, tags, found.name)
        bump = largest_bump(fragments)
        version = next_version(base, bump)
        files = rewrite_versions(tree, found.name, found.version, version)
    except ReleaseError as exc:
        return None, exc.problems
    notes = f"{NOTES_DIR}/{tag_for(found.name, version)}.md"
    if (tree / notes).exists():
        return None, [f"{notes} already exists"]
    files[notes] = release_notes_text(found.name, version, base, bump, fragments)
    delete = [f"{FRAGMENTS_DIR}/{f.name}" for f in fragments]
    link_problems = [x for x in (symlink_problem(tree, rel) for rel in [*files, *delete]) if x]
    if link_problems:
        return None, link_problems
    return ReleasePlan(version, base, bump, files, delete, notes), []


def release_inputs(root: Path, commit: str, dest: Path,
                   plugin: str = RELEASE_PLUGIN) -> list[str]:
    """Rebuild under `dest` what a checkout of `commit` shows `prepare` in plugins/, README.md and
    docs/, so release_plan meets each entry as `prepare` would: a directory for each directory,
    an empty directory for each submodule (a fresh clone leaves it so), a symlink for each
    symlink (pointing to a path that does not exist, never to the PR's target: release_plan,
    like `prepare`, refuses a symlink on an input path before reading through it), the bytes git
    stores for each file `prepare` reads (each plugin's `.claude-plugin/plugin.json`, the plugin's
    `skills/*/SKILL.md`, the director-mode scripts, README.md, the fragments directory's `*.md`),
    so line endings are kept, and an empty file for each other file (`prepare` only lists those
    or checks they exist). Returns why it cannot, writing nothing more: a `.gitattributes`
    anywhere in `commit` (it could make a checkout differ from the stored bytes read here), or a
    path a checkout would not write (an empty, `.`, `..` or `.git` part).
    """
    skills = f"plugins/{plugin}/skills/"
    scripts = {f"{skills}director-mode/scripts/{s}" for s in DIRECTOR_SCRIPTS}

    def read_by_prepare(rel: str, parts: list[str]) -> bool:
        return (rel in scripts or rel == "README.md"
                or (len(parts) == 4 and parts[0] == "plugins"
                    and parts[2:] == [".claude-plugin", "plugin.json"])
                or (len(parts) == 5 and rel.startswith(skills) and parts[4] == "SKILL.md")
                or (len(parts) == 4 and rel.startswith(FRAGMENTS_DIR + "/")
                    and rel.endswith(".md")))

    dest.mkdir(parents=True, exist_ok=True)
    problems = [f"{one_line_quote(rel)} is at this PR's merge base, and a .gitattributes can make "
                "a checkout (what `prepare` reads) differ from the files as git stores them (what "
                "the gate reads), so the gate cannot check a release PR there"
                for rel in (p.decode("utf-8", "surrogateescape") for p in git_bytes(
                    root, "ls-tree", "-r", "-t", "-z", "--full-tree", "--name-only", commit
                ).split(b"\0") if p)
                if rel.rsplit("/", 1)[-1].casefold() == ".gitattributes"]
    nowhere = dest.with_name(dest.name + ".absent")  # every symlink's target; never created
    if problems or nowhere.exists() or nowhere.is_symlink():
        return problems or [f"{nowhere} exists, so the symlinks could point somewhere"]
    listing = git_bytes(root, "ls-tree", "-r", "-t", "-z", "--full-tree", commit, "--",
                        "plugins", "README.md", "docs")
    for record in listing.split(b"\0"):
        if not record:
            continue
        meta, _, path = record.partition(b"\t")
        mode, _kind, sha = meta.decode("ascii").split(" ")
        rel = path.decode("utf-8", "surrogateescape")
        parts = rel.split("/")
        if any(part in ("", ".", "..") or part.casefold() == ".git" for part in parts):
            return [f"{one_line_quote(rel)} at this PR's merge base is a path a checkout would "
                    "not write, so `prepare` could not run there and the gate cannot check a "
                    "release PR there"]
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if mode in ("040000", "160000"):  # a directory; a submodule, as a fresh clone leaves it
            target.mkdir(exist_ok=True)
        elif mode == "120000":
            target.symlink_to(nowhere)
        elif read_by_prepare(rel, parts):
            target.write_bytes(git_bytes(root, "cat-file", "blob", sha))
        else:
            target.touch()
    return []


def release_pr_problems_in(changes: list[Change], read_blob: Callable[[str], bytes],
                           version: str, left: list[str], plan: ReleasePlan | None,
                           refusals: list[str], on_main: Iterable[str] = ()
                           ) -> tuple[list[str], list[str]]:
    """(problems, facts) for a release PR for `version` (its branch's version). It must leave no
    fragment after it merges (`left`), and its changes must be exactly what `prepare` writes
    from the merge base (`plan`, from release_plan; `refusals` when prepare would refuse there):
    the same version, every file in plan.files changed or added to that exact text with its mode
    kept (the notes file added as 100644), every fragment in plan.delete deleted, and nothing
    else. `on_main` is the version places on the default branch now; each must be one the plan
    changes, or the merged tree would keep it at the old version."""
    problems: list[str] = []
    facts: list[str] = []
    if left:
        names = ", ".join(one_line_quote(n) for n in left)
        problems.append(
            f"this release PR would leave {len(left)} release-notes fragment(s) in "
            f"{FRAGMENTS_DIR}/ after it merges ({names}); a release PR deletes every fragment "
            "it releases. One that merged to main after `prepare` made this PR is not in its "
            f"notes: replace the PR with `python3 tooling/release_plugins.py prepare {REPLACE_FLAG}`, "
            "run from a checkout of main")
    else:
        facts.append(f"no release-notes fragment is left in {FRAGMENTS_DIR}/")
    if plan is None:
        problems += [f"at this PR's merge base, `prepare` would refuse: {why}" for why in refusals]
        return problems, facts
    facts.append(f"`prepare` at the merge base would release {plan.version} (the next "
                 f"{plan.bump} after {plan.base}), deleting {len(plan.delete)} fragment(s)")
    if version != plan.version:
        problems.append(f"this release PR's branch is for {version}, but `prepare` at its merge "
                        f"base would release {plan.version} (the next {plan.bump} after "
                        f"{plan.base}); replace it with `python3 tooling/release_plugins.py "
                        f"prepare {REPLACE_FLAG}`")
    seen: set[str] = set()
    for c in changes:
        rel = one_line_quote(c.path)
        seen.add(c.path)
        if c.path in plan.delete and c.status == "D":
            continue
        if c.path in plan.files:
            added = c.path == plan.notes
            right_kind = (c.status == "A" and c.new_mode == "100644") if added else (
                c.status == "M" and c.new_mode == c.old_mode)
            try:
                same = read_blob(c.new_blob).decode("utf-8") == plan.files[c.path]
            except UnicodeDecodeError:
                same = False
            if not (right_kind and same):
                problems.append(f"this release PR {'adds' if added else 'changes'} {rel}, but not "
                                f"as `prepare` writes it for {plan.version}")
            continue
        problems.append(f"this release PR changes {rel} ({c.status}); a release PR changes only "
                        "what `prepare` writes: the version places, its notes file and the "
                        "fragment deletes. Make any other change in its own PR")
    for rel in sorted(set(plan.files) - seen):
        problems.append(f"this release PR does not change {one_line_quote(rel)}, which `prepare` "
                        f"writes for {plan.version}")
    for rel in sorted(set(plan.delete) - seen):
        problems.append(f"this release PR does not delete the fragment {one_line_quote(rel)}, "
                        "which `prepare` releases")
    for rel in sorted(set(on_main) - set(plan.files)):
        problems.append(f"{one_line_quote(rel)} on the default branch carries the version, but "
                        "it is not at this release PR's merge base, so the PR leaves it at the "
                        "old version; replace the PR with `python3 tooling/release_plugins.py "
                        f"prepare {REPLACE_FLAG}`, run from a checkout of main")
    return problems, facts


def pr_check_problems(changes: list[Change], read_blob: Callable[[str], bytes],
                      release: str | None, left: list[str], plan: ReleasePlan | None = None,
                      refusals: list[str] | None = None, on_main: Iterable[str] = (),
                      plugin: str = RELEASE_PLUGIN) -> tuple[list[str], list[str]]:
    """(problems, facts) for a PR whose own changes are `changes`.

    `read_blob` gives a blob's bytes by SHA. `release` is the version of a release PR
    (is_release_pr), whose rules are release_pr_problems_in's, with `left` from
    release_fragments_left, `plan` and `refusals` from release_plan and `on_main` the version
    places on the default branch now; None for any other PR. Any other PR deletes no fragment, every
    fragment it adds or changes is a regular file whose text parse_fragment takes, a PR that
    changes anything under plugins/<plugin>/ (in any letter case) adds a fragment or changes one's
    content, and no version place it changes reads other values, or carries its version
    differently (version_shape), than at the merge base.
    Text from the PR goes through one_line_quote or repr, so each message stays on one line.
    """
    if release is not None:
        return release_pr_problems_in(changes, read_blob, release, left, plan, refusals or [],
                                      on_main)
    problems: list[str] = []
    facts: list[str] = []
    for c in changes:
        if c.status == "D" and fragment_name(c.path):
            problems.append(
                f"this PR deletes the release-notes fragment {one_line_quote(c.path)}; only a "
                "release PR deletes fragments, since `prepare` releases the fragments on main and "
                "a deleted one's notes and bump would be lost")
        elif c.status != "D" and odd_fragment_entry(c.path):
            problems.append(f"{one_line_quote(c.path)}: {odd_fragment_entry(c.path)}; the next "
                            "`prepare` run would fail on it")
    fragments = [c for c in changes if c.status != "D" and fragment_name(c.path)]
    for c in fragments:
        rel = one_line_quote(c.path)
        if c.new_mode not in REGULAR_FILE_MODES:
            problems.append(f"{rel} is not a regular file (mode {c.new_mode}); a release-notes "
                            "fragment is a plain Markdown file")
            continue
        try:
            # newlines as prepare's read_text reads them: CRLF and a lone CR are line ends
            raw = read_blob(c.new_blob).decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            problems.append(f"{rel}: not UTF-8 text")
            continue
        parsed, why = parse_fragment(fragment_name(c.path) or "", raw)
        if parsed is None:
            problems.append(f"{rel}: {why}")
        else:
            facts.append(f"release-notes fragment {rel}: bump {parsed.bump}")
    # a mode change alone (same content) does not count as adding or changing a fragment
    counted = [c for c in fragments if c.status == "A" or c.new_blob != c.old_blob]
    dv_prefix = f"plugins/{plugin}/".casefold()
    if any(c.path.casefold().startswith(dv_prefix) for c in changes):
        facts.append(f"this PR changes plugins/{plugin}/")
        if not counted:
            problems.append(
                f"this PR changes plugins/{plugin}/ but adds or changes no release-notes fragment: "
                f"add {FRAGMENTS_DIR}/<VIL-N>.md (its ticket's id), whose first line is "
                "`bump: patch`, `bump: minor` or `bump: major` and whose other lines are the notes "
                "text (AGENTS.md, \"Releases publish themselves\")")
    else:
        facts.append(f"this PR changes nothing under plugins/{plugin}/")

    changed_places = 0
    for c in changes:
        kind = version_place(c.path, plugin)
        if kind is None or c.status not in ("M", "T"):  # an added or deleted place is not compared
            continue
        old_text, new_text = (read_blob(sha).decode("utf-8", "replace")
                              for sha in (c.old_blob, c.new_blob))
        old, new = (version_readings(kind, text, plugin) for text in (old_text, new_text))
        if old != new:
            changed_places += 1
            problems.append(
                f"this PR changes the {plugin} version in {one_line_quote(c.path)} "
                f"({_readings_text(old)} on the base, {_readings_text(new)} here); a {plugin} PR "
                "changes no version: its fragment's bump line says how much the release raises "
                "it, and the release PR made by `tooling/release_plugins.py prepare` sets it")
            continue
        old_shape, new_shape = version_shape(kind, old_text), version_shape(kind, new_text)
        if old_shape != new_shape:
            changed_places += 1
            problems.append(
                f"this PR changes how {one_line_quote(c.path)} carries the {plugin} version "
                f"({'; '.join(map(one_line_quote, old_shape))} on the base, "
                f"{'; '.join(map(one_line_quote, new_shape))} here); a {plugin} PR changes no "
                "version, in a second key or line either")
    if not changed_places:
        facts.append("no version place changes")
    return problems, facts


def git_bytes(root: Path, *args: str) -> bytes:
    """A git command's standard output as bytes (paths need not be UTF-8)."""
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


PR_HEAD_REF_NAME = "refs/pr-check/head"  # where pr-check fetches the PR's head commit, as data


def release_fragments_left(on_base: Iterable[str], changes: list[Change]) -> list[str]:
    """The fragment file names a release PR would leave after it merges: those on the default
    branch that it does not delete, and those it adds or changes."""
    deleted = {fragment_name(c.path) for c in changes if c.status == "D"} - {None}
    added = {fragment_name(c.path) for c in changes if c.status != "D"} - {None}
    return sorted((set(on_base) - deleted) | added)


def pr_check_main(argv: list[str], runner: Callable[..., str] = run) -> int:
    ap = argparse.ArgumentParser(
        prog="release_plugins.py pr-check",
        description="The release-notes gate for a pull request, run by "
                    ".github/workflows/release-notes-gate.yml on pull_request_target in a checkout "
                    "of the default branch. Reads GITHUB_REPOSITORY, GITHUB_SHA, PR_HEAD_SHA, "
                    "PR_HEAD_REF and PR_HEAD_REPO from the environment, fetches the PR's head "
                    "commit as data and runs nothing from it; the module docstring says what it "
                    "checks.",
    )
    ap.add_argument("--root", default=".",
                    help="the checkout of the default branch at GITHUB_SHA (default: .)")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    env = os.environ
    try:
        try:
            repo = check_repo(env.get("GITHUB_REPOSITORY", ""))
        except ReleaseError:  # not echoed, as check_repo does
            raise ReleaseError(["GITHUB_REPOSITORY is not a valid OWNER/NAME"]) from None
        base, head = env.get("GITHUB_SHA", ""), env.get("PR_HEAD_SHA", "")
        bad = [name for name, value in (("GITHUB_SHA", base), ("PR_HEAD_SHA", head))
               if not SHA_RE.fullmatch(value)]
        if bad:  # not echoed: the value can come from anywhere
            raise ReleaseError([f"{name} is not a 40-character lowercase commit SHA" for name in bad])
        checked_out = git_bytes(root, "rev-parse", "--verify", "HEAD").decode("ascii").strip()
        if checked_out != base:
            raise ReleaseError([f"the checkout is at {checked_out}, not at GITHUB_SHA {base}, the "
                                "default branch commit this job runs from"])
        url = github_url(repo)
        rewrites = url_rewrite_problems(root, url, runner)
        if rewrites:  # git would fetch from somewhere else
            raise ReleaseError(rewrites)
        # the event's head commit, by SHA, into a ref of its own: objects only, nothing checked out
        runner(["git", "fetch", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head",
                url, f"+{head}:{PR_HEAD_REF_NAME}"], cwd=root)
        fetched = git_bytes(root, "rev-parse", "--verify",
                            PR_HEAD_REF_NAME + "^{commit}").decode("ascii").strip()
        if fetched != head:
            raise ReleaseError([f"fetching the PR's head {head} gave {fetched}"])
        try:
            bases = git_bytes(root, "merge-base", "--all", base, head).decode("ascii").split()
        except subprocess.CalledProcessError as exc:
            if exc.returncode != 1:
                raise
            bases = []
        if len(bases) != 1:
            raise ReleaseError([
                f"the PR's head {head} and {base} have {len(bases)} merge bases, not 1; pr-check "
                "compares the head with its one merge base with the default branch, so it cannot "
                "tell what the PR changes"])
        merge_base = bases[0]
        print(f"pr-check: the PR's head {head}, compared with {merge_base}, its merge base with "
              f"the default branch at {base}, which this job runs from.")
        head_ref, head_repo = env.get("PR_HEAD_REF", ""), env.get("PR_HEAD_REPO", "")
        release = (head_ref.removeprefix(RELEASE_BRANCH_PREFIX)
                   if is_release_pr(head_ref, head_repo, repo) else None)
        if release is not None:
            print(f"The PR's head is {head_ref} in {repo}: a release PR, so it must leave no "
                  "release-notes fragment and change only what `prepare` writes for "
                  f"{release}.")
        elif RELEASE_BRANCH_RE.fullmatch(head_ref):
            print(f"The PR's head branch is named {head_ref}, but the head is not in {repo}, so "
                  "it is not a release PR and the ordinary rules apply.")
        # --no-textconv and --no-ext-diff: no diff driver the PR's .gitattributes could name runs
        changes = parse_raw_diff(git_bytes(root, "diff", "--raw", "-z", "--no-renames",
                                           "--no-abbrev", "--no-textconv", "--no-ext-diff",
                                           merge_base, head))
        left: list[str] = []
        plan: ReleasePlan | None = None
        refusals: list[str] = []
        on_main: list[str] = []
        if release is not None:
            listing = git_bytes(root, "ls-tree", "-z", "--full-tree", "--name-only", base, "--",
                                f"{FRAGMENTS_DIR}/")
            left = release_fragments_left(
                [n for n in (fragment_name(p.decode("utf-8", "surrogateescape"))
                             for p in listing.split(b"\0") if p) if n], changes)
            # What prepare would write at the merge base, from the releases and tags it would see:
            # published releases through the read-only token (drafts need push access), and the
            # `dv--v*` tags, read as prepare reads them.
            published, drafts = fetch_releases(repo)
            tags = ls_remote_tags(runner(["git", "ls-remote", "--tags", url,
                                          f"refs/tags/{RELEASE_PLUGIN}--v*"], cwd=root))
            with tempfile.TemporaryDirectory(prefix="pr-check-") as tmp:
                cannot = release_inputs(root, merge_base, Path(tmp) / "tree")
                if cannot:
                    raise ReleaseError(cannot)
                plan, refusals = release_plan(Path(tmp) / "tree", published | drafts | tags)
            # the version places on main now: one that merged after the merge base is not in plan
            on_main = [rel for rel in (p.decode("utf-8", "surrogateescape") for p in git_bytes(
                root, "ls-tree", "-r", "-z", "--full-tree", "--name-only", base, "--",
                "plugins", "README.md").split(b"\0") if p) if version_place(rel)]
        problems, facts = pr_check_problems(
            changes, lambda sha: git_bytes(root, "cat-file", "blob", sha), release, left, plan,
            refusals, on_main)
    except ReleaseError as exc:
        problems, facts = exc.problems, []
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr or ""
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        problems, facts = [redact(f"{' '.join(exc.cmd[:3])} failed ({exc.returncode}): "
                                  f"{one_line_quote(stderr.strip())}")], []
    except (OSError, ValueError) as exc:
        problems, facts = [redact(f"{type(exc).__name__}: {one_line_quote(str(exc))}")], []
    for fact in facts:
        print(fact)
    sys.stdout.flush()  # the facts before the errors, in a log that interleaves the two streams
    if problems:
        for problem in problems:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                # the runner reads %25, %0D and %0A in a command's message as %, CR and LF
                problem = problem.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            say_error(problem)
        print("pr-check failed: the release-notes rules above are not met.", file=sys.stderr)
        return 1
    print("pr-check passed.")
    return 0


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] == "prepare":
        return prepare_main(argv[1:])
    if argv and argv[0] == "pr-check":
        return pr_check_main(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="print what would be published; change nothing")
    ap.add_argument("--repo", help="OWNER/NAME (default: GITHUB_REPOSITORY, else the gh default)")
    ap.add_argument("--root", default=".", help="repo checkout to read (default: .)")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()

    try:
        repo = check_repo(args.repo or detect_repo(root))
        sha = run(["git", "rev-parse", "HEAD"], cwd=root).strip()
        if not SHA_RE.fullmatch(sha):
            raise ReleaseError([f"git rev-parse HEAD gave {sha!r}, not a commit SHA"])
        # On workflow_run, GITHUB_SHA is main's tip, not the validated commit,
        # so the workflow passes that commit as RELEASE_SHA.
        env_var = "RELEASE_SHA" if os.environ.get("RELEASE_SHA") else "GITHUB_SHA"
        env_sha = os.environ.get(env_var)
        if env_sha and env_sha != sha:
            raise ReleaseError([f"checkout is at {sha} but {env_var} is {env_sha}"])
        if not args.dry_run and not (
            os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("RELEASE_SHA")
        ):
            raise ReleaseError([
                "publishing runs only in GitHub Actions on refs/heads/main with RELEASE_SHA "
                "set; use --dry-run to see what would be published"
            ])

        plugins = read_plugins(root)
        published, drafts = fetch_releases(repo)
        candidates = {tag_for(p.name, p.version) for p in plugins} - published
        existing = {t for t in candidates if tag_exists(repo, t)}
        # On a pull request HEAD is GitHub's test merge, which never lands on main.
        hint_sha = "<sha-on-main>" if os.environ.get("GITHUB_EVENT_NAME") == "pull_request" else sha
        releases = plan(plugins, published, drafts, existing,
                        lambda n: notes_problem(root, n), repo=repo, sha=hint_sha)
    # Every message below can hold text from git, gh or the environment, so each goes through
    # `redact`.
    except ReleaseError as exc:
        for problem in exc.problems:
            say_error(redact(problem))
        print("Nothing was tagged or released.", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        say_error(redact(f"{' '.join(exc.cmd)} failed ({exc.returncode}): {exc.stderr.strip()}"))
        print("Nothing was tagged or released.", file=sys.stderr)
        return 1

    if not releases:
        for p in plugins:
            print(f"{p.name} {p.version}: already released as {tag_for(p.name, p.version)}")
        print("Nothing to publish.")
        return 0

    for r in releases:
        if r.tag_exists:
            where = f"on existing tag {r.tag}"
        elif args.dry_run:
            # On a pull request HEAD is GitHub's test merge, not the commit that will land.
            where = f"as new tag {r.tag} at the commit pushed to main (HEAD here: {sha})"
        else:
            where = f"as new tag {r.tag} at {sha}"
        verb = "Would publish" if args.dry_run else "Publishing"
        print(f"{verb} {r.title} {where} (notes {r.notes}, latest={str(r.latest).lower()})")
    if args.dry_run:
        return 0

    rc = 0
    for r in releases:
        try:
            print(redact(run(create_command(r, repo, sha), cwd=root).strip()))
        except subprocess.CalledProcessError as exc:
            # Stop here: whatever is left is retried by the next push or a re-run.
            say_error(redact(
                f"gh release create {r.tag} failed ({exc.returncode}): {exc.stderr.strip()}"))
            return 1
        try:
            run(dispatch_command(r, repo), cwd=root)
            print(f"Started validate on {r.tag}.")
        except subprocess.CalledProcessError as exc:
            say_error(redact(
                f"{r.tag} is released, but starting validate on it failed: {exc.stderr.strip()}. "
                f"Run: gh workflow run validate.yml --repo {repo} --ref {r.tag}"
            ))
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
