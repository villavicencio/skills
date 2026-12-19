#!/usr/bin/env python3
"""Unit tests for tooling/release_plugins.py's decision logic (VIL-809).

Stdlib only, no network: GitHub state is passed in as sets.

    python3 tooling/test_release_plugins.py
"""

from __future__ import annotations

import contextlib
import errno
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import release_plugins  # noqa: E402
from release_plugins import (  # noqa: E402
    Fragment,
    Plugin,
    ReleaseError,
    ReleasePr,
    base_version,
    create_command,
    dispatch_command,
    largest_bump,
    ls_remote_tags,
    next_version,
    plan,
    prepare_main,
    read_fragments,
    read_plugins,
    release_notes_text,
    rewrite_versions,
)

DV = Plugin(name="dv", version="0.14.2", manifest="plugins/dv/.claude-plugin/plugin.json")
RELEASED = {"dv--v0.9.1", "dv--v0.14.1", "dv--v0.10.0", "pickup-handoff--v0.1.0"}
SHA = "a" * 40
FAKE_TOKEN = "ghp_FAKETOKEN123"
OTHER_TOKEN = "ghp_OTHERTOKEN456"
OTHER_URL = f"https://{FAKE_TOKEN}@github.com/other/repo.git"
PUSH_URL = f"https://{OTHER_TOKEN}@github.com/another/repo.git"


def notes_ok(_path: str) -> None:
    return None


def notes_missing(path: str) -> str:
    return f"release notes file missing: {path}"


class PlanTest(unittest.TestCase):
    def test_already_released_does_nothing(self):
        p = Plugin("dv", "0.14.1", DV.manifest)
        self.assertEqual(plan([p], RELEASED, set(), set(), notes_missing), [])

    def test_new_version_gets_new_tag_and_latest(self):
        [r] = plan([DV], RELEASED, set(), set(), notes_ok)
        self.assertEqual(r.tag, "dv--v0.14.2")
        self.assertEqual(r.title, "dv v0.14.2")
        self.assertEqual(r.notes, "docs/release-notes/dv--v0.14.2.md")
        self.assertFalse(r.tag_exists)
        self.assertTrue(r.latest)

    def test_semver_compared_numerically_not_as_text(self):
        # "0.10.0" > "0.9.1" numerically; as text it would sort lower.
        [r] = plan([Plugin("dv", "0.10.1", DV.manifest)], {"dv--v0.9.1", "dv--v0.10.0"},
                   set(), set(), notes_ok)
        self.assertTrue(r.latest)

    def test_existing_tag_without_release_is_released_on_that_tag(self):
        [r] = plan([DV], RELEASED, set(), {"dv--v0.14.2"}, notes_ok)
        self.assertTrue(r.tag_exists)

    def test_older_version_on_existing_tag_is_released_but_not_latest(self):
        p = Plugin("dv", "0.7.2", DV.manifest)
        [r] = plan([p], RELEASED, set(), {"dv--v0.7.2"}, notes_ok)
        self.assertTrue(r.tag_exists)
        self.assertFalse(r.latest)

    def test_older_version_without_tag_is_refused_with_by_hand_command(self):
        # Covers a plugin.json revert and two merges whose validate runs
        # finished out of order: both are refused, wherever the commit sits.
        p = Plugin("dv", "0.14.0", DV.manifest)
        with self.assertRaises(ReleaseError) as cm:
            plan([p], RELEASED, set(), set(), notes_ok, repo="o/r", sha=SHA)
        msg = str(cm.exception)
        self.assertIn("lower than the released dv 0.14.1", msg)
        self.assertIn(
            f'gh release create dv--v0.14.0 --repo o/r --target {SHA} '
            '--title "dv v0.14.0" --notes-file docs/release-notes/dv--v0.14.0.md '
            '--latest=false', msg)
        self.assertNotIn("\n", msg)

    def test_missing_notes_names_the_path_and_plans_nothing(self):
        with self.assertRaises(ReleaseError) as cm:
            plan([DV], RELEASED, set(), set(), notes_missing)
        self.assertIn("docs/release-notes/dv--v0.14.2.md", str(cm.exception))

    def test_one_bad_plugin_blocks_every_release(self):
        other = Plugin("other", "1.0.0", "plugins/other/.claude-plugin/plugin.json")

        def notes(path: str):
            return notes_missing(path) if "other" in path else None

        with self.assertRaises(ReleaseError) as cm:
            plan([DV, other], RELEASED, set(), set(), notes)
        self.assertEqual(len(cm.exception.problems), 1)

    def test_draft_on_the_tag_is_refused(self):
        with self.assertRaises(ReleaseError) as cm:
            plan([DV], RELEASED, {"dv--v0.14.2"}, set(), notes_ok)
        self.assertIn("draft release", str(cm.exception))

    def test_first_release_of_a_plugin_is_latest(self):
        p = Plugin("newplug", "0.1.0", "plugins/newplug/.claude-plugin/plugin.json")
        [r] = plan([p], RELEASED, set(), set(), notes_ok)
        self.assertTrue(r.latest)

    def test_similar_plugin_names_do_not_share_history(self):
        # dv-extra's releases must not count as dv's (and vice versa).
        p = Plugin("dv", "0.1.0", DV.manifest)
        [r] = plan([p], {"dv-extra--v5.0.0"}, set(), set(), notes_ok)
        self.assertTrue(r.latest)


class CommandTest(unittest.TestCase):
    def test_new_tag_targets_the_commit(self):
        [r] = plan([DV], RELEASED, set(), set(), notes_ok)
        cmd = create_command(r, "o/r", SHA)
        self.assertEqual(cmd[:4], ["gh", "release", "create", "dv--v0.14.2"])
        self.assertIn("--latest=true", cmd)
        self.assertEqual(cmd[cmd.index("--target") + 1], SHA)
        self.assertEqual(cmd[cmd.index("--notes-file") + 1], "docs/release-notes/dv--v0.14.2.md")
        self.assertNotIn("--verify-tag", cmd)

    def test_existing_tag_is_verified_not_targeted(self):
        p = Plugin("dv", "0.7.2", DV.manifest)
        [r] = plan([p], RELEASED, set(), {"dv--v0.7.2"}, notes_ok)
        cmd = create_command(r, "o/r", SHA)
        self.assertIn("--verify-tag", cmd)
        self.assertNotIn("--target", cmd)
        self.assertIn("--latest=false", cmd)

    def test_dispatch_runs_validate_on_the_tag(self):
        [r] = plan([DV], RELEASED, set(), set(), notes_ok)
        self.assertEqual(dispatch_command(r, "o/r"),
                         ["gh", "workflow", "run", "validate.yml", "--repo", "o/r",
                          "--ref", "dv--v0.14.2"])


class PublishCommandTest(unittest.TestCase):
    """main(), the publish command, against a dv tree whose `run` is a stand-in that answers git
    and gh: no command reaches git or GitHub. Its repository check is prepare's, and what it
    prints from git, gh or the environment is masked."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "work tree"
        make_tree(self.root)  # dv 0.86.0, not released yet
        write(self.root, "docs/release-notes/dv--v0.86.0.md", "# dv v0.86.0\n\nNotes.\n")
        env = mock.patch.dict(os.environ, {"RELEASE_SHA": SHA, "GITHUB_ACTIONS": "", "GITHUB_REF": "",
                                           "GITHUB_EVENT_NAME": "", "GITHUB_REPOSITORY": "o/r"})
        env.start()
        self.addCleanup(env.stop)
        self.calls: list[list[str]] = []

    def main(self, *args, publish=False, fail_on=(), stderr="",
             release_out="https://github.com/o/r/releases/tag/dv--v0.86.0\n"):
        """Run main(); the stand-in fails the command starting with `fail_on` with `stderr`.
        `publish` sets the GitHub Actions environment a real publish needs."""

        def run(cmd, cwd=None):
            self.calls.append(list(cmd))
            if fail_on and cmd[:len(fail_on)] == list(fail_on):
                raise subprocess.CalledProcessError(1, cmd, stderr=stderr)
            if cmd == ["git", "rev-parse", "HEAD"]:
                return SHA + "\n"
            if cmd[:3] == ["gh", "api", "--paginate"]:  # the releases: none yet
                return ""
            if cmd[:2] == ["gh", "api"]:  # whether the tag exists: no
                return "[]"
            if cmd[:3] == ["gh", "release", "create"]:
                return release_out
            if cmd[:3] == ["gh", "workflow", "run"]:
                return ""
            raise AssertionError(f"unexpected command {cmd}")

        env = {"GITHUB_ACTIONS": "true", "GITHUB_REF": "refs/heads/main"} if publish else {}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env), mock.patch.object(release_plugins, "run", side_effect=run), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = release_plugins.main([*args, "--root", str(self.root)])
        return rc, out.getvalue(), err.getvalue()

    def test_the_stand_in_publishes_a_due_release(self):
        rc, out, err = self.main("--repo", "o/r", publish=True)
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("Started validate on dv--v0.86.0.", out)
        [create] = [c for c in self.calls if c[:3] == ["gh", "release", "create"]]
        self.assertEqual(create[create.index("--target") + 1], SHA)

    def test_a_bad_repository_is_refused_without_being_echoed_wherever_it_comes_from(self):
        # the last three pass the loose OWNER/NAME pattern the publish command used before
        cases = [(("--repo", OTHER_URL), {}), ((), {"GITHUB_REPOSITORY": OTHER_URL}),
                 (("--repo", "o/r.git"), {}), (("--repo", "o.x/r"), {}), (("--repo", "o/.."), {})]
        for actions in ("true", ""):
            for repo_args, env in cases:
                bad = repo_args[1] if repo_args else env["GITHUB_REPOSITORY"]
                with self.subTest(repo=bad[:12], actions=actions), \
                        mock.patch.dict(os.environ, {**env, "GITHUB_ACTIONS": actions}):
                    self.calls.clear()
                    rc, out, err = self.main("--dry-run", *repo_args)
                    self.assertEqual(rc, 1)
                    self.assertIn(release_plugins.INVALID_REPO, err)
                    self.assertIn("Nothing was tagged or released.", err)
                    self.assertEqual(self.calls, [])  # no git or gh command ran
                    self.assertNotIn(bad, out + err)
                    self.assertNotIn(FAKE_TOKEN, out + err)
        # the gh default
        self.calls.clear()
        with mock.patch.object(release_plugins, "detect_repo", return_value=OTHER_URL):
            rc, out, err = self.main("--dry-run")
        self.assertEqual((rc, self.calls), (1, []))
        self.assertIn(release_plugins.INVALID_REPO, err)
        self.assertNotIn(FAKE_TOKEN, out + err)

    def test_the_text_of_a_failed_command_is_shown_with_its_credentials_masked(self):
        stderr = f"fatal: unable to access 'https://{FAKE_TOKEN}@github.com/o/r.git/': 403"
        # (the command that fails, whether it runs only in a real publish)
        cases = [(["git", "rev-parse"], False), (["gh", "api", "--paginate"], False),
                 (["gh", "release", "create"], True), (["gh", "workflow", "run"], True)]
        for fail_on, publish in cases:
            # a real publish runs only under GitHub Actions, so only with its error prefix
            for actions in (("true",) if publish else ("true", "")):
                with self.subTest(fail_on=fail_on, actions=actions), \
                        mock.patch.dict(os.environ, {"GITHUB_ACTIONS": actions}):
                    rc, out, err = self.main("--repo", "o/r", *(() if publish else ("--dry-run",)),
                                             publish=publish, fail_on=fail_on, stderr=stderr)
                    self.assertEqual(rc, 1)
                    self.assertIn("unable to access 'https://***@github.com/o/r.git/': 403", err)
                    self.assertNotIn(FAKE_TOKEN, out + err)

    def test_a_refusal_that_quotes_the_environment_is_masked(self):
        for actions in ("true", ""):
            with self.subTest(actions=actions), mock.patch.dict(os.environ, {
                    "GITHUB_ACTIONS": actions, "RELEASE_SHA": f"https://{FAKE_TOKEN}@github.com/o/r"}):
                rc, out, err = self.main("--repo", "o/r", "--dry-run")
                self.assertEqual(rc, 1)
                self.assertIn(f"checkout is at {SHA} but RELEASE_SHA is https://***@github.com/o/r", err)
                self.assertNotIn(FAKE_TOKEN, out + err)

    def test_what_gh_release_create_prints_is_masked(self):
        rc, out, err = self.main("--repo", "o/r", publish=True, release_out=(
            f"https://{FAKE_TOKEN}@github.com/o/r/releases/tag/dv--v0.86.0\n"))
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("https://***@github.com/o/r/releases/tag/dv--v0.86.0", out)
        self.assertNotIn(FAKE_TOKEN, out + err)


class ReadPluginsTest(unittest.TestCase):
    def write(self, root: Path, dir_name: str, data) -> None:
        d = root / "plugins" / dir_name / ".claude-plugin"
        d.mkdir(parents=True)
        (d / "plugin.json").write_text(json.dumps(data), encoding="utf-8")

    def read(self, dir_name: str, data):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(Path(tmp), dir_name, data)
            return read_plugins(Path(tmp))

    def test_valid_manifest(self):
        self.assertEqual(self.read("dv", {"name": "dv", "version": "1.2.3"}),
                         [Plugin("dv", "1.2.3", "plugins/dv/.claude-plugin/plugin.json")])

    def test_bad_versions_are_rejected(self):
        for v in ["1.2", "01.2.3", "1.2.3-rc.1", "1.2.3+b", "v1.2.3", "1.2.3; rm -rf /", 1, None]:
            with self.subTest(version=v), self.assertRaises(ReleaseError):
                self.read("dv", {"name": "dv", "version": v})

    def test_bad_names_are_rejected(self):
        for n in ["DV", "dv--x", "-dv", "dv;x", "$(x)", "", None]:
            with self.subTest(name=n), self.assertRaises(ReleaseError):
                self.read("dv", {"name": n, "version": "1.0.0"})

    def test_plugin_dir_without_manifest_is_a_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(Path(tmp), "dv", {"name": "dv", "version": "1.0.0"})
            (Path(tmp) / "plugins" / "other").mkdir()
            with self.assertRaises(ReleaseError) as cm:
                read_plugins(Path(tmp))
            self.assertIn("plugins/other/ has no .claude-plugin/plugin.json", str(cm.exception))

    def test_no_plugin_dirs_is_a_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ReleaseError):
                read_plugins(Path(tmp))
            (Path(tmp) / "plugins").mkdir()
            (Path(tmp) / "plugins" / "README.md").write_text("not a plugin", encoding="utf-8")
            with self.assertRaises(ReleaseError):
                read_plugins(Path(tmp))

    def test_name_must_match_directory(self):
        with self.assertRaises(ReleaseError):
            self.read("dv", {"name": "other", "version": "1.0.0"})


# --- prepare (VIL-1462) -------------------------------------------------------


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def fragment(root: Path, name: str, text: str) -> None:
    write(root, f"docs/release-notes/unreleased/{name}", text)


class ReadFragmentsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_each_bump_word_is_read_with_its_text(self):
        for word in ("patch", "minor", "major"):
            with self.subTest(bump=word):
                fragment(self.root, f"{word}.md", f"bump: {word}\nFirst line.\n\nSecond.\n")
        got = {f.name: f for f in read_fragments(self.root)}
        self.assertEqual({n: f.bump for n, f in got.items()},
                         {"major.md": "major", "minor.md": "minor", "patch.md": "patch"})
        self.assertEqual(got["minor.md"].text, "First line.\n\nSecond.")

    def test_fragments_come_back_in_file_name_order(self):
        for name in ("b.md", "a.md", "c.md"):
            fragment(self.root, name, "bump: patch\ntext\n")
        self.assertEqual([f.name for f in read_fragments(self.root)], ["a.md", "b.md", "c.md"])

    def test_crlf_and_trailing_spaces_on_the_bump_line(self):
        fragment(self.root, "a.md", "bump: minor  \r\nBody.\r\n")
        [f] = read_fragments(self.root)
        self.assertEqual((f.bump, f.text), ("minor", "Body."))

    def test_bad_first_lines_are_rejected_and_each_file_is_named(self):
        bad = {
            "unknown.md": "bump: huge\ntext\n",
            "missing.md": "Just some notes.\n",
            "empty.md": "",
            "case.md": "Bump: patch\ntext\n",
            "blank-first.md": "\nbump: patch\ntext\n",
            "suffix.md": "bump: patch please\ntext\n",
            "no-text.md": "bump: patch\n   \n",
        }
        for name, text in bad.items():
            fragment(self.root, name, text)
        fragment(self.root, "good.md", "bump: patch\ntext\n")
        with self.assertRaises(ReleaseError) as cm:
            read_fragments(self.root)
        self.assertEqual(len(cm.exception.problems), len(bad))
        for name in bad:
            self.assertTrue(any(name in p for p in cm.exception.problems), name)
        self.assertFalse(any("good.md" in p for p in cm.exception.problems))

    def test_first_line_indentation_of_the_notes_is_kept(self):
        fragment(self.root, "a.md", "bump: patch\n\n    code block first\n\nthen text\n\n\n")
        [f] = read_fragments(self.root)
        self.assertEqual(f.text, "    code block first\n\nthen text")

    def test_a_symlinked_fragment_directory_or_file_is_refused(self):
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        outside = Path(other.name)
        (outside / "x.md").write_text("bump: patch\ntext\n", encoding="utf-8")
        (self.root / "docs/release-notes").mkdir(parents=True)
        (self.root / "docs/release-notes/unreleased").symlink_to(outside)
        with self.assertRaises(ReleaseError) as cm:
            read_fragments(self.root)
        self.assertIn("unreleased is a symlink", str(cm.exception))
        (self.root / "docs/release-notes/unreleased").unlink()
        (self.root / "docs/release-notes/unreleased").mkdir()
        (self.root / "docs/release-notes/unreleased/y.md").symlink_to(outside / "x.md")
        with self.assertRaises(ReleaseError) as cm:
            read_fragments(self.root)
        self.assertIn("y.md is a symlink", str(cm.exception))

    def test_no_directory_or_no_md_files_is_an_empty_list(self):
        self.assertEqual(read_fragments(self.root), [])
        write(self.root, "docs/release-notes/unreleased/.gitkeep", "")
        write(self.root, "docs/release-notes/unreleased/notes.txt", "bump: patch\nx\n")
        self.assertEqual(read_fragments(self.root), [])


class VersionMathTest(unittest.TestCase):
    def test_each_bump_resets_what_is_below_it(self):
        self.assertEqual(next_version("0.86.3", "patch"), "0.86.4")
        self.assertEqual(next_version("0.86.3", "minor"), "0.87.0")
        self.assertEqual(next_version("0.86.3", "major"), "1.0.0")

    def test_numbers_are_compared_and_bumped_as_numbers(self):
        self.assertEqual(next_version("0.9.9", "patch"), "0.9.10")
        self.assertEqual(next_version("0.9.9", "minor"), "0.10.0")

    def test_the_largest_bump_among_fragments_wins(self):
        def frags(*bumps):
            return [Fragment(f"{i}.md", b, "t") for i, b in enumerate(bumps)]
        self.assertEqual(largest_bump(frags("patch")), "patch")
        self.assertEqual(largest_bump(frags("patch", "minor", "patch")), "minor")
        self.assertEqual(largest_bump(frags("minor", "major", "patch")), "major")

    def test_base_is_main_when_it_is_the_highest(self):
        self.assertEqual(base_version("0.87.0", {"dv--v0.86.0"}, "dv"), "0.87.0")

    def test_base_is_the_highest_release_when_it_is_above_main(self):
        self.assertEqual(base_version("0.86.0", {"dv--v0.9.0", "dv--v0.88.1"}, "dv"), "0.88.1")

    def test_other_plugins_and_malformed_tags_are_ignored(self):
        tags = {"dv-extra--v9.0.0", "other--v5.0.0", "dv--v1.x", "dv--v0.86.0"}
        self.assertEqual(base_version("0.85.0", tags, "dv"), "0.86.0")

    def test_main_version_not_yet_released_is_not_reused(self):
        # main holds 0.87.0 with no release yet: the next minor is 0.88.0, not 0.87.0.
        base = base_version("0.87.0", {"dv--v0.86.0"}, "dv")
        self.assertEqual(next_version(base, "minor"), "0.88.0")

    def test_ls_remote_tags_reads_annotated_lines_as_the_tag_and_keeps_names_whole(self):
        out = "\n".join([
            f"{SHA}\trefs/tags/dv--v0.1.0",
            f"{'b' * 40}\trefs/tags/dv--v0.2.0",  # annotated: the tag object ...
            f"{SHA}\trefs/tags/dv--v0.2.0^{{}}",  # ... and the commit it points at
            f"{SHA}\trefs/tags/x/refs/tags/dv--v9.0.0",  # ls-remote's pattern lists it too
            f"{SHA}\trefs/heads/dv--v8.0.0",  # a branch, not a tag
            f"{SHA}\trefs/tags/dv--v1.0",  # not MAJOR.MINOR.PATCH
            "not a listing line",
        ])
        tags = ls_remote_tags(out + "\n")
        self.assertEqual(tags, {"dv--v0.1.0", "dv--v0.2.0", "x/refs/tags/dv--v9.0.0", "dv--v1.0"})
        self.assertEqual(base_version("0.0.1", tags, "dv"), "0.2.0")

    def test_notes_file_has_heading_every_fragment_and_numbering_line(self):
        text = release_notes_text("dv", "0.87.0", "0.86.0", "minor",
                                  [Fragment("a.md", "patch", "Alpha."),
                                   Fragment("b.md", "minor", "Beta.\n\nMore.")])
        self.assertTrue(text.startswith("# dv \u2014 v0.87.0\n\nAlpha.\n\nBeta.\n\nMore.\n\n"))
        self.assertIn("Numbering: 0.87.0 is the next minor after 0.86.0", text)
        self.assertTrue(text.endswith("\n"))


def make_tree(root: Path, version: str = "0.86.0", skills=("alpha", "beta")) -> None:
    """A dv plugin tree shaped like the repo's: every place a bump changes."""
    write(root, "plugins/dv/.claude-plugin/plugin.json",
          '{\n  "name": "dv",\n  "version": "%s",\n  "description": "Uses %s of the tool, \\"version\\" too.",\n'
          '  "keywords": ["a"]\n}\n' % (version, version))
    for skill in skills:
        write(root, f"plugins/dv/skills/{skill}/SKILL.md",
              f'---\nname: {skill}\ndescription: Mentions version: "{version}" in prose.\n'
              f'metadata:\n  author: x\n  version: "{version}"\n---\n\n# {skill}\n\nBody says {version}.\n')
    for script in ("head_wait.py", "head_request_check.py", "head_decision_check.py", "owner_start_check.py"):
        write(root, f"plugins/dv/skills/director-mode/scripts/{script}",
              f'"""Doc mentions {version}."""\nOTHER = "{version}"\nVERSION = "{version}"\nprint(VERSION)\n')
    write(root, "plugins/dv/skills/director-mode/SKILL.md",
          f'---\nname: director-mode\nmetadata:\n  version: "{version}"\n---\n\nBody.\n')
    write(root, "README.md",
          "# skills\n\n| Plugin | Version | Skills | Description |\n| --- | --- | --- | --- |\n"
          f"| [`dv`](plugins/dv/) | `{version}` | `alpha`, `beta` | Mentions `{version}` in text. |\n"
          f"| [`other`](plugins/other/) | `{version}` | `x` | Another plugin. |\n")


class RewriteVersionsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        make_tree(self.root)

    def test_every_version_place_changes_and_nothing_else(self):
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertEqual(sorted(out), sorted([
            "plugins/dv/.claude-plugin/plugin.json",
            "plugins/dv/skills/alpha/SKILL.md",
            "plugins/dv/skills/beta/SKILL.md",
            "plugins/dv/skills/director-mode/SKILL.md",
            "plugins/dv/skills/director-mode/scripts/head_wait.py",
            "plugins/dv/skills/director-mode/scripts/head_request_check.py",
            "plugins/dv/skills/director-mode/scripts/head_decision_check.py",
            "plugins/dv/skills/director-mode/scripts/owner_start_check.py",
            "README.md",
        ]))
        for rel, text in out.items():
            old = (self.root / rel).read_text(encoding="utf-8")
            # Exactly one spot differs: undoing the one replaced version gives the old text back.
            self.assertEqual(text.count("0.87.0"), 1, rel)
            self.assertEqual(text.replace("0.87.0", "0.86.0"), old, rel)

    def test_it_writes_nothing(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)

    def test_prose_mentions_and_other_plugin_rows_are_left_alone(self):
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertIn('"description": "Uses 0.86.0 of the tool', out["plugins/dv/.claude-plugin/plugin.json"])
        self.assertIn('Body says 0.86.0.', out["plugins/dv/skills/alpha/SKILL.md"])
        self.assertIn('description: Mentions version: "0.86.0" in prose.',
                      out["plugins/dv/skills/alpha/SKILL.md"])
        self.assertIn('OTHER = "0.86.0"', out["plugins/dv/skills/director-mode/scripts/head_wait.py"])
        readme = out["README.md"]
        self.assertIn("| [`dv`](plugins/dv/) | `0.87.0` | `alpha`, `beta` | Mentions `0.86.0` in text. |", readme)
        self.assertIn("| [`other`](plugins/other/) | `0.86.0` |", readme)

    def test_plugin_json_is_not_reserialised(self):
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertIn('{\n  "name": "dv",\n  "version": "0.87.0",\n', out["plugins/dv/.claude-plugin/plugin.json"])
        json.loads(out["plugins/dv/.claude-plugin/plugin.json"])

    def test_a_place_that_does_not_hold_the_version_names_itself_and_nothing_is_returned(self):
        write(self.root, "plugins/dv/skills/beta/SKILL.md",
              '---\nname: beta\nmetadata:\n  version: "0.85.0"\n---\n')
        write(self.root, "plugins/dv/skills/director-mode/scripts/head_wait.py", "print(1)\n")
        with self.assertRaises(ReleaseError) as cm:
            rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        msg = str(cm.exception)
        self.assertIn("plugins/dv/skills/beta/SKILL.md", msg)
        self.assertIn("plugins/dv/skills/director-mode/scripts/head_wait.py", msg)
        self.assertEqual(len(cm.exception.problems), 2)

    def test_a_version_key_outside_metadata_is_not_taken_for_metadata_version(self):
        # metadata.version has drifted; another mapping carries the old version.
        write(self.root, "plugins/dv/skills/beta/SKILL.md",
              '---\nname: beta\ncompat:\n  version: "0.86.0"\nmetadata:\n  author: x\n'
              '  version: "0.85.0"\n---\n\nBody.\n')
        with self.assertRaises(ReleaseError) as cm:
            rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertIn("plugins/dv/skills/beta/SKILL.md: expected metadata.version to read 0.86.0 once, found 0",
                      str(cm.exception))

    def test_a_version_nested_deeper_under_metadata_is_not_taken_for_metadata_version(self):
        write(self.root, "plugins/dv/skills/beta/SKILL.md",
              '---\nname: beta\nmetadata:\n  author: x\n  version: "0.85.0"\n  compat:\n'
              '    version: "0.86.0"\n---\n\nBody.\n')
        with self.assertRaises(ReleaseError) as cm:
            rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertIn("beta/SKILL.md: expected metadata.version to read 0.86.0 once, found 0",
                      str(cm.exception))

    def test_comment_lines_do_not_set_the_indent_or_end_the_metadata_mapping(self):
        write(self.root, "plugins/dv/skills/beta/SKILL.md",
              '---\nname: beta\nmetadata:  # the mapping\n  # a note indented less than the keys\n'
              '    author: x\n# a note at column 0\n\n    version: "0.86.0"  # bumped by prepare\n---\n')
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertIn('    version: "0.87.0"  # bumped by prepare\n', out["plugins/dv/skills/beta/SKILL.md"])
        self.assertEqual(out["plugins/dv/skills/beta/SKILL.md"].count("0.87.0"), 1)

    def test_a_trailing_comment_on_a_script_VERSION_line_is_kept(self):
        write(self.root, "plugins/dv/skills/director-mode/scripts/head_wait.py",
              'VERSION = "0.86.0"  # keep in step\n')
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertEqual(out["plugins/dv/skills/director-mode/scripts/head_wait.py"],
                         'VERSION = "0.87.0"  # keep in step\n')

    def test_a_four_space_metadata_mapping_is_read_by_its_own_indent(self):
        write(self.root, "plugins/dv/skills/beta/SKILL.md",
              '---\nname: beta\nmetadata:\n    author: x\n    version: "0.86.0"\n---\n')
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertIn('    version: "0.87.0"', out["plugins/dv/skills/beta/SKILL.md"])

    def test_the_version_under_metadata_changes_when_another_mapping_has_a_version_too(self):
        write(self.root, "plugins/dv/skills/beta/SKILL.md",
              '---\nname: beta\ncompat:\n  version: "0.86.0"\nmetadata:\n  author: x\n'
              '  version: "0.86.0"\n---\n\nBody.\n')
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertEqual(out["plugins/dv/skills/beta/SKILL.md"],
                         '---\nname: beta\ncompat:\n  version: "0.86.0"\nmetadata:\n  author: x\n'
                         '  version: "0.87.0"\n---\n\nBody.\n')

    def test_crlf_files_keep_their_line_endings(self):
        for rel in ("plugins/dv/.claude-plugin/plugin.json", "plugins/dv/skills/alpha/SKILL.md",
                    "plugins/dv/skills/director-mode/scripts/head_wait.py", "README.md"):
            path = self.root / rel
            path.write_bytes(path.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        for rel in ("plugins/dv/.claude-plugin/plugin.json", "plugins/dv/skills/alpha/SKILL.md",
                    "plugins/dv/skills/director-mode/scripts/head_wait.py", "README.md"):
            old = (self.root / rel).read_bytes().decode("utf-8")
            self.assertEqual(out[rel].replace("0.87.0", "0.86.0"), old, rel)
            self.assertNotIn("\n", out[rel].replace("\r\n", ""), rel)  # every newline still CRLF

    def test_a_symlinked_version_file_is_refused(self):
        outside = self.root.parent / (self.root.name + "-outside.md")
        outside.write_text("secret\n", encoding="utf-8")
        self.addCleanup(outside.unlink)
        (self.root / "README.md").unlink()
        (self.root / "README.md").symlink_to(outside)
        with self.assertRaises(ReleaseError) as cm:
            rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertIn("README.md: README.md is a symlink", str(cm.exception))

    def test_a_skill_without_frontmatter_is_refused(self):
        write(self.root, "plugins/dv/skills/beta/SKILL.md", "# no frontmatter\n")
        with self.assertRaises(ReleaseError) as cm:
            rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertIn("cannot find where metadata.version lives", str(cm.exception))

    MANIFEST = "plugins/dv/.claude-plugin/plugin.json"

    def test_a_nested_version_key_before_the_top_level_one_is_left_alone(self):
        # an object that comes first carries the same version; a match at any depth finds two
        text = ('{\n  "author": {\n    "name": "x",\n    "version": "0.86.0"\n  },\n'
                '  "name": "dv",\n  "version": "0.86.0"\n}\n')
        write(self.root, self.MANIFEST, text)
        out = rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
        self.assertEqual(out[self.MANIFEST],
                         '{\n  "author": {\n    "name": "x",\n    "version": "0.86.0"\n  },\n'
                         '  "name": "dv",\n  "version": "0.87.0"\n}\n')

    def test_a_nested_version_key_is_not_taken_for_the_top_level_one(self):
        # each holds the old version only in a nested object or array, before a top-level key
        # that is drifted, malformed or missing; a match at any depth would rewrite the nested one
        cases = {
            "only a nested key": '{\n  "name": "dv",\n  "engines": {\n    "version": "0.86.0"\n  }\n}\n',
            "a drifted top-level key": ('{\n  "compat": [\n    {\n      "version": "0.86.0"\n    }\n'
                                        '  ],\n  "version": "0.85.0"\n}\n'),
            "a malformed top-level value": ('{\n  "meta": {\n    "version": "0.86.0"\n  },\n'
                                            '  "version": "v0.86.0"\n}\n'),
            # a brace inside a string, after an escaped quote, must not lift the nested key
            "a string holding a brace": ('{\n  "note": "a \\"}\\" brace",\n  "meta": {\n'
                                         '    "version": "0.86.0"\n  },\n  "version": 86\n}\n'),
        }
        for name, text in cases.items():
            with self.subTest(case=name):
                json.loads(text)  # each case is valid JSON
                write(self.root, self.MANIFEST, text)
                with self.assertRaises(ReleaseError) as cm:
                    rewrite_versions(self.root, "dv", "0.86.0", "0.87.0")
                self.assertEqual(cm.exception.problems, [
                    f'{self.MANIFEST}: expected the top-level "version" to read 0.86.0 once, found 0'])


GIT_ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
}


class GithubUrlTest(unittest.TestCase):
    def test_the_url_is_built_from_a_checked_owner_and_name(self):
        for repo, url in (("o/r", "https://github.com/o/r.git"),
                          ("villavicencio/skills", "https://github.com/villavicencio/skills.git"),
                          ("my-org/a.b-c_d", "https://github.com/my-org/a.b-c_d.git"),
                          ("user_abc/x", "https://github.com/user_abc/x.git"),
                          ("A1/..x", "https://github.com/A1/..x.git"),
                          ("a" * 39 + "/" + "b" * 100, f"https://github.com/{'a' * 39}/{'b' * 100}.git")):
            with self.subTest(repo=repo[:30]):
                self.assertEqual(release_plugins.github_url(repo), url)

    def test_anything_outside_github_s_characters_is_refused_and_not_echoed(self):
        for repo in ("", "o", "o/", "/r", "o/r/x", "o/r.git", "o/.", "o/..", "-o/r", "_o/r", "o r/x",
                     "o/r x", "o/r\n", "o\n/r", "o.x/r", "o/r?x=1", "o/r#x", "o/r%2fx", "o:p/r", "o@h/r",
                     f"https://{FAKE_TOKEN}@github.com/o/r", f"{FAKE_TOKEN}@github.com:o/r",
                     "a" * 40 + "/r", "o/" + "b" * 101, "o\u00e9/r", "o/r\u00e9"):
            with self.subTest(repo=repo[:30]):
                with self.assertRaises(ReleaseError) as cm:
                    release_plugins.github_url(repo)
                # one fixed sentence: nothing of the rejected value is in it
                self.assertEqual(str(cm.exception), release_plugins.INVALID_REPO)


class RedactTest(unittest.TestCase):
    def test_userinfo_of_every_url_is_masked(self):
        cases = {
            f"fatal: unable to access 'https://{FAKE_TOKEN}@github.com/o/r.git/': 403":
                "fatal: unable to access 'https://***@github.com/o/r.git/': 403",
            "To https://user:pa55@github.com/o/r.git and ssh://git@github.com/o/r.git":
                "To https://***@github.com/o/r.git and ssh://***@github.com/o/r.git",
            "https://user:p@ss@github.com/o/r.git": "https://***@github.com/o/r.git",
            "plain text and git@github.com:o/r.git and https://github.com/o/r.git":
                "plain text and git@github.com:o/r.git and https://github.com/o/r.git",
        }
        for text, masked in cases.items():
            with self.subTest(text=text):
                self.assertEqual(release_plugins.redact(text), masked)


class InputSymlinkTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "root"
        self.root.mkdir()
        self.addCleanup(self._tmp.cleanup)
        self.outside = Path(self._tmp.name) / "outside"
        self.outside.mkdir()
        make_tree(self.root)
        fragment(self.root, "a.md", "bump: patch\ntext\n")

    def test_a_clean_tree_has_no_problem(self):
        self.assertEqual(release_plugins.input_symlink_problems(self.root), [])

    def test_missing_directories_are_not_listed_and_are_not_a_problem(self):
        import shutil
        shutil.rmtree(self.root / "docs/release-notes/unreleased")
        shutil.rmtree(self.root / "plugins/dv/skills/alpha")
        self.assertEqual(release_plugins.input_symlink_problems(self.root), [])
        shutil.rmtree(self.root / "plugins")
        self.assertEqual(release_plugins.input_symlink_problems(self.root), [])

    def test_each_input_kind_is_checked(self):
        def link(rel: str, target: Path):
            path = self.root / rel
            if path.is_dir() and not path.is_symlink():
                import shutil
                shutil.rmtree(path)
            else:
                path.unlink()
            path.symlink_to(target)

        cases = {
            "plugins/dv/.claude-plugin/plugin.json": self.outside / "m.json",
            "plugins/dv/skills/alpha/SKILL.md": self.outside / "s.md",
            "plugins/dv/skills/director-mode/scripts/head_wait.py": self.outside / "h.py",
            "README.md": self.outside / "r.md",
            "docs/release-notes/unreleased/a.md": self.outside / "f.md",
        }
        for rel, target in cases.items():
            target.write_text("x\n", encoding="utf-8")
            with self.subTest(rel=rel):
                saved = (self.root / rel).read_bytes()
                try:
                    link(rel, target)
                    problems = release_plugins.input_symlink_problems(self.root)
                    self.assertTrue(any(rel in p for p in problems), problems)
                finally:  # a failed subtest must not leave the tree broken for the next one
                    (self.root / rel).unlink(missing_ok=True)
                    (self.root / rel).write_bytes(saved)

    def test_a_symlinked_directory_is_refused_and_not_listed_through(self):
        import shutil
        listed: list[Path] = []
        real_iterdir, real_glob = Path.iterdir, Path.glob

        def iterdir(path):
            listed.append(path)
            return real_iterdir(path)

        def glob(path, *args, **kwargs):
            listed.append(path)
            return real_glob(path, *args, **kwargs)

        for rel in ("plugins/dv/skills/alpha", "plugins/dv/skills", "plugins/dv", "plugins",
                    "docs/release-notes"):
            with self.subTest(rel=rel):
                backup = Path(self._tmp.name) / "backup"
                shutil.rmtree(backup, ignore_errors=True)
                shutil.move(self.root / rel, backup)
                (self.root / rel).symlink_to(backup)
                try:
                    listed.clear()
                    with mock.patch.object(Path, "iterdir", iterdir), mock.patch.object(Path, "glob", glob):
                        problems = release_plugins.input_symlink_problems(self.root)
                    self.assertTrue(problems, rel)
                    self.assertTrue(any(f"{rel.split('/')[-1]} is a symlink" in p for p in problems), problems)
                    # a directory is listed only when it and its parents are real: nothing at or
                    # under the symlink (or reached through it) is listed
                    through = [str(x) for x in listed
                               if x == self.root / rel or (self.root / rel) in x.parents]
                    self.assertEqual(through, [], rel)
                finally:  # a failed subtest must not leave the tree broken for the next one
                    (self.root / rel).unlink()
                    shutil.move(backup, self.root / rel)

    def test_a_symlinked_plugin_directory_other_than_dv_is_refused(self):
        (self.root / "plugins/other").symlink_to(self.outside)
        problems = release_plugins.input_symlink_problems(self.root)
        self.assertTrue(any("plugins/other: other is a symlink" in p for p in problems), problems)


class RecoveryTextTest(unittest.TestCase):
    def test_the_checkout_path_is_shell_quoted(self):
        import shlex
        text = release_plugins.recovery_text(Path("/a b/c'd; rm -rf x"), "o/r", "release/dv-v1.0.0")
        command = text.split("`")[1]
        self.assertEqual(shlex.split(command)[:3], ["cd", "/a b/c'd; rm -rf x", "&&"])
        self.assertEqual(shlex.split(command)[3:6], ["gh", "pr", "create"])

    def test_a_control_character_in_the_checkout_path_stays_on_one_line(self):
        text = release_plugins.recovery_text(Path("/a\nb/c'd"), "o/r", "release/dv-v1.0.0")
        self.assertNotIn("\n", text)
        command = text.split("`")[1]
        self.assertTrue(command.startswith("cd $'/a\\x0ab/c\\'d' && gh pr create"), command)
        # bash reads it back as the path
        out = subprocess.run(["bash", "-c", f"printf %s {command.split(' && ')[0][3:]}"],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, "/a\nb/c'd")
        # a Unicode line break splits lines for Python too, so it is escaped as well
        for char, escape in (("\u2028", "\\xe2\\x80\\xa8"), ("\x85", "\\xc2\\x85"),
                             ("\x7f", "\\x7f")):
            quoted = release_plugins.one_line_quote(f"/x{char}y")
            self.assertEqual(quoted, f"$'/x{escape}y'")
            self.assertEqual(len(quoted.splitlines()), 1)
            back = subprocess.run(["bash", "-c", f"printf %s {quoted}"], capture_output=True,
                                  check=True).stdout.decode("utf-8")
            self.assertEqual(back, f"/x{char}y")
        self.assertEqual(release_plugins.one_line_quote("/caf\u00e9 x"), "'/caf\u00e9 x'")


class OpenReleasePrsTest(unittest.TestCase):
    def test_every_page_is_read_and_only_release_branches_are_kept(self):
        def pr(number, head, head_repo="o/r"):
            return {"number": number, "head": head, "head_repo": head_repo, "head_sha": SHA}
        lines = "\n".join(json.dumps(x) for x in [
            pr(3, "feat/x"),
            pr(4, "release/dv-v0.87.0"),
            pr(1200, "release/dv-v1.0.0"),  # beyond the first 1000 PRs
            pr(5, "release/other-v1.0.0"),
            pr(6, "release/dv-v0.88.0", "someone/fork"),  # a fork's: listed, by its name
            pr(7, "release/dv-v0.89.0", None),  # a deleted fork's: GitHub names no repository
        ])
        with mock.patch.object(release_plugins, "run", return_value=lines + "\n") as run:
            self.assertEqual(release_plugins.open_release_prs("o/r"), [
                ReleasePr(4, "release/dv-v0.87.0", "o/r", SHA),
                ReleasePr(1200, "release/dv-v1.0.0", "o/r", SHA),
                ReleasePr(6, "release/dv-v0.88.0", "someone/fork", SHA),
                ReleasePr(7, "release/dv-v0.89.0", None, SHA)])
        cmd = run.call_args[0][0]
        self.assertIn("--paginate", cmd)
        self.assertIn("head_repo: .head.repo.full_name", cmd[-1])
        self.assertIn("head_sha: .head.sha", cmd[-1])


NETWORK_GIT = {"ls-remote", "push", "fetch", "pull", "clone", "remote"}
URL = "https://github.com/o/r.git"  # what prepare targets for --repo o/r
# git commands that can discard or move uncommitted changes; prepare runs none of them
CHECKOUT_CHANGING_GIT = {"reset", "stash", "clean", "checkout", "restore", "rm", "mv"}
# git switch flags that throw away or merge local changes; prepare passes none of them
CHANGE_DISCARDING_SWITCH_FLAGS = {"-f", "--force", "--discard-changes", "-m", "--merge"}


class FakeGhRunner:
    """Runs git for real and answers `gh pr create`; records every command.

    Refuses a network git command (ls-remote, push, fetch, pull, clone, remote) that does not
    name the explicit URL, or that names `origin`: prepare must not read or use the remote's
    config. It runs an allowed one with URL replaced by `stand_in`, the bare repo that stands in
    for GitHub (PrepareFixture sets it), so the test side aims the URL there and no git
    `url.<base>.insteadOf` setting is needed, which prepare would refuse. The recorded call
    keeps URL.
    """

    stand_in: str | None = None

    def __init__(self):
        self.calls: list[list[str]] = []

    def __call__(self, cmd, cwd=None):
        self.calls.append(list(cmd))
        if cmd[0] == "git" and (cmd[1] in CHECKOUT_CHANGING_GIT or (
                cmd[1] == "switch" and CHANGE_DISCARDING_SWITCH_FLAGS & set(cmd))):
            raise AssertionError(f"a git command that can discard or move local changes: {cmd}")
        if cmd[0] == "git" and cmd[1] in NETWORK_GIT:
            if cmd[1] == "remote" or URL not in cmd or "origin" in cmd:
                raise AssertionError(f"a network git call that does not go to {URL}: {cmd}")
            if self.stand_in is None:
                raise AssertionError(f"no stand-in for GitHub is set for {cmd}")
            cmd = [self.stand_in if arg == URL else arg for arg in cmd]
        if cmd[0] == "gh":
            if cmd[1:3] == ["pr", "create"]:
                return "https://github.com/o/r/pull/1\n"
            if cmd[1:3] == ["pr", "close"]:
                return ""
            raise AssertionError(f"unexpected gh call {cmd}")
        return release_plugins.run(cmd, cwd=cwd)

    def network_calls(self) -> list[list[str]]:
        return [c for c in self.calls if c[0] == "git" and c[1] in NETWORK_GIT]

    def pushed_or_opened(self) -> bool:
        return any(c[:2] == ["git", "push"] or c[:3] == ["gh", "pr", "create"] for c in self.calls)

    def closed_or_deleted(self) -> bool:
        """Whether it closed a PR, pushed anything (a branch delete is a push) or deleted a ref."""
        return any(c[:3] == ["gh", "pr", "close"] or c[:2] in (["git", "push"], ["git", "update-ref"])
                   for c in self.calls)

    def index(self, prefix: list[str]) -> int:
        """The position of the first call that starts with `prefix`."""
        return next(n for n, c in enumerate(self.calls) if c[:len(prefix)] == prefix)


class FailingRunner(FakeGhRunner):
    """FakeGhRunner whose command starting with `fail_on` fails with `stderr`."""

    def __init__(self, fail_on: list[str], stderr: str):
        super().__init__()
        self.fail_on, self.stderr = fail_on, stderr

    def __call__(self, cmd, cwd=None):
        if cmd[:len(self.fail_on)] == self.fail_on:
            self.calls.append(list(cmd))
            raise subprocess.CalledProcessError(128, cmd, stderr=self.stderr)
        return super().__call__(cmd, cwd)


class Raising(FakeGhRunner):
    """FakeGhRunner whose `nth` command starting with `prefix` raises `error` instead of running."""

    def __init__(self, prefix: list[str], error: BaseException, nth: int = 1):
        super().__init__()
        self.prefix, self.error, self.left = prefix, error, nth

    def __call__(self, cmd, cwd=None):
        if cmd[:len(self.prefix)] == self.prefix:
            self.left -= 1
            if self.left == 0:
                self.calls.append(list(cmd))
                raise self.error
        return super().__call__(cmd, cwd)


class After(FakeGhRunner):
    """FakeGhRunner that calls `action()` once, right after the first command starting with
    `prefix` has run."""

    def __init__(self, prefix: list[str], action):
        super().__init__()
        self.prefix, self.action, self.done = prefix, action, False

    def __call__(self, cmd, cwd=None):
        out = super().__call__(cmd, cwd)
        if not self.done and cmd[:len(self.prefix)] == self.prefix:
            self.done = True
            self.action()
        return out


