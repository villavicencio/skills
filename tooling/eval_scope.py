#!/usr/bin/env python3
"""Which eval-harness tests a `validate` run must run (VIL-1591).

`validate` runs `tooling/evals/test_*.py` in parallel shards: each slow file in a shard of its
own (`HEAVY`), every other file in the shard `rest`, so a new test file is picked up with no
workflow edit. Nearly every one of those tests reads the dv plugin's skill text or scripts, so
every change runs them all, with one exception: a generated release, which `decide` proves.

    eval_scope.py shards          the shard names, as `shards=<JSON list>` for $GITHUB_OUTPUT
    eval_scope.py files SHARD     the test files that shard runs, one per line
    eval_scope.py decide          `evals=skip` or `evals=full` for $GITHUB_OUTPUT, with the
                                  reasons on standard error

`decide` prints `evals=skip` only when all of these are proven, and `evals=full` otherwise,
including on any error (it never fails the job, so a bug in it can only cost time):

  1. The candidate commit. On a push to main: the pushed commit (GITHUB_SHA, checked out), with
     exactly one parent, which is the push's `before`. On a pull request: the PR's head, on a
     `release/dv-v<version>` branch of this repository, with exactly one parent; the checked-out
     test merge commit's parents are exactly that parent and the head, and its tree is the
     head's tree, so the run's other jobs check the candidate's exact content. That one parent
     is the base.
  2. The candidate is exactly what `release_plugins.py prepare` writes on the base: every version
     place rewritten as `prepare` rewrites it, its release notes file added, every fragment it
     releases deleted, no fragment left, and nothing else. This is the release-notes gate's own
     check of a release PR (release_plan and release_pr_problems_in), run here on the base and
     the candidate. Those changes reach the eval tests only through the version parity checks,
     which a consistent rewrite keeps passing.
  3. The base passed every eval shard: this repository's `validate.yml` has a successful run for a
     push to main at exactly the base, and in that run's latest attempt the `structure` and
     `validate` jobs and every `evals (<shard>)` job of `shards` concluded success. A base whose
     own eval shards were skipped (a release on a release) does not count. The base has this
     same workflow and tooling, since the candidate changes neither (condition 2).

The other jobs still run on the candidate: the structure and version-parity checks, and this
file's unit tests (tooling/test_eval_scope.py). release.yml still publishes only after
`validate` passes on the exact pushed commit.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_plugins as rp  # noqa: E402

EVALS_DIR = "tooling/evals"
HEAVY = ("merge_custody", "head_wait", "required_checks", "plain_setup")  # one shard each
REST = "rest"
WORKFLOW = ".github/workflows/validate.yml"


def shards() -> list[str]:
    return [*HEAVY, REST]


def shard_files(root: Path, shard: str) -> list[str]:
    """The test files `shard` runs: `test_<shard>.py` for a heavy shard, every other
    `test_*.py` for `rest`. A missing heavy file raises, so a rename can't drop it silently."""
    tests = sorted(p.name for p in (root / EVALS_DIR).glob("test_*.py"))
    if shard == REST:
        heavy = {f"test_{h}.py" for h in HEAVY}
        return [f"{EVALS_DIR}/{t}" for t in tests if t not in heavy]
    if shard not in HEAVY:
        raise ValueError(f"no shard named {shard!r}")
    name = f"test_{shard}.py"
    if name not in tests:
        raise ValueError(f"{EVALS_DIR}/{name} is missing; update HEAVY in tooling/eval_scope.py")
    return [f"{EVALS_DIR}/{name}"]


# --- the decision ---------------------------------------------------------------------------


def git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


def git_text(root: Path, *args: str) -> str:
    return git(root, *args).decode("ascii").strip()


def parents(root: Path, sha: str) -> list[str]:
    return git_text(root, "rev-list", "--parents", "-n", "1", sha).split()[1:]


def tree(root: Path, sha: str) -> str:
    return git_text(root, "rev-parse", f"{sha}^{{tree}}")


