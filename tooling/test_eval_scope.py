#!/usr/bin/env python3
"""Unit tests for tooling/eval_scope.py (VIL-1591): the eval shards, and when `decide` lets a
`validate` run skip them.

Stdlib and git only, no network: each case builds a throwaway repository from this checkout's
plugins/, README.md and docs/, makes the release `prepare` would make on it, and passes GitHub's
answers in as stand-ins.

    python3 tooling/test_eval_scope.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import eval_scope  # noqa: E402
import release_plugins as rp  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
REPO = "villavicencio/skills"
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def sh(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV}).stdout.strip()


def good_run(base: str, **over) -> dict:
    return {"id": 7, "path": eval_scope.WORKFLOW, "event": "push", "head_branch": "main",
            "head_sha": base, "status": "completed", "conclusion": "success",
            "repository": {"full_name": REPO}, "head_repository": {"full_name": REPO}, **over}


def good_jobs(_rid: int) -> list[dict]:
    return [{"name": n, "conclusion": "success"} for n in
            ("scope", "structure", "validate", *(f"evals ({s})" for s in eval_scope.shards()))]


class Lab:
    """A repository with a base commit (this checkout's plugin, plus one fragment) and the
    release `prepare` makes on it."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="eval-scope-test-"))
        self.root = self.dir / "repo"
        self.root.mkdir()
        archive = subprocess.run(["git", "archive", "HEAD", "plugins", "README.md", "docs"],
                                 cwd=REPO_ROOT, check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(self.root)], input=archive, check=True)
        frag = self.root / rp.FRAGMENTS_DIR / "VIL-0.md"
        frag.parent.mkdir(parents=True, exist_ok=True)
        frag.write_text("bump: minor\nA test release.\n")
        sh(self.root, "init", "-q", "-b", "main")
        sh(self.root, "add", "-A")
        sh(self.root, "commit", "-q", "-m", "base")
        self.base = sh(self.root, "rev-parse", "HEAD")
        inputs = self.dir / "inputs"
        assert not rp.release_inputs(self.root, self.base, inputs)
        self.plan, refusals = rp.release_plan(inputs, set())
        assert self.plan is not None, refusals

    def release(self, extra=None) -> str:
        """Commit `prepare`'s release on the base (then `extra(root)`), and return it."""
        sh(self.root, "checkout", "-q", "--detach", self.base)
        for rel, text in self.plan.files.items():
            (self.root / rel).write_text(text)
        for rel in self.plan.delete:
            (self.root / rel).unlink()
        if extra:
            extra(self.root)
        sh(self.root, "add", "-A")
        sh(self.root, "commit", "-q", "-m", "release")
        return sh(self.root, "rev-parse", "HEAD")

    def merge_ref(self, head: str, first_parent: str | None = None, tree_of: str | None = None
                  ) -> str:
        """A test merge commit like GitHub's refs/pull/N/merge, checked out."""
        t = sh(self.root, "rev-parse", f"{tree_of or head}^{{tree}}")
        m = sh(self.root, "commit-tree", t, "-p", first_parent or self.base, "-p", head,
               "-m", "merge")
        sh(self.root, "checkout", "-q", "--detach", m)
        return m

    def push_env(self, sha: str, **over) -> dict:
        return {"GITHUB_REPOSITORY": REPO, "EVENT_NAME": "push", "GITHUB_REF": "refs/heads/main",
                "GITHUB_SHA": sha, "BEFORE": self.base, **over}

    def pr_env(self, merge: str, head: str, **over) -> dict:
        return {"GITHUB_REPOSITORY": REPO, "EVENT_NAME": "pull_request", "GITHUB_SHA": merge,
                "PR_HEAD_SHA": head, "PR_HEAD_REF": f"release/dv-v{self.plan.version}",
                "PR_HEAD_REPO": REPO, **over}

    def decide(self, env, runs=None, jobs=good_jobs, tags=frozenset()):
        return eval_scope.decide(self.root, env, lambda: set(tags),
                                 lambda base: [good_run(base)] if runs is None else runs,
                                 jobs)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class ShardTest(unittest.TestCase):
    def test_every_test_file_runs_in_exactly_one_shard(self):
        every = sorted(f"tooling/evals/{p.name}"
                       for p in (REPO_ROOT / "tooling/evals").glob("test_*.py"))
        ran = [f for s in eval_scope.shards() for f in eval_scope.shard_files(REPO_ROOT, s)]
        self.assertEqual(sorted(ran), every)
        self.assertEqual(len(ran), len(set(ran)))
        for h in eval_scope.HEAVY:
            self.assertEqual(eval_scope.shard_files(REPO_ROOT, h), [f"tooling/evals/test_{h}.py"])

    def test_a_missing_heavy_file_or_unknown_shard_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "tooling/evals").mkdir(parents=True)
            with self.assertRaises(ValueError):
                eval_scope.shard_files(Path(tmp), eval_scope.HEAVY[0])
        with self.assertRaises(ValueError):
            eval_scope.shard_files(REPO_ROOT, "nope")


class DecideTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.release = cls.lab.release()

    @classmethod
    def tearDownClass(cls):
        cls.lab.close()

    def push(self, sha=None, **over):
        sh(self.lab.root, "checkout", "-q", "--detach", sha or self.release)
        return self.lab.push_env(sha or self.release, **over)

    def assertSkip(self, result):
        skip, reasons = result
        self.assertTrue(skip, reasons)

    def assertFull(self, result, *words):
        skip, reasons = result
        self.assertFalse(skip, reasons)
        for w in words:
            self.assertIn(w, " ".join(reasons))

    # positive: the generated release, on a push to main and as a release PR
    def test_the_release_commit_on_main_skips(self):
        self.assertSkip(self.lab.decide(self.push()))

    def test_the_release_pr_skips(self):
        m = self.lab.merge_ref(self.release)
        self.assertSkip(self.lab.decide(self.lab.pr_env(m, self.release)))

    # drift from prepare's output
    def test_a_changed_skill_line_beyond_the_version_runs_everything(self):
        def drift(root):
            p = root / "plugins/dv/skills/handoff/SKILL.md"
            p.write_text(p.read_text() + "\nOne more rule.\n")
        self.assertFull(self.lab.decide(self.push(self.lab.release(drift))), "handoff/SKILL.md")

    def test_any_other_file_runs_everything(self):
        for rel in ("docs/extra.md", "tooling/evals/test_new.py", ".github/workflows/x.yml"):
            def extra(root, rel=rel):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text("x\n")
            self.assertFull(self.lab.decide(self.push(self.lab.release(extra))), rel)

    def test_a_stale_version_place_or_a_kept_fragment_runs_everything(self):
        script = next(r for r in self.lab.plan.files if r.endswith("head_wait.py"))
        def stale(root):
            sh(root, "checkout", self.lab.base, "--", script)
        self.assertFull(self.lab.decide(self.push(self.lab.release(stale))), "head_wait.py")
        def keep(root):
            sh(root, "checkout", self.lab.base, "--", *self.lab.plan.delete)
        self.assertFull(self.lab.decide(self.push(self.lab.release(keep))), "fragment")

    def test_a_version_prepare_would_not_release_runs_everything(self):
        later = f"{rp.RELEASE_PLUGIN}--v{self.lab.plan.version}"  # as if already released
        self.assertFull(self.lab.decide(self.push(), tags={later}))

    # the base's receipt
    def test_a_base_whose_eval_shards_were_skipped_runs_everything(self):
        def skipped(rid):
            return [{**j, "conclusion": "skipped"} if j["name"].startswith("evals (") else j
                    for j in good_jobs(rid)]
        self.assertFull(self.lab.decide(self.push(), jobs=skipped), "not success")

    def test_a_base_missing_a_shard_or_the_validate_job_runs_everything(self):
        for gone in ("evals (rest)", "validate", "structure"):
            jobs = lambda rid, gone=gone: [j for j in good_jobs(rid) if j["name"] != gone]  # noqa
            self.assertFull(self.lab.decide(self.push(), jobs=jobs), gone)

    def test_a_base_run_that_is_not_a_successful_main_push_of_the_base_runs_everything(self):
        base = self.lab.base
        for over in ({"head_sha": "0" * 40}, {"conclusion": "failure"}, {"event": "pull_request"},
                     {"head_branch": "release/dv-v9.9.9"}, {"path": ".github/workflows/x.yml"},
                     {"status": "in_progress"}, {"repository": {"full_name": "fork/skills"}},
                     {"head_repository": {"full_name": "fork/skills"}}):
            self.assertFull(self.lab.decide(self.push(), runs=[good_run(base, **over)]),
                            "not a successful")
        self.assertFull(self.lab.decide(self.push(), runs=[]), "no .github/workflows/validate.yml")

    # mismatched commits
    def test_a_push_whose_before_is_not_the_parent_runs_everything(self):
        for before in ("0" * 40, self.release, ""):
            self.assertFull(self.lab.decide(self.push(BEFORE=before)), "before")

    def test_a_checkout_off_github_sha_or_a_push_off_main_runs_everything(self):
        env = self.push()
        self.assertFull(self.lab.decide({**env, "GITHUB_SHA": self.lab.base}), "checkout")
        self.assertFull(self.lab.decide({**env, "GITHUB_REF": "refs/heads/x"}), "not to main")

    def test_a_pr_merge_off_the_heads_parent_or_tree_runs_everything(self):
        other = sh(self.lab.root, "commit-tree", f"{self.lab.base}^{{tree}}", "-p",
                   self.lab.base, "-m", "main moved")
        m = self.lab.merge_ref(self.release, first_parent=other)
        self.assertFull(self.lab.decide(self.lab.pr_env(m, self.release)), "base branch moved")
        m = self.lab.merge_ref(self.release, tree_of=self.lab.base)
        self.assertFull(self.lab.decide(self.lab.pr_env(m, self.release)), "tree")
        m = self.lab.merge_ref(self.release)
        self.assertFull(self.lab.decide(self.lab.pr_env(m, self.release, PR_HEAD_SHA="0" * 40)))

    def test_a_pr_that_is_not_this_release_runs_everything(self):
        m = self.lab.merge_ref(self.release)
        for over in ({"PR_HEAD_REF": "feat/vil-1-x"}, {"PR_HEAD_REPO": "fork/skills"},
                     {"PR_HEAD_REF": "release/dv-v99.0.0"}):
            self.assertFull(self.lab.decide(self.lab.pr_env(m, self.release, **over)))

    def test_other_events_and_errors_run_everything(self):
        env = self.push()
        for event in ("workflow_dispatch", "pull_request_target", ""):
            self.assertFull(self.lab.decide({**env, "EVENT_NAME": event}))
        def boom(*_):
            raise RuntimeError("gh api failed")
        self.assertFull(eval_scope.decide(self.lab.root, env, boom, boom, boom), "gh api failed")
        self.assertFull(self.lab.decide(env, jobs=boom), "gh api failed")
        self.assertFull(self.lab.decide({**env, "GITHUB_REPOSITORY": "not a repo"}))


if __name__ == "__main__":
    unittest.main()
