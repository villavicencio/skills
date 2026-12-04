#!/usr/bin/env python3
"""Unit tests for tooling/release_plugins.py's decision logic (VIL-809).

Stdlib only, no network: GitHub state is passed in as sets.

    python3 tooling/test_release_plugins.py
"""

from __future__ import annotations

import contextlib
import io
import json
import os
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
    base_version,
    create_command,
    dispatch_command,
    largest_bump,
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
    for script in ("head_wait.py", "head_request_check.py", "owner_start_check.py"):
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


GIT_ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
}


class GithubRepoOfTest(unittest.TestCase):
    def test_https_and_ssh_forms_with_or_without_dot_git(self):
        for url in ("https://github.com/o/r", "https://github.com/o/r.git", "https://github.com/o/r/",
                    "https://tok@github.com/o/r.git", "git@github.com:o/r", "git@github.com:o/r.git",
                    "ssh://git@github.com/o/r.git", " https://github.com/o/r.git\n"):
            with self.subTest(url=url):
                self.assertEqual(release_plugins.github_repo_of(url), "o/r")

    def test_other_hosts_paths_and_odd_urls_do_not_resolve(self):
        for url in ("https://gitlab.com/o/r.git", "https://github.com/o", "https://github.com/o/r/x",
                    "/local/path.git", "file:///x/o/r.git", "https://github.com.evil.com/o/r", ""):
            with self.subTest(url=url):
                self.assertIsNone(release_plugins.github_repo_of(url))

    def test_dots_and_dashes_in_names_survive(self):
        self.assertEqual(release_plugins.github_repo_of("git@github.com:my-org/a.b-c.git"), "my-org/a.b-c")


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
                link(rel, target)
                problems = release_plugins.input_symlink_problems(self.root)
                self.assertTrue(any(rel in p for p in problems), problems)
                (self.root / rel).unlink()
                (self.root / rel).write_bytes(saved)

    def test_a_symlinked_directory_is_refused_and_not_listed_through(self):
        import shutil
        for rel in ("plugins/dv/skills/alpha", "plugins/dv/skills", "plugins", "docs/release-notes"):
            with self.subTest(rel=rel):
                backup = Path(self._tmp.name) / "backup"
                shutil.rmtree(backup, ignore_errors=True)
                shutil.move(self.root / rel, backup)
                (self.root / rel).symlink_to(backup)
                problems = release_plugins.input_symlink_problems(self.root)
                self.assertTrue(problems, rel)
                self.assertTrue(any(f"{rel.split('/')[-1]} is a symlink" in p for p in problems), problems)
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


class OpenReleasePrsTest(unittest.TestCase):
    def test_every_page_is_read_and_only_release_branches_are_kept(self):
        lines = "\n".join(json.dumps(x) for x in [
            {"number": 3, "head": "feat/x"},
            {"number": 4, "head": "release/dv-v0.87.0"},
            {"number": 1200, "head": "release/dv-v1.0.0"},  # beyond the first 1000 PRs
            {"number": 5, "head": "release/other-v1.0.0"},
        ])
        with mock.patch.object(release_plugins, "run", return_value=lines + "\n") as run:
            self.assertEqual(release_plugins.open_release_prs("o/r"),
                             [(4, "release/dv-v0.87.0"), (1200, "release/dv-v1.0.0")])
        self.assertIn("--paginate", run.call_args[0][0])


class FakeGhRunner:
    """Runs git for real and answers `gh pr create`; records every command."""

    def __init__(self):
        self.calls: list[list[str]] = []
        # what `git remote get-url origin` says; the real origin is a local bare repo
        self.origin_url = "https://github.com/o/r.git"
        self.push_url = None  # None: same as origin_url

    def __call__(self, cmd, cwd=None):
        self.calls.append(list(cmd))
        if cmd[:3] == ["git", "remote", "get-url"]:
            return ((self.push_url or self.origin_url) if "--push" in cmd else self.origin_url) + "\n"
        if cmd[0] == "gh":
            if cmd[1:3] == ["pr", "create"]:
                return "https://github.com/o/r/pull/1\n"
            raise AssertionError(f"unexpected gh call {cmd}")
        return release_plugins.run(cmd, cwd=cwd)

    def pushed_or_opened(self) -> bool:
        return any(c[:2] == ["git", "push"] or c[:3] == ["gh", "pr", "create"] for c in self.calls)