class PrepareFixture(unittest.TestCase):
    """prepare against a real temporary git repo and a fake gh. The bare repo `origin.git` stands
    in for GitHub: the runner (FakeGhRunner) runs prepare's network git calls with
    https://github.com/o/r.git replaced by its path, so they reach it without the network and
    without a URL rewrite setting. The clone's own `origin` remote also points at it until a
    test changes that.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.origin = tmp / "origin.git"
        self.root = tmp / "work tree"  # a space, so every printed path must be quoted
        env = mock.patch.dict(os.environ, {
            **GIT_ENV, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "1",
            # say_error prints `::error::` instead of `error: ` under GitHub Actions
            "GITHUB_ACTIONS": "",
            # a stray use of the credential URL fails at once on this path, never on the network;
            # it rewrites another repository's URL, so prepare's rewrite check lets it be
            "GIT_CONFIG_KEY_0": f"url.{tmp / 'nowhere.git'}.insteadOf", "GIT_CONFIG_VALUE_0": OTHER_URL,
        })
        env.start()
        self.addCleanup(env.stop)
        stand_in = mock.patch.object(FakeGhRunner, "stand_in", str(self.origin))
        stand_in.start()
        self.addCleanup(stand_in.stop)
        self.git(tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git(tmp, "clone", "-q", str(self.origin), str(self.root))
        self.git(self.root, "switch", "-q", "-c", "main")
        make_tree(self.root)
        fragment(self.root, "VIL-1.md", "bump: patch\nFix one thing.\n")
        fragment(self.root, "VIL-2.md", "bump: minor\nAdd another.\n")
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "base")
        self.git(self.root, "push", "-q", "origin", "main")
        self.released = ({"dv--v0.86.0", "other--v9.0.0"}, set())
        self.open_prs: list[ReleasePr] = []
        for name, value in (
            ("fetch_releases", lambda repo: self.released),
            ("open_release_prs", lambda repo: self.open_prs),
        ):
            patcher = mock.patch.object(release_plugins, name, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def git(self, cwd, *args) -> str:
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                              text=True).stdout

    def prepare(self, *extra, runner=None, repo_args=("--repo", "o/r")):
        runner = runner or FakeGhRunner()
        err = io.StringIO()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = prepare_main([*repo_args, "--root", str(self.root), *extra], runner=runner)
        return rc, out.getvalue(), err.getvalue(), runner

    def state(self) -> tuple:
        files = {p.relative_to(self.root).as_posix(): p.read_bytes()
                 for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}
        return (self.git(self.root, "branch", "--list"), self.git(self.root, "rev-parse", "HEAD"),
                self.git(self.root, "status", "--porcelain"), files,
                self.git(self.origin, "branch", "--list"))

    def head(self) -> str:
        """Where the clone's HEAD is: `refs/heads/<name>` on a branch, else the commit's SHA."""
        ref = subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=self.root,
                             capture_output=True, text=True)
        # only the closing newline: a branch name can end in Unicode whitespace
        return ref.stdout.removesuffix("\n") if ref.returncode == 0 else self.git(
            self.root, "rev-parse", "HEAD").strip()

    def version_on(self, branch: str) -> str:
        """dv's plugin.json version in the commit `branch` points at (whatever is checked out)."""
        manifest = self.git(self.root, "show", f"{branch}:plugins/dv/.claude-plugin/plugin.json")
        return json.loads(manifest)["version"]

    def recovery_line(self, err: str) -> str:
        """The one line a stopped run prints after its error lines. Every other line on stderr
        is an error line, so no second recovery line can hide a command."""
        prefix = "::error::" if os.environ.get("GITHUB_ACTIONS") == "true" else "error: "
        lines = err.splitlines()
        self.assertTrue(lines, "nothing on stderr")
        self.assertTrue(all(line.startswith(prefix) for line in lines[:-1]), err)
        self.assertFalse(lines[-1].startswith(prefix), err)
        return lines[-1]

    RELEASE = "release/dv-v0.87.0"  # the branch a run from the fixture makes
    PLANNED = sorted([
        "README.md", "docs/release-notes/dv--v0.87.0.md", "docs/release-notes/unreleased/VIL-1.md",
        "docs/release-notes/unreleased/VIL-2.md", "plugins/dv/.claude-plugin/plugin.json",
        "plugins/dv/skills/alpha/SKILL.md", "plugins/dv/skills/beta/SKILL.md",
        "plugins/dv/skills/director-mode/SKILL.md",
        *(f"plugins/dv/skills/director-mode/scripts/{s}"
          for s in ("head_wait.py", "head_request_check.py", "head_decision_check.py", "owner_start_check.py"))])

    def pr_command(self) -> str:
        """The command the facts give after a push: it opens the PR on GitHub."""
        return (f"`cd {shlex.quote(str(self.root.resolve()))} && gh pr create --repo o/r --base "
                f"main --head {self.RELEASE} --fill`")

    def facts(self, step: str, made: str = "was not made") -> str:
        """The facts a run from the fixture's main prints when it stops after `step`, the last
        step it finished: "checks" (`made` says what became of the branch), "branch" (made; a
        write or delete failed), "files" (all written and deleted; staging or the commit
        failed), "commit", "push"."""
        root, b = shlex.quote(str(self.root.resolve())), self.RELEASE
        start = self.git(self.origin, "rev-parse", "main").strip()
        files = ", ".join(shlex.quote(rel) for rel in self.PLANNED)
        made = {"was not made": f"there is no branch {b}",
                "made": f"branch {b} exists, at {start}",
                "unreadable": f"whether branch {b} exists could not be read (the error is above)"
                }[made]
        return {
            "checks": f"prepare stopped while creating branch {b} from commit {start} in {root}: "
                      f"{made}. No file was written, and no release commit was made or pushed.",
            "branch": f"prepare stopped while changing files in {root}. It created branch {b} "
                      f"from commit {start}, and was writing or deleting: {files}. No release "
                      "commit was made or pushed.",
            "files": f"prepare stopped before committing in {root}. It created branch {b} from "
                     f"commit {start}, and wrote or deleted every planned file: {files}. No "
                     "release commit was made or pushed.",
            "commit": f"prepare committed the release on branch {b} in {root}, on top of commit "
                      f"{start}, and stopped before or while pushing it to GitHub in o/r, so it "
                      "opened no PR.",
            "push": f"prepare pushed {b}, but gh pr create reported no PR. If none is open for {b}, "
                    f"open it with {self.pr_command()} (the commit message carries the planned PR "
                    f"body). A new prepare run refuses while {b} exists on GitHub.",
        }[step]

    def assert_no_checkout_command(self, line: str, allowed: str = ""):
        """`line` names no command, apart from `allowed`: the `gh pr create` command printed after
        a push, which changes GitHub, not the checkout. The checkout's path, the planned files,
        the branch names and commit SHAs are taken out first, since they can hold any word; a
        command would show as backquoted text, a `git `, `rm ` or `cd ` word, or an option."""
        text = line.replace(allowed, "") if allowed else line
        for name in (shlex.quote(str(self.root.resolve())), *map(shlex.quote, self.PLANNED),
                     self.RELEASE):
            text = text.replace(name, "")
        # the facts name the commit a run started from, and a SHA ending in `cd` would read as a
        # `cd ` command with the space after it (VIL-1542)
        text = re.sub(r"\b[0-9a-f]{40}\b|\b[0-9a-f]{64}\b", "", text)
        for word in ("`", "git ", "rm ", "cd ", "--", "branch -", "reset", "stash", "restore"):
            self.assertNotIn(word, text, line)


class PrepareTest(PrepareFixture):
    def test_real_run_branches_rewrites_commits_pushes_and_opens_the_pr(self):
        rc, out, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        self.assertEqual(out.splitlines(), ["https://github.com/o/r/pull/1",
                                            "The checkout is on main, where prepare started."])
        branch = "release/dv-v0.87.0"
        self.assertEqual(self.git(self.root, "branch", "--show-current").strip(), "main")
        self.assertIn(branch, self.git(self.origin, "branch", "--list"))
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")
        # one commit on top of main; the diff is exactly the version places, the notes, the fragments
        changed = dict(line.split("\t")[::-1] for line in self.git(
            self.root, "diff", "--no-renames", "--name-status", f"main..{branch}").splitlines())
        self.assertEqual(changed["docs/release-notes/dv--v0.87.0.md"], "A")
        self.assertEqual(changed["docs/release-notes/unreleased/VIL-1.md"], "D")
        self.assertEqual(changed["docs/release-notes/unreleased/VIL-2.md"], "D")
        self.assertEqual(len(changed), 9 + 3)  # 9 version places (fixture), notes, 2 fragments
        self.assertEqual(self.git(self.root, "rev-list", "--count", f"main..{branch}").strip(), "1")
        notes = self.git(self.root, "show", f"{branch}:docs/release-notes/dv--v0.87.0.md")
        self.assertIn("Fix one thing.", notes)
        self.assertIn("Add another.", notes)
        self.assertEqual(self.version_on(branch), "0.87.0")
        [pr] = [c for c in runner.calls if c[:3] == ["gh", "pr", "create"]]
        self.assertEqual(pr[pr.index("--head") + 1], "release/dv-v0.87.0")
        self.assertEqual(pr[pr.index("--base") + 1], "main")
        self.assertEqual(pr[pr.index("--title") + 1], "Release dv v0.87.0")
        self.assertIn("VIL-1.md", pr[pr.index("--body") + 1])

    def test_a_release_higher_than_main_raises_the_base(self):
        self.released = ({"dv--v0.88.2"}, {"dv--v0.89.0"})  # a published one and a draft
        rc, *_ = self.prepare()
        self.assertEqual(rc, 0)
        self.assertEqual(self.version_on("release/dv-v0.90.0"), "0.90.0")

    def test_a_dv_tag_on_github_with_no_release_raises_the_base(self):
        # 0.86.0 is released. A dv--v<x> tag on the stand-in for GitHub has no release. Without
        # counting it, the minor bump picks 0.87.0 whatever the tags, and if dv--v0.87.0 is the
        # tag, the publisher finds it made (--verify-tag) and publishes on that older commit.
        cases = [
            (["dv--v0.87.0"], "0.88.0"),  # a lightweight tag
            (["-a", "-m", "annotated", "dv--v0.88.0"], "0.89.0"),  # listed twice, once as ^{}
        ]
        for tag_args, expected in cases:
            with self.subTest(tag_args=tag_args):
                self.setUp()
                self.git(self.origin, "tag", *tag_args, "main")
                # neither of these counts: the name only ends in a dv tag's, or is not semver
                self.git(self.origin, "tag", "x/refs/tags/dv--v9.0.0", "main")
                self.git(self.origin, "tag", "dv--v1.0", "main")
                rc, out, err, runner = self.prepare()
                self.assertEqual((rc, err), (0, ""), err)
                self.assertEqual(self.version_on(f"release/dv-v{expected}"), expected)
                self.assertIn(f"release/dv-v{expected}", self.git(self.origin, "branch", "--list"))
                # the run ends back on main; read the release commit's tree from here on
                self.git(self.root, "switch", "-q", f"release/dv-v{expected}")
                self.assertIn(["git", "ls-remote", "--tags", URL, "refs/tags/dv--v*"], runner.calls)
                # the new version's tag is not on GitHub, so the publisher makes it at the
                # merge commit (--target) instead of publishing on an existing tag
                tags = ls_remote_tags(self.git(self.origin, "ls-remote", "--tags", "."))
                self.assertNotIn(f"dv--v{expected}", tags)
                plugins = release_plugins.read_plugins(self.root)
                [release] = plan(plugins, *self.released, existing_tags=tags, notes_check=notes_ok)
                self.assertIn("--target", create_command(release, "o/r", SHA))
                self.assertNotIn("--verify-tag", create_command(release, "o/r", SHA))

    def test_the_pr_body_and_the_commit_message_name_main_s_commit(self):
        main_sha = self.git(self.origin, "rev-parse", "main").strip()
        rc, out, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        [pr] = [c for c in runner.calls if c[:3] == ["gh", "pr", "create"]]
        line = f"from main at commit `{main_sha}`"
        self.assertIn(line, pr[pr.index("--body") + 1])
        self.assertIn(line, self.git(self.root, "log", "-1", "--format=%B", "release/dv-v0.87.0"))
        self.assertEqual(self.git(self.root, "rev-parse", "release/dv-v0.87.0~1").strip(), main_sha)

    def test_head_moving_after_the_checks_stops_before_anything_changes(self):
        class Moves(FakeGhRunner):
            def __call__(self, cmd, cwd=None):
                if cmd[:3] == ["git", "rev-parse", "HEAD"]:
                    self.heads = getattr(self, "heads", 0) + 1
                    if self.heads == 2:  # the start commit, read after the checks
                        self.calls.append(list(cmd))
                        return "b" * 40 + "\n"
                return super().__call__(cmd, cwd)

        before = self.state()
        rc, _, err, runner = self.prepare(runner=Moves())
        self.assertEqual(rc, 1)
        self.assertIn(f"to {'b' * 40} after the checks", err)
        self.assertIn("prepare changed nothing.", err)
        self.assertFalse(runner.closed_or_deleted() or runner.pushed_or_opened())
        self.assertEqual(self.state(), before)

    def test_dry_run_prints_the_version_and_files_and_writes_nothing(self):
        before = self.state()
        rc, out, err, runner = self.prepare("--dry-run")
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("-> 0.87.0", out)
        self.assertIn("release/dv-v0.87.0", out)
        self.assertIn("Would change 12 files", out)
        self.assertIn("  A docs/release-notes/dv--v0.87.0.md", out)
        self.assertIn("  D docs/release-notes/unreleased/VIL-1.md", out)
        self.assertIn("  M README.md", out)
        self.assertEqual(self.state(), before)
        self.assertFalse(runner.pushed_or_opened())
        self.assertFalse([c for c in runner.calls if c[:2] in (["git", "switch"], ["git", "commit"])])

    def test_refuses_with_no_fragments_and_changes_nothing(self):
        for p in (self.root / "docs/release-notes/unreleased").glob("*.md"):
            p.unlink()
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "no fragments")
        self.git(self.root, "push", "-q", "origin", "main")
        for extra in ((), ("--dry-run",)):
            before = self.state()
            rc, out, err, runner = self.prepare(*extra)
            self.assertEqual(rc, 1)
            self.assertIn("no release-notes fragments", err)
            self.assertIn("prepare changed nothing", err)
            self.assertEqual(self.state(), before)
            self.assertFalse(runner.pushed_or_opened())

    def test_refuses_when_a_release_pr_is_open_and_changes_nothing(self):
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", SHA)]
        for extra in ((), ("--dry-run",)):
            before = self.state()
            rc, out, err, runner = self.prepare(*extra)
            self.assertEqual(rc, 1)
            self.assertIn("release PR is already open: #41 from release/dv-v0.86.1", err)
            self.assertIn("or run this command again with --replace-release-pr to close it and "
                          "delete its branch", err)
            self.assertFalse(runner.closed_or_deleted())
            self.assertEqual(self.state(), before)
            self.assertFalse(runner.pushed_or_opened())
            self.assertFalse([c for c in runner.calls if c[:2] in (["git", "switch"], ["git", "commit"])])

    def test_the_refusal_names_the_flag_only_when_the_flag_would_go_ahead(self):
        for prs in ([ReleasePr(41, "release/dv-v0.86.1", "o/r", SHA),
                     ReleasePr(42, "release/dv-v0.86.2", "o/r", SHA)],
                    [ReleasePr(41, "release/dv-v0.86.1", "someone/r", SHA)]):
            with self.subTest(prs=prs):
                self.open_prs = prs
                rc, _, err, runner = self.prepare()
                self.assertEqual(rc, 1)
                self.assertIn("release PR is already open: #41 from release/dv-v0.86.1; merge or "
                              "close it first\n", err)
                self.assertNotIn("--replace-release-pr", err)

    def test_both_refusals_are_listed_together(self):
        for p in (self.root / "docs/release-notes/unreleased").glob("*.md"):
            p.unlink()
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", SHA)]
        rc, _, err, _ = self.prepare("--dry-run")
        self.assertEqual(rc, 1)
        self.assertIn("no release-notes fragments", err)
        self.assertIn("already open", err)

    def test_a_bad_fragment_refuses_and_changes_nothing(self):
        fragment(self.root, "VIL-3.md", "no bump line\n")
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "bad")
        self.git(self.root, "push", "-q", "origin", "main")
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("VIL-3.md", err)
        self.assertEqual(self.state(), before)
        self.assertFalse(runner.pushed_or_opened())

    def test_a_real_run_refuses_a_dirty_tree_or_a_checkout_behind_main(self):
        write(self.root, "stray.txt", "x")
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("working tree is not clean", err)
        self.assertEqual(self.state(), before)
        # the same state is only a note under --dry-run
        rc, out, _, _ = self.prepare("--dry-run")
        self.assertEqual(rc, 0)
        self.assertIn("note: a real run would refuse: the working tree is not clean", out)
        (self.root / "stray.txt").unlink()
        write(self.root, "docs/x.md", "x")
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "ahead of origin")
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("is not main on GitHub in o/r", err)
        self.assertFalse(runner.pushed_or_opened())

    def push_side_branch(self, name: str, commit: bool = False):
        """Put `refs/heads/<name>` on the stand-in for GitHub, at HEAD or at a new commit."""
        if commit:
            self.git(self.root, "switch", "-q", "-c", "side")
            write(self.root, "side.txt", "side")
            self.git(self.root, "add", "-A")
            self.git(self.root, "commit", "-q", "-m", "side")
        self.git(self.root, "push", "-q", "origin", f"HEAD:refs/heads/{name}")
        if commit:
            self.git(self.root, "switch", "-q", "main")
            self.git(self.root, "branch", "-q", "-D", "side")

    def ls_remote_stub(self, main_output: str):
        """A runner whose `git ls-remote <url> refs/heads/main` answers `main_output`."""
        class Stub(FakeGhRunner):
            def __call__(self, cmd, cwd=None):
                if cmd[:2] == ["git", "ls-remote"] and cmd[-1] == "refs/heads/main":
                    self.calls.append(list(cmd))
                    return main_output
                return super().__call__(cmd, cwd)
        return Stub()

    def test_a_branch_that_only_ends_in_the_release_branch_name_is_not_a_taken_name(self):
        # ls-remote matches `release/dv-v0.87.0` at a slash boundary, so it lists this one too
        self.push_side_branch("foo/release/dv-v0.87.0")
        self.assertIn("refs/heads/foo/release/dv-v0.87.0",
                      self.git(self.origin, "ls-remote", ".", "release/dv-v0.87.0"))
        rc, _, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        self.assertTrue(runner.pushed_or_opened())

    def test_a_ref_that_only_ends_in_refs_heads_main_does_not_change_the_compared_sha(self):
        # it sorts before refs/heads/main and points at another commit
        self.push_side_branch("a/refs/heads/main", commit=True)
        listed = self.git(self.origin, "ls-remote", ".", "refs/heads/main")
        self.assertIn("refs/heads/a/refs/heads/main", listed)
        self.assertTrue(listed.splitlines()[0].endswith("refs/heads/a/refs/heads/main"))
        rc, _, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        self.assertTrue(runner.pushed_or_opened())

    def test_two_exact_main_lines_refuse_as_ambiguous_without_comparing_head(self):
        head = self.git(self.root, "rev-parse", "HEAD").strip()
        out = f"{head}\trefs/heads/main\n{'0' * 40}\trefs/heads/main\n"
        before = self.state()
        rc, _, err, runner = self.prepare(runner=self.ls_remote_stub(out))
        self.assertEqual(rc, 1)
        self.assertIn("main on GitHub in o/r is ambiguous", err)
        self.assertNotIn("is not main on GitHub", err)
        self.assertIn("prepare changed nothing.", err)
        self.assertFalse(runner.pushed_or_opened())
        self.assertEqual(self.state(), before)

    def test_an_empty_main_listing_refuses_as_unreadable(self):
        for out in ("", f"{'a' * 40}\trefs/heads/other\n", "not-a-sha\trefs/heads/main\n"):
            with self.subTest(out=out):
                before = self.state()
                rc, _, err, runner = self.prepare(runner=self.ls_remote_stub(out))
                self.assertEqual(rc, 1)
                self.assertIn("main on GitHub in o/r is unreadable", err)
                self.assertFalse(runner.pushed_or_opened())
                self.assertEqual(self.state(), before)

    def test_a_branch_name_already_taken_refuses(self):
        self.git(self.root, "branch", "release/dv-v0.87.0")
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("local branch release/dv-v0.87.0 already exists", err)
        self.assertEqual(self.state(), before)

    def test_a_branch_name_already_on_github_refuses(self):
        self.git(self.root, "push", "-q", "origin", "main:refs/heads/release/dv-v0.87.0")
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("branch release/dv-v0.87.0 already exists on GitHub in o/r", err)
        self.assertEqual(self.state(), before)
        self.assertFalse(runner.pushed_or_opened())

    def test_a_version_place_that_does_not_match_refuses_before_any_write(self):
        write(self.root, "plugins/dv/skills/beta/SKILL.md",
              '---\nname: beta\nmetadata:\n  version: "0.85.0"\n---\n')
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "drift")
        self.git(self.root, "push", "-q", "origin", "main")
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("plugins/dv/skills/beta/SKILL.md", err)
        self.assertEqual(self.state(), before)

    def test_unusual_file_names_do_not_trip_the_staged_diff_check(self):
        fragment(self.root, "\u00e9t\u00e9.md", "bump: patch\nAccented name.\n")
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "accented")
        self.git(self.root, "push", "-q", "origin", "main")
        rc, _, err, _ = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)

    def test_a_symlinked_fragment_directory_refuses_before_any_branch_or_delete(self):
        outside = Path(self._tmp.name) / "outside"
        outside.mkdir()
        (outside / "keep.md").write_text("bump: patch\nSomeone else's file.\n", encoding="utf-8")
        frag_dir = self.root / "docs/release-notes/unreleased"
        for p in frag_dir.glob("*.md"):
            p.unlink()
        frag_dir.rmdir()
        frag_dir.symlink_to(outside)
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "symlink")
        self.git(self.root, "push", "-q", "origin", "main")
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("unreleased is a symlink", err)
        self.assertEqual(self.state(), before)
        self.assertTrue((outside / "keep.md").exists())
        self.assertFalse(runner.pushed_or_opened())

    def test_one_long_fragment_that_git_would_pair_with_the_notes_file_as_a_rename(self):
        for p in (self.root / "docs/release-notes/unreleased").glob("*.md"):
            p.unlink()
        body = "\n".join(f"Release note line {i}: a fairly long sentence about one change." for i in range(12))
        fragment(self.root, "VIL-7.md", f"bump: patch\n{body}\n")
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "one long fragment")
        self.git(self.root, "push", "-q", "origin", "main")
        rc, _, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        self.assertTrue(runner.pushed_or_opened())
        # the fixture really is a rename for git when detection is on
        new = "main..release/dv-v0.86.1"  # the run ends back on main
        status = self.git(self.root, "diff", "-M", "--name-status", new)
        self.assertRegex(status, r"(?m)^R\d+\tdocs/release-notes/unreleased/VIL-7\.md\tdocs/release-notes/dv--v0\.86\.1\.md$")
        changed = self.git(self.root, "diff", "--no-renames", "--name-status", new)
        self.assertIn("D\tdocs/release-notes/unreleased/VIL-7.md", changed)
        self.assertIn("A\tdocs/release-notes/dv--v0.86.1.md", changed)

    def test_a_symlinked_manifest_of_another_plugin_refuses_before_read_plugins_opens_it(self):
        other = self.root / "plugins/other/.claude-plugin"
        other.mkdir(parents=True)
        elsewhere = Path(self._tmp.name) / "elsewhere.json"
        elsewhere.write_text('{"name": "other", "version": "1.0.0"}', encoding="utf-8")
        (other / "plugin.json").symlink_to(elsewhere)
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "symlinked manifest")
        self.git(self.root, "push", "-q", "origin", "main")
        before = self.state()
        with mock.patch.object(release_plugins, "read_plugins",
                               side_effect=AssertionError("opened a manifest")) as rp:
            rc, _, err, runner = self.prepare("--dry-run")
            self.assertEqual(rc, 1)
            rp.assert_not_called()
        self.assertIn("plugins/other/.claude-plugin/plugin.json: plugin.json is a symlink", err)
        self.assertEqual(self.state(), before)

    def test_a_failed_pr_create_after_the_push_says_how_to_recover(self):
        class Failing(FakeGhRunner):
            def __call__(self, cmd, cwd=None):
                if cmd[:3] == ["gh", "pr", "create"]:
                    self.calls.append(list(cmd))
                    raise subprocess.CalledProcessError(1, cmd, stderr="boom")
                return super().__call__(cmd, cwd)

        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = prepare_main(["--repo", "o/r", "--root", str(self.root)], runner=Failing())
        self.assertEqual(rc, 1)
        msg = err.getvalue()
        self.assertIn("pushed release/dv-v0.87.0, but gh pr create reported no PR", msg)
        self.assertIn("gh pr create --repo o/r --base main --head release/dv-v0.87.0 --fill", msg)
        self.assertNotIn("branch -D", msg)
        self.assertTrue(self.recovery_line(msg).endswith(
            "The checkout is on main, where prepare started."), msg)
        self.assertEqual(self.head(), "refs/heads/main")
        # --fill rebuilds the PR from the commit, so the commit message holds the planned body
        body = self.git(self.root, "log", "-1", "--format=%B", "release/dv-v0.87.0")
        self.assertTrue(body.startswith("Release dv v0.87.0\n\n"))
        self.assertIn("`VIL-1.md` (patch)", body)
        self.assertIn("Merging it publishes the release", body)
        self.assertNotIn("Fix one thing", msg)  # the PR body is not dumped into the error

    def ignore(self, pattern: str):
        """Make git ignore `pattern` in the clone without a tracked file changing."""
        with open(self.root / ".git/info/exclude", "a", encoding="utf-8") as fh:
            fh.write(pattern + "\n")

    def test_an_ignored_untracked_fragment_is_refused_before_anything_is_deleted(self):
        fragment(self.root, "VIL-9.md", "bump: patch\nAn ignored one.\n")
        self.ignore("docs/release-notes/unreleased/VIL-9.md")
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")  # the tree is clean
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("docs/release-notes/unreleased/VIL-9.md would be deleted, but git does not "
                      "track it", err)
        self.assertIn("prepare changed nothing.", err)
        self.assertTrue((self.root / "docs/release-notes/unreleased/VIL-9.md").exists())
        self.assertFalse(any(c[:2] == ["git", "switch"] for c in runner.calls))
        self.assertEqual(self.state(), before)

    def test_an_ignored_notes_target_is_refused_before_anything_is_deleted(self):
        self.ignore("docs/release-notes/dv--v0.87.0.md")
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("docs/release-notes/dv--v0.87.0.md would be written, but git ignores it", err)
        self.assertIn("prepare changed nothing.", err)
        self.assertFalse(any(c[:2] == ["git", "switch"] for c in runner.calls))
        self.assertEqual(self.state(), before)
        for name in ("VIL-1.md", "VIL-2.md"):
            self.assertTrue((self.root / "docs/release-notes/unreleased" / name).exists())

    def test_a_dry_run_prints_the_unstageable_files_as_notes(self):
        fragment(self.root, "VIL-9.md", "bump: patch\nAn ignored one.\n")
        self.ignore("docs/release-notes/unreleased/VIL-9.md")
        self.ignore("docs/release-notes/dv--v0.87.0.md")
        before = self.state()
        rc, out, err, _ = self.prepare("--dry-run")
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("note: a real run would refuse: docs/release-notes/unreleased/VIL-9.md "
                      "would be deleted, but git does not track it", out)
        self.assertIn("note: a real run would refuse: docs/release-notes/dv--v0.87.0.md "
                      "would be written, but git ignores it", out)
        self.assertEqual(self.state(), before)

    def test_a_path_with_a_space_is_quoted_in_the_refusal(self):
        fragment(self.root, "VIL 9.md", "bump: patch\nA spaced one.\n")
        self.ignore("docs/release-notes/unreleased/VIL 9.md")
        rc, _, err, _ = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("'docs/release-notes/unreleased/VIL 9.md' would be deleted", err)

    def test_tracked_files_that_match_an_ignore_rule_are_not_refused(self):
        # tracked files are staged whatever the ignore rules say, so they must pass
        self.ignore("docs/release-notes/unreleased/*.md")
        self.ignore("plugins/dv/.claude-plugin/plugin.json")
        rc, _, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        self.assertTrue(runner.pushed_or_opened())
        self.assertEqual(self.git(self.root, "ls-tree", "--name-only", "release/dv-v0.87.0",
                                  "docs/release-notes/unreleased/"), "")  # both fragments deleted

    def run_prepare_with_open_failing_on_write(self, which: int):
        """Run a real prepare whose `which`th file write (1-based) raises ENOSPC."""
        real_open, writes = open, []

        def flaky(path, mode="r", *args, **kwargs):
            if "w" in mode and Path(path).is_relative_to(self.root.resolve()):
                writes.append(str(path))
                if len(writes) == which:
                    raise OSError(errno.ENOSPC, "No space left on device", str(path))
            return real_open(path, mode, *args, **kwargs)

        err = io.StringIO()
        with mock.patch("builtins.open", flaky), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = prepare_main(["--repo", "o/r", "--root", str(self.root)], runner=FakeGhRunner())
        return rc, err.getvalue()

    def assert_write_phase_recovery(self, rc, msg, start):
        """A write-phase failure prints facts only: branch, start commit, planned files."""
        self.assertEqual(rc, 1)
        self.assertNotIn("Traceback", msg)
        self.assertIn("error: could not write or delete a file: ", msg)
        self.assertIn("It created branch release/dv-v0.87.0 from commit " + start, msg)
        self.assertIn("No release commit was made or pushed.", msg)
        root = shlex.quote(str(self.root.resolve()))
        self.assertIn(f"prepare stopped while changing files in {root}.", msg)
        files = ("docs/release-notes/dv--v0.87.0.md", "docs/release-notes/unreleased/VIL-1.md",
                 "docs/release-notes/unreleased/VIL-2.md", "plugins/dv/.claude-plugin/plugin.json")
        for rel in files:
            self.assertIn(shlex.quote(rel), msg)
        # no command and no advice to run one: what is safe to discard depends on the checkout.
        # Every line after the error lines is checked, not only the first.
        line = self.recovery_line(msg)
        self.assertTrue(line.startswith(f"prepare stopped while changing files in {root}."), line)
        self.assertTrue(line.endswith(
            "The checkout is on release/dv-v0.87.0, but prepare started on main: the release "
            "changes are not committed, and switching would carry them over to main."), line)
        self.assert_no_checkout_command(line)
        self.assertEqual(self.git(self.origin, "branch", "--list").split(), ["*", "main"])
        self.assertEqual(self.git(self.root, "branch", "--show-current").strip(), "release/dv-v0.87.0")
        self.assertEqual(self.git(self.root, "rev-list", "--count", "main..HEAD").strip(), "0")

    def test_a_failed_write_after_the_branch_is_made_says_what_state_it_is_in(self):
        start = self.git(self.root, "rev-parse", "HEAD").strip()
        rc, msg = self.run_prepare_with_open_failing_on_write(2)  # one file is already rewritten
        self.assertTrue(self.git(self.root, "status", "--porcelain").strip(), "a partial change")
        self.assert_write_phase_recovery(rc, msg, start)

    def test_a_failed_fragment_delete_says_what_state_it_is_in(self):
        start = self.git(self.root, "rev-parse", "HEAD").strip()
        real_unlink = Path.unlink

        def flaky(path, *args, **kwargs):
            if path.name == "VIL-2.md":
                raise PermissionError(errno.EACCES, "Permission denied", str(path))
            return real_unlink(path, *args, **kwargs)

        err = io.StringIO()
        with mock.patch.object(Path, "unlink", flaky), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = prepare_main(["--repo", "o/r", "--root", str(self.root)], runner=FakeGhRunner())
        self.assertIn("Permission denied", err.getvalue())
        self.assert_write_phase_recovery(rc, err.getvalue(), start)

    def test_an_unreadable_start_commit_stops_before_anything_changes(self):
        probe = FakeGhRunner()
        self.prepare(runner=probe)
        heads = [n for n, c in enumerate(probe.calls) if c[:3] == ["git", "rev-parse", "HEAD"]]
        self.git(self.root, "switch", "-q", "main")
        self.git(self.root, "branch", "-q", "-D", "release/dv-v0.87.0")
        self.git(self.root, "push", "-q", "origin", "--delete", "release/dv-v0.87.0")

        class Garbled(FakeGhRunner):
            def __call__(self, cmd, cwd=None):
                if len(self.calls) == heads[-1]:
                    self.calls.append(list(cmd))
                    return "not a sha\n"
                return super().__call__(cmd, cwd)

        before = self.state()
        rc, _, err, runner = self.prepare(runner=Garbled())
        self.assertEqual(rc, 1)
        self.assertIn("git rev-parse HEAD gave 'not a sha', not a commit SHA", err)
        self.assertIn("prepare changed nothing.", err)
        self.assertFalse(any(c[:2] == ["git", "switch"] for c in runner.calls))
        self.assertEqual(self.state(), before)

    def test_a_missing_tool_before_any_write_says_prepare_changed_nothing(self):
        class NoGit(FakeGhRunner):
            def __call__(self, cmd, cwd=None):
                if cmd[:2] == ["git", "status"]:  # during the checks, before any write
                    self.calls.append(list(cmd))
                    raise FileNotFoundError(errno.ENOENT, "No such file or directory", "git")
                return super().__call__(cmd, cwd)

        before = self.state()
        rc, _, err, runner = self.prepare(runner=NoGit())
        self.assertEqual(rc, 1)
        self.assertNotIn("Traceback", err)
        self.assertIn("FileNotFoundError", err)
        self.assertIn("prepare changed nothing.", err)
        self.assertEqual(self.state(), before)


    def test_old_invocation_is_not_routed_to_prepare(self):
        with mock.patch.object(release_plugins, "prepare_main") as pm, \
                mock.patch.object(release_plugins, "detect_repo", side_effect=ReleaseError(["stop"])), \
                contextlib.redirect_stderr(io.StringIO()):
            release_plugins.main(["--dry-run", "--root", str(self.root)])
            pm.assert_not_called()
            release_plugins.main(["prepare", "--dry-run"])
            pm.assert_called_once_with(["--dry-run"])


