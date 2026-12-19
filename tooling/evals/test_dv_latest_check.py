#!/usr/bin/env python3
"""Runs plugins/dv/scripts/dv_latest_check.py against a stand-in `gh`, never the real one.

Each case builds a throwaway client home (a Claude Code one with plugins/installed_plugins.json,
or a Codex one with only version directories in its plugin cache), puts a stand-in `gh` first on
PATH, runs `python3 -I dv_latest_check.py <base dir> [--pr <N>]` and checks the outcome word, the
exit code and the versions named. The stand-in `gh` records its argv, then prints a release list
from a file, exits with an error, prints something that isn't JSON or sleeps; it answers
`gh pr view <N>` and `gh api .../git/ref/tags/<tag>` from per-PR and per-tag files (gh's not-found
error when there is none); with no stand-in and no real `gh` on PATH, the run checks the
"gh missing" path.

Checked (each name below is printed with ok or FAIL):
  current (Claude Code and Codex homes, a SKILL.md path given instead of its directory, a
  development copy read by metadata.version, one ahead of the release); an installed copy ahead
  of every stable release is not verified, whether it is the loaded copy or only the installed
  version (with the loaded copy at or below the release); which Claude Code entry applies (a project-scope
  entry for the working directory or a parent, one for another directory, one with no projectPath,
  an unplaceable entry making the install unknown even when another entry plainly applies; two
  disagreeing entries at one path making the install unknown, and two disagreeing user-scope
  entries giving not verified when no project or local entry applies); stale with the install
  current (a fresh session is enough) and with the install itself behind, on both clients, and
  with the installed version unreadable; the latest release ignoring drafts, pre-releases, other
  plugins' tags and malformed dv tags, and gh asked to exclude drafts and pre-releases; release
  unreadable (gh exits non-zero, prints non-JSON, lists no dv release, is missing, times out);
  DV_LATEST_CHECK_GH naming the gh to run;
  patch-behind (one or several patches newer, either client, a development copy) and a minor, a
  major, or a major with the same minor still stale; own-release with --pr in the merging
  session's and the Manager's situations (a minor, a major and a patch release) and from a
  development copy, a release from another merge stale (patch-behind when a patch), --pr not read
  when current and not lifting an install ahead of every release; a loaded version not among the
  releases read getting neither go-on result; own-release failing closed (a release between, a PR
  not merged, unreadable, not JSON, another PR or no merge commit, a tag read failing, not JSON,
  annotated, another ref or no full SHA, the merge commit read failing, another commit or no
  readable first parent, dv's plugin.json before the merge unreadable, and dv's version before
  the merge not the loaded one); a malformed --pr or argument list not verified; digit runs past
  Python's int-conversion limit (a --pr, a dv tag, a base path's version) with no traceback;
  a loaded copy that an update removed (the version still read from its path); base path
  unreadable or malformed (missing, relative, empty, an unfilled placeholder, a development copy
  with no metadata.version); and every dv SKILL.md runs the same first step before its first section,
  naming each outcome, --pr and the Manager's closeout limit, director-mode's merge step;
  a stale line that leads with the full hold and then names dv:handoff without its
  default-branch commit and push and the line to a verified Director, the same two
  exceptions named in every first step, and not verified naming neither (VIL-1405)
  passes --pr; every first step and both modes' rerun lines require the check to run
  alone in its own tool call and its first line to be read before a dv-dependent action
  or write starts, and both modes' rerun lines hold at the reload seam (VIL-1481).

Stdlib only, no network.

    python3 tooling/evals/test_dv_latest_check.py [path/to/dv_latest_check.py]
"""

from __future__ import annotations

import base64
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (
    REPO / "plugins" / "dv" / "scripts" / "dv_latest_check.py")

FAILURES: list = []
MERGE_A = "2026e0df105a7cb305358bd6722b7595538e7db0"
MERGE_B = "809ca16101c5c812a85dc720143b3ad9d67562ea"
PARENT = "62302818d2947a2d2f07d233498e34cb83d7fe88"

# Absolute paths only: the "gh missing" cases run with a PATH that has nothing on it (a CI runner
# has a real gh in /usr/bin).
FAKE_GH = r"""#!/bin/sh
# gh pr view <N> and gh api (a tag ref, a commit, dv's plugin.json at a ref) answer from
# pr-<N>.json, ref-<tag>.json, commit-<sha>.json and contents-<sha>.json; a missing file is gh's
# not-found error. Each call's argv is appended to argv-pr or argv-api.
case "$1" in
  pr|api)
    printf '%s\n' "$@" >> "$FAKE_GH_DIR/argv-$1"
    if [ "$FAKE_GH_MODE" = "$1-garbage" ]; then echo "not json"; exit 0; fi
    case "$1 $2" in
      pr*) f="$FAKE_GH_DIR/pr-$3.json" ;;
      */git/ref/tags/*) f="$FAKE_GH_DIR/ref-${2##*/}.json" ;;
      */commits/*) f="$FAKE_GH_DIR/commit-${2##*/}.json" ;;
      */contents/plugins/dv/.claude-plugin/plugin.json\?ref=*) f="$FAKE_GH_DIR/contents-${2##*=}.json" ;;
      *) f="$FAKE_GH_DIR/no-such-route" ;;
    esac
    if [ -f "$f" ]; then /bin/cat "$f"; exit 0; fi
    echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
esac
printf '%s\n' "$@" > "$FAKE_GH_DIR/argv"
case "$FAKE_GH_MODE" in
  fail) echo "error connecting to api.github.com" >&2; exit 1 ;;
  garbage) echo "not json"; exit 0 ;;
  sleep) /bin/sleep 5; exit 0 ;;
esac
/bin/cat "$FAKE_GH_DIR/releases.json"
"""


def releases(*tags, drafts=(), pre=()):
    rows = [{"tagName": t, "isDraft": False, "isPrerelease": False} for t in tags]
    rows += [{"tagName": t, "isDraft": True, "isPrerelease": False} for t in drafts]
    rows += [{"tagName": t, "isDraft": False, "isPrerelease": True} for t in pre]
    return rows