class PrepareTest(unittest.TestCase):
    """prepare against a real temporary git repo, a bare origin and a fake gh."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = mock.patch.dict(os.environ, GIT_ENV)
        env.start()
        self.addCleanup(env.stop)
        tmp = Path(self._tmp.name)
        self.origin = tmp / "origin.git"
        self.root = tmp / "work"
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
        self.open_prs: list[tuple[int, str]] = []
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

    def prepare(self, *extra, origin_url=None):
        runner = FakeGhRunner()
        if origin_url:
            runner.origin_url = origin_url
        err = io.StringIO()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = prepare_main(["--repo", "o/r", "--root", str(self.root), *extra], runner=runner)
        return rc, out.getvalue(), err.getvalue(), runner

    def state(self) -> tuple:
        files = {p.relative_to(self.root).as_posix(): p.read_bytes()
                 for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}
        return (self.git(self.root, "branch", "--list"), self.git(self.root, "rev-parse", "HEAD"),
                self.git(self.root, "status", "--porcelain"), files,
                self.git(self.origin, "branch", "--list"))

    def test_real_run_branches_rewrites_commits_pushes_and_opens_the_pr(self):
        rc, out, err, runner = self.prepare()
        self.assertEqual((rc, err), (0, ""), err)
        self.assertEqual(out.strip(), "https://github.com/o/r/pull/1")
        self.assertEqual(self.git(self.root, "branch", "--show-current").strip(), "release/dv-v0.87.0")
        self.assertIn("release/dv-v0.87.0", self.git(self.origin, "branch", "--list"))
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")
        # one commit on top of main; the diff is exactly the version places, the notes, the fragments
        changed = dict(line.split("\t")[::-1] for line in
                       self.git(self.root, "diff", "--no-renames", "--name-status", "main..HEAD").splitlines())
        self.assertEqual(changed["docs/release-notes/dv--v0.87.0.md"], "A")
        self.assertEqual(changed["docs/release-notes/unreleased/VIL-1.md"], "D")
        self.assertEqual(changed["docs/release-notes/unreleased/VIL-2.md"], "D")
        self.assertEqual(len(changed), 8 + 3)  # 8 version places (fixture), notes, 2 fragments
        self.assertEqual(self.git(self.root, "rev-list", "--count", "main..HEAD").strip(), "1")
        notes = (self.root / "docs/release-notes/dv--v0.87.0.md").read_text(encoding="utf-8")
        self.assertIn("Fix one thing.", notes)
        self.assertIn("Add another.", notes)
        self.assertEqual(release_plugins.read_plugins(self.root)[0].version, "0.87.0")
        [pr] = [c for c in runner.calls if c[:3] == ["gh", "pr", "create"]]
        self.assertEqual(pr[pr.index("--head") + 1], "release/dv-v0.87.0")
        self.assertEqual(pr[pr.index("--base") + 1], "main")
        self.assertEqual(pr[pr.index("--title") + 1], "Release dv v0.87.0")
        self.assertIn("VIL-1.md", pr[pr.index("--body") + 1])

    def test_a_release_higher_than_main_raises_the_base(self):
        self.released = ({"dv--v0.88.2"}, {"dv--v0.89.0"})  # a published one and a draft
        rc, *_ = self.prepare()
        self.assertEqual(rc, 0)
        self.assertEqual(release_plugins.read_plugins(self.root)[0].version, "0.90.0")

    def test_dry_run_prints_the_version_and_files_and_writes_nothing(self):
        before = self.state()
        rc, out, err, runner = self.prepare("--dry-run")
        self.assertEqual((rc, err), (0, ""), err)
        self.assertIn("-> 0.87.0", out)
        self.assertIn("release/dv-v0.87.0", out)
        self.assertIn("Would change 11 files", out)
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
        self.open_prs = [(41, "release/dv-v0.86.1")]
        for extra in ((), ("--dry-run",)):
            before = self.state()
            rc, out, err, runner = self.prepare(*extra)
            self.assertEqual(rc, 1)
            self.assertIn("release PR is already open: #41 from release/dv-v0.86.1", err)
            self.assertEqual(self.state(), before)
            self.assertFalse(runner.pushed_or_opened())
            self.assertFalse([c for c in runner.calls if c[:2] in (["git", "switch"], ["git", "commit"])])

    def test_both_refusals_are_listed_together(self):
        for p in (self.root / "docs/release-notes/unreleased").glob("*.md"):
            p.unlink()
        self.open_prs = [(41, "release/dv-v0.86.1")]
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
        self.assertIn("is not origin's main", err)
        self.assertFalse(runner.pushed_or_opened())

    def test_a_branch_name_already_taken_refuses(self):
        self.git(self.root, "branch", "release/dv-v0.87.0")
        before = self.state()
        rc, _, err, runner = self.prepare()
        self.assertEqual(rc, 1)
        self.assertIn("local branch release/dv-v0.87.0 already exists", err)
        self.assertEqual(self.state(), before)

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
        status = self.git(self.root, "diff", "-M", "--name-status", "main..HEAD")
        self.assertRegex(status, r"(?m)^R\d+\tdocs/release-notes/unreleased/VIL-7\.md\tdocs/release-notes/dv--v0\.86\.1\.md$")
        changed = self.git(self.root, "diff", "--no-renames", "--name-status", "main..HEAD")
        self.assertIn("D\tdocs/release-notes/unreleased/VIL-7.md", changed)
        self.assertIn("A\tdocs/release-notes/dv--v0.86.1.md", changed)

    def test_origin_that_is_not_the_repo_refuses_before_any_write(self):
        for url in ("git@github.com:other/r.git", "https://github.com/o/other", "/some/local/bare.git",
                    "https://gitlab.com/o/r.git"):
            with self.subTest(origin=url):
                before = self.state()
                rc, _, err, runner = self.prepare(origin_url=url)
                self.assertEqual(rc, 1)
                self.assertIn("must be the same repository", err)
                self.assertEqual(self.state(), before)
                self.assertFalse(runner.pushed_or_opened())
                self.assertFalse([c for c in runner.calls if c[:2] in (["git", "switch"], ["git", "commit"])])
        # a dry run only notes it
        rc, out, _, _ = self.prepare("--dry-run", origin_url="git@github.com:other/r.git")
        self.assertEqual(rc, 0)
        self.assertIn("note: a real run would refuse: origin is", out)

    def test_a_push_url_that_is_not_the_repo_refuses_even_when_the_fetch_url_is(self):
        runner = FakeGhRunner()
        runner.push_url = "git@github.com:other/r.git"
        problem = release_plugins.origin_problem(self.root, "o/r", runner)
        self.assertIn("origin (push) is", problem)
        self.assertIsNone(release_plugins.origin_problem(self.root, "o/r", FakeGhRunner()))

    def test_origin_given_in_another_url_form_or_case_is_accepted(self):
        rc, _, err, _ = self.prepare(origin_url="git@github.com:O/R.git")
        self.assertEqual((rc, err), (0, ""), err)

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
        self.assertIn("pushed release/dv-v0.87.0 but did not open the PR", msg)
        self.assertIn("gh pr create --repo o/r --base main --head release/dv-v0.87.0 --fill", msg)
        self.assertNotIn("branch -D", msg)
        # --fill rebuilds the PR from the commit, so the commit message holds the planned body
        body = self.git(self.root, "log", "-1", "--format=%B")
        self.assertTrue(body.startswith("Release dv v0.87.0\n\n"))
        self.assertIn("`VIL-1.md` (patch)", body)
        self.assertIn("Merging it publishes the release", body)
        self.assertNotIn("Fix one thing", msg)  # the PR body is not dumped into the error

    def test_old_invocation_is_not_routed_to_prepare(self):
        with mock.patch.object(release_plugins, "prepare_main") as pm, \
                mock.patch.object(release_plugins, "detect_repo", side_effect=ReleaseError(["stop"])), \
                contextlib.redirect_stderr(io.StringIO()):
            release_plugins.main(["--dry-run", "--root", str(self.root)])
            pm.assert_not_called()
            release_plugins.main(["prepare", "--dry-run"])
            pm.assert_called_once_with(["--dry-run"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