class EndStateTest(PrepareFixture):
    """Where a real run leaves the checkout, and the one line of facts it prints when it stops."""

    BACK = "The checkout is on main, where prepare started."
    STAYED = (f"The checkout is on {PrepareFixture.RELEASE}, but prepare started on main: "
              "the release changes are not committed, and switching would carry them over to main.")

    def test_a_real_run_ends_on_the_branch_or_the_commit_it_started_on(self):
        branch = self.RELEASE
        for start in ("main", "fix/elsewhere", None):  # None: a detached HEAD at main's commit
            with self.subTest(start=start):
                self.setUp()
                main = self.git(self.root, "rev-parse", "HEAD").strip()
                if start == "fix/elsewhere":
                    self.git(self.root, "switch", "-q", "-c", start)
                elif start is None:
                    self.git(self.root, "switch", "-q", "--detach")
                rc, out, err, runner = self.prepare()
                self.assertEqual((rc, err), (0, ""), err)
                place = f"on {start}" if start else f"at commit {main} with no branch checked out"
                self.assertEqual(out.splitlines(), ["https://github.com/o/r/pull/1",
                                                    f"The checkout is {place}, where prepare "
                                                    "started."])
                self.assertEqual(self.head(), f"refs/heads/{start}" if start else main)
                self.assertEqual(self.git(self.root, "status", "--porcelain"), "")
                # the release commit stays on its branch, here and on the stand-in for GitHub
                self.assertEqual(self.git(self.root, "rev-parse", f"{branch}~1").strip(), main)
                self.assertEqual(self.git(self.origin, "rev-parse", branch),
                                 self.git(self.root, "rev-parse", branch))
                # a plain switch each way; FakeGhRunner refuses any flag that drops local changes
                back = (["git", "switch", "--no-guess", "--no-overwrite-ignore",
                         "--end-of-options", start] if start
                        else ["git", "switch", "--detach", "--no-overwrite-ignore", main])
                self.assertEqual([c for c in runner.calls if c[:2] == ["git", "switch"]],
                                 [["git", "switch", "--no-track", "-c", branch], back])

    def test_a_branch_name_with_unicode_whitespace_is_kept_whole_and_named_on_one_line(self):
        # a no-break space at the end (strip() would drop it and name `fix/x`, which exists too)
        # and a line separator inside (it would split the one line of facts)
        cases = [("fix/x\u00a0", "$'fix/x\\xc2\\xa0'"), ("fix/a\u2028b", "$'fix/a\\xe2\\x80\\xa8b'")]
        for start, shown in cases:
            with self.subTest(start=start):
                self.setUp()
                self.git(self.root, "branch", "fix/x")
                self.git(self.root, "switch", "-q", "-c", start)
                rc, out, err, runner = self.prepare()  # ends back on the start branch
                self.assertEqual((rc, err), (0, ""), err)
                self.assertEqual(out.split("\n")[1], f"The checkout is on {shown}, where prepare "
                                                      "started.")
                self.assertEqual(self.head(), f"refs/heads/{start}")
                self.setUp()
                self.git(self.root, "switch", "-q", "-c", start)
                rc, out, err, runner = self.prepare(runner=FailingRunner(["git", "commit"], "no"))
                self.assertEqual((rc, out), (1, ""), err)
                line = self.recovery_line(err)  # one line, however Python splits lines
                self.assertTrue(line.endswith(
                    f"The checkout is on {self.RELEASE}, but prepare started on {shown}: the "
                    f"release changes are not committed, and switching would carry them over to "
                    f"{shown}."), line)

    def test_a_run_that_stops_at_each_step_prints_that_step_s_facts_and_where_the_checkout_is(self):
        branch, real_open = self.RELEASE, open

        @contextlib.contextmanager
        def full_disk():  # the second file write fails, after one file is rewritten
            writes = []

            def flaky(path, mode="r", *args, **kwargs):
                if "w" in mode and Path(path).is_relative_to(self.root.resolve()):
                    writes.append(path)
                    if len(writes) == 2:
                        raise OSError(errno.ENOSPC, "No space left on device", str(path))
                return real_open(path, mode, *args, **kwargs)

            with mock.patch("builtins.open", flaky):
                yield

        class ExtraStaged(FakeGhRunner):  # git lists a file the plan does not hold
            def __call__(self, cmd, cwd=None):
                out = super().__call__(cmd, cwd)
                return out + "stray.txt\0" if cmd[:3] == ["git", "diff", "--cached"] else out

        class RewriteBeforePush(FakeGhRunner):  # the second read is the one before the push
            reads = 0

            def __call__(self, cmd, cwd=None):
                if cmd[:3] == ["git", "config", "-z"]:
                    self.reads += 1
                    if self.reads == 2:
                        self.calls.append(list(cmd))
                        return f"url./elsewhere.git.pushinsteadof\n{URL}\0"
                return super().__call__(cmd, cwd)

        eio = OSError(errno.EIO, "Input/output error")
        no_gh = FileNotFoundError(errno.ENOENT, "No such file or directory", "gh")
        # what fails, the runner, the error line(s), the last step done, whether the run ends back
        cases = [
            ("git switch -c", lambda: FailingRunner(["git", "switch", "--no-track", "-c"],
                                                    "fatal: cannot lock"),
             ["error: git switch --no-track failed (128): fatal: cannot lock"], "checks", True),
            ("a file write", FakeGhRunner,
             ["error: could not write or delete a file: [Errno 28] No space left on device"],
             "branch", False),
            ("git add", lambda: FailingRunner(["git", "add"], "fatal: index.lock exists"),
             ["error: git add -- failed (128): fatal: index.lock exists"], "files", False),
            ("the staged-diff check", ExtraStaged,
             ["error: the staged diff is not the planned set of files (extra: ['stray.txt'], "
              "missing: [])"], "files", False),
            ("git commit", lambda: FailingRunner(["git", "commit"], "hook said no"),
             ["error: git commit -q failed (128): hook said no"], "files", False),
            ("git that cannot start at the commit", lambda: Raising(["git", "commit"], eio),
             ["error: OSError: [Errno 5] Input/output error"], "files", False),
            ("the URL rewrite check before the push", RewriteBeforePush,
             ["error: a git url.<base>.pushInsteadOf setting applies to the GitHub URL",
              f"error: nothing was pushed; the commit is on the local branch {branch}"],
             "commit", True),
            ("git push", lambda: FailingRunner(["git", "push"], "! [rejected]"),
             [f"error: git push {URL} failed (128): ! [rejected]"], "commit", True),
            ("gh pr create", lambda: FailingRunner(["gh", "pr", "create"], "HTTP 502"),
             ["error: gh pr create failed (128): HTTP 502"], "push", True),
            ("gh that cannot start", lambda: Raising(["gh", "pr", "create"], no_gh),
             ["error: FileNotFoundError: [Errno 2] No such file or directory: 'gh'"], "push", True),
        ]
        for what, make_runner, errors, step, back in cases:
            with self.subTest(fails=what):
                self.setUp()
                start = self.git(self.root, "rev-parse", "HEAD").strip()
                with full_disk() if what == "a file write" else contextlib.nullcontext():
                    rc, out, err, runner = self.prepare(runner=make_runner())
                self.assertEqual((rc, out), (1, ""), err)
                self.assertNotIn("Traceback", err)
                for error in errors:
                    self.assertIn(error, err)
                self.assertEqual(len(err.splitlines()), len(errors) + 1, err)
                line = self.recovery_line(err)
                self.assertEqual(line, f"{self.facts(step)} {self.BACK if back else self.STAYED}")
                self.assert_no_checkout_command(line, self.pr_command() if step == "push" else "")
                switches = [c for c in runner.calls if c[:2] == ["git", "switch"]]
                status = self.git(self.root, "status", "--porcelain")
                if not back:  # still on the release branch, its changes in the tree, uncommitted
                    self.assertEqual(self.head(), f"refs/heads/{branch}")
                    self.assertTrue(status, "the uncommitted release changes are still there")
                    self.assertEqual(self.git(self.root, "rev-parse", "HEAD").strip(), start)
                    self.assertEqual(switches, [["git", "switch", "--no-track", "-c", branch]])
                elif step == "checks":  # nothing changed
                    self.assertEqual((self.head(), status), ("refs/heads/main", ""))
                    self.assertEqual(switches, [["git", "switch", "--no-track", "-c", branch]])
                    self.assertEqual(self.git(self.root, "branch", "--list", branch), "")
                else:  # back on main; the release commit is on its branch
                    self.assertEqual((self.head(), status), ("refs/heads/main", ""))
                    self.assertEqual(self.git(self.root, "rev-parse", f"{branch}~1").strip(), start)
                    self.assertEqual(switches[-1], ["git", "switch", "--no-guess",
                                                    "--no-overwrite-ignore", "--end-of-options",
                                                    "main"])
                    pushed = branch in self.git(self.origin, "branch", "--list")
                    self.assertEqual(pushed, step == "push")

    def test_a_run_that_does_not_end_where_it_started_says_where_and_why(self):
        branch = self.RELEASE
        eio = OSError(errno.EIO, "Input/output error")
        opened = ["gh", "pr", "create"]
        cases = [
            ("a change appears after the commit",
             lambda: After(opened, lambda: write(self.root, "stray.txt", "x")), [],
             f"on {branch}", "the working tree or index has changes, and switching could carry "
             "them over to main"),
            ("main is checked out in another worktree meanwhile",
             lambda: After(opened, lambda: self.git(
                 self.root, "worktree", "add", "-q", str(Path(self._tmp.name) / "wt"), "main")),
             ["error: switching the checkout back to main: git switch --no-guess failed (128): "
              "fatal: 'main' is already used by worktree"],
             f"on {branch}", "switching back failed (the error is above)"),
            ("HEAD is moved off the release branch meanwhile",
             lambda: After(opened, lambda: self.git(self.root, "switch", "-q", "-c", "elsewhere")),
             [], "on elsewhere", f"it is not on the release branch {branch}, so prepare left it "
             "where it is"),
            ("HEAD moves again right after the switch back",
             lambda: After(["git", "switch", "--no-guess"],
                           lambda: self.git(self.root, "switch", "-q", "-c", "elsewhere")),
             [], "on elsewhere", "the switch back reported success, but HEAD is not there"),
            ("the working tree's state cannot be read",
             lambda: Raising(["git", "status", "--porcelain", "--untracked-files=normal"], eio),
             ["error: could not read whether the working tree is clean: OSError: [Errno 5] "
              "Input/output error"],
             f"on {branch}", "prepare could not read whether the working tree is clean (the "
             "error is above)"),
        ]
        for what, make_runner, errors, place, why in cases:
            with self.subTest(what=what):
                self.setUp()
                rc, out, err, runner = self.prepare(runner=make_runner())
                self.assertEqual((rc, out), (1, "https://github.com/o/r/pull/1\n"), err)
                for error in errors:
                    self.assertIn(error, err)
                self.assertEqual(len(err.splitlines()), len(errors) + 1, err)
                line = self.recovery_line(err)
                self.assertEqual(line, f"The release PR for {branch} is open. The checkout is "
                                       f"{place}, but prepare started on main: {why}.")
                self.assert_no_checkout_command(line)
                self.assertEqual(self.head(), f"refs/heads/{place[3:]}")
                if what.startswith("a change"):  # not switched over, and the change is kept
                    self.assertEqual([c for c in runner.calls if c[:2] == ["git", "switch"]],
                                     [["git", "switch", "--no-track", "-c", branch]])
                    self.assertEqual((self.root / "stray.txt").read_text(encoding="utf-8"), "x")
        # HEAD cannot be read: when the run ends; again after a failed switch back; or for a
        # detached start, whose read is `git rev-parse HEAD`
        read_error = ("error: could not read where the checkout is: OSError: [Errno 5] "
                      "Input/output error")
        busy = ("error: switching the checkout back to main: git switch --no-guess failed (128): "
                "fatal: 'main' is already used by worktree")

        class BusyThenUnreadable(Raising):  # main is taken by another worktree, then no reads
            def __call__(inner, cmd, cwd=None):
                if cmd[:3] == ["gh", "pr", "create"]:
                    self.git(self.root, "worktree", "add", "-q",
                             str(Path(self._tmp.name) / "wt"), "main")
                return super().__call__(cmd, cwd)

        class Garbled(FakeGhRunner):  # the third `git rev-parse HEAD`: the read after the switch
            heads = 0

            def __call__(inner, cmd, cwd=None):
                if cmd[:3] == ["git", "rev-parse", "HEAD"]:
                    inner.heads += 1
                    if inner.heads == 3:
                        inner.calls.append(list(cmd))
                        return "garbled\n"
                return super().__call__(cmd, cwd)

        cases = [
            ("at the end", lambda: Raising(["git", "symbolic-ref"], eio, nth=2), [read_error],
             False, "on main", f"refs/heads/{branch}"),
            ("after a failed switch", lambda: BusyThenUnreadable(["git", "symbolic-ref"], eio, 3),
             [busy, read_error], False, "on main", f"refs/heads/{branch}"),
            ("for a detached start", Garbled,
             ["error: could not read where the checkout is: ValueError: git rev-parse HEAD gave "
              "'garbled', not a commit SHA"], True, None, None),  # None: back at main's commit
        ]
        for what, make_runner, errors, detached, started, head in cases:
            with self.subTest(head_unreadable=what):
                self.setUp()
                main = self.git(self.root, "rev-parse", "HEAD").strip()
                if detached:
                    self.git(self.root, "switch", "-q", "--detach")
                rc, out, err, runner = self.prepare(runner=make_runner())
                self.assertEqual((rc, out), (1, "https://github.com/o/r/pull/1\n"), err)
                for error in errors:
                    self.assertIn(error, err)
                self.assertEqual(len(err.splitlines()), len(errors) + 1, err)
                started = started or f"at commit {main} with no branch checked out"
                self.assertEqual(self.recovery_line(err), (
                    f"The release PR for {branch} is open. prepare could not read where the "
                    f"checkout is now (the error is above); it started {started}."))
                self.assertEqual(self.head(), head or main)

    def test_the_release_branch_gets_no_upstream_whatever_branch_autosetupmerge_says(self):
        branch = self.RELEASE
        settings = "^branch\\." + branch.replace(".", "\\.") + "\\."
        for mode in ("always", "inherit"):  # each gives a plain `git switch -c` an upstream
            with self.subTest(mode=mode):
                self.setUp()
                self.git(self.root, "config", "branch.main.remote", "origin")
                self.git(self.root, "config", "branch.main.merge", "refs/heads/main")
                self.git(self.root, "config", "branch.autoSetupMerge", mode)
                rc, out, err, runner = self.prepare()
                self.assertEqual((rc, err), (0, ""), err)
                self.assertEqual(subprocess.run(["git", "config", "--get-regexp", settings],
                                                cwd=self.root, capture_output=True).returncode, 1)
                self.assertEqual([c for c in runner.calls if c[:2] == ["git", "push"]],
                                 [["git", "push", URL, f"refs/heads/{branch}:refs/heads/{branch}"]])

    def test_a_stop_from_another_branch_or_a_detached_head_names_that_start(self):
        branch = self.RELEASE
        for start in ("fix/elsewhere", None):  # None: a detached HEAD at main's commit
            for fails, back in ((["git", "commit"], False), (["git", "push"], True)):
                with self.subTest(start=start, fails=fails[1]):
                    self.setUp()
                    main = self.git(self.root, "rev-parse", "HEAD").strip()
                    self.git(self.root, "switch", "-q", *(["-c", start] if start else ["--detach"]))
                    rc, out, err, runner = self.prepare(runner=FailingRunner(fails, "no"))
                    self.assertEqual((rc, out), (1, ""), err)
                    place = f"on {start}" if start else f"at commit {main} with no branch checked out"
                    line = self.recovery_line(err)
                    if back:
                        self.assertTrue(line.endswith(
                            f"The checkout is {place}, where prepare started."), line)
                        self.assertEqual(self.head(), f"refs/heads/{start}" if start else main)
                    else:
                        self.assertTrue(line.endswith(
                            f"The checkout is on {branch}, but prepare started {place}: the "
                            "release changes are not committed, and switching would carry them "
                            f"over to {start or 'commit ' + main}."), line)
                        self.assertEqual(self.head(), f"refs/heads/{branch}")
                    self.assert_no_checkout_command(line)

    def test_a_closed_stdout_after_the_pr_opens_still_gives_the_facts(self):
        class ClosedPipe(io.StringIO):
            def write(self, text):
                raise BrokenPipeError(errno.EPIPE, "Broken pipe")

        err = io.StringIO()
        with contextlib.redirect_stdout(ClosedPipe()), contextlib.redirect_stderr(err):
            rc = prepare_main(["--repo", "o/r", "--root", str(self.root)], runner=FakeGhRunner())
        self.assertEqual(rc, 1)
        self.assertNotIn("Traceback", err.getvalue())
        self.assertIn("error: BrokenPipeError: [Errno 32] Broken pipe", err.getvalue())
        self.assertEqual(self.recovery_line(err.getvalue()), (
            f"prepare pushed {self.RELEASE} from {shlex.quote(str(self.root.resolve()))} to "
            "GitHub in o/r and opened its PR (https://github.com/o/r/pull/1), then stopped. "
            f"{self.BACK}"))
        self.assertEqual(self.head(), "refs/heads/main")

    def test_an_ignored_file_the_switch_back_would_overwrite_is_kept(self):
        # git switch overwrites an ignored file unless told not to, and git status lists none
        fragment_path = "docs/release-notes/unreleased/VIL-1.md"  # deleted by the release commit

        def ignored_file():
            with open(self.root / ".git/info/exclude", "a", encoding="utf-8") as fh:
                fh.write(fragment_path + "\n")
            write(self.root, fragment_path, "precious")

        rc, out, err, runner = self.prepare(runner=After(["gh", "pr", "create"], ignored_file))
        self.assertEqual((rc, out), (1, "https://github.com/o/r/pull/1\n"), err)
        self.assertIn("error: switching the checkout back to main: git switch --no-guess failed",
                      err)
        self.assertIn("would be overwritten", err)
        self.assertTrue(err.endswith(
            f"The release PR for {self.RELEASE} is open. The checkout is on {self.RELEASE}, but "
            "prepare started on main: switching back failed (the error is above).\n"), err)
        self.assertEqual((self.root / fragment_path).read_text(encoding="utf-8"), "precious")
        self.assertEqual(self.head(), f"refs/heads/{self.RELEASE}")

    def test_a_head_on_a_ref_outside_refs_heads_never_gets_past_the_checks(self):
        # so a run starts on a branch or on a detached HEAD, the two places it switches back to
        self.git(self.root, "update-ref", "refs/foo", "HEAD")
        self.git(self.root, "symbolic-ref", "HEAD", "refs/foo")
        heads = self.git(self.root, "for-each-ref", "refs/heads")  # `git branch` fails here
        rc, out, err, runner = self.prepare()
        self.assertEqual(rc, 1, err)
        self.assertIn("HEAD not found below refs/heads", err)
        self.assertIn("prepare changed nothing.", err)
        self.assertFalse([c for c in runner.calls if c[:2] == ["git", "switch"]])
        self.assertEqual(self.head(), "refs/foo")
        self.assertEqual(self.git(self.root, "for-each-ref", "refs/heads"), heads)
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

    def test_a_switch_that_fails_after_moving_head_is_read_back(self):
        # a failing post-checkout hook makes git switch exit non-zero after HEAD has moved, so
        # where the checkout is comes from reading HEAD again, not from git switch's status
        hook = self.root / ".git" / "hooks" / "post-checkout"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        rc, out, err, runner = self.prepare()
        self.assertEqual((rc, out), (1, ""), err)
        self.assertIn("error: git switch --no-track failed (1): ", err)
        self.assertIn("error: switching the checkout back to main: git switch --no-guess failed "
                      "(1): ", err)
        self.assertEqual(self.recovery_line(err), (
            f"{self.facts('checks', 'made')} The checkout is on main, where prepare started, but "
            "switching back reported an error (the error is above)."))
        self.assertEqual(self.head(), "refs/heads/main")
        self.assertTrue(self.git(self.root, "branch", "--list", self.RELEASE))  # as the facts say

    def test_a_failed_switch_back_that_moved_head_is_still_a_failure(self):
        # the hook fails only when HEAD changes commit: the switch back, not `git switch -c`
        hook = self.root / ".git" / "hooks" / "post-checkout"
        hook.write_text('#!/bin/sh\n[ "$1" = "$2" ] || exit 1\n', encoding="utf-8")
        hook.chmod(0o755)
        rc, out, err, runner = self.prepare()
        self.assertEqual((rc, out), (1, "https://github.com/o/r/pull/1\n"), err)
        self.assertIn("error: switching the checkout back to main: git switch --no-guess failed "
                      "(1): ", err)
        self.assertEqual(self.recovery_line(err), (
            f"The release PR for {self.RELEASE} is open. The checkout is on main, where prepare "
            "started, but switching back reported an error (the error is above)."))
        self.assertEqual(self.head(), "refs/heads/main")

    def test_whether_a_failed_git_switch_c_made_the_branch_is_read_or_said_unread(self):
        eio = OSError(errno.EIO, "Input/output error")

        class NoSwitchNoRefs(FailingRunner):  # `git switch -c` fails, then for-each-ref cannot run
            def __call__(inner, cmd, cwd=None):
                if cmd[:2] == ["git", "for-each-ref"]:
                    inner.calls.append(list(cmd))
                    raise eio
                return super().__call__(cmd, cwd)

        rc, out, err, runner = self.prepare(
            runner=NoSwitchNoRefs(["git", "switch", "--no-track", "-c"], "fatal: cannot lock"))
        self.assertEqual((rc, out), (1, ""), err)
        self.assertIn(f"error: could not read whether {self.RELEASE} exists: OSError: [Errno 5] "
                      "Input/output error", err)
        self.assertEqual(self.recovery_line(err), f"{self.facts('checks', 'unreadable')} {self.BACK}")

    def test_a_control_character_in_a_planned_path_keeps_the_facts_on_one_line(self):
        fragment(self.root, "VIL\n3.md", "bump: patch\nA name with a newline.\n")
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", "newline fragment")
        self.git(self.root, "push", "-q", "origin", "main")
        rc, out, err, runner = self.prepare(runner=FailingRunner(["git", "add"], "no"))
        self.assertEqual((rc, out), (1, ""), err)
        line = self.recovery_line(err)  # one line: every other line is an error line
        self.assertIn("$'docs/release-notes/unreleased/VIL\\x0a3.md'", line)
        self.assertTrue(line.endswith(self.STAYED), line)

    def test_a_commit_sha_ending_in_cd_is_not_a_checkout_command(self):
        # VIL-1542: the facts name the commit a run started from, and a SHA ending in `cd` read
        # as a `cd ` command with the space after it; only a real `cd ` must still fail
        root = shlex.quote(str(self.root.resolve()))
        for sha in ("63526da6da419dbe67d2005761146ea348df34cd",  # 40 characters, ends in cd
                    "0" * 62 + "cd"):  # a 64-character (SHA-256) SHA, also ending in cd
            with self.subTest(sha=sha):
                line = (f"prepare stopped while creating branch {self.RELEASE} from commit {sha} "
                        f"in {root}: there is no branch {self.RELEASE}.")
                self.assert_no_checkout_command(line)
        with self.assertRaises(AssertionError):
            self.assert_no_checkout_command(
                f"prepare stopped while creating branch {self.RELEASE} from commit "
                f"{'0' * 62 + 'cd'} in {root}: cd /tmp")


