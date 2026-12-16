#!/usr/bin/env python3
"""Fail when a plugin skill directory has no trigger-eval fixture.

Every ``plugins/*/skills/*/`` directory must contain ``evals/triggers.json``.
The behavioral-evals job iterates only fixtures that exist, so without this
check a new or renamed skill can silently lose trigger coverage. This check is
standard-library only and makes no network or paid-provider calls.

    python3 tooling/check_trigger_fixtures.py [repo-root]

Exits non-zero and names every skill whose fixture is missing.
"""

from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parents[1]
    skill_dirs = sorted(path for path in root.glob("plugins/*/skills/*") if path.is_dir())
    missing = [path for path in skill_dirs if not (path / "evals" / "triggers.json").is_file()]

    for skill_dir in missing:
        rel = skill_dir.relative_to(root)
        print(
            f"::error::{rel}/evals/triggers.json is missing "
            f"(skill '{skill_dir.name}'); every skill needs trigger coverage."
        )

    if missing:
        names = ", ".join(f"{path.parent.parent.name}/{path.name}" for path in missing)
        print(f"Missing trigger fixtures for {len(missing)} skill(s): {names}")
        return 1

    if not skill_dirs:
        print("OK: no plugins/*/skills/*/ directories — no trigger fixtures to check.")
    else:
        print(f"OK: all {len(skill_dirs)} skill directories have evals/triggers.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