def candidate_and_base(root: Path, env: dict, repo: str) -> tuple[str, str, str | None]:
    """(candidate, base, the version a release PR's branch names or None), or ValueError."""
    event, sha = env.get("EVENT_NAME", ""), env.get("GITHUB_SHA", "")
    if not rp.SHA_RE.fullmatch(sha):
        raise ValueError("GITHUB_SHA is not a commit SHA")
    if git_text(root, "rev-parse", "--verify", "HEAD") != sha:
        raise ValueError("the checkout is not at GITHUB_SHA")
    if event == "push":
        if env.get("GITHUB_REF") != "refs/heads/main":
            raise ValueError(f"a push to {env.get('GITHUB_REF')!r}, not to main")
        ps = parents(root, sha)
        if len(ps) != 1:
            raise ValueError(f"the pushed commit has {len(ps)} parents, not 1")
        if env.get("BEFORE") != ps[0]:
            raise ValueError("the push's `before` is not the pushed commit's parent (more than "
                             "one commit, a new branch or a force push)")
        return sha, ps[0], None
    if event == "pull_request":
        head, ref, head_repo = (env.get("PR_HEAD_SHA", ""), env.get("PR_HEAD_REF", ""),
                                env.get("PR_HEAD_REPO", ""))
        if not rp.is_release_pr(ref, head_repo, repo):
            raise ValueError("not a release PR (head release/dv-v<version> in this repository)")
        if not rp.SHA_RE.fullmatch(head):
            raise ValueError("PR_HEAD_SHA is not a commit SHA")
        ps = parents(root, head)
        if len(ps) != 1:
            raise ValueError(f"the PR's head has {len(ps)} parents, not 1")
        if parents(root, sha) != [ps[0], head]:
            raise ValueError("the test merge commit is not the PR's head on its own parent (the "
                             "base branch moved since the head was made)")
        if tree(root, sha) != tree(root, head):
            raise ValueError("the test merge commit's tree is not the PR's head's tree")
        return head, ps[0], ref.removeprefix(rp.RELEASE_BRANCH_PREFIX)
    raise ValueError(f"event {event!r} is not a push to main or a pull request")


def release_problems(root: Path, base: str, candidate: str, version: str | None,
                     tags: set[str]) -> tuple[list[str], str | None]:
    """(why the candidate is not exactly `prepare`'s output on the base, the version it would
    release). Empty problems means it is."""
    changes = rp.parse_raw_diff(git(root, "diff", "--raw", "-z", "--no-renames", "--no-abbrev",
                                    "--no-textconv", "--no-ext-diff", base, candidate))
    listing = git(root, "ls-tree", "-z", "--full-tree", "--name-only", base, "--",
                  f"{rp.FRAGMENTS_DIR}/")
    left = rp.release_fragments_left(
        [n for n in (rp.fragment_name(p.decode("utf-8", "surrogateescape"))
                     for p in listing.split(b"\0") if p) if n], changes)
    with tempfile.TemporaryDirectory(prefix="eval-scope-") as tmp:
        cannot = rp.release_inputs(root, base, Path(tmp) / "tree")
        if cannot:
            return cannot, None
        plan, refusals = rp.release_plan(Path(tmp) / "tree", tags)
    on_base = [rel for rel in (p.decode("utf-8", "surrogateescape") for p in git(
        root, "ls-tree", "-r", "-z", "--full-tree", "--name-only", base, "--",
        "plugins", "README.md").split(b"\0") if p) if rp.version_place(rel)]
    want = version if version is not None else (plan.version if plan else "")
    problems, _facts = rp.release_pr_problems_in(
        changes, lambda sha: git(root, "cat-file", "blob", sha), want, left, plan, refusals,
        on_base)
    return problems, plan.version if plan else None