class ReplaceTest(PrepareFixture):
    """prepare --replace-release-pr against the stand-in for GitHub and a fake gh."""

    FLAG = "--replace-release-pr"

    def release_branch(self, name: str, local: bool = True) -> str:
        """A commit on branch `name`, on the stand-in for GitHub and (if `local`) here; its SHA.

        HEAD goes back to main and the tree stays clean.
        """
        self.git(self.root, "switch", "-q", "-c", name)
        write(self.root, "stale.txt", name)
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", f"stale {name}")
        sha = self.git(self.root, "rev-parse", "HEAD").strip()
        self.git(self.root, "push", "-q", "origin", f"{name}:refs/heads/{name}")
        self.git(self.root, "switch", "-q", "main")
        if not local:
            self.git(self.root, "update-ref", "-d", f"refs/heads/{name}", sha)
        return sha

    def refs(self, where) -> dict[str, str]:
        out = self.git(where, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")
        return dict(line.split(" ") for line in out.splitlines())

    def assert_nothing_closed_or_deleted(self, before, runner):
        self.assertEqual(self.state(), before)
        self.assertFalse(runner.closed_or_deleted())
        self.assertFalse(runner.pushed_or_opened())

    def test_it_closes_the_pr_and_deletes_its_branch_before_it_makes_the_new_one(self):
        # the usual case: nothing raised the bump since, so the new branch has the old name
        stale = self.release_branch("release/dv-v0.87.0")
        self.git(self.root, "config", "branch.release/dv-v0.87.0.remote", "origin")
        self.git(self.root, "config", "branch.release/dv-v0.87.0.merge", "refs/heads/release/dv-v0.87.0")
        other = self.release_branch("release/dv-v0.85.0")  # no open PR: never touched
        self.open_prs = [ReleasePr(41, "release/dv-v0.87.0", "o/r", stale)]
        github, here = self.refs(self.origin), self.refs(self.root)
        rc, out, err, runner = self.prepare(self.FLAG)
        self.assertEqual((rc, err), (0, ""), err)
        branch = "release/dv-v0.87.0"
        close = ["gh", "pr", "close", "41", "--repo", "o/r"]
        lease = ["git", "push", f"--force-with-lease=refs/heads/{branch}:{stale}", URL,
                 f":refs/heads/{branch}"]
        unref = ["git", "update-ref", "-d", f"refs/heads/{branch}", stale]
        self.assertIn(close, runner.calls)
        self.assertIn(lease, runner.calls)
        self.assertIn(unref, runner.calls)
        order = [runner.index(close), runner.index(lease), runner.index(unref),
                 runner.index(["git", "switch", "--no-track", "-c"]), runner.index(["git", "push", URL]),
                 runner.index(["gh", "pr", "create"])]
        self.assertEqual(order, sorted(order))
        self.assertEqual(out.splitlines(), [
            "Closed release PR #41 in o/r.",
            f"Deleted {branch} on GitHub in o/r (it was at {stale}).",
            f"Deleted the local branch {branch} (it was at {stale}) and its branch.{branch} settings.",
            "https://github.com/o/r/pull/1",
            "The checkout is on main, where prepare started."])
        # the branch is the new one, on GitHub and here: one commit on main, not the stale one
        new = self.git(self.root, "rev-parse", branch).strip()
        self.assertNotEqual(new, stale)
        self.assertEqual(self.git(self.root, "rev-parse", f"{branch}~1").strip(),
                         github["refs/heads/main"])
        self.assertEqual(self.refs(self.origin), {**github, f"refs/heads/{branch}": new})
        self.assertEqual(self.refs(self.root), {**here, f"refs/heads/{branch}": new})
        self.assertEqual(self.refs(self.origin)["refs/heads/release/dv-v0.85.0"], other)
        self.assertEqual(subprocess.run(["git", "config", f"branch.{branch}.remote"], cwd=self.root,
                                        capture_output=True).returncode, 1)
        [pr] = [c for c in runner.calls if c[:3] == ["gh", "pr", "create"]]
        body = pr[pr.index("--body") + 1]
        self.assertIn(f"It replaces release PR #41: the run that made it closed that PR and "
                      f"deleted its branch `{branch}` (at `{stale}`).", body)

    def test_a_stale_branch_with_another_name_and_no_local_copy(self):
        stale = self.release_branch("release/dv-v0.86.1", local=False)
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", stale)]
        github, here = self.refs(self.origin), self.refs(self.root)
        rc, out, err, runner = self.prepare(self.FLAG)
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("There is no local branch release/dv-v0.86.1, so none was deleted.", out)
        self.assertFalse([c for c in runner.calls if c[:2] == ["git", "update-ref"]])
        new = self.git(self.root, "rev-parse", "release/dv-v0.87.0").strip()
        del github["refs/heads/release/dv-v0.86.1"]
        self.assertEqual(self.refs(self.origin), {**github, "refs/heads/release/dv-v0.87.0": new})
        self.assertEqual(self.refs(self.root), {**here, "refs/heads/release/dv-v0.87.0": new})

    def test_settings_left_by_a_branch_deleted_another_way_are_removed_too(self):
        # the stale branch was deleted here without its settings (update-ref leaves them); the
        # new branch has the same name and must not take over the old upstream
        branch = "release/dv-v0.87.0"
        stale = self.release_branch(branch, local=False)
        self.git(self.root, "config", f"branch.{branch}.remote", "origin")
        self.git(self.root, "config", f"branch.{branch}.merge", f"refs/heads/{branch}")
        self.open_prs = [ReleasePr(41, branch, "o/r", stale)]
        rc, out, err, runner = self.prepare(self.FLAG, "--dry-run")
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn(f"There is no local branch {branch} to delete; any branch.{branch} settings "
                      "left would be removed.", out)
        rc, out, err, runner = self.prepare(self.FLAG)
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn(f"There is no local branch {branch}, so none was deleted; removed its "
                      f"leftover branch.{branch} settings.", out)
        self.assertFalse([c for c in runner.calls if c[:2] == ["git", "update-ref"]])
        self.assertEqual(subprocess.run(["git", "config", "--get-regexp", rf"^branch\.{branch}\."],
                                        cwd=self.root, capture_output=True).returncode, 1)
        self.assertNotEqual(self.git(self.root, "rev-parse", branch).strip(), stale)

    def test_two_open_release_prs_refuse_and_nothing_is_closed_or_deleted(self):
        a = self.release_branch("release/dv-v0.86.1")
        b = self.release_branch("release/dv-v0.87.0")
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", a),
                         ReleasePr(42, "release/dv-v0.87.0", "o/r", b)]
        for extra in ((), ("--dry-run",)):
            with self.subTest(extra=extra):
                before = self.state()
                rc, out, err, runner = self.prepare(self.FLAG, *extra)
                self.assertEqual(rc, 1)
                self.assertIn("2 release PRs are open (#41 from release/dv-v0.86.1, #42 from "
                              "release/dv-v0.87.0); --replace-release-pr replaces one, so it "
                              "closes and deletes nothing", err)
                self.assertIn("prepare changed nothing.", err)
                self.assert_nothing_closed_or_deleted(before, runner)

    def test_a_pr_from_a_fork_with_a_release_branch_name_refuses(self):
        # o/r has a branch of that very name at that very commit; it is still not the PR's
        stale = self.release_branch("release/dv-v0.86.1")
        for head_repo in ("someone/r", None):
            with self.subTest(head_repo=head_repo):
                self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", head_repo, stale)]
                before = self.state()
                rc, _, err, runner = self.prepare(self.FLAG)
                self.assertEqual(rc, 1)
                self.assertIn(f"release PR #41 (head release/dv-v0.86.1) comes from "
                              f"{head_repo or 'a repository GitHub does not name'}, not from o/r",
                              err)
                self.assert_nothing_closed_or_deleted(before, runner)
        # the same name and commit from o/r itself is replaced, and GitHub's case does not matter
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "O/R", stale)]
        rc, _, err, runner = self.prepare(self.FLAG)
        self.assertEqual((rc, err), (0, ""), err)

    def test_it_deletes_no_branch_but_a_release_dv_v_version_one(self):
        for name in ("release/dv-vnext", "release/dv-v0.86.1/x", "release/dv-v0.86"):
            with self.subTest(name=name):
                sha = self.release_branch(name)
                self.open_prs = [ReleasePr(41, name, "o/r", sha)]
                before = self.state()
                rc, _, err, runner = self.prepare(self.FLAG)
                self.assertEqual(rc, 1)
                self.assertIn(f"release PR #41 (head {name}): --replace-release-pr deletes only "
                              "a branch named release/dv-v<version>", err)
                self.assert_nothing_closed_or_deleted(before, runner)
                self.git(self.origin, "update-ref", "-d", f"refs/heads/{name}")
                self.git(self.root, "update-ref", "-d", f"refs/heads/{name}")

    def test_a_github_branch_not_at_the_pr_head_refuses_before_anything_is_closed(self):
        stale = self.release_branch("release/dv-v0.86.1")
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", "c" * 40)]
        before = self.state()
        rc, _, err, runner = self.prepare(self.FLAG)
        self.assertEqual(rc, 1)
        self.assertIn(f"release PR #41's branch release/dv-v0.86.1 on GitHub in o/r is at {stale}, "
                      f"not at the PR's head {'c' * 40}", err)
        self.assert_nothing_closed_or_deleted(before, runner)
        # and when the branch is not on GitHub at all
        self.git(self.origin, "update-ref", "-d", "refs/heads/release/dv-v0.86.1")
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", stale)]
        before = self.state()
        rc, _, err, runner = self.prepare(self.FLAG)
        self.assertEqual(rc, 1)
        self.assertIn("release/dv-v0.86.1 on GitHub in o/r is not there", err)
        self.assert_nothing_closed_or_deleted(before, runner)

    def test_a_local_branch_at_another_commit_refuses_before_anything_is_closed(self):
        stale = self.release_branch("release/dv-v0.86.1")
        self.git(self.root, "branch", "-f", "release/dv-v0.86.1", "main")
        main = self.git(self.root, "rev-parse", "main").strip()
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", stale)]
        before = self.state()
        rc, out, err, runner = self.prepare(self.FLAG)
        self.assertEqual(rc, 1)
        self.assertIn(f"the local branch release/dv-v0.86.1 is at {main}, not at release PR #41's "
                      f"head {stale}", err)
        self.assert_nothing_closed_or_deleted(before, runner)
        rc, out, err, runner = self.prepare(self.FLAG, "--dry-run")
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("note: a real run would refuse: the local branch release/dv-v0.86.1 is at", out)
        self.assert_nothing_closed_or_deleted(before, runner)

    def test_a_local_branch_a_worktree_uses_refuses_before_anything_is_closed(self):
        stale = self.release_branch("release/dv-v0.86.1")
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", stale)]
        other = Path(self._tmp.name) / "other worktree"
        self.git(self.root, "worktree", "add", "-q", str(other), "release/dv-v0.86.1")
        before = self.state()
        rc, _, err, runner = self.prepare(self.FLAG)
        self.assertEqual(rc, 1)
        self.assertIn("a worktree has release/dv-v0.86.1 checked out", err)
        self.assert_nothing_closed_or_deleted(before, runner)
        self.git(self.root, "worktree", "remove", str(other))
        # a rebase in progress in this worktree that names it
        gitdir = Path(self.git(self.root, "rev-parse", "--absolute-git-dir").strip())
        write(gitdir, "rebase-merge/head-name", "refs/heads/release/dv-v0.86.1\n")
        before = self.state()
        rc, _, err, runner = self.prepare(self.FLAG)
        self.assertEqual(rc, 1)
        self.assertIn("a rebase or bisect in progress names release/dv-v0.86.1", err)
        self.assert_nothing_closed_or_deleted(before, runner)

    def test_a_dry_run_says_what_it_would_close_and_delete_and_changes_nothing(self):
        stale = self.release_branch("release/dv-v0.87.0")
        self.open_prs = [ReleasePr(41, "release/dv-v0.87.0", "o/r", stale)]
        before = self.state()
        rc, out, err, runner = self.prepare(self.FLAG, "--dry-run")
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn(f"Would close release PR #41 in o/r, then delete release/dv-v0.87.0 on GitHub "
                      f"in o/r if it still points at {stale}, then delete the local branch "
                      "release/dv-v0.87.0 and its branch.release/dv-v0.87.0 settings if it points "
                      "at that commit and no worktree uses it.", out)
        self.assertNotIn("already exists", out)  # the branch it deletes is not a taken name
        self.assertIn("Dry run: nothing was closed, deleted, written or pushed.", out)
        self.assert_nothing_closed_or_deleted(before, runner)

    def test_with_no_release_pr_open_it_runs_as_usual_and_says_so(self):
        rc, out, err, runner = self.prepare(self.FLAG)
        self.assertEqual((rc, err), (0, ""), err)
        self.assertEqual(out.splitlines(), [
            "note: no release PR is open in o/r, so --replace-release-pr closes and deletes "
            "nothing; this run makes a release PR as it does without the flag.",
            "https://github.com/o/r/pull/1",
            "The checkout is on main, where prepare started."])
        self.assertFalse([c for c in runner.calls if c[:3] == ["gh", "pr", "close"]
                          or c[:2] == ["git", "update-ref"]])

    def test_a_step_that_fails_after_the_replace_prints_that_step_s_facts(self):
        # the replace's own steps (close, deletes) come first; the facts are the new branch's
        branch = self.RELEASE
        no_gh = FileNotFoundError(errno.ENOENT, "No such file or directory", "gh")
        cases = [(lambda: FailingRunner(["git", "push", URL], "! [rejected]"), "commit"),
                 (lambda: Raising(["gh", "pr", "create"], no_gh), "push")]
        for make_runner, step in cases:
            with self.subTest(step=step):
                self.setUp()
                stale = self.release_branch(branch)
                self.open_prs = [ReleasePr(41, branch, "o/r", stale)]
                rc, out, err, runner = self.prepare(self.FLAG, runner=make_runner())
                self.assertEqual(rc, 1, err)
                self.assertEqual(out.splitlines()[0], "Closed release PR #41 in o/r.")
                self.assertEqual(len(out.splitlines()), 3, out)  # the replace's three steps
                line = self.recovery_line(err)
                self.assertEqual(line, f"{self.facts(step)} The checkout is on main, where "
                                       "prepare started.")
                self.assert_no_checkout_command(line, self.pr_command() if step == "push" else "")
                self.assertEqual(self.head(), "refs/heads/main")
                self.assertNotEqual(self.git(self.root, "rev-parse", branch).strip(), stale)

    def assert_facts_only(self, err):
        """The facts line names no command and gives no advice to run one."""
        [facts] = [line for line in err.splitlines() if line.startswith("prepare stopped while")]
        self.assertTrue(facts.endswith("It made no new branch and wrote no file."), facts)
        for word in ("`", "run ", "git ", "gh ", "reset", "switch", "checkout", "restore",
                     "branch -d", "branch -D", "push", "update-ref"):
            self.assertNotIn(word, facts)
        return facts

    def test_a_github_branch_that_moves_after_the_close_is_kept_and_the_facts_say_so(self):
        stale = self.release_branch("release/dv-v0.86.1")
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", stale)]
        fixture = self

        class PushedMeanwhile(FakeGhRunner):
            def __call__(self, cmd, cwd=None):
                out = super().__call__(cmd, cwd)
                if cmd[:3] == ["gh", "pr", "close"]:  # someone pushes to it right after the close
                    fixture.git(fixture.origin, "update-ref", "refs/heads/release/dv-v0.86.1",
                                fixture.git(fixture.origin, "rev-parse", "main").strip())
                return out

        rc, out, err, runner = self.prepare(self.FLAG, runner=PushedMeanwhile())
        self.assertEqual(rc, 1)
        self.assertIn("error: git push --force-with-lease=", err)
        self.assertIn("stale info", err)
        facts = self.assert_facts_only(err)
        self.assertIn(f"(head release/dv-v0.86.1 at {stale}). It closed PR #41; it did not delete "
                      "release/dv-v0.86.1 on GitHub in o/r; it did not delete the local branch "
                      "release/dv-v0.86.1.", facts)
        self.assertEqual(out, "Closed release PR #41 in o/r.\n")
        self.assertEqual(self.git(self.root, "rev-parse", "release/dv-v0.86.1").strip(), stale)
        self.assertIn("refs/heads/release/dv-v0.86.1", self.refs(self.origin))
        self.assertFalse([c for c in runner.calls if c[:2] in (["git", "update-ref"], ["git", "switch"])
                          or c[:3] == ["gh", "pr", "create"]])
        self.assertEqual(self.git(self.root, "branch", "--show-current").strip(), "main")

    def test_a_local_branch_that_moves_after_the_checks_is_kept_and_the_facts_say_so(self):
        stale = self.release_branch("release/dv-v0.86.1")
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", stale)]
        main = self.git(self.root, "rev-parse", "main").strip()
        fixture = self

        class MovedMeanwhile(FakeGhRunner):
            def __call__(self, cmd, cwd=None):
                out = super().__call__(cmd, cwd)
                if cmd[:2] == ["git", "push"] and "--force-with-lease" in cmd[2]:
                    fixture.git(fixture.root, "branch", "-f", "release/dv-v0.86.1", "main")
                return out

        rc, out, err, runner = self.prepare(self.FLAG, runner=MovedMeanwhile())
        self.assertEqual(rc, 1)
        self.assertIn(f"error: the local branch release/dv-v0.86.1 is at {main}, not at {stale}, "
                      "so it was kept", err)
        facts = self.assert_facts_only(err)
        self.assertIn(f"It closed PR #41; it deleted release/dv-v0.86.1 on GitHub in o/r (it was at "
                      f"{stale}); it did not delete the local branch release/dv-v0.86.1.", facts)
        self.assertEqual(self.git(self.root, "rev-parse", "release/dv-v0.86.1").strip(), main)
        self.assertNotIn("refs/heads/release/dv-v0.86.1", self.refs(self.origin))
        self.assertFalse([c for c in runner.calls if c[:2] in (["git", "update-ref"], ["git", "switch"])])

    def test_a_url_rewrite_that_appears_after_the_checks_stops_it_before_the_close(self):
        stale = self.release_branch("release/dv-v0.86.1")
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", stale)]

        class RewriteAppears(FakeGhRunner):
            reads = 0

            def __call__(self, cmd, cwd=None):
                if cmd[:3] == ["git", "config", "-z"] and r"^url\." in cmd:
                    self.reads += 1
                    if self.reads == 2:  # the preflight read passed; this is the one before the close
                        self.calls.append(list(cmd))
                        return f"url./elsewhere.git.insteadof\n{URL}\0"
                return super().__call__(cmd, cwd)

        before = self.state()
        rc, out, err, runner = self.prepare(self.FLAG, runner=RewriteAppears())
        self.assertEqual(rc, 1)
        self.assertFalse([c for c in runner.calls if c[:3] == ["gh", "pr", "close"]])
        self.assertEqual(runner.reads, 2)
        self.assertIn("error: a git url.<base>.insteadOf setting applies to the GitHub URL", err)
        self.assertNotIn("/elsewhere.git", err)  # the setting's key and value are not echoed
        facts = self.assert_facts_only(err)
        self.assertIn("It did not close PR #41; it did not delete release/dv-v0.86.1 on GitHub in "
                      "o/r; it did not delete the local branch release/dv-v0.86.1.", facts)
        self.assert_nothing_closed_or_deleted(before, runner)

    def test_a_failed_close_deletes_nothing(self):
        stale = self.release_branch("release/dv-v0.86.1")
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", stale)]
        before = self.state()
        rc, out, err, runner = self.prepare(
            self.FLAG, runner=FailingRunner(["gh", "pr", "close"], "can't be closed: merged"))
        self.assertEqual(rc, 1)
        facts = self.assert_facts_only(err)
        self.assertIn("It did not close PR #41; it did not delete release/dv-v0.86.1 on GitHub in "
                      "o/r; it did not delete the local branch release/dv-v0.86.1.", facts)
        self.assertEqual(self.state(), before)
        self.assertFalse([c for c in runner.calls if c[:2] in (["git", "push"], ["git", "update-ref"])])


