#!/usr/bin/env python3
"""Unit tests for tooling/check_trigger_fixtures.py; stdlib only, no network.

    python3 tooling/evals/test_trigger_fixture_coverage.py
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tooling" / "check_trigger_fixtures.py"
failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    if not condition:
        failures.append(name + (f"\n     {detail}" if detail else ""))


def run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(root)],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )


def add_skill(root: Path, plugin: str, skill: str, fixture: bool = True) -> Path:
    skill_dir = root / "plugins" / plugin / "skills" / skill
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: test\n---\n", encoding="utf-8")
    if fixture:
        (skill_dir / "evals").mkdir()
        (skill_dir / "evals" / "triggers.json").write_text("{}\n", encoding="utf-8")
    return skill_dir


with tempfile.TemporaryDirectory(prefix="trigger-fixture-empty-") as tmp:
    result = run(Path(tmp))
    check("empty plugin tree passes", result.returncode == 0, result.stdout + result.stderr)
    check("empty tree is explicit", "no trigger fixtures to check" in result.stdout, result.stdout)

with tempfile.TemporaryDirectory(prefix="trigger-fixture-tree-") as tmp:
    root = Path(tmp)
    add_skill(root, "dv", "covered")
    missing = add_skill(root, "dv", "missing", fixture=False)
    add_skill(root, "other", "also-covered")
    (root / "plugins" / "dv" / "skills" / "not-a-directory").write_text("ignored\n")

    result = run(root)
    check("missing fixture fails", result.returncode == 1, result.stdout + result.stderr)
    check("failure names the skill", "skill 'missing'" in result.stdout, result.stdout)
    check("failure names the fixture path",
          "plugins/dv/skills/missing/evals/triggers.json" in result.stdout, result.stdout)
    check("covered skills are not errors", "skill 'covered'" not in result.stdout, result.stdout)
    check("non-directories are ignored", "not-a-directory" not in result.stdout, result.stdout)

    (missing / "evals").mkdir()
    (missing / "evals" / "triggers.json").write_text("{}\n", encoding="utf-8")
    result = run(root)
    check("complete tree passes", result.returncode == 0, result.stdout + result.stderr)
    check("success counts every plugin skill", "all 3 skill directories" in result.stdout,
          result.stdout)

    (missing / "evals" / "triggers.json").unlink()
    (missing / "evals" / "triggers.json").mkdir()
    result = run(root)
    check("a directory named triggers.json is not a fixture", result.returncode == 1,
          result.stdout + result.stderr)

if failures:
    print(f"FAILED — {len(failures)} check(s):", file=sys.stderr)
    for failure in failures:
        print(f"  - {failure}", file=sys.stderr)
    sys.exit(1)

print("ok — trigger fixture coverage")