def base_receipt_problems(base: str, repo: str, runs: list[dict],
                          jobs_for: Callable[[int], list[dict]]) -> tuple[list[str], int | None]:
    """(why no run proves the base passed every eval shard, the run that does)."""
    need = {"structure", "validate", *(f"evals ({s})" for s in shards())}
    why: list[str] = []
    for r in runs:
        rid = r.get("id")
        same = lambda v: isinstance(v, str) and v.lower() == repo.lower()  # noqa: E731
        if not (r.get("path") == WORKFLOW and r.get("event") == "push"
                and r.get("head_branch") == "main" and r.get("head_sha") == base
                and r.get("status") == "completed" and r.get("conclusion") == "success"
                and same((r.get("repository") or {}).get("full_name"))
                and same((r.get("head_repository") or {}).get("full_name"))):
            why.append(f"run {rid} is not a successful {WORKFLOW} push run on main at {base}")
            continue
        jobs = jobs_for(rid)
        bad = sorted({j.get("name") for j in jobs if j.get("name") in need
                      and j.get("conclusion") != "success"})
        missing = sorted(need - {j.get("name") for j in jobs})
        if bad or missing:
            why.append(f"run {rid}: not every eval shard ran and passed (missing: "
                       f"{', '.join(missing) or 'none'}; not success: {', '.join(bad) or 'none'})")
            continue
        return [], rid
    return (why or [f"no {WORKFLOW} run for a push to main at {base}"]), None


def decide(root: Path, env: dict, tags_for: Callable[[], set[str]],
           runs_for: Callable[[str], list[dict]],
           jobs_for: Callable[[int], list[dict]]) -> tuple[bool, list[str]]:
    """(skip the eval shards, the reasons). Any error means run them."""
    try:
        repo = rp.check_repo(env.get("GITHUB_REPOSITORY", ""))
        candidate, base, version = candidate_and_base(root, env, repo)
        problems, released = release_problems(root, base, candidate, version, tags_for())
        if problems:
            return False, [f"not exactly `prepare`'s output on {base}: {p}" for p in problems]
        problems, rid = base_receipt_problems(base, repo, runs_for(base), jobs_for)
        if problems:
            return False, problems
        return True, [f"{candidate} is exactly `prepare`'s release of dv {released} on {base}, "
                      f"and {base} passed every eval shard in validate run {rid}"]
    except Exception as exc:  # noqa: BLE001 - any doubt runs the full suite
        return False, [f"{type(exc).__name__}: {rp.one_line_quote(str(exc))}"]


# --- GitHub reads (thin; the logic above is unit-tested with stand-ins) ---------------------


def gh_lines(path: str, jq: str) -> list[dict]:
    out = rp.run(["gh", "api", "--paginate", path, "--jq", jq])
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def live_tags(repo: str) -> set[str]:
    published, drafts = rp.fetch_releases(repo)
    return published | drafts | rp.ls_remote_tags(rp.run(
        ["git", "ls-remote", "--tags", rp.github_url(repo), f"refs/tags/{rp.RELEASE_PLUGIN}--v*"]))


def live_runs(repo: str, base: str) -> list[dict]:
    return gh_lines(f"repos/{repo}/actions/workflows/validate.yml/runs?head_sha={base}"
                    "&event=push&branch=main&status=success&per_page=100", ".workflow_runs[]")


def live_jobs(repo: str, run_id: int) -> list[dict]:
    return gh_lines(f"repos/{repo}/actions/runs/{int(run_id)}/jobs?filter=latest&per_page=100",
                    ".jobs[] | {name, conclusion}")


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[1]
    if argv == ["shards"]:
        print(f"shards={json.dumps(shards())}")
        return 0
    if len(argv) == 2 and argv[0] == "files":
        print("\n".join(shard_files(root, argv[1])))
        return 0
    if argv == ["decide"]:
        env = dict(os.environ)
        repo = env.get("GITHUB_REPOSITORY", "")
        skip, reasons = decide(root, env, lambda: live_tags(repo),
                               lambda base: live_runs(repo, base),
                               lambda rid: live_jobs(repo, rid))
        for reason in reasons:
            print(f"eval scope: {reason}", file=sys.stderr)
        print(f"eval scope: {'skip the eval shards' if skip else 'run every eval shard'}",
              file=sys.stderr)
        print(f"evals={'skip' if skip else 'full'}")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