class RemoteUrlTest(PrepareFixture):
    """The clone's origin has a credential in its fetch URL and two push URLs, all naming another
    repository. prepare neither uses origin nor prints a URL or credential from any config."""

    def setUp(self):
        super().setUp()
        self.git(self.root, "remote", "set-url", "origin", OTHER_URL)
        self.git(self.root, "remote", "set-url", "--push", "origin", OTHER_URL)
        self.git(self.root, "remote", "set-url", "--add", "--push", "origin", PUSH_URL)
        self.remote_config = self.git(self.root, "config", "--get-regexp", r"^remote\.")

    def publish_main(self, message):
        """Commit everything and push main to the stand-in for GitHub (origin is unusable here)."""
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "-m", message)
        self.git(self.root, "push", "-q", str(self.origin), "main")

    def assert_no_remote_text(self, out, err, passthrough=False):
        """No credential and no raw configured URL; unless `passthrough` (the text of a failed
        command, shown with its userinfo masked), none of their host or path either."""
        text = out + err
        for secret in (FAKE_TOKEN, OTHER_TOKEN, OTHER_URL, PUSH_URL):
            self.assertNotIn(secret, text)
        if not passthrough:
            for part in ("other/repo", "another/repo", "@github.com"):
                self.assertNotIn(part, text)

    def refuses(self, expected, *extra, **kwargs):
        before = self.state()
        rc, out, err, runner = self.prepare(*extra, **kwargs)
        self.assertEqual(rc, 1, err)
        self.assertIn(expected, err)
        self.assertEqual(self.state(), before)
        self.assertFalse(runner.pushed_or_opened())
        self.assert_no_remote_text(out, err)

    def test_a_real_run_pushes_to_the_explicit_url_and_never_names_origin(self):
        rc, out, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        self.assert_no_remote_text(out, err)
        branch = "release/dv-v0.87.0"
        self.assertIn(branch, self.git(self.origin, "branch", "--list"))  # it landed where the URL points
        self.assertEqual(
            runner.network_calls(),
            [["git", "ls-remote", "--tags", URL, "refs/tags/dv--v*"],
             ["git", "ls-remote", URL, "refs/heads/main"],
             ["git", "ls-remote", "--heads", URL, branch],
             ["git", "push", URL, f"refs/heads/{branch}:refs/heads/{branch}"]])
        self.assertFalse([c for c in runner.calls if "origin" in c or c[:2] == ["git", "remote"]])
        [pr] = [c for c in runner.calls if c[:3] == ["gh", "pr", "create"]]
        self.assertEqual(pr[pr.index("--repo") + 1], "o/r")
        # no remote or upstream setting was written
        self.assertEqual(self.git(self.root, "config", "--get-regexp", r"^remote\."), self.remote_config)
        self.assertEqual(subprocess.run(["git", "config", f"branch.{branch}.remote"], cwd=self.root,
                                        capture_output=True).returncode, 1)

    def test_a_dry_run_reads_main_and_the_branch_name_from_the_explicit_url(self):
        before = self.state()
        rc, out, err, runner = self.prepare("--dry-run")
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("push it to o/r on GitHub", out)
        self.assertEqual([c[:2] for c in runner.network_calls()], [["git", "ls-remote"]] * 3)
        self.assertEqual(self.state(), before)
        self.assert_no_remote_text(out, err)

    def test_every_checkout_refusal_and_note_prints_no_remote_text(self):
        write(self.root, "docs/x.md", "x")
        self.publish_main("ahead of the pushed main")
        self.git(self.root, "reset", "-q", "--hard", "HEAD~1")  # behind main on GitHub
        self.git(self.root, "branch", "release/dv-v0.87.0")  # taken locally
        self.git(self.origin, "branch", "release/dv-v0.87.0", "main")  # and on GitHub
        write(self.root, "stray.txt", "x")  # dirty
        expected = ("the working tree is not clean", "is not main on GitHub in o/r",
                    "local branch release/dv-v0.87.0 already exists",
                    "branch release/dv-v0.87.0 already exists on GitHub in o/r")
        rc, out, err, _ = self.prepare("--dry-run")
        self.assertEqual((rc, err), (0, ""), err)
        notes = [line for line in out.splitlines() if line.startswith("note: a real run would refuse: ")]
        self.assertEqual(len(notes), 4, out)
        for line in expected:
            self.assertTrue(any(line in note for note in notes), (line, notes))
        self.assert_no_remote_text(out, err)
        rc, out, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        for line in expected:
            self.assertIn(line, err)
        self.assertFalse(runner.pushed_or_opened())
        self.assert_no_remote_text(out, err)

    def test_the_preflight_refusals_print_no_remote_text(self):
        self.open_prs = [ReleasePr(41, "release/dv-v0.86.1", "o/r", SHA)]
        self.refuses("release PR is already open: #41 from release/dv-v0.86.1")
        self.refuses("release PR is already open: #41 from release/dv-v0.86.1", "--dry-run")

    def test_no_fragments_prints_no_remote_text(self):
        for p in (self.root / "docs/release-notes/unreleased").glob("*.md"):
            p.unlink()
        self.publish_main("no fragments")
        self.refuses("no release-notes fragments")

    def test_a_bad_fragment_prints_no_remote_text(self):
        fragment(self.root, "VIL-3.md", "no bump line\n")
        self.publish_main("bad")
        self.refuses("VIL-3.md")

    def test_a_version_place_that_does_not_match_prints_no_remote_text(self):
        write(self.root, "plugins/dv/skills/beta/SKILL.md", '---\nname: beta\nmetadata:\n  version: "0.85.0"\n---\n')
        self.publish_main("drift")
        self.refuses("plugins/dv/skills/beta/SKILL.md")

    def test_a_symlink_prints_no_remote_text(self):
        (self.root / "plugins/other").symlink_to(self.root)
        self.publish_main("symlink")
        self.refuses("plugins/other: other is a symlink")

    def test_a_bad_repository_is_refused_without_being_echoed_wherever_it_comes_from(self):
        cases = [
            (("--repo", OTHER_URL), {}),
            (("--repo", "o/r/x"), {}),
            (("--repo", "o/r.git"), {}),
            ((), {"GITHUB_REPOSITORY": OTHER_URL}),  # the environment
        ]
        for repo_args, env in cases:
            with self.subTest(repo_args=repo_args, env=env), mock.patch.dict(os.environ, env):
                rc, out, err, runner = self.prepare(repo_args=repo_args)
                self.assertEqual(rc, 1)
                self.assertIn("not a valid OWNER/NAME", err)
                self.assertIn("prepare changed nothing", err)
                self.assertEqual(runner.calls, [])  # no git command ran
                self.assert_no_remote_text(out, err)
        # the gh default
        with mock.patch.object(release_plugins, "detect_repo", return_value=OTHER_URL):
            rc, out, err, runner = self.prepare(repo_args=())
        self.assertEqual((rc, runner.calls), (1, []))
        self.assertIn("not a valid OWNER/NAME", err)
        self.assert_no_remote_text(out, err)

    def test_the_text_of_a_failed_command_is_shown_with_its_credentials_masked(self):
        stderr = (f"fatal: unable to access '{OTHER_URL}/': The requested URL returned error: 403\n"
                  f"To {PUSH_URL}\n ! [remote rejected] x -> x (denied)")
        for fail_on in (["git", "ls-remote"], ["git", "push"], ["gh", "pr", "create"]):
            with self.subTest(fail_on=fail_on):
                self.setUp()  # a fresh repo: a failed push leaves its branch behind
                rc, out, err, _ = self.prepare(runner=FailingRunner(fail_on, stderr))
                self.assertEqual(rc, 1)
                self.assertIn("https://***@github.com/other/repo.git/", err)  # shown, masked
                self.assert_no_remote_text(out, err, passthrough=True)
                if fail_on[0] == "gh":
                    self.assertIn("pushed release/dv-v0.87.0, but gh pr create reported no PR", err)


REWRITE_TOKEN = "ghp_REWRITETOKEN789"
TOKEN_BASE = f"https://x-access-token:{REWRITE_TOKEN}@github.com/"


class UrlRewriteTest(PrepareFixture):
    """prepare refuses while a git url.<base>.insteadOf or url.<base>.pushInsteadOf setting applies
    to https://github.com/o/r.git, and prints neither the key's URL (`<base>`) nor the value. The
    settings here are real git settings; the stand-in for GitHub is the runner's, as in every
    PrepareFixture test."""

    def setUp(self):
        super().setUp()
        self.elsewhere = Path(self._tmp.name) / "elsewhere dir" / "r.git"
        # what: (<base>, value). Each value is a prefix of URL, so git rewrites URL to <base>...
        self.rewrites = {
            "a token URL": (TOKEN_BASE, "https://github.com/"),
            "an absolute path": (str(self.elsewhere), URL),
            "a file:// URL": (f"file://{self.elsewhere}", URL),
            "the same repository over SSH": ("git@github.com:o/r.git", URL),
        }

    def env_setting(self, *pairs):
        """os.environ entries adding each (key, value) after the fixture's GIT_CONFIG_COUNT ones."""
        n = int(os.environ["GIT_CONFIG_COUNT"])
        env = {"GIT_CONFIG_COUNT": str(n + len(pairs))}
        for i, (key, value) in enumerate(pairs, n):
            env |= {f"GIT_CONFIG_KEY_{i}": key, f"GIT_CONFIG_VALUE_{i}": value}
        return env

    def assert_nothing_of_the_settings(self, text):
        for part in (REWRITE_TOKEN, FAKE_TOKEN, "x-access-token", "github.com/", "@github.com",
                     str(self.elsewhere), "elsewhere dir"):
            self.assertNotIn(part, text)

    def assert_refused(self, kinds, *extra):
        """prepare refuses naming each kind in `kinds`, before any network call or GitHub read."""
        release_plugins.open_release_prs.reset_mock()
        release_plugins.fetch_releases.reset_mock()
        before = self.state()
        rc, out, err, runner = self.prepare(*extra)
        self.assertEqual(rc, 1, err)
        for kind in ("insteadOf", "pushInsteadOf"):
            line = f"a git url.<base>.{kind} setting applies to the GitHub URL prepare "
            self.assertEqual(line in err, kind in kinds, (kind, err))
        listing = (f"`git -C {shlex.quote(str(self.root.resolve()))} config --show-origin "
                   "--get-regexp '^url\\..*insteadof$'` lists these settings")
        self.assertIn(listing, err)
        self.assertIn("prepare changed nothing.", err)
        self.assertEqual(self.state(), before)
        self.assertEqual([c[:2] for c in runner.calls], [["git", "config"]])  # the check, alone
        self.assertFalse(release_plugins.open_release_prs.called or release_plugins.fetch_releases.called)
        self.assert_nothing_of_the_settings(out + err)

    def test_a_rewrite_of_either_kind_that_applies_is_refused_and_not_echoed(self):
        for kind in ("insteadOf", "pushInsteadOf"):
            for what, (base, value) in self.rewrites.items():
                for actions in ("", "true"):
                    for extra in ((), ("--dry-run",)):
                        with self.subTest(kind=kind, to=what, actions=actions, mode=extra), \
                                mock.patch.dict(os.environ, {
                                    **self.env_setting((f"url.{base}.{kind}", value)),
                                    "GITHUB_ACTIONS": actions}):
                            self.assert_refused([kind], *extra)

    def test_both_kinds_at_once_are_each_named(self):
        with mock.patch.dict(os.environ, self.env_setting(
                (f"url.{TOKEN_BASE}.insteadOf", "https://github.com/"),
                (f"url.{self.elsewhere}.pushInsteadOf", URL))):
            self.assert_refused(["insteadOf", "pushInsteadOf"], "--dry-run")

    @contextlib.contextmanager
    def set_in(self, scope, key, value):
        """`key = value` set in git config `scope` while the block runs."""
        section = key.rpartition(".")[0]
        conf = Path(self._tmp.name) / f"{scope} config"
        if scope in ("system", "global", "include"):
            self.git(self.root, "config", "--file", str(conf), key, value)
        try:
            if scope in ("system", "global"):
                with mock.patch.dict(os.environ, {f"GIT_CONFIG_{scope.upper()}": str(conf)}):
                    yield
            elif scope == "include":
                self.git(self.root, "config", "include.path", str(conf))
                yield
            elif scope == "local":
                self.git(self.root, "config", key, value)
                yield
            elif scope == "worktree":
                self.git(self.root, "config", "extensions.worktreeConfig", "true")
                self.git(self.root, "config", "--worktree", key, value)
                yield
            elif scope == "GIT_CONFIG_COUNT":
                with mock.patch.dict(os.environ, self.env_setting((key, value))):
                    yield
            elif scope == "GIT_CONFIG_PARAMETERS":
                with mock.patch.dict(os.environ, {"GIT_CONFIG_PARAMETERS": f"'{key}'='{value}'"}):
                    yield
        finally:  # a failed subtest must not leave the setting for the next one
            for args in (("--remove-section", section), ("--unset", "include.path"),
                         ("--unset", "extensions.worktreeConfig")):
                subprocess.run(["git", "config", *args], cwd=self.root, capture_output=True)
            conf.unlink(missing_ok=True)
            config_worktree = self.root / ".git" / "config.worktree"
            config_worktree.unlink(missing_ok=True)

    def test_a_rewrite_from_every_scope_git_reads_is_refused(self):
        scopes = ("system", "global", "local", "worktree", "include", "GIT_CONFIG_COUNT",
                  "GIT_CONFIG_PARAMETERS")
        for kind in ("insteadOf", "pushInsteadOf"):
            for scope in scopes:
                with self.subTest(kind=kind, scope=scope), \
                        self.set_in(scope, f"url.{TOKEN_BASE}.{kind}", "https://github.com/"):
                    self.assert_refused([kind], "--dry-run")
        # and every setting was removed again
        self.assertEqual(self.prepare("--dry-run")[0], 0)

    def test_a_rewrite_that_does_not_apply_is_not_refused(self):
        settings = (
            (f"url.{TOKEN_BASE}.insteadOf", "https://github.com/o/r2"),  # another repository
            (f"url.{self.elsewhere}.pushInsteadOf", "https://github.com/other/"),
            (f"url.{TOKEN_BASE}.pushInsteadOf", "https://gitlab.com/"),  # another host
            (f"url.{TOKEN_BASE}.insteadOf", "git@github.com:"),  # the SSH form, not this URL
            (f"url.{TOKEN_BASE}.insteadOf", "HTTPS://GITHUB.COM/"),  # git compares case and all
            ("url.insteadOf", "https://"),  # no <base>: git ignores the key
            (f"url.{TOKEN_BASE}.other", "https://"),  # not a rewrite setting
        )
        with mock.patch.dict(os.environ, self.env_setting(*settings)):
            rc, out, err, _ = self.prepare("--dry-run")
            self.assertEqual((rc, err), (0, ""), err)
            rc, out, err, runner = self.prepare()
            self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("release/dv-v0.87.0", self.git(self.origin, "branch", "--list"))
        self.assertEqual(len([c for c in runner.calls if c[:2] == ["git", "config"]]), 2)  # both checks ran
        self.assertNotIn(REWRITE_TOKEN, out + err)

    def test_no_url_setting_at_all_is_not_a_problem(self):
        # `git config --get-regexp` exits 1 when nothing matches
        with mock.patch.dict(os.environ, {"GIT_CONFIG_COUNT": "0"}):
            self.assertNotEqual(subprocess.run(["git", "config", "--get-regexp", r"^url\."], cwd=self.root,
                                               capture_output=True).returncode, 0)
            rc, out, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        self.assertTrue(runner.pushed_or_opened())

    def test_the_check_agrees_with_git_about_which_values_apply(self):
        # git's own answer: the URL ls-remote would read (insteadOf) and the push URL of a remote
        # with that URL (pushInsteadOf, else insteadOf), compared with the URL as given
        self.git(self.root, "remote", "add", "probe", URL)
        base = "/probe base/"
        values = (URL, "https://github.com/", "https://github.com/o/r", "https://", "", "h",
                  URL + "/", "https://github.com/o/r2", "HTTPS://github.com/", "git@github.com:",
                  "https://github.com/other/", "github.com/o/r.git")
        for kind, command in (("insteadOf", ("ls-remote", "--get-url", URL)),
                              ("pushInsteadOf", ("remote", "get-url", "--push", "probe"))):
            for value in values:
                with self.subTest(kind=kind, value=value), \
                        mock.patch.dict(os.environ, self.env_setting((f"url.{base}.{kind}", value))):
                    git_rewrites = self.git(self.root, *command).strip() != URL
                    ours = release_plugins.url_rewrite_problems(self.root, URL)
                    self.assertEqual(bool(ours), git_rewrites)

    def test_a_rewrite_that_applies_only_on_the_release_branch_stops_the_push(self):
        branch_config = Path(self._tmp.name) / "release branch config"
        self.git(self.root, "config", "--file", str(branch_config), f"url.{TOKEN_BASE}.pushInsteadOf",
                 "https://github.com/")
        self.git(self.root, "config", "includeIf.onbranch:release/**.path", str(branch_config))
        rc, out, err, _ = self.prepare("--dry-run")  # on main the setting is not read
        self.assertEqual((rc, err), (0, ""), err)
        branch = "release/dv-v0.87.0"
        for actions in ("", "true"):
            with self.subTest(actions=actions), mock.patch.dict(os.environ, {"GITHUB_ACTIONS": actions}):
                try:
                    rc, out, err, runner = self.prepare()
                    self.assertEqual(rc, 1)
                    self.assertIn("a git url.<base>.pushInsteadOf setting applies to the GitHub URL", err)
                    self.assertIn(f"nothing was pushed; the commit is on the local branch {branch}", err)
                    self.assertEqual(self.recovery_line(err),
                                     f"{self.facts('commit')} The checkout is on main, where "
                                     "prepare started.")
                    self.assertEqual(self.head(), "refs/heads/main")
                    self.assertFalse(runner.pushed_or_opened())
                    self.assertEqual(self.git(self.origin, "branch", "--list").split(), ["*", "main"])
                    self.assert_nothing_of_the_settings(out + err)
                finally:  # back to main with no release branch here or on the stand-in, for the next one
                    for cwd, args in ((self.root, ("switch", "-q", "main")),
                                      (self.root, ("branch", "-q", "-D", branch)),
                                      (self.origin, ("branch", "-q", "-D", branch))):
                        subprocess.run(["git", *args], cwd=cwd, capture_output=True)

    def test_an_unreadable_setting_list_is_refused_without_git_s_text(self):
        failures = (subprocess.CalledProcessError(3, ["git", "config"], stderr=f"error: bad value {REWRITE_TOKEN}"),
                    UnicodeDecodeError("utf-8", REWRITE_TOKEN.encode(), 0, 1, "invalid start byte"))

        class Unreadable(FakeGhRunner):
            def __call__(self, cmd, cwd=None):
                if cmd[:3] == ["git", "config", "-z"]:
                    self.calls.append(list(cmd))
                    raise self.failure
                return super().__call__(cmd, cwd)

        for failure in failures:
            for actions in ("", "true"):
                for extra in ((), ("--dry-run",)):
                    with self.subTest(failure=type(failure).__name__, actions=actions, mode=extra), \
                            mock.patch.dict(os.environ, {"GITHUB_ACTIONS": actions}):
                        runner = Unreadable()
                        runner.failure = failure
                        before = self.state()
                        rc, out, err, _ = self.prepare(*extra, runner=runner)
                        self.assertEqual(rc, 1)
                        self.assertIn(release_plugins.URL_REWRITES_UNREADABLE, err)
                        self.assertIn("prepare changed nothing.", err)
                        self.assertEqual([c[:3] for c in runner.calls], [["git", "config", "-z"]])
                        self.assertEqual(self.state(), before)
                        self.assert_nothing_of_the_settings(out + err)

    def test_GIT_CONFIG_in_the_environment_is_refused(self):
        # `git config` would read only this file and miss the local setting; git push would not
        only = Path(self._tmp.name) / "only this config"
        only.write_text("", encoding="utf-8")
        self.git(self.root, "config", f"url.{TOKEN_BASE}.pushInsteadOf", "https://github.com/")
        for actions in ("", "true"):
            with self.subTest(actions=actions), \
                    mock.patch.dict(os.environ, {"GIT_CONFIG": str(only), "GITHUB_ACTIONS": actions}):
                before = self.state()
                rc, out, err, runner = self.prepare("--dry-run")
                self.assertEqual(rc, 1)
                self.assertIn(release_plugins.GIT_CONFIG_SET, err)
                self.assertNotIn(str(only), out + err)
                self.assertEqual(runner.calls, [])
                self.assertEqual(self.state(), before)
                self.assert_nothing_of_the_settings(out + err)