class Sandbox:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="dv-latest-check-"))
        self.bin = self.root / "bin"
        self.bin.mkdir()
        gh = self.bin / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.set_releases(releases("dv--v0.51.0", "dv--v0.50.0"))

    def set_releases(self, rows):
        (self.bin / "releases.json").write_text(json.dumps(rows))

    def set_pr(self, number: int, merge: str | None, state: str = "MERGED", body=None):
        data = body if body is not None else {
            "number": number, "state": state, "mergeCommit": {"oid": merge} if merge else None}
        (self.bin / f"pr-{number}.json").write_text(
            data if isinstance(data, str) else json.dumps(data))

    def set_tag(self, tag: str, sha: str, kind: str = "commit", ref: str | None = None):
        (self.bin / f"ref-{tag}.json").write_text(json.dumps(
            {"ref": ref or f"refs/tags/{tag}", "object": {"sha": sha, "type": kind}}))

    def set_commit(self, sha: str, parent: str | None, body=None):
        data = body if body is not None else {"sha": sha, "parents": [{"sha": parent}] if parent else []}
        (self.bin / f"commit-{sha}.json").write_text(
            data if isinstance(data, str) else json.dumps(data))

    def set_version_at(self, sha: str, version: str, body=None):
        content = base64.b64encode(json.dumps({"name": "dv", "version": version}).encode()).decode()
        data = body if body is not None else {"encoding": "base64", "content": content}
        (self.bin / f"contents-{sha}.json").write_text(
            data if isinstance(data, str) else json.dumps(data))

    def skill(self, home: Path, version: str, name: str = "pickup", meta: str | None = None) -> Path:
        d = home / "plugins" / "cache" / "villavicencio-skills" / "dv" / version / "skills" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(skill_md(meta or version))
        return d

    def claude_home(self, installed: str | None, *loaded: str) -> Path:
        home = self.root / "claude"
        for v in loaded:
            self.skill(home, v)
        (home / "plugins").mkdir(parents=True, exist_ok=True)
        if installed is not None:
            manifest = {"version": 2, "plugins": {"dv@villavicencio-skills": [
                {"scope": "user", "version": installed,
                 "installPath": str(home / f"plugins/cache/villavicencio-skills/dv/{installed}")}]}}
            (home / "plugins" / "installed_plugins.json").write_text(json.dumps(manifest))
        return home

    def codex_home(self, *versions: str) -> Path:
        home = self.root / "codex"
        for v in versions:
            self.skill(home, v)
        return home

    def run(self, arg, mode: str = "", gh: bool = True, extra: dict | None = None,
            cwd: str | None = None):
        env = {"PATH": f"{self.bin}:/usr/bin:/bin" if gh else str(self.root / "empty"),
               "FAKE_GH_DIR": str(self.bin), "FAKE_GH_MODE": mode, "HOME": str(self.root)}
        for k, v in (extra or {}).items():
            env[k] = v.replace("{bin}", str(self.bin))
        run_dir = None
        if cwd:
            run_dir = Path(cwd.replace("{root}", str(self.root)))
            run_dir.mkdir(parents=True, exist_ok=True)
        args = list(arg) if isinstance(arg, (list, tuple)) else [arg]
        proc = subprocess.run([sys.executable, "-I", str(SCRIPT)] + args, capture_output=True,
                              text=True, env=env, timeout=60, cwd=run_dir)
        return proc.returncode, proc.stdout, proc.stderr

    def gh_argv(self, kind: str = ""):
        f = self.bin / ("argv-" + kind if kind else "argv")
        return f.read_text().split("\n") if f.exists() else []

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def skill_md(version: str | None) -> str:
    meta = f'metadata:\n  author: villavicencio\n  version: "{version}"\n' if version else ""
    return f"---\nname: pickup\ndescription: test\nlicense: Apache-2.0\n{meta}---\n\n# /pickup\n"


def expect(name: str, cond: bool, detail: str = ""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"\n     {detail}"))
    if not cond:
        FAILURES.append(name)


def case(name, arg_fn, code, first_word, contains=(), absent=(), mode="", gh=True, setup=None,
         env=None, cwd=None):
    sb = Sandbox()
    try:
        if setup:
            setup(sb)
        rc, out, err = sb.run(arg_fn(sb), mode=mode, gh=gh, extra=env, cwd=cwd)
        first = out.splitlines()[0] if out else ""
        ok = (rc == code and first.startswith(f"dv-latest-check: {first_word}")
              and all(c in first for c in contains) and not any(a in first for a in absent))
        expect(name, ok, f"exit {rc}, first line {first!r}, stderr {err.strip()!r}")
        return {"": sb.gh_argv(), "pr": sb.gh_argv("pr"), "api": sb.gh_argv("api")}
    finally:
        sb.close()