# --- pr-check (VIL-1463) ---------------------------------------------------------

FRAG = "bump: patch\nFix a thing in alpha.\n"
UNRELEASED = "docs/release-notes/unreleased"


class PrCheckTest(unittest.TestCase):
    """pr-check as the gate job runs it, against real repositories. A bare repository stands in
    for GitHub (the runner sends https://github.com/o/r.git there); an author's clone makes main
    (dv 0.88.0) and each PR, pushing a PR's head to `refs/pull/<n>/head` and main's moves to main;
    the job's clone holds only the default branch, detached at its tip (GITHUB_SHA), and gets the
    PR's head only through pr-check's own fetch."""

    # every place rewrite_versions changes in make_tree's dv tree
    PLACES = sorted([
        "plugins/dv/.claude-plugin/plugin.json",
        "plugins/dv/skills/alpha/SKILL.md",
        "plugins/dv/skills/beta/SKILL.md",
        "plugins/dv/skills/director-mode/SKILL.md",
        *(f"plugins/dv/skills/director-mode/scripts/{s}"
          for s in ("head_wait.py", "head_request_check.py", "head_decision_check.py", "owner_start_check.py")),
        "README.md",
    ])

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.origin, self.author, self.root = tmp / "origin.git", tmp / "author", tmp / "job"
        env = mock.patch.dict(os.environ, {**GIT_ENV, "GITHUB_ACTIONS": "",
                                           "GIT_TERMINAL_PROMPT": "0"})
        env.start()
        self.addCleanup(env.stop)
        stand_in = mock.patch.object(FakeGhRunner, "stand_in", str(self.origin))
        stand_in.start()
        self.addCleanup(stand_in.stop)
        self.git("init", "-q", "--bare", "-b", "main", str(self.origin), cwd=tmp)
        # GitHub serves a commit by SHA when a ref reaches it (refs/pull/<n>/head does)
        self.git("config", "uploadpack.allowReachableSHA1InWant", "true", cwd=self.origin)
        self.git("init", "-q", "-b", "main", str(self.author), cwd=tmp)
        self.git("remote", "add", "origin", str(self.origin))
        make_tree(self.author, "0.88.0")
        write(self.author, "tooling/tool.py", "print('x')\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "main")
        self.git("push", "-q", "origin", "main")
        self.git("clone", "-q", str(self.origin), str(self.root), cwd=tmp)
        # what prepare would write for 0.89.0, read from main's tree
        self.bumped = rewrite_versions(self.author, "dv", "0.88.0", "0.89.0")
        self.alpha = self.read("plugins/dv/skills/alpha/SKILL.md") + "More about alpha.\n"
        self.n = 0
        # the GitHub releases pr-check reads for a release PR: (published, draft) tag names
        self.released: tuple[set, set] = (set(), set())
        patcher = mock.patch.object(release_plugins, "fetch_releases",
                                    side_effect=lambda repo: self.released)
        patcher.start()
        self.addCleanup(patcher.stop)

    def git(self, *args, cwd=None) -> str:
        """git in the author's clone, or in `cwd`."""
        return subprocess.run(["git", *args], cwd=cwd or self.author, check=True,
                              capture_output=True, text=True).stdout

    def read(self, rel: str) -> str:
        return self.git("show", f"main:{rel}")

    def apply(self, files: dict):
        """Write (str or bytes), symlink ({"link": target}) or delete (None) each path in the
        author's clone, and stage it. {"chmod": "+x"} changes only the mode; {"index": text}
        stages a file at exactly that path without writing it (a case-insensitive file system
        would fold the path's case into an existing directory's); {"gitlink": sha} stages a
        submodule entry."""
        for rel, value in files.items():
            path = self.author / rel
            if value is None:
                self.git("rm", "-q", "--", rel)
                continue
            if isinstance(value, dict) and "chmod" in value:
                self.git("update-index", f"--chmod={value['chmod']}", "--", rel)
                continue
            if isinstance(value, dict) and "index" in value:
                blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=self.author,
                                      input=value["index"], check=True, capture_output=True,
                                      text=True).stdout.strip()
                self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{rel}")
                continue
            if isinstance(value, dict) and "gitlink" in value:
                self.git("update-index", "--add", "--cacheinfo",
                         f"160000,{value['gitlink']},{rel}")
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(value, dict):
                if path.is_symlink() or path.exists():
                    path.unlink()
                path.symlink_to(value["link"])
            elif isinstance(value, bytes):
                path.write_bytes(value)
            else:
                path.write_text(value, encoding="utf-8", newline="")
            self.git("add", "--", rel)

    def commit_on_main(self, files: dict):
        self.git("switch", "-q", "main")
        self.apply(files)
        self.git("commit", "-q", "-m", "main moves")
        self.git("push", "-q", "origin", "main")

    def job_checkout(self) -> str:
        """Put the job's clone at the default branch's tip, as the gate's checkout does; its SHA."""
        self.git("fetch", "-q", "origin", "main", cwd=self.root)
        self.git("switch", "-q", "--detach", "FETCH_HEAD", cwd=self.root)
        return self.git("rev-parse", "HEAD", cwd=self.root).strip()

    def pr(self, files: dict, branch: str | None = None, main_moves: dict | None = None):
        """Make a PR from main with `files` and push its head to refs/pull/<n>/head, optionally
        move main on with `main_moves`, then check the job's clone out at main's tip. Returns
        (GITHUB_SHA, PR head, branch)."""
        self.n += 1
        branch = branch or f"feat/vil-{self.n}-change"
        self.git("switch", "-q", "-C", branch, "main")
        self.apply(files)
        self.git("commit", "-q", "-m", "pr")
        head = self.git("rev-parse", "HEAD").strip()
        self.git("push", "-q", "origin", f"+HEAD:refs/pull/{self.n}/head")
        if main_moves:
            self.commit_on_main(main_moves)
        return self.job_checkout(), head, branch

    def check(self, base: str, head: str, branch: str, head_repo: str = "o/r", runner=None,
              **env):
        values = {"GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": base, "PR_HEAD_SHA": head,
                  "PR_HEAD_REF": branch, "PR_HEAD_REPO": head_repo, **env}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, values), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            rc = release_plugins.pr_check_main(["--root", str(self.root)],
                                               runner=runner or FakeGhRunner())
        return rc, out.getvalue(), err.getvalue()

    def run_pr(self, files: dict, branch: str | None = None, head_repo: str = "o/r",
               main_moves: dict | None = None):
        base, head, branch = self.pr(files, branch, main_moves)
        return self.check(base, head, branch, head_repo)

    def release_files(self, keep=(), version="0.89.0", base="0.88.0"):
        """What `prepare`'s release PR for `version` changes, from main as it is (main holds
        0.88.0, and the release's base is `base`), built with prepare's own functions, with the
        fragments in `keep` left in place."""
        self.git("switch", "-q", "main")
        fragments = read_fragments(self.author)
        files = dict(rewrite_versions(self.author, "dv", "0.88.0", version))
        files[f"docs/release-notes/dv--v{version}.md"] = release_notes_text(
            "dv", version, base, largest_bump(fragments), fragments)
        for f in fragments:
            if f.name not in keep:
                files[f"{UNRELEASED}/{f.name}"] = None
        return files

    def two_fragments_on_main(self):
        self.commit_on_main({f"{UNRELEASED}/VIL-1.md": FRAG,
                             f"{UNRELEASED}/VIL-2.md": "bump: minor\nAdd a thing.\n"})

    def test_a_dv_change_with_a_valid_fragment_and_no_version_change_passes(self):
        rc, out, err = self.run_pr({"plugins/dv/skills/alpha/SKILL.md": self.alpha,
                                    f"{UNRELEASED}/VIL-1.md": "bump: minor\nAdd more to alpha.\n"})
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn(f"release-notes fragment {UNRELEASED}/VIL-1.md: bump minor", out)
        self.assertIn("this PR changes plugins/dv/", out)
        self.assertIn("no version place changes", out)
        self.assertTrue(out.endswith("pr-check passed.\n"), out)

    def test_a_dv_change_with_no_fragment_fails(self):
        alpha = {"plugins/dv/skills/alpha/SKILL.md": self.alpha}
        for what, files in (
            ("a changed skill", alpha),
            ("a deleted skill", {"plugins/dv/skills/beta/SKILL.md": None}),
            ("a file added outside skills/", {"plugins/dv/scripts/new.py": "x = 1\n"}),
            ("a fragment that is not .md", {**alpha, f"{UNRELEASED}/VIL-1.txt": FRAG}),
            ("a fragment in a subdirectory", {**alpha, f"{UNRELEASED}/sub/VIL-1.md": FRAG}),
            ("notes outside unreleased/", {**alpha, "docs/release-notes/VIL-1.md": FRAG}),
        ):
            with self.subTest(what):
                rc, out, err = self.run_pr(files)
                self.assertEqual(rc, 1, out)
                self.assertIn("this PR changes plugins/dv/ but adds or changes no release-notes "
                              f"fragment: add {UNRELEASED}/<VIL-N>.md", err)
                self.assertTrue(err.endswith("pr-check failed: the release-notes rules above are "
                                             "not met.\n"), err)

    def test_deleting_a_fragment_does_not_count_as_adding_one(self):
        self.commit_on_main({f"{UNRELEASED}/VIL-0.md": FRAG})
        rc, _, err = self.run_pr({"plugins/dv/skills/alpha/SKILL.md": self.alpha,
                                  f"{UNRELEASED}/VIL-0.md": None})
        self.assertEqual(rc, 1)
        self.assertIn("adds or changes no release-notes fragment", err)

    def test_a_pr_other_than_a_release_pr_that_deletes_a_fragment_fails(self):
        self.commit_on_main({f"{UNRELEASED}/VIL-0.md": FRAG})
        for what, files in (
            ("only the deletion", {f"{UNRELEASED}/VIL-0.md": None}),
            ("a dv PR that adds its own fragment and deletes another",
             {"plugins/dv/skills/alpha/SKILL.md": self.alpha,
              f"{UNRELEASED}/VIL-1.md": FRAG, f"{UNRELEASED}/VIL-0.md": None}),
            ("a rename", {f"{UNRELEASED}/VIL-0.md": None, f"{UNRELEASED}/VIL-00.md": FRAG}),
        ):
            with self.subTest(what):
                rc, out, err = self.run_pr(files)
                self.assertEqual(rc, 1, out)
                self.assertIn(f"error: this PR deletes the release-notes fragment {UNRELEASED}/VIL-0.md; "
                              "only a release PR deletes fragments", err)
                self.assertEqual(err.count("deletes the release-notes fragment"), 1, err)

    def test_changing_an_existing_fragment_counts(self):
        self.commit_on_main({f"{UNRELEASED}/VIL-0.md": FRAG})
        rc, out, err = self.run_pr({"plugins/dv/skills/alpha/SKILL.md": self.alpha,
                                    f"{UNRELEASED}/VIL-0.md": FRAG + "\nMore notes.\n"})
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn(f"release-notes fragment {UNRELEASED}/VIL-0.md: bump patch", out)

    def test_crlf_or_lone_cr_line_ends_parse_as_prepare_reads_them(self):
        for name, content in (("crlf.md", "bump: minor \r\nNotes.\r\n"), ("cr.md", "bump: minor\rNotes.\r")):
            with self.subTest(name):
                fragment(self.root, name, content)  # prepare reads it from the working tree
                [parsed] = [f for f in read_fragments(self.root) if f.name == name]
                self.assertEqual((parsed.bump, parsed.text), ("minor", "Notes."))
                (self.root / UNRELEASED / name).unlink()
                rc, out, err = self.run_pr({"plugins/dv/skills/alpha/SKILL.md": self.alpha,
                                            f"{UNRELEASED}/{name}": content})
                self.assertEqual((rc, err), (0, ""), err)
                self.assertIn(f"release-notes fragment {UNRELEASED}/{name}: bump minor", out)

    def test_an_invalid_fragment_fails_and_is_named_even_beside_a_valid_one(self):
        for name, content in (
            ("unknown.md", "bump: huge\ntext\n"),
            ("missing.md", "Just some notes.\n"),
            ("no-text.md", "bump: patch\n   \n"),
            ("empty.md", ""),
            ("not-utf8.md", b"bump: patch\n\xff\xfe\n"),
            ("link.md", {"link": "../../../README.md"}),
        ):
            with self.subTest(name):
                rc, out, err = self.run_pr({"plugins/dv/skills/alpha/SKILL.md": self.alpha,
                                            f"{UNRELEASED}/good.md": FRAG,
                                            f"{UNRELEASED}/{name}": content})
                self.assertEqual(rc, 1, out)
                self.assertIn(f"error: {UNRELEASED}/{name}", err)
                self.assertNotIn(f"error: {UNRELEASED}/good.md", err)
        self.assertIn("is not a regular file (mode 120000)", err)

    def test_an_entry_prepare_would_refuse_in_the_fragments_directory_fails(self):
        for what, rel, message in (
            ("a file inside a directory named like a fragment", f"{UNRELEASED}/example.md/child",
             "inside a directory named example.md, which `prepare` reads as a fragment"),
            ("a file where the directory should be", UNRELEASED,
             "a file where the release-notes fragments directory should be"),
            ("a file where a directory above it should be", "docs/release-notes",
             "a file where the release-notes fragments directory should be"),
        ):
            with self.subTest(what):
                rc, out, err = self.run_pr({rel: "x\n"})
                self.assertEqual(rc, 1, out)
                self.assertIn(f"error: {rel}: {message}; the next `prepare` run would fail on it", err)
        self.assertFalse(release_plugins.odd_fragment_entry(f"{UNRELEASED}/sub/x.md"))
        self.assertFalse(release_plugins.odd_fragment_entry(f"{UNRELEASED}/x.md"))
        self.assertFalse(release_plugins.odd_fragment_entry("docs/release-notes/dv--v1.0.0.md"))

    def test_an_invalid_fragment_fails_in_a_pr_that_changes_nothing_under_plugins_dv(self):
        rc, out, err = self.run_pr({f"{UNRELEASED}/VIL-1.md": "notes with no bump line\n"})
        self.assertEqual(rc, 1, out)
        self.assertIn(f"{UNRELEASED}/VIL-1.md: first line must be `bump: patch`", err)

    def test_the_test_s_places_are_every_place_prepare_writes(self):
        self.assertEqual(sorted(self.bumped), self.PLACES)

    def test_a_version_change_fails_in_each_version_place(self):
        for rel in self.PLACES:
            with self.subTest(place=rel):
                rc, out, err = self.run_pr({rel: self.bumped[rel], f"{UNRELEASED}/VIL-1.md": FRAG})
                self.assertEqual(rc, 1, out)
                self.assertIn(f"error: this PR changes the dv version in {rel} (0.88.0 on the base, "
                              "0.89.0 here); a dv PR changes no version", err)
                self.assertEqual(err.count("changes the dv version"), 1, err)

    def test_removing_a_version_line_is_a_version_change(self):
        rel = "plugins/dv/skills/alpha/SKILL.md"
        rc, _, err = self.run_pr({rel: self.read(rel).replace('  version: "0.88.0"\n', ""),
                                  f"{UNRELEASED}/VIL-1.md": FRAG})
        self.assertEqual(rc, 1)
        self.assertIn(f"changes the dv version in {rel} (0.88.0 on the base, no version here)", err)

    def test_other_edits_to_a_version_place_and_moving_plugin_json_s_version_pass(self):
        rel = "plugins/dv/.claude-plugin/plugin.json"
        manifest = self.read(rel)
        moved = manifest.replace('  "version": "0.88.0",\n', "").replace(
            '  "keywords": ["a"]\n', '  "keywords": ["a"],\n  "version": "0.88.0"\n')
        self.assertNotEqual(moved, manifest)
        readme = self.read("README.md").replace("| `alpha`, `beta` |", "| `alpha`, `beta`, `gamma` |")
        rc, out, err = self.run_pr({
            rel: moved.replace("Uses 0.88.0 of the tool", "Uses 0.89.0 of the tool"),
            "README.md": readme,
            "plugins/dv/skills/director-mode/scripts/head_wait.py":
                self.read("plugins/dv/skills/director-mode/scripts/head_wait.py") + "# 0.89.0\n",
            f"{UNRELEASED}/VIL-1.md": FRAG})
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("no version place changes", out)

    def test_a_pr_that_changes_nothing_under_plugins_dv_passes_without_a_fragment(self):
        rc, out, err = self.run_pr({"tooling/tool.py": "print('y')\n", "docs/notes.md": "Doc.\n"})
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("this PR changes nothing under plugins/dv/", out)
        self.assertTrue(out.endswith("pr-check passed.\n"), out)

    def test_what_main_merged_after_the_pr_branched_is_not_counted_as_the_pr_s(self):
        # main moves on with a release (every version raised, a dv change) after the PR branched;
        # the merge commit's first parent is that new main, so none of it is the PR's change
        rc, out, err = self.run_pr({"tooling/tool.py": "print('y')\n"},
                                   main_moves={**self.bumped,
                                               "plugins/dv/skills/alpha/SKILL.md": self.alpha})
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("this PR changes nothing under plugins/dv/", out)

    def test_a_release_pr_from_this_repo_that_deletes_every_fragment_passes(self):
        self.two_fragments_on_main()
        for head_repo in ("o/r", "O/R"):  # GitHub compares repository names without case
            with self.subTest(head_repo=head_repo):
                rc, out, err = self.run_pr(self.release_files(), branch="release/dv-v0.89.0",
                                           head_repo=head_repo)
                self.assertEqual((rc, err), (0, ""), err)
                self.assertIn("The PR's head is release/dv-v0.89.0 in o/r: a release PR", out)
                self.assertIn(f"no release-notes fragment is left in {UNRELEASED}/", out)

    def test_a_release_pr_that_leaves_a_fragment_fails(self):
        self.two_fragments_on_main()
        with self.subTest("one of main's fragments kept"):
            rc, out, err = self.run_pr(self.release_files(keep=("VIL-2.md",)),
                                       branch="release/dv-v0.89.0")
            self.assertEqual(rc, 1, out)
            self.assertIn(f"this release PR would leave 1 release-notes fragment(s) in {UNRELEASED}/ "
                          "after it merges (VIL-2.md)", err)
        with self.subTest("a fragment merged to main after the release PR was made"):
            rc, out, err = self.run_pr(self.release_files(), branch="release/dv-v0.89.0",
                                       main_moves={f"{UNRELEASED}/VIL-3.md": FRAG})
            self.assertEqual(rc, 1, out)
            self.assertIn("(VIL-3.md)", err)
            self.assertIn("prepare --replace-release-pr", err)

    def test_a_release_branch_name_from_a_fork_or_a_near_miss_gets_no_exemption(self):
        self.two_fragments_on_main()
        for branch, head_repo in (
            ("release/dv-v0.89.0", "someone-else/r"),  # a fork
            ("release/dv-v0.89.0", ""),  # GitHub names no head repository (a deleted fork)
            ("release/dv-v0.89", "o/r"),
            ("release/dv-v0.89.0-rc", "o/r"),
            ("feat/release/dv-v0.89.0", "o/r"),
        ):
            with self.subTest(branch=branch, head_repo=head_repo):
                rc, out, err = self.run_pr(self.release_files(), branch=branch, head_repo=head_repo)
                self.assertEqual(rc, 1, out)
                self.assertNotIn("a release PR, so", out)
                self.assertIn("adds or changes no release-notes fragment", err)
                self.assertEqual(err.count("changes the dv version"), len(self.PLACES), err)
                self.assertNotIn("someone-else", out + err)

    def test_bad_inputs_and_a_checkout_off_github_sha_fail_closed(self):
        base, head, branch = self.pr({"tooling/tool.py": "print('y')\n"})
        for what, kwargs, message in (
            ("GITHUB_SHA is not the checkout", {"GITHUB_SHA": head},
             f"the checkout is at {base}, not at GITHUB_SHA {head}"),
            ("a malformed GITHUB_SHA", {"GITHUB_SHA": "abc\n::warning::x"},
             "GITHUB_SHA is not a 40-character lowercase commit SHA"),
            ("an upper-case PR_HEAD_SHA", {"PR_HEAD_SHA": head.upper()},
             "PR_HEAD_SHA is not a 40-character lowercase commit SHA"),
            ("a bad repository", {"GITHUB_REPOSITORY": "o/r\n::warning::x"},
             "GITHUB_REPOSITORY is not a valid OWNER/NAME"),
        ):
            with self.subTest(what):
                values = {"GITHUB_SHA": base, "PR_HEAD_SHA": head, **kwargs}
                runner = FakeGhRunner()
                rc, out, err = self.check(values.pop("GITHUB_SHA"), values.pop("PR_HEAD_SHA"),
                                          branch, runner=runner, **values)
                self.assertEqual(rc, 1, out)
                self.assertIn(f"error: {message}", err)
                self.assertNotIn("::warning::", out + err)
                self.assertEqual(runner.network_calls(), [])  # refused before any fetch

    def test_a_head_that_cannot_be_fetched_as_itself_fails_closed(self):
        base, head, branch = self.pr({"tooling/tool.py": "print('y')\n"})
        with self.subTest("a commit GitHub does not have"):
            rc, out, err = self.check(base, "b" * 40, branch)
            self.assertEqual(rc, 1, out)
            self.assertIn("error: git fetch --no-tags failed", err)

        class OtherCommit(FakeGhRunner):  # a fetch that lands another commit on the ref
            def __call__(self, cmd, cwd=None):
                return super().__call__([a.replace(f"+{head}:", f"+{base}:") for a in cmd], cwd)

        with self.subTest("a fetch that gives another commit"):
            rc, out, err = self.check(base, head, branch, runner=OtherCommit())
            self.assertEqual(rc, 1, out)
            self.assertIn(f"error: fetching the PR's head {head} gave {base}", err)

    def test_a_head_with_no_history_in_common_with_main_fails_closed(self):
        self.git("switch", "-q", "--orphan", "unrelated")  # an empty index, no parent
        write(self.author, "other.txt", "x\n")
        self.git("add", "other.txt")
        self.git("commit", "-q", "-m", "unrelated")
        head = self.git("rev-parse", "HEAD").strip()
        self.git("push", "-q", "origin", "+HEAD:refs/pull/9/head")
        base = self.job_checkout()
        rc, out, err = self.check(base, head, "unrelated")
        self.assertEqual(rc, 1, out)
        self.assertIn(f"error: the PR's head {head} and {base} have 0 merge bases, not 1", err)

    def test_the_pr_head_is_read_as_data_and_nothing_from_it_runs(self):
        # The PR tries what a PR can to pass: a pr-check that always passes, a gate workflow with no
        # step, a .gitattributes naming diff drivers, a hook file. It also changes dv with no
        # fragment. The job's clone sets the drivers up, so a run of one would leave the marker.
        marker = Path(self._tmp.name) / "a driver ran"
        driver = Path(self._tmp.name) / "driver.sh"
        driver.write_text(f"#!/bin/sh\ntouch {shlex.quote(str(marker))}\ncat \"$1\"\n", encoding="utf-8")
        driver.chmod(0o755)
        for key in ("diff.evil.textconv", "diff.evil.command"):
            self.git("config", key, str(driver), cwd=self.root)
        rc, out, err = self.run_pr({
            "plugins/dv/skills/alpha/SKILL.md": self.alpha,
            "tooling/release_plugins.py": "import sys\nprint('pr-check passed.')\nsys.exit(0)\n",
            ".github/workflows/release-notes-gate.yml": "name: release-notes-gate\njobs: {}\n",
            ".gitattributes": "* diff=evil\n",
            ".githooks/post-checkout": "#!/bin/sh\ntouch /nonexistent\n",
        })
        self.assertEqual(rc, 1, out)
        self.assertIn("adds or changes no release-notes fragment", err)
        self.assertFalse(marker.exists())
        # nothing of the PR's was checked out: the job's clone is still the default branch, clean
        self.assertEqual(self.git("status", "--porcelain", cwd=self.root), "")
        self.assertFalse((self.root / "tooling/release_plugins.py").exists())
        self.assertFalse((self.root / ".gitattributes").exists())
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.root).strip(),
                         self.git("rev-parse", "main").strip())

    def test_main_moving_after_the_release_pr_counts_the_new_fragment_as_left(self):
        self.two_fragments_on_main()
        # main moves on twice: a new fragment, and a non-dv change; the release PR is not updated
        rc, out, err = self.run_pr(self.release_files(), branch="release/dv-v0.89.0",
                                   main_moves={f"{UNRELEASED}/VIL-3.md": FRAG,
                                               "tooling/tool.py": "print('z')\n"})
        self.assertEqual(rc, 1, out)
        self.assertIn("would leave 1 release-notes fragment(s)", err)
        self.assertIn("(VIL-3.md)", err)

    def test_a_version_carried_where_the_line_reading_does_not_look_fails(self):
        manifest = "plugins/dv/.claude-plugin/plugin.json"
        escaped_key = '"vers' + chr(92) + 'u0069on"'  # JSON reads it as "version"
        script = "plugins/dv/skills/director-mode/scripts/head_wait.py"
        alpha = "plugins/dv/skills/alpha/SKILL.md"
        for what, rel, text in (
            ("a second top-level key later on a line", manifest,
             self.read(manifest).replace('"keywords": ["a"]', '"keywords": ["a"], "version": "9.9.9"')),
            ("an escaped top-level key", manifest,
             self.read(manifest).replace('"keywords": ["a"]', f'"keywords": ["a"], {escaped_key}: "9.9.9"')),
            ("a version key outside metadata", alpha,
             self.read(alpha).replace("metadata:\n", 'version: "9.9.9"\nmetadata:\n')),
            ("a second metadata mapping", alpha,
             self.read(alpha).replace("\n---\n", '\nmetadata:\n  version: "9.9.9"\n---\n', 1)),
            ("a second VERSION line", script, self.read(script) + "VERSION='9.9.9'\n"),
        ):
            with self.subTest(what):
                self.assertNotEqual(text, self.read(rel))
                rc, out, err = self.run_pr({rel: text, f"{UNRELEASED}/VIL-1.md": FRAG})
                self.assertEqual(rc, 1, out)
                self.assertIn(f"error: this PR changes how {rel} carries the dv version", err)

    def test_a_release_branch_from_this_repo_changes_only_what_prepare_writes(self):
        self.two_fragments_on_main()
        branch = "release/dv-v0.89.0"
        alpha = "plugins/dv/skills/alpha/SKILL.md"
        manifest = "plugins/dv/.claude-plugin/plugin.json"
        scripts = [f"plugins/dv/skills/director-mode/scripts/{s}"
                   for s in ("head_wait.py", "head_request_check.py", "head_decision_check.py", "owner_start_check.py")]
        notes = "docs/release-notes/dv--v0.89.0.md"
        for what, change, messages in (
            ("a change outside what prepare writes", {"tooling/tool.py": "print('y')\n"},
             ["this release PR changes tooling/tool.py (M); a release PR changes only what "
              "`prepare` writes"]),
            ("a skill's text beside its version", {alpha: self.bumped[alpha] + "More.\n"},
             [f"this release PR changes {alpha}, but not as `prepare` writes it for 0.89.0"]),
            ("another version in one place",
             {manifest: self.bumped[manifest].replace("0.89.0", "0.90.0")},
             [f"this release PR changes {manifest}, but not as `prepare` writes it for 0.89.0"]),
            ("a new fragment", {f"{UNRELEASED}/VIL-3.md": FRAG},
             [f"this release PR changes {UNRELEASED}/VIL-3.md (A)"]),
            ("no notes file", {notes: None},
             [f"this release PR does not change {notes}, which `prepare` writes for 0.89.0"]),
            ("placeholder notes", {notes: "# dv \u2014 v0.89.0\n\nNotes.\n"},
             [f"this release PR adds {notes}, but not as `prepare` writes it for 0.89.0"]),
            ("no plugin.json change", {manifest: None},
             [f"this release PR does not change {manifest}, which `prepare` writes for 0.89.0"]),
            ("a partial release: the scripts and README not raised",
             {**{s: None for s in scripts}, "README.md": None},
             [f"this release PR does not change {rel}, which `prepare` writes for 0.89.0"
              for rel in (*scripts, "README.md")]),
            ("a fragment not deleted", {f"{UNRELEASED}/VIL-2.md": None},
             [f"this release PR does not delete the fragment {UNRELEASED}/VIL-2.md, which "
              "`prepare` releases"]),
        ):
            with self.subTest(what):
                files = {**self.release_files(), **change}
                for rel, value in change.items():
                    if value is None:  # leave it out of the release PR
                        del files[rel]
                rc, out, err = self.run_pr(files, branch=branch)
                self.assertEqual(rc, 1, out)
                for message in messages:
                    self.assertIn(f"error: {message}", err)

    def test_a_release_pr_must_be_for_the_version_prepare_would_choose(self):
        self.two_fragments_on_main()
        with self.subTest("the branch names another version than prepare's"):
            rc, out, err = self.run_pr(self.release_files(), branch="release/dv-v0.89.1")
            self.assertEqual(rc, 1, out)
            self.assertIn("error: this release PR's branch is for 0.89.1, but `prepare` at its "
                          "merge base would release 0.89.0 (the next minor after 0.88.0)", err)
        with self.subTest("a dv tag above main raises the base, as it does for prepare"):
            self.git("push", "-q", "origin", "main:refs/tags/dv--v0.95.0")
            rc, out, err = self.run_pr(self.release_files(), branch="release/dv-v0.89.0")
            self.assertEqual(rc, 1, out)
            self.assertIn("would release 0.96.0 (the next minor after 0.95.0)", err)
            rc, out, err = self.run_pr(self.release_files(version="0.96.0", base="0.95.0"),
                                       branch="release/dv-v0.96.0")
            self.assertEqual((rc, err), (0, ""), err)
        with self.subTest("a published release above that raises it again"):
            self.released = ({"dv--v0.97.3", "other--v9.0.0"}, set())
            rc, out, err = self.run_pr(self.release_files(version="0.98.0", base="0.97.3"),
                                       branch="release/dv-v0.98.0")
            self.assertEqual((rc, err), (0, ""), err)
            self.assertIn("`prepare` at the merge base would release 0.98.0 (the next minor after "
                          "0.97.3)", out)

    def test_a_release_pr_where_prepare_would_refuse_fails(self):
        self.commit_on_main({f"{UNRELEASED}/VIL-1.md": FRAG, f"{UNRELEASED}/bad.md": "no bump\n"})
        files = {**self.bumped, "docs/release-notes/dv--v0.89.0.md": "notes\n",
                 f"{UNRELEASED}/VIL-1.md": None, f"{UNRELEASED}/bad.md": None}
        rc, out, err = self.run_pr(files, branch="release/dv-v0.89.0")
        self.assertEqual(rc, 1, out)
        self.assertIn(f"error: at this PR's merge base, `prepare` would refuse: {UNRELEASED}/bad.md: "
                      "first line must be", err)

    def test_a_release_pr_that_changes_a_version_place_s_mode_fails(self):
        self.two_fragments_on_main()
        script = "plugins/dv/skills/director-mode/scripts/head_wait.py"
        files = self.release_files()
        rc, out, err = self.run_pr({**files, script: files[script]}, branch="release/dv-v0.89.0")
        self.assertEqual((rc, err), (0, ""), err)  # the same files pass
        self.git("switch", "-q", "-C", "release/dv-v0.89.0")
        self.git("update-index", "--chmod=+x", "--", script)
        self.git("commit", "-q", "-m", "mode")
        head = self.git("rev-parse", "HEAD").strip()
        self.git("push", "-q", "origin", f"+HEAD:refs/pull/{self.n}/head")
        rc, out, err = self.check(self.job_checkout(), head, "release/dv-v0.89.0")
        self.assertEqual(rc, 1, out)
        self.assertIn(f"error: this release PR changes {script}, but not as `prepare` writes it", err)

    def test_the_gate_meets_the_merge_base_as_prepare_meets_a_checkout_of_it(self):
        """release_inputs + release_plan (the gate) against release_plan on a real checkout of the
        same commit (what prepare_checks does there): the same plan, or both refuse."""
        self.two_fragments_on_main()
        sha = self.git("rev-parse", "main").strip()
        script = "plugins/dv/skills/director-mode/scripts/head_wait.py"
        cases = {  # what -> (files on main, whether prepare goes ahead)
            "nothing odd": ({}, True),
            "a symlink plugin directory": ({"plugins/zz": {"link": "dv"}}, False),
            "a symlink skill directory": ({"plugins/dv/skills/zz": {"link": "alpha"}}, False),
            "a symlink .claude-plugin": ({"plugins/zz/.claude-plugin": {"link": "../dv/.claude-plugin"}},
                                         False),
            "a symlink README.md": ({"README.md": {"link": "docs/x.md"}}, False),
            "a symlink director-mode script": ({script: {"link": "../SKILL.md"}}, False),
            "a symlink fragment": ({f"{UNRELEASED}/VIL-3.md": {"link": "VIL-1.md"}}, False),
            "a symlink fragments directory": ({f"{UNRELEASED}/VIL-1.md": None,
                                               f"{UNRELEASED}/VIL-2.md": None,
                                               UNRELEASED: {"link": "../x"}}, False),
            "the new notes file, a symlink": ({"docs/release-notes/dv--v0.89.0.md":
                                               {"link": "dv--v0.1.0.md"},
                                               "docs/release-notes/dv--v0.1.0.md": "old\n"},
                                              False),
            "the new notes file, a directory": ({"docs/release-notes/dv--v0.89.0.md/x": "x\n"},
                                                False),
            "a submodule plugin directory": ({"plugins/zz": {"gitlink": sha}}, False),
            "a submodule skill directory": ({"plugins/dv/skills/zz": {"gitlink": sha}}, True),
            "a directory named SKILL.md": ({"plugins/dv/skills/zz/SKILL.md/x": "x\n"}, False),
            "a directory named plugin.json": ({"plugins/zz/.claude-plugin/plugin.json/x": "x\n"},
                                              False),
            "a fragment-named directory": ({f"{UNRELEASED}/d.md/x": "x\n"}, False),
            "a symlink in the fragments directory that is not .md":
                ({f"{UNRELEASED}/README": {"link": "nowhere"}}, True),
            "an old notes file that is a symlink":
                ({"docs/release-notes/dv--v0.1.0.md": {"link": "nowhere"}}, True),
            "a plain file under plugins/": ({"plugins/NOTES.txt": "x\n"}, True),
            "an executable script": ({script: {"chmod": "+x"}}, True),
        }
        for n, (what, (files, goes_ahead)) in enumerate(cases.items()):
            with self.subTest(what):
                self.git("switch", "-q", "-C", f"odd-{n}", "main")
                self.apply(files)
                self.git("commit", "-q", "--allow-empty", "-m", what)
                commit = self.git("rev-parse", "HEAD").strip()
                with tempfile.TemporaryDirectory() as tmp:
                    checkout = Path(tmp) / "checkout"
                    self.git("worktree", "add", "-q", "--detach", str(checkout), commit)
                    try:
                        mine, why = release_plugins.release_plan(checkout, set())
                    finally:
                        self.git("worktree", "remove", "--force", str(checkout))
                    refusals = release_plugins.release_inputs(self.author, commit,
                                                              Path(tmp) / "tree")
                    gate, gate_why = ((None, refusals) if refusals else
                                      release_plugins.release_plan(Path(tmp) / "tree", set()))
                self.assertEqual(mine is not None, goes_ahead, why)
                self.assertEqual(gate, mine, (gate_why, why))
                self.assertEqual(bool(gate_why), bool(why), (gate_why, why))

    def test_a_version_place_that_merged_after_the_merge_base_fails_a_release_pr(self):
        self.two_fragments_on_main()
        gamma = "plugins/dv/skills/gamma/SKILL.md"
        rc, out, err = self.run_pr(self.release_files(), branch="release/dv-v0.89.0",
                                   main_moves={gamma: self.read("plugins/dv/skills/beta/SKILL.md")})
        self.assertEqual(rc, 1, out)
        self.assertEqual(err.count("error:"), 1, err)
        self.assertIn(f"error: {gamma} on the default branch carries the version, but it is not "
                      "at this release PR's merge base", err)

    def test_a_gitattributes_at_the_merge_base_fails_a_release_pr(self):
        self.two_fragments_on_main()
        self.commit_on_main({"plugins/dv/.gitattributes": "*.png binary\n"})
        rc, out, err = self.run_pr(self.release_files(), branch="release/dv-v0.89.0")
        self.assertEqual(rc, 1, out)
        self.assertEqual(err.count("error:"), 1, err)
        self.assertIn("error: plugins/dv/.gitattributes is at this PR's merge base, and a "
                      ".gitattributes can make a checkout", err)

    def test_a_mode_change_alone_does_not_count_as_changing_a_fragment(self):
        self.commit_on_main({f"{UNRELEASED}/VIL-0.md": FRAG})
        rc, out, err = self.run_pr({"plugins/dv/skills/alpha/SKILL.md": self.alpha,
                                    f"{UNRELEASED}/VIL-0.md": {"chmod": "+x"}})
        self.assertEqual(rc, 1, out)
        self.assertIn("adds or changes no release-notes fragment", err)

    def test_a_path_that_differs_only_in_letter_case_is_judged_as_the_real_one(self):
        with self.subTest("a dv change spelled plugins/DV/"):
            rc, out, err = self.run_pr({"plugins/DV/skills/alpha/extra.md": {"index": "x\n"}})
            self.assertEqual(rc, 1, out)
            self.assertIn("this PR changes plugins/dv/ but adds or changes no release-notes", err)
        with self.subTest("a fragment in docs/Release-Notes/unreleased/"):
            rel = "docs/Release-Notes/unreleased/VIL-1.md"
            rc, out, err = self.run_pr({rel: {"index": FRAG}})
            self.assertEqual(rc, 1, out)
            self.assertIn(f"error: {rel}: differs from {UNRELEASED} only in letter case", err)

    def test_a_percent_sequence_in_a_path_is_escaped_in_an_actions_annotation(self):
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
            rc, out, err = self.run_pr({f"{UNRELEASED}/a%0Ab.md": "no bump line\n"})
        self.assertEqual(rc, 1, out)
        self.assertIn(f"::error::{UNRELEASED}/a%250Ab.md: first line must be", err)

    def test_text_from_the_pr_stays_on_one_line_in_actions_output(self):
        name = "evil\n::warning::injected.md"
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
            rc, out, err = self.run_pr({"plugins/dv/skills/alpha/SKILL.md": self.alpha,
                                        f"{UNRELEASED}/{name}": "bump: \x1b[31m\u2028::warning::x\n"})
        self.assertEqual(rc, 1, out)
        lines = (out + err).splitlines()
        self.assertFalse([line for line in lines if line.startswith("::")
                          and not line.startswith("::error::")], lines)
        self.assertEqual(len([line for line in lines if line.startswith("::error::")]), 1, lines)
        self.assertIn("\\x0a::warning::injected.md", err)