def main() -> int:
    if not SCRIPT.is_file():
        print(f"FAIL script missing: {SCRIPT}")
        return 1

    # --- current -------------------------------------------------------------------------
    argv = case("current: Claude Code, loaded = latest = installed",
                lambda sb: str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")),
                0, "current", ("loaded dv 0.51.0", "latest release 0.51.0", "installed 0.51.0"))
    expect("gh asked for stable releases of villavicencio/skills only",
           all(a in argv[""] for a in ("release", "list", "villavicencio/skills", "--exclude-drafts",
                                       "--exclude-pre-releases")), repr(argv))
    case("current: Codex home, installed read from its cache directories",
         lambda sb: str(sb.skill(sb.codex_home("0.51.0"), "0.51.0")),
         0, "current", ("loaded dv 0.51.0", "installed 0.51.0"))
    case("current: a SKILL.md path is taken as its directory",
         lambda sb: str(sb.skill(sb.codex_home("0.51.0"), "0.51.0") / "SKILL.md"),
         0, "current", ("loaded dv 0.51.0",))
    case("current: a development copy is read by metadata.version",
         lambda sb: str(make_dev(sb, "0.51.0")),
         0, "current", ("loaded dv 0.51.0", "installed unknown"))
    case("current: loaded ahead of the latest release",
         lambda sb: str(make_dev(sb, "0.53.0")),
         0, "current", ("loaded dv 0.53.0 (development copy ahead of the latest release)",))
    case("not verified: an installed cache copy ahead of every stable release",
         lambda sb: str(sb.skill(sb.claude_home("0.53.0"), "0.53.0")),
         2, "not verified", ("loaded dv 0.53.0 is ahead of the latest stable release 0.51.0",
                             "installed 0.53.0"))

    case("not verified: loaded the latest release, but the install is ahead of every release",
         lambda sb: str(sb.skill(sb.claude_home("0.52.0", "0.52.0"), "0.51.0")),
         2, "not verified", ("installed dv 0.52.0 is ahead of the latest stable release 0.51.0",
                             "loaded dv 0.51.0"))
    case("not verified: loaded below the release, install ahead of every release (no fresh-session advice)",
         lambda sb: str(sb.skill(sb.codex_home("0.49.0", "0.52.0"), "0.49.0")),
         2, "not verified", ("installed dv 0.52.0 is ahead", "loaded dv 0.49.0"),
         ("fresh session",))
    case("current: a development copy at the release ignores the installed version",
         lambda sb: str(make_dev(sb, "0.51.0")), 0, "current", ("installed unknown",))

    # --- which Claude Code install applies ------------------------------------------------------
    case("installed: a project-scope entry for this directory wins over the user entry",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), project("0.50.0", "{root}/proj")], "0.50.0")),
         1, "stale", ("loaded dv 0.50.0", "installed 0.50.0", "install itself is behind"),
         cwd="{root}/proj/sub")
    case("installed: a project-scope entry for another directory is ignored",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), project("0.50.0", "{root}/other")], "0.50.0")),
         1, "stale", ("installed 0.51.0", "a fresh session picks up"), cwd="{root}/proj")
    case("installed: a non-user entry with no projectPath makes it unknown",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), {"scope": "project", "version": "0.50.0"}], "0.50.0")),
         1, "stale", ("installed unknown",), cwd="{root}/proj")
    # A malformed dv@<marketplace> value is an unknown install, never a traceback or a guess.
    # (A bare string, a list holding a non-object, an object with no usable version.)
    for label, value in (("a number", 5), ("a string", "0.51.0"), ("true", True),
                         ("a list holding a non-object", [user("0.51.0"), "0.50.0"]),
                         ("a list holding null", [None, user("0.51.0")])):
        def malformed(sb, value=value):
            home = sb.claude_home(None)
            d = sb.skill(home, "0.50.0")
            (home / "plugins" / "installed_plugins.json").write_text(
                json.dumps({"version": 2, "plugins": {"dv@villavicencio-skills": value}}))
            return d
        case(f"installed: the dv entry is {label} -> unknown, no traceback",
             lambda sb, malformed=malformed: str(malformed(sb)),
             1, "stale", ("loaded dv 0.50.0", "installed unknown"), ("Traceback",))
    case("installed: an applicable project entry with an invalid version is unknown, not the user version",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), project("not-a-version", "{root}/proj")], "0.50.0")),
         1, "stale", ("installed unknown",), ("installed 0.51.0", "a fresh session picks up"),
         cwd="{root}/proj/sub")
    case("installed: an applicable project entry with no version is unknown, not the user version",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), {"scope": "local", "projectPath": "{root}/proj"}], "0.50.0")),
         1, "stale", ("installed unknown",), ("installed 0.51.0", "a fresh session picks up"),
         cwd="{root}/proj")
    case("installed: a project entry with an invalid version for another directory is ignored",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), project("not-a-version", "{root}/other")], "0.50.0")),
         1, "stale", ("installed 0.51.0", "a fresh session picks up"), cwd="{root}/proj")
    # An entry whose applicability can't be decided makes the install unknown even when another
    # entry plainly applies: it might apply here too, and a known version would be a guess.
    case("installed: an applicable project entry plus a non-user entry with no projectPath is unknown",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), project("0.51.0", "{root}/proj"),
                                         {"scope": "local", "version": "0.50.0"}], "0.50.0")),
         1, "stale", ("installed unknown",), ("installed 0.51.0", "a fresh session picks up"),
         cwd="{root}/proj/sub")
    case("installed: an applicable project entry plus a non-object item is unknown",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), project("0.51.0", "{root}/proj"), "0.50.0"],
                                    "0.50.0")),
         1, "stale", ("installed unknown",), ("installed 0.51.0", "a fresh session picks up"),
         cwd="{root}/proj/sub")
    # Two applicable entries at the same depth with different versions: nothing says which one
    # Claude Code loads, so neither is taken (not the higher one).
    case("installed: two entries at the same path with different versions is unknown",
         lambda sb: str(scoped_home(sb, [project("0.50.0", "{root}/proj"),
                                         {"scope": "local", "version": "0.51.0",
                                          "projectPath": "{root}/proj"}], "0.50.0")),
         1, "stale", ("installed unknown",), ("installed 0.51.0", "a fresh session picks up"),
         cwd="{root}/proj/sub")
    case("installed: two entries at the same path with the same version is that version",
         lambda sb: str(scoped_home(sb, [project("0.51.0", "{root}/proj"),
                                         {"scope": "local", "version": "0.51.0",
                                          "projectPath": "{root}/proj"}], "0.50.0")),
         1, "stale", ("installed 0.51.0", "a fresh session picks up"), ("installed unknown",),
         cwd="{root}/proj/sub")
    case("installed: one unreadable version among the deepest entries is unknown, not the readable sibling",
         lambda sb: str(scoped_home(sb, [project("0.51.0", "{root}/proj"),
                                         {"scope": "local", "version": "not-a-version",
                                          "projectPath": "{root}/proj"}], "0.50.0")),
         1, "stale", ("installed unknown",), ("installed 0.51.0", "a fresh session picks up"),
         cwd="{root}/proj/sub")
    case("installed: a deeper entry wins over two disagreeing shallower ones",
         lambda sb: str(scoped_home(sb, [project("0.49.0", "{root}/proj"), project("0.51.0", "{root}/proj"),
                                         project("0.50.0", "{root}/proj/sub")], "0.50.0")),
         1, "stale", ("installed 0.50.0", "install itself is behind"), cwd="{root}/proj/sub")
    case("installed: a deeper valid project entry wins over a shallower invalid one",
         lambda sb: str(scoped_home(sb, [project("not-a-version", "{root}/proj"),
                                         project("0.50.0", "{root}/proj/sub")], "0.50.0")),
         1, "stale", ("installed 0.50.0", "install itself is behind"), cwd="{root}/proj/sub")
    case("installed: a user entry with an invalid version and no scoped entry is unknown",
         lambda sb: str(scoped_home(sb, [user("not-a-version")], "0.50.0")),
         1, "stale", ("installed unknown",), cwd="{root}/proj")
    # Two user-scope entries with different versions: nothing says which one Claude Code loads,
    # so neither is taken (the same rule as two entries at the same path, VIL-1267).
    case("installed: two user-scope entries with different versions is unknown",
         lambda sb: str(scoped_home(sb, [user("0.50.0"), user("0.51.0")], "0.50.0")),
         2, "not verified", ("installed unknown",), ("installed 0.51.0", "a fresh session picks up"),
         cwd="{root}/proj")
    case("installed: two user-scope entries with the same version is that version",
         lambda sb: str(scoped_home(sb, [user("0.51.0"), user("0.51.0")], "0.50.0")),
         1, "stale", ("installed 0.51.0", "a fresh session picks up"), ("installed unknown",),
         cwd="{root}/proj")
    # The ticket's reproduction: entries 0.53.0 and 0.54.0, the loaded copy from the 0.53.0
    # cache directory, the latest release at 0.54.0.
    case("installed: the ticket's reproduction, user entries 0.53.0 and 0.54.0",
         lambda sb: str(scoped_home(sb, [user("0.53.0"), user("0.54.0")], "0.53.0")),
         2, "not verified", ("loaded dv 0.53.0", "latest release 0.54.0", "installed unknown",
                             "user-scope entries name different versions"),
         ("installed 0.54.0", "a fresh session picks up"), cwd="{root}/proj",
         setup=lambda sb: sb.set_releases(releases("dv--v0.54.0", "dv--v0.53.0")))
    # A disagreement whose highest version is ahead of every release must not read current: the
    # pre-change check took the higher version and said not verified (MergeWren, PR 307).
    case("not verified: disagreeing user entries both ahead of every release, loaded at the release",
         lambda sb: str(scoped_home(sb, [user("0.52.0"), user("0.53.0")], "0.51.0")),
         2, "not verified", ("the installed dv version is unknown", "0.53.0",
                             "latest stable release 0.51.0", "loaded dv 0.51.0"))
    case("not verified: one user entry ahead of every release while the other is behind",
         lambda sb: str(scoped_home(sb, [user("0.50.0"), user("0.52.0")], "0.51.0")),
         2, "not verified", ("the installed dv version is unknown", "0.52.0",
                             "latest stable release 0.51.0"))

    # --- latest release selection ------------------------------------------------------------
    def noisy(sb):
        sb.set_releases(releases("other--v9.0.0", "dv--v0.52.0", "dv--v0.9.9", "dv--vbad",
                                 "dv--v0.52", drafts=("dv--v0.60.0",), pre=("dv--v0.61.0",)))
    case("latest: highest stable dv tag, ignoring drafts, pre-releases, other plugins, bad tags",
         lambda sb: str(sb.skill(sb.claude_home("0.52.0"), "0.51.0")),
         1, "stale", ("loaded dv 0.51.0", "latest release 0.52.0"), setup=noisy)
    case("latest: semver order, not string order (0.10.0 > 0.9.0)",
         lambda sb: str(sb.skill(sb.claude_home("0.10.0"), "0.9.0")),
         1, "stale", ("latest release 0.10.0",),
         setup=lambda sb: sb.set_releases(releases("dv--v0.9.0", "dv--v0.10.0")))

    # --- stale -----------------------------------------------------------------------------------
    case("stale: long-running session on an older dv, install current -> fresh session",
         lambda sb: str(sb.skill(sb.claude_home("0.51.0", "0.51.0"), "0.48.0")),
         1, "stale", ("loaded dv 0.48.0", "latest release 0.51.0", "installed 0.51.0",
                      "a fresh session picks up"), ("install itself is behind",))
    case("stale: install itself behind the release (Claude Code)",
         lambda sb: str(sb.skill(sb.claude_home("0.50.0"), "0.50.0")),
         1, "stale", ("loaded dv 0.50.0", "latest release 0.51.0", "installed 0.50.0",
                      "install itself is behind"), ("fresh session picks up",))
    case("stale: install itself behind the release (Codex)",
         lambda sb: str(sb.skill(sb.codex_home("0.49.0", "0.50.0"), "0.49.0")),
         1, "stale", ("loaded dv 0.49.0", "installed 0.50.0", "install itself is behind"))
    case("stale: Codex install current, older loaded copy still on disk",
         lambda sb: str(sb.skill(sb.codex_home("0.50.0", "0.51.0"), "0.50.0")),
         1, "stale", ("installed 0.51.0", "a fresh session picks up"))
    case("stale: installed version unreadable is named unknown",
         lambda sb: str(make_bad_manifest(sb)),
         1, "stale", ("loaded dv 0.50.0", "installed unknown"))
    case("stale: loaded copy removed by an update still names the loaded version (Codex)",
         lambda sb: str(sb.codex_home("0.53.0") / "plugins/cache/villavicencio-skills/dv/0.52.0/skills/pickup"),
         1, "stale", ("loaded dv 0.52.0", "latest release 0.54.0", "installed 0.53.0",
                      "install itself is behind"),
         setup=lambda sb: sb.set_releases(releases("dv--v0.54.0", "dv--v0.53.0")))
    case("current: cache-shaped path with no SKILL.md is read from the path",
         lambda sb: str(make_cache_dir_only(sb)), 0, "current", ("loaded dv 0.51.0",))
    case("stale: development copy below the release",
         lambda sb: str(make_dev(sb, "0.50.0")),
         1, "stale", ("loaded dv 0.50.0", "latest release 0.51.0"))

    # --- patch-behind; a minor or major release still holds -------------------------------------
    case("patch-behind: latest X.Y.(Z+1), install current (Claude Code)",
         lambda sb: str(sb.skill(sb.claude_home("0.51.1", "0.51.1"), "0.51.0")),
         3, "patch-behind", ("loaded dv 0.51.0", "latest release 0.51.1", "installed 0.51.1",
                             "next seam", "a fresh session picks up"),
         setup=lambda sb: sb.set_releases(releases("dv--v0.51.1", "dv--v0.51.0")))
    case("patch-behind: install itself behind (Codex)",
         lambda sb: str(sb.skill(sb.codex_home("0.51.0"), "0.51.0")),
         3, "patch-behind", ("loaded dv 0.51.0", "latest release 0.51.1", "install itself is behind"),
         setup=lambda sb: sb.set_releases(releases("dv--v0.51.1", "dv--v0.51.0")))
    case("patch-behind: several patches newer names the highest",
         lambda sb: str(sb.skill(sb.claude_home("0.51.2", "0.51.2"), "0.51.0")),
         3, "patch-behind", ("loaded dv 0.51.0", "latest release 0.51.2"),
         setup=lambda sb: sb.set_releases(releases("dv--v0.51.2", "dv--v0.51.1", "dv--v0.51.0")))
    case("patch-behind: development copy one patch below",
         lambda sb: str(make_dev(sb, "0.51.0")),
         3, "patch-behind", ("loaded dv 0.51.0", "latest release 0.51.1"),
         setup=lambda sb: sb.set_releases(releases("dv--v0.51.1", "dv--v0.51.0")))
    case("stale: latest X.(Y+1).0, a minor release (unchanged: still holds)",
         lambda sb: str(sb.skill(sb.claude_home("0.52.0", "0.52.0"), "0.51.0")),
         1, "stale", ("loaded dv 0.51.0", "latest release 0.52.0", "Hold every dv-dependent action"),
         ("next seam",), setup=lambda sb: sb.set_releases(releases("dv--v0.52.0", "dv--v0.51.0")))
    case("stale: latest (X+1).0.0, a major release (unchanged: still holds)",
         lambda sb: str(sb.skill(sb.claude_home("1.0.0", "1.0.0"), "0.51.0")),
         1, "stale", ("loaded dv 0.51.0", "latest release 1.0.0", "Hold every dv-dependent action"),
         ("next seam",), setup=lambda sb: sb.set_releases(releases("dv--v1.0.0", "dv--v0.51.0")))
    check_stale_exceptions()
    case("stale: a major release with the same minor and a higher patch is not a patch",
         lambda sb: str(sb.skill(sb.claude_home("1.51.1", "1.51.1"), "0.51.0")),
         1, "stale", ("latest release 1.51.1",),
         setup=lambda sb: sb.set_releases(releases("dv--v1.51.1", "dv--v0.51.0")))
    case("stale: a minor release over a higher loaded patch is not a patch",
         lambda sb: str(sb.skill(sb.claude_home("0.52.0", "0.52.0"), "0.51.2")),
         1, "stale", ("loaded dv 0.51.2", "latest release 0.52.0"),
         setup=lambda sb: sb.set_releases(releases("dv--v0.52.0", "dv--v0.51.2")))

    # --- own-release: the latest release is the session's own PR's merge (--pr) -----------------
    # The script can't tell which session passes --pr; the two "session" cases below are the
    # merging session's and the Manager's situations, told apart only by the PR and release.
    def own(sb, tags, tag, tag_sha=MERGE_A, pr=163, merge=MERGE_A, before="0.51.0"):
        sb.set_releases(releases(*tags))
        sb.set_pr(pr, merge)
        sb.set_tag(tag, tag_sha)
        if merge:
            sb.set_commit(merge, PARENT)
        sb.set_version_at(PARENT, before)
    argv = case("own-release: the merging session's case, PR 163 it merged (minor release, Claude Code)",
                lambda sb: [str(sb.skill(sb.claude_home("0.52.0", "0.52.0"), "0.51.0")), "--pr", "163"],
                4, "own-release", ("loaded dv 0.51.0", "latest release 0.52.0", "dv--v0.52.0",
                                   MERGE_A, "PR 163", "next seam", "a fresh session picks up"),
                setup=lambda sb: own(sb, ("dv--v0.52.0", "dv--v0.51.0"), "dv--v0.52.0"))
    expect("own-release: gh read PR 163, the latest tag, its commit and dv's version before it",
           all(a in argv["pr"] for a in ("pr", "view", "163", "villavicencio/skills"))
           and all(a in argv["api"] for a in (
               "repos/villavicencio/skills/git/ref/tags/dv--v0.52.0",
               f"repos/villavicencio/skills/commits/{MERGE_A}",
               f"repos/villavicencio/skills/contents/plugins/dv/.claude-plugin/plugin.json?ref={PARENT}")),
           repr(argv))
    case("own-release: the Manager's case, its own PR 170 (major release, Codex)",
         lambda sb: [str(sb.skill(sb.codex_home("0.51.0"), "0.51.0")), "--pr", "170"],
         4, "own-release", ("loaded dv 0.51.0", "latest release 1.0.0", "dv--v1.0.0", MERGE_B,
                            "PR 170", "install itself is behind"),
         setup=lambda sb: own(sb, ("dv--v1.0.0", "dv--v0.51.0"), "dv--v1.0.0", MERGE_B, 170, MERGE_B))
    case("own-release: an own patch release says own-release, not patch-behind",
         lambda sb: [str(sb.skill(sb.claude_home("0.51.1", "0.51.1"), "0.51.0")), "--pr", "163"],
         4, "own-release", ("latest release 0.51.1", MERGE_A),
         setup=lambda sb: own(sb, ("dv--v0.51.1", "dv--v0.51.0"), "dv--v0.51.1"))
    case("own-release: a development copy at a released version",
         lambda sb: [str(make_dev(sb, "0.51.0")), "--pr", "163"],
         4, "own-release", ("loaded dv 0.51.0", "latest release 0.52.0", MERGE_A),
         setup=lambda sb: own(sb, ("dv--v0.52.0", "dv--v0.51.0"), "dv--v0.52.0"))
    case("stale: the release came from another merge (tag at another commit than PR 163's)",
         lambda sb: [str(sb.skill(sb.claude_home("0.52.0", "0.52.0"), "0.51.0")), "--pr", "163"],
         1, "stale", ("latest release 0.52.0", "Not PR 163's own release",
                      f"dv--v0.52.0 is tagged at {MERGE_B}, not at PR 163's merge commit {MERGE_A}"),
         ("next seam",),
         setup=lambda sb: own(sb, ("dv--v0.52.0", "dv--v0.51.0"), "dv--v0.52.0", MERGE_B))
    case("patch-behind: a patch release from another merge, with --pr",
         lambda sb: [str(sb.skill(sb.claude_home("0.51.1", "0.51.1"), "0.51.0")), "--pr", "163"],
         3, "patch-behind", ("latest release 0.51.1",),
         setup=lambda sb: own(sb, ("dv--v0.51.1", "dv--v0.51.0"), "dv--v0.51.1", MERGE_B))
    argv = case("current: --pr is not read when the loaded copy is the latest",
                lambda sb: [str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")), "--pr", "163"],
                0, "current", ("loaded dv 0.51.0",))
    expect("current: no PR or tag read with --pr", not argv["pr"] and not argv["api"], repr(argv))
    case("not verified: --pr does not lift an install ahead of every release",
         lambda sb: [str(sb.skill(sb.claude_home("0.53.0"), "0.53.0")), "--pr", "163"],
         2, "not verified", ("ahead of the latest stable release",))

    # A loaded version that is not among the releases read gets neither go-on result.
    case("stale: a patch release over a loaded version that was never released",
         lambda sb: str(sb.skill(sb.claude_home("0.51.1", "0.51.1"), "0.51.0")),
         1, "stale", ("loaded dv 0.51.0", "latest release 0.51.1",
                      "is not among the stable releases read"), ("next seam",),
         setup=lambda sb: sb.set_releases(releases("dv--v0.51.1", "dv--v0.50.0")))
    argv = case("stale: an own release when the release list read does not reach the loaded version",
                lambda sb: [str(sb.skill(sb.claude_home("0.53.0", "0.53.0"), "0.51.0")), "--pr", "163"],
                1, "stale", ("is not among the stable releases read",), ("next seam",),
                setup=lambda sb: own(sb, ("dv--v0.53.0", "dv--v0.50.0"), "dv--v0.53.0"))
    expect("stale: no PR read when the loaded version is not among the releases read",
           not argv["pr"] and not argv["api"], repr(argv))

    # own-release fails closed: each read that fails or doesn't match gives stale (or
    # patch-behind for a patch release), never own-release.
    def minor_pr(sb):
        return [str(sb.skill(sb.claude_home("0.53.0", "0.53.0"), "0.51.0")), "--pr", "163"]
    full = ("dv--v0.53.0", "dv--v0.51.0")
    for label, setup, mode, text in (
            ("another release lies between",
             lambda sb: own(sb, ("dv--v0.53.0", "dv--v0.52.0", "dv--v0.51.0"), "dv--v0.53.0"), "",
             "release 0.52.0 lies between loaded 0.51.0 and 0.53.0"),
            ("two releases lie between",
             lambda sb: own(sb, ("dv--v0.53.0", "dv--v0.52.1", "dv--v0.52.0", "dv--v0.51.0"),
                            "dv--v0.53.0"), "",
             "releases 0.52.0, 0.52.1 lie between"),
            ("the PR is not merged",
             lambda sb: own(sb, full, "dv--v0.53.0", merge=None)
             or sb.set_pr(163, None, state="OPEN"), "", "PR 163 is not merged"),
            ("the PR read fails",
             lambda sb: (sb.set_releases(releases(*full)), sb.set_tag("dv--v0.53.0", MERGE_A)), "",
             "gh pr view 163 exited 1"),
            ("the PR read is not JSON",
             lambda sb: own(sb, full, "dv--v0.53.0"), "pr-garbage", "gh pr view 163 did not return JSON"),
            ("the PR read describes another PR",
             lambda sb: own(sb, full, "dv--v0.53.0")
             or sb.set_pr(163, None, body={"number": 162, "state": "MERGED",
                                           "mergeCommit": {"oid": MERGE_A}}), "",
             "did not describe PR 163"),
            ("the merged PR has no merge commit",
             lambda sb: own(sb, full, "dv--v0.53.0", merge=None), "", "PR 163 has no readable merge commit"),
            ("the tag read fails",
             lambda sb: (sb.set_releases(releases(*full)), sb.set_pr(163, MERGE_A)), "",
             "gh api for tag dv--v0.53.0 exited 1"),
            ("the tag read is not JSON",
             lambda sb: own(sb, full, "dv--v0.53.0"), "api-garbage",
             "gh api for tag dv--v0.53.0 did not return JSON"),
            ("the tag is annotated, not a plain tag on a commit",
             lambda sb: own(sb, full, "dv--v0.53.0") or sb.set_tag("dv--v0.53.0", MERGE_A, kind="tag"),
             "", "points at a 'tag', not a commit"),
            ("the tag read names another ref",
             lambda sb: own(sb, full, "dv--v0.53.0")
             or sb.set_tag("dv--v0.53.0", MERGE_A, ref="refs/tags/dv--v0.51.0"), "",
             "did not describe tag dv--v0.53.0"),
            ("the tag's commit is not a full SHA",
             lambda sb: own(sb, full, "dv--v0.53.0", tag_sha="2026e0d"), "",
             "tag dv--v0.53.0 has no readable commit"),
            ("the merge commit read fails",
             lambda sb: own(sb, full, "dv--v0.53.0") or (sb.bin / f"commit-{MERGE_A}.json").unlink(),
             "", f"gh api for commit {MERGE_A} exited 1"),
            ("the merge commit read describes another commit",
             lambda sb: own(sb, full, "dv--v0.53.0")
             or sb.set_commit(MERGE_A, None, body={"sha": MERGE_B, "parents": [{"sha": PARENT}]}), "",
             f"did not describe commit {MERGE_A}"),
            ("the merge commit has no parent",
             lambda sb: own(sb, full, "dv--v0.53.0") or sb.set_commit(MERGE_A, None), "",
             f"commit {MERGE_A} has no readable first parent"),
            ("the merge commit's parents are not a list",
             lambda sb: own(sb, full, "dv--v0.53.0")
             or sb.set_commit(MERGE_A, None, body={"sha": MERGE_A, "parents": {"0": {"sha": PARENT}}}),
             "", f"commit {MERGE_A} has no readable first parent"),
            ("dv's plugin.json before the merge can't be read",
             lambda sb: own(sb, full, "dv--v0.53.0") or (sb.bin / f"contents-{PARENT}.json").unlink(),
             "", f"gh api for dv's plugin.json at {PARENT} exited 1"),
            ("dv's plugin.json before the merge is not base64",
             lambda sb: own(sb, full, "dv--v0.53.0")
             or sb.set_version_at(PARENT, "", body={"encoding": "none", "content": ""}), "",
             f"dv's version at {PARENT} can't be read"),
            ("dv's plugin.json before the merge has no version",
             lambda sb: own(sb, full, "dv--v0.53.0")
             or sb.set_version_at(PARENT, "", body={"encoding": "base64",
                                                    "content": base64.b64encode(b"{}").decode()}), "",
             f"dv's version at {PARENT} can't be read"),
            ("another PR's unreleased version change came just before the merge",
             lambda sb: own(sb, full, "dv--v0.53.0", before="0.52.5"), "",
             "dv's version just before PR 163's merge was 0.52.5, not the loaded 0.51.0"),
            ("the PR changed no version (it released an earlier PR's bump)",
             lambda sb: own(sb, full, "dv--v0.53.0", before="0.53.0"), "",
             "dv's version just before PR 163's merge was 0.53.0, not the loaded 0.51.0")):
        case(f"stale: own-release not confirmed when {label}", minor_pr, 1, "stale",
             ("Not PR 163's own release", text), ("own-release:", "next seam"), mode=mode,
             setup=setup)
    case("stale: a PR number read back as true is not PR 1",
         lambda sb: [str(sb.skill(sb.claude_home("0.53.0", "0.53.0"), "0.51.0")), "--pr", "1"],
         1, "stale", ("did not describe PR 1",),
         setup=lambda sb: own(sb, full, "dv--v0.53.0", pr=1)
         or sb.set_pr(1, None, body={"number": True, "state": "MERGED", "mergeCommit": {"oid": MERGE_A}}))
    case("patch-behind: a patch release whose own-release check fails stays patch-behind",
         lambda sb: [str(sb.skill(sb.claude_home("0.51.1", "0.51.1"), "0.51.0")), "--pr", "163"],
         3, "patch-behind", ("latest release 0.51.1",),
         setup=lambda sb: sb.set_releases(releases("dv--v0.51.1", "dv--v0.51.0")))
    for label, version, extra in (
            ("a PR number that is not a number", "0.51.0", ["--pr", "abc"]),
            ("PR 0", "0.51.0", ["--pr", "0"]), ("a negative PR number", "0.51.0", ["--pr", "-5"]),
            ("a PR number with a suffix", "0.51.0", ["--pr", "163x"]),
            ("a PR number with a trailing newline", "0.51.0", ["--pr", "163\n"]),
            ("a PR number of 11 digits", "0.51.0", ["--pr", "12345678901"]),
            ("a PR number past Python's 4300-digit int limit", "0.51.0", ["--pr", "9" * 5000]),
            ("--pr with no number", "0.51.0", ["--pr"]),
            ("an unknown option", "0.51.0", ["--merged", "163"]),
            ("an extra argument", "0.51.0", ["--pr", "163", "164"]),
            ("a malformed --pr when the loaded copy is current", "0.52.0", ["--pr", "abc"])):
        case(f"not verified: {label}",
             lambda sb, version=version, extra=extra:
             [str(sb.skill(sb.claude_home("0.52.0", "0.52.0"), version))] + extra,
             2, "not verified", ("usage", "--pr <number>"),
             setup=lambda sb: own(sb, ("dv--v0.52.0", "dv--v0.51.0"), "dv--v0.52.0"))
    # Digit runs past Python's int-conversion limit never reach int(): no traceback.
    case("latest: a dv tag with a 5000-digit part is ignored",
         lambda sb: str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")),
         0, "current", ("latest release 0.51.0",), ("Traceback",),
         setup=lambda sb: sb.set_releases(releases("dv--v0.51." + "9" * 5000, "dv--v0.51.0")))
    case("not verified: a cache-shaped base path with a 5000-digit version",
         lambda sb: str(sb.root / "claude/plugins/cache/villavicencio-skills/dv"
                        / ("0.1." + "9" * 5000) / "skills/pickup"),
         2, "not verified", ("loaded dv version can't be read",), ("Traceback",))
    case("not verified: --pr before the base directory",
         lambda sb: ["--pr", "163", str(sb.skill(sb.claude_home("0.52.0", "0.52.0"), "0.51.0"))],
         2, "not verified", ("usage",),
         setup=lambda sb: own(sb, ("dv--v0.52.0", "dv--v0.51.0"), "dv--v0.52.0"))

    # --- release unreadable -------------------------------------------------------------------
    for label, mode, extra in (("gh exits non-zero", "fail", "error connecting"),
                               ("gh prints non-JSON", "garbage", "did not return JSON")):
        case(f"not verified: {label}",
             lambda sb: str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")),
             2, "not verified", ("loaded dv 0.51.0", "latest release unreadable", extra),
             mode=mode)
    case("not verified: no dv release in the list",
         lambda sb: str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")),
         2, "not verified", ("no stable dv--v<version> release",),
         setup=lambda sb: sb.set_releases(releases("other--v1.0.0", drafts=("dv--v0.51.0",))))
    case("not verified: gh missing",
         lambda sb: str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")),
         2, "not verified", ("gh is not installed",), gh=False)
    case("not verified: names no stale exception (the full hold stays)",
         lambda sb: str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")),
         2, "not verified", ("Hold every dv-dependent action",),
         ("dv:handoff", "verified Director", "Not held"), mode="fail")
    check_timeout()
    check_unknown_reasons()
    case("DV_LATEST_CHECK_GH names the gh to run when gh is not on PATH",
         lambda sb: str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")),
         0, "current", ("latest release 0.51.0",), gh=False,
         env={"DV_LATEST_CHECK_GH": "{bin}/gh"})

    # --- base path unreadable or malformed ----------------------------------------------------------
    for label, fn, text in (
            ("missing directory", lambda sb: str(sb.root / "nope" / "skills" / "pickup"),
             "no readable SKILL.md"),
            ("relative path", lambda sb: "plugins/dv/skills/pickup", "not absolute"),
            ("empty argument", lambda sb: "", "no skill base directory"),
            ("unfilled placeholder", lambda sb: "<base directory>", "not absolute"),
            ("development copy with no metadata.version", lambda sb: str(make_dev(sb, None)),
             "no metadata.version")):
        case(f"not verified: base path {label}", fn, 2, "not verified",
             ("loaded dv version can't be read", text))

    check_skill_files()

    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILED: " + "; ".join(FAILURES))
        return 1
    print("all dv_latest_check tests passed")
    return 0


def user(version: str) -> dict:
    return {"scope": "user", "version": version}


def project(version: str, path: str) -> dict:
    return {"scope": "project", "version": version, "projectPath": path}


def scoped_home(sb: Sandbox, entries: list, loaded: str) -> Path:
    home = sb.claude_home(None)
    d = sb.skill(home, loaded)
    for e in entries:
        if "projectPath" in e:
            e["projectPath"] = e["projectPath"].replace("{root}", str(sb.root))
            Path(e["projectPath"]).mkdir(parents=True, exist_ok=True)
    manifest = {"version": 2, "plugins": {"dv@villavicencio-skills": entries}}
    (home / "plugins" / "installed_plugins.json").write_text(json.dumps(manifest))
    return d


def make_dev(sb: Sandbox, version: str | None) -> Path:
    d = sb.root / "worktree" / "plugins" / "dv" / "skills" / "pickup"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(skill_md(version))
    return d


def make_bad_manifest(sb: Sandbox) -> Path:
    home = sb.claude_home(None)
    d = sb.skill(home, "0.50.0")
    (home / "plugins" / "installed_plugins.json").write_text("{not json")
    return d


def make_cache_dir_only(sb: Sandbox) -> Path:
    d = sb.root / "claude" / "plugins" / "cache" / "villavicencio-skills" / "dv" / "0.51.0" / "skills" / "pickup"
    d.mkdir(parents=True)
    return d


def check_timeout():
    """In-process: a gh that outlives the timeout is 'not verified', not a hang."""
    sb = Sandbox()
    old_path = os.environ.get("PATH", "")
    try:
        spec = importlib.util.spec_from_file_location("dv_latest_check", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.GH_TIMEOUT_SECONDS = 1
        os.environ["PATH"] = f"{sb.bin}:/usr/bin:/bin"
        os.environ["FAKE_GH_DIR"] = str(sb.bin)
        os.environ["FAKE_GH_MODE"] = "sleep"
        code, lines = mod.check(str(sb.skill(sb.claude_home("0.51.0"), "0.51.0")))
        expect("not verified: gh times out", code == 2 and "did not answer within 1 s" in lines[0],
               repr((code, lines)))
    finally:
        os.environ["PATH"] = old_path
        os.environ.pop("FAKE_GH_MODE", None)
        os.environ.pop("FAKE_GH_DIR", None)
        sb.close()


def check_unknown_reasons():
    """In-process: each unknown install names its reason in the client text, and a known one does not."""
    spec = importlib.util.spec_from_file_location("dv_latest_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sb = Sandbox()
    try:
        proj = sb.root / "proj"
        (proj / "sub").mkdir(parents=True)
        applicable = {"scope": "project", "version": "0.51.0", "projectPath": str(proj)}
        for name, entries, reason in (
                ("an unplaced non-user entry", [applicable, {"scope": "local", "version": "0.50.0"}],
                 "has no projectPath"),
                ("a non-object item", [applicable, "0.50.0"], "is not an object"),
                ("disagreeing entries at one path",
                 [applicable, dict(applicable, scope="local", version="0.50.0")],
                 "entries for the same directory name different versions"),
                ("disagreeing user entries", [user("0.50.0"), user("0.51.0")],
                 "user-scope entries name different versions"),
                ("an applicable entry with no version",
                 [{"scope": "project", "projectPath": str(proj)}], "has no readable version")):
            version, client, candidates = mod.active_entry_version(entries, Path("m.json"), "mk", str(proj / "sub"))
            expect(f"installed reason: {name}", version is None and reason in client,
                   repr((version, client)))
        version, client, candidates = mod.active_entry_version([user("0.50.0"), user("0.52.0")],
                                                                Path("m.json"), "mk", str(proj / "sub"))
        expect("installed candidates: disagreeing user entries keep their versions",
               version is None and candidates == [(0, 50, 0), (0, 52, 0)],
               repr((version, candidates)))
        version, client, candidates = mod.active_entry_version([applicable, dict(applicable, scope="local")],
                                                                Path("m.json"), "mk", str(proj / "sub"))
        expect("installed reason: agreeing entries at one path are known",
               version == (0, 51, 0) and client == "Claude Code" and candidates is None,
               repr((version, client, candidates)))
    finally:
        sb.close()


def check_stale_exceptions():
    """A stale line leads with the full hold, then names the two things it does not hold (VIL-1405)."""
    sb = Sandbox()
    try:
        sb.set_releases(releases("dv--v0.52.0", "dv--v0.51.0"))
        rc, out, err = sb.run(str(sb.skill(sb.claude_home("0.52.0", "0.52.0"), "0.51.0")))
        first = out.splitlines()[0] if out else ""
        at = [first.find(s) for s in (
            "Hold every dv-dependent action.",
            "dv:handoff through writing HANDOFF.md and its shared-store copy",
            "its commit and push of HANDOFF.md on the default branch stay held",
            "one line to a verified Director saying this session is held on stale dv",
            "the loaded and latest versions, the PR it owns (if any), and the "
            "uncommitted HANDOFF.md and its shared-store path")]
        expect("stale: the line leads with the full hold, then names dv:handoff without its "
               "default-branch commit and push, then the line to a verified Director",
               rc == 1 and first.startswith("dv-latest-check: stale:") and at[0] > -1
               and at == sorted(at) and len(set(at)) == len(at),
               f"exit {rc}, positions {at}, first line {first!r}, stderr {err.strip()!r}")
    finally:
        sb.close()


def check_skill_files():
    """Every dv SKILL.md runs the same first step, before its first section."""
    skills = sorted((REPO / "plugins" / "dv" / "skills").glob("*/SKILL.md"))
    expect("17 dv skills found", len(skills) == 17, f"{len(skills)}: {[s.parent.name for s in skills]}")
    blocks = {}
    for f in skills:
        lines = f.read_text(encoding="utf-8").split("\n")
        try:
            h1 = next(i for i, l in enumerate(lines) if l.startswith("# "))
            h2 = next(i for i, l in enumerate(lines) if i > h1 and l.startswith("## "))
        except StopIteration:
            expect(f"{f.parent.name}: has an H1 and a section", False)
            continue
        first = lines[h2]
        end = next((i for i, l in enumerate(lines) if i > h2 and l.startswith("## ")), len(lines))
        block = "\n".join(lines[h2:end]).strip()
        blocks[f.parent.name] = block
        expect(f"{f.parent.name}: first section is the dv-latest-check step",
               first == "## First step: dv-latest-check"
               and "scripts/dv_latest_check.py" in block, first)
    expect("the first step is identical in every dv skill", len(set(blocks.values())) == 1,
           ", ".join(sorted(blocks)))
    words = ("`current`", "`patch-behind`", "`own-release`", "`stale`", "`not verified`",
             "`--pr <its number>`", "`dv:closeout` completes")
    for word in words:
        expect(f"the first step names {word}", all(word in b for b in blocks.values()),
               ", ".join(sorted(n for n, b in blocks.items() if word not in b)))
    flat = {n: " ".join(b.split()) for n, b in blocks.items()}
    for phrase in ("On `stale` only, two things are not held",
                   "`dv:handoff` through writing `HANDOFF.md` and its shared-store copy, with its "
                   "commit and push of `HANDOFF.md` on the default branch held",
                   "with a verified Director (`dv:manager-mode`, \"Highlights\"), one line to it",
                   "held on stale dv, with the loaded and latest versions, the PR it owns (if any), "
                   "and the uncommitted `HANDOFF.md` and its shared-store path"):
        expect(f"the first step's stale exception names: {phrase[:60]}...",
               all(phrase in b for b in flat.values()),
               ", ".join(sorted(n for n, b in flat.items() if phrase not in b)))
    for phrase in ("Run this check alone, in a tool call of its own.",
                   "Let it complete and read its first line before sending any dv-dependent action",
                   "start any dv-dependent write only in a later tool call"):
        expect(f"the first step requires its own tool call: {phrase[:60]}...",
               all(phrase in b for b in flat.values()),
               ", ".join(sorted(n for n, b in flat.items() if phrase not in b)))
    director = (REPO / "plugins" / "dv" / "skills" / "director-mode" / "SKILL.md").read_text(encoding="utf-8")
    expect("director-mode: the merge step passes --pr to later checks",
           "`--pr <N>` to your later dv-latest-check runs" in director)
    for mode in ("director-mode", "manager-mode"):
        text = (REPO / "plugins" / "dv" / "skills" / mode / "SKILL.md").read_text(encoding="utf-8")
        expect(f"{mode}: reruns the check before later dv-dependent actions",
               "Rerun dv-latest-check" in text)
        flat_mode = " ".join(text.split())
        for phrase in ("in a tool call of its own before each dv-dependent action",
                       "Let it complete and read its first line before sending that action",
                       "start a dv-dependent write only in a later tool call"):
            expect(f"{mode}: a rerun requires its own tool call: {phrase[:60]}...",
                   phrase in flat_mode, phrase)
        expect(f"{mode}: a rerun on stale leaves the first step's two exceptions unheld (VIL-1405)",
               "On `stale`, what the first step leaves unheld (`dv:handoff` short of its "
               "default-branch commit and push, and the line to a verified Director) still goes "
               "ahead." in " ".join(text.split()))
        expect(f"{mode}: a rerun holds on patch-behind or own-release at the reload seam",
               "or on `patch-behind` or `own-release` at the seam where the first step says to\nreload"
               in text or "or on `patch-behind` or `own-release` at the seam where the first step "
               "says to reload" in text)


if __name__ == "__main__":
    sys.exit(main())