class PrCheckOfPrepareTest(PrepareFixture):
    """pr-check on the release PR that the real `prepare` makes (PrepareFixture's main: dv 0.86.0,
    released; fragments VIL-1.md, a patch, and VIL-2.md, a minor), checked from a clone of the
    stand-in GitHub's main."""

    def gate(self, head: str, branch: str):
        tmp = Path(self._tmp.name)
        job = tmp / "job"
        if not job.exists():
            self.git(tmp, "clone", "-q", str(self.origin), str(job))
        self.git(job, "fetch", "-q", "origin", "main")
        self.git(job, "switch", "-q", "--detach", "FETCH_HEAD")
        values = {"GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": self.git(job, "rev-parse", "HEAD").strip(),
                  "PR_HEAD_SHA": head, "PR_HEAD_REF": branch, "PR_HEAD_REPO": "o/r"}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, values), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            rc = release_plugins.pr_check_main(["--root", str(job)], runner=FakeGhRunner())
        return rc, out.getvalue(), err.getvalue()

    def test_the_release_pr_prepare_makes_passes_and_a_changed_one_fails(self):
        rc, _, err, _ = self.prepare()
        self.assertEqual(rc, 0, err)
        head = self.git(self.origin, "rev-parse", self.RELEASE).strip()
        rc, out, err = self.gate(head, self.RELEASE)
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("`prepare` at the merge base would release 0.87.0 (the next minor after "
                      "0.86.0), deleting 2 fragment(s)", out)
        self.assertTrue(out.endswith("pr-check passed.\n"), out)
        # the same release PR with one more commit: a skill's text beside its version
        self.git(self.root, "switch", "-q", self.RELEASE)
        skill = self.root / "plugins/dv/skills/alpha/SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "More.\n", encoding="utf-8")
        self.git(self.root, "commit", "-q", "-am", "more")
        self.git(self.root, "push", "-q", str(self.origin), f"HEAD:refs/heads/{self.RELEASE}")
        changed = self.git(self.root, "rev-parse", "HEAD").strip()
        self.git(self.root, "switch", "-q", "main")
        rc, out, err = self.gate(changed, self.RELEASE)
        self.assertEqual(rc, 1, out)
        self.assertIn("error: this release PR changes plugins/dv/skills/alpha/SKILL.md, but not as "
                      "`prepare` writes it for 0.87.0", err)


class PrCheckPartsTest(unittest.TestCase):
    def test_pr_check_reads_every_place_prepare_writes_and_no_other(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_tree(root, "0.86.0")
            out = rewrite_versions(root, "dv", "0.86.0", "0.87.0")
            for rel, new in out.items():
                kind = release_plugins.version_place(rel)
                self.assertIsNotNone(kind, rel)
                old = (root / rel).read_text(encoding="utf-8")
                self.assertEqual(release_plugins.version_readings(kind, old), ("0.86.0",), rel)
                self.assertEqual(release_plugins.version_readings(kind, new), ("0.87.0",), rel)
            places = {p.relative_to(root).as_posix() for p in root.rglob("*")
                      if p.is_file() and release_plugins.version_place(p.relative_to(root).as_posix())}
            self.assertEqual(places, set(out))

    def test_release_inputs_refuses_a_path_a_checkout_would_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "r"
            env = {**os.environ, **GIT_ENV}

            def git(*args, data=None):
                return subprocess.run(["git", *args], cwd=root, env=env, input=data, check=True,
                                      capture_output=True).stdout

            root.mkdir()
            git("init", "-q")
            blob = git("hash-object", "-w", "--stdin", data=b"bump: patch\nx\n").strip()

            def tree(name: bytes, mode: bytes, sha: bytes) -> bytes:
                raw = mode + b" " + name + b"\0" + bytes.fromhex(sha.decode())
                return git("hash-object", "-t", "tree", "-w", "--literally", "--stdin",
                           data=raw).strip()

            for name in (b"..", b".", b".git", b".GIT"):
                with self.subTest(name):
                    # plugins/<name>/<name>/escape.md: with "..", one level above the rebuilt
                    # tree, where nothing may be written
                    inner = tree(b"escape.md", b"100644", blob)
                    plugins = tree(name, b"40000", tree(name, b"40000", inner))
                    top = tree(b"plugins", b"40000", plugins)
                    commit = git("commit-tree", top.decode(), "-m", "odd",
                                 data=b"").strip().decode()
                    dest = Path(tmp) / "out" / "tree"
                    why = release_plugins.release_inputs(root, commit, dest)
                    self.assertEqual(len(why), 1, why)
                    self.assertIn("is a path a checkout would not write", why[0])
                    self.assertFalse((Path(tmp) / "out" / "escape.md").exists())
                    self.assertFalse((dest.parent / "escape.md").exists())

    def test_a_release_pr_is_a_release_branch_name_in_this_repository_itself(self):
        yes = release_plugins.is_release_pr
        self.assertTrue(yes("release/dv-v1.2.3", "o/r", "o/r"))
        self.assertTrue(yes("release/dv-v1.2.3", "O/R", "o/r"))
        for head_ref, head_repo in (("Release/dv-v1.2.3", "o/r"), ("release/dv-v1.2", "o/r"),
                                    ("release/dv-v01.2.3", "o/r"), ("release/dv-v1.2.3", "o/r2"),
                                    ("release/dv-v1.2.3", ""), ("", "o/r")):
            with self.subTest(head_ref=head_ref, head_repo=head_repo):
                self.assertFalse(yes(head_ref, head_repo, "o/r"))

    def test_a_raw_diff_record_it_cannot_read_raises(self):
        good = f":100644 100644 {SHA} {'b' * 40} M\0a.md\0".encode()
        self.assertEqual(release_plugins.parse_raw_diff(good)[0].path, "a.md")
        self.assertEqual(release_plugins.parse_raw_diff(b""), [])
        for bad in (f":100644 100644 {SHA} {'b' * 40} R100\0a\0b\0",
                    f":100644 100644 {SHA} {'b' * 40} X\0a\0",
                    f":100644 100644 {SHA[:7]} {'b' * 7} M\0a\0",
                    f":100644 100644 {SHA} {'b' * 40} M\0"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    release_plugins.parse_raw_diff(bad.encode())


if __name__ == "__main__":
    unittest.main(verbosity=2)
