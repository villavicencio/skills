#!/usr/bin/env python3
"""dv-latest-check: is the dv this skill was loaded from the latest stable dv release?

    python3 -I dv_latest_check.py <skill base directory> [--pr <number>]

Every dv skill runs this as its first step, passing the directory the client gave when it loaded
the skill (Claude Code: "Base directory for this skill: ..."; Codex: the directory of the SKILL.md
it read). It reads three versions:

  loaded     from that path: <home>/plugins/cache/<marketplace>/dv/<version>/skills/<name>, even
             when an update has since removed that directory. A path outside a plugin cache (a
             development copy loaded with --plugin-dir) falls back to metadata.version in its
             SKILL.md.
  latest     the highest dv--v<version> tag among the newest 100 stable releases of
             villavicencio/skills (drafts and pre-releases excluded, other plugins' tags
             ignored), read with `gh`.
  installed  Claude Code: <home>/plugins/installed_plugins.json, entry dv@<marketplace>: the
             version of the project- or local-scope entry whose projectPath is the working
             directory or a parent of it (the deepest wins), else the user-scope entry. Unknown
             instead, even when another entry plainly applies, when any item of the list is not
             an object or any non-user entry has no projectPath (it might apply here too), when
             one of the deepest applicable entries (or the user entry, when none applies) has no
             readable version, or when the deepest ones name different versions; also when the
             dv entry is not a list or an object. A home with no such file (Codex): the highest
             version directory in <home>/plugins/cache/<marketplace>/dv/. A development copy:
             unknown.

--pr <number> names the session's own PR in villavicencio/skills (which sessions may pass it is
the skill's first step's rule; this check can't tell who merged). It is read only when the loaded
version is behind the latest release.

The first printed line starts with the outcome, and the exit code matches it:

  dv-latest-check: current ...        exit 0  go on
  dv-latest-check: patch-behind ...   exit 3  go on up to the next seam, then reload: the
                                              loaded version is among the releases read and
                                              the latest release has its major and minor and a
                                              higher patch (names loaded, latest and installed)
  dv-latest-check: own-release ...    exit 4  go on up to the next seam, then reload: with
                                              --pr, the loaded version is among the releases
                                              read, no release lies between it and the latest,
                                              the PR is merged, the latest release's tag is a
                                              plain tag on its merge commit, and dv's version
                                              at that commit's first parent (main just before
                                              the merge) is the loaded one (names the release,
                                              the PR and the commit). Any of these reads
                                              failing or not matching gives stale, or
                                              patch-behind for a patch release.
  dv-latest-check: stale ...          exit 1  hold dv-dependent actions, except dv:handoff
                                              short of its default-branch commit and push,
                                              and one line to a verified Director (names
                                              both exceptions; names loaded, latest and
                                              installed, and whether a fresh session is
                                              enough, the install itself is behind, or the
                                              installed version is unknown: update if behind,
                                              then start a fresh session; with --pr, why the
                                              release is not that PR's own)
  dv-latest-check: not verified ...   exit 2  hold dv-dependent actions until a rerun says
                                              current (release or base path unreadable, or the
                                              loaded or installed version of an installed
                                              plugin ahead of every stable release, or the
                                              arguments malformed)

DV_LATEST_CHECK_GH, when set, names the gh binary to run instead of the one on PATH: a stand-in for
tests and live checks (a Codex shell rebuilds PATH from the login profile, so PATH alone can't).

Stdlib only; runs on Python 3.9 or later. Tests: tooling/evals/test_dv_latest_check.py.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from stat import S_ISDIR, S_ISREG

REPO = "villavicencio/skills"
PLUGIN = "dv"
GH_TIMEOUT_SECONDS = 30
# Bounded digit runs, so int() never meets a string past Python's 4300-digit conversion limit.
SEMVER = r"(\d{1,9})\.(\d{1,9})\.(\d{1,9})"
TAG_RE = re.compile(r"^dv--v" + SEMVER + r"$")
VERSION_RE = re.compile(r"^" + SEMVER + r"$")
CACHE_RE = re.compile(
    r"^(?P<home>.+)/plugins/cache/(?P<marketplace>[^/]+)/dv/(?P<version>" + SEMVER + r")"
    r"/skills/(?P<skill>[^/]+)$"
)
SHA_RE = re.compile(r"[0-9a-f]{40}")
PR_RE = re.compile(r"[1-9][0-9]{0,9}")
MANIFEST = "plugins/dv/.claude-plugin/plugin.json"
PREFIX = "dv-latest-check:"

EXIT_CURRENT, EXIT_STALE, EXIT_NOT_VERIFIED, EXIT_PATCH_BEHIND, EXIT_OWN_RELEASE = 0, 1, 2, 3, 4
GO_ON = "Go on up to the next seam, as the skill's first step says, then reload."
# On stale (not on not verified), the two things the skill's first step does not hold.
STALE_EXCEPTIONS = (
    " Not held, so what only this session knows is saved before the reload: dv:handoff through "
    "writing HANDOFF.md and its shared-store copy (its commit and push of HANDOFF.md on the "
    "default branch stay held), then one line to a verified Director saying this session is "
    "held on stale dv, with the loaded and latest versions, the PR it owns (if any), and the "
    "uncommitted HANDOFF.md and its shared-store path.")
USAGE = "usage: dv_latest_check.py <skill base directory> [--pr <number>]"


class CheckError(Exception):
    """A version that can't be read; the message says which and why."""


def parse_version(text: str) -> tuple:
    m = VERSION_RE.match(text.strip())
    if not m:
        raise ValueError(text)
    return tuple(int(part) for part in m.groups())


def fmt(version: tuple) -> str:
    return ".".join(str(part) for part in version)


def is_file(path: Path) -> bool:
    """Path.is_file(), but False for a path the OS refuses to stat (a name too long, say), which
    Python before 3.14 raises as an error."""
    try:
        return path.is_file()
    except (OSError, ValueError):
        return False


def skill_md_version(skill_dir: Path) -> tuple:
    """metadata.version from the SKILL.md frontmatter, read without a YAML library."""
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise CheckError(f"{skill_dir / 'SKILL.md'} has no frontmatter")
    in_metadata = False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if re.match(r"^metadata:\s*$", line):
            in_metadata = True
            continue
        if in_metadata:
            if line and not line[0].isspace():
                in_metadata = False
                continue
            m = re.match(r"^\s+version:\s*['\"]?([^'\"\s]+)['\"]?\s*$", line)
            if m:
                try:
                    return parse_version(m.group(1))
                except ValueError:
                    raise CheckError(f"metadata.version {m.group(1)!r} is not a version")
    raise CheckError(f"{skill_dir / 'SKILL.md'} has no metadata.version")


def read_loaded(arg: str) -> dict:
    """The loaded version and where to look for the installed one, from the base path."""
    if not arg.strip():
        raise CheckError("no skill base directory was given")
    path = Path(arg.strip()).expanduser()
    if path.name == "SKILL.md":
        path = path.parent
    if not path.is_absolute():
        raise CheckError(f"base path {arg!r} is not absolute")
    path = Path(os.path.normpath(str(path)))
    m = CACHE_RE.match(str(path))
    if m:
        # The version is in the path the client reported. An update can remove that copy while
        # a session still runs on it (Codex replaces the cache directory), so a missing
        # directory doesn't make the loaded version unknown.
        gone = not is_file(path / "SKILL.md")
        return {
            "version": parse_version(m.group("version")),
            "home": Path(m.group("home")),
            "marketplace": m.group("marketplace"),
            "source": "plugin cache, no longer on disk" if gone else "plugin cache",
            "path": path,
        }
    if not is_file(path / "SKILL.md"):
        raise CheckError(f"base path {path} has no readable SKILL.md")
    try:
        version = skill_md_version(path)
    except (OSError, UnicodeDecodeError) as exc:
        raise CheckError(f"base path {path}: {exc}")
    return {"version": version, "home": None, "marketplace": None,
            "source": "development copy", "path": path}


def run_gh(args: list, what: str) -> str:
    """stdout of `gh <args>`; any failure raises CheckError naming `what`."""
    gh = os.environ.get("DV_LATEST_CHECK_GH") or "gh"
    try:
        proc = subprocess.run([gh] + args, capture_output=True, text=True,
                              timeout=GH_TIMEOUT_SECONDS)
    except FileNotFoundError:
        raise CheckError(f"{gh} is not installed or not on PATH")
    except subprocess.TimeoutExpired:
        raise CheckError(f"{what} did not answer within {GH_TIMEOUT_SECONDS} s")
    except OSError as exc:
        raise CheckError(f"{what} could not run: {exc}")
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        reason = detail[0] if detail else "no output"
        raise CheckError(f"{what} exited {proc.returncode}: {reason}")
    return proc.stdout


def read_releases(repo: str = REPO) -> list:
    """Every dv--v<version> tag among the newest 100 stable releases, as versions, via gh."""
    out = run_gh(["release", "list", "-R", repo, "--exclude-drafts", "--exclude-pre-releases",
                  "--limit", "100", "--json", "tagName,isDraft,isPrerelease"], "gh release list")
    try:
        releases = json.loads(out)
    except ValueError:
        raise CheckError("gh release list did not return JSON")
    if not isinstance(releases, list):
        raise CheckError("gh release list did not return a list")
    versions = []
    for rel in releases:
        if not isinstance(rel, dict) or rel.get("isDraft") or rel.get("isPrerelease"):
            continue
        m = TAG_RE.match(str(rel.get("tagName", "")))
        if m:
            versions.append(tuple(int(part) for part in m.groups()))
    if not versions:
        raise CheckError(f"no stable dv--v<version> release found in {repo}")
    return versions


def read_json(args: list, what: str):
    """`gh <args>` parsed as JSON; any failure raises CheckError naming `what`."""
    out = run_gh(args, what)
    try:
        return json.loads(out)
    except ValueError:
        raise CheckError(f"{what} did not return JSON")


def read_pr_merge_commit(pr: int, repo: str = REPO) -> str:
    """The merge commit of a merged PR, via gh."""
    data = read_json(["pr", "view", str(pr), "-R", repo, "--json", "number,state,mergeCommit"],
                     f"gh pr view {pr}")
    number = data.get("number") if isinstance(data, dict) else None
    if type(number) is not int or number != pr:
        raise CheckError(f"gh pr view {pr} did not describe PR {pr}")
    if data.get("state") != "MERGED":
        raise CheckError(f"PR {pr} is not merged (state {data.get('state')!r})")
    commit = data.get("mergeCommit")
    oid = commit.get("oid") if isinstance(commit, dict) else None
    if not isinstance(oid, str) or not SHA_RE.fullmatch(oid):
        raise CheckError(f"PR {pr} has no readable merge commit")
    return oid


def read_tag_commit(tag: str, repo: str = REPO) -> str:
    """The commit a tag points at, via gh. A tag that is not a plain (lightweight) tag on a
    commit is an error: the release workflow's own tags are plain, and none is peeled here."""
    data = read_json(["api", f"repos/{repo}/git/ref/tags/{tag}"], f"gh api for tag {tag}")
    obj = data.get("object") if isinstance(data, dict) else None
    if not isinstance(obj, dict) or data.get("ref") != f"refs/tags/{tag}":
        raise CheckError(f"gh api did not describe tag {tag}")
    if obj.get("type") != "commit":
        raise CheckError(f"tag {tag} points at a {obj.get('type')!r}, not a commit")
    sha = obj.get("sha")
    if not isinstance(sha, str) or not SHA_RE.fullmatch(sha):
        raise CheckError(f"tag {tag} has no readable commit")
    return sha


def read_version_before(merge: str, repo: str = REPO) -> tuple:
    """dv's plugin.json version at a merge commit's first parent (main just before the merge)."""
    data = read_json(["api", f"repos/{repo}/commits/{merge}"], f"gh api for commit {merge}")
    parents = data.get("parents") if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get("sha") != merge:
        raise CheckError(f"gh api did not describe commit {merge}")
    parent = (parents[0].get("sha") if isinstance(parents, list) and parents
              and isinstance(parents[0], dict) else None)
    if not isinstance(parent, str) or not SHA_RE.fullmatch(parent):
        raise CheckError(f"commit {merge} has no readable first parent")
    what = f"gh api for dv's plugin.json at {parent}"
    data = read_json(["api", f"repos/{repo}/contents/{MANIFEST}?ref={parent}"], what)
    try:
        if data.get("encoding") != "base64":
            raise ValueError("not base64")
        manifest = json.loads(base64.b64decode(data["content"]).decode("utf-8"))
        return parse_version(str(manifest["version"]))
    except (AttributeError, KeyError, TypeError, ValueError, binascii.Error) as exc:
        raise CheckError(f"dv's version at {parent} can't be read ({exc})")


def own_release(loaded: tuple, latest: tuple, versions: list, pr: int, repo: str = REPO):
    """(commit, why not): the latest release's commit when PR <pr>'s merge is where that release
    came from and no other release or version lies between the loaded version and it: the
    release is tagged at the PR's merge commit, main carried the loaded version just before that
    merge, and no stable release lies between. Otherwise None and the reason."""
    between = sorted(v for v in versions if loaded < v < latest)
    if between:
        which = "release" if len(between) == 1 else "releases"
        verb = "lies" if len(between) == 1 else "lie"
        return None, (f"{which} {', '.join(fmt(v) for v in between)} {verb} between loaded "
                      f"{fmt(loaded)} and {fmt(latest)}")
    tag = f"dv--v{fmt(latest)}"
    try:
        merge = read_pr_merge_commit(pr, repo)
        tagged = read_tag_commit(tag, repo)
        if tagged != merge:
            return None, f"{tag} is tagged at {tagged}, not at PR {pr}'s merge commit {merge}"
        before = read_version_before(merge, repo)
    except CheckError as exc:
        return None, str(exc)
    if before != loaded:
        # Main carried another version just before the merge: another PR's version change (or
        # none from this PR) is in the release too.
        return None, (f"dv's version just before PR {pr}'s merge was {fmt(before)}, not the "
                      f"loaded {fmt(loaded)}")
    return tagged, ""


def applicable_claude_entries(entries, cwd=None):
    """Select the deepest applicable Claude Code entries, falling back to user scope."""
    cwd_path = Path(os.path.realpath(cwd or os.getcwd()))
    scoped, user = [], []
    for entry in entries:
        if not isinstance(entry, dict):
            raise CheckError("an install entry is not an object")
        scope = entry.get("scope", "user")
        if scope == "user":
            user.append(entry)
            continue
        project = entry.get("projectPath")
        if not isinstance(project, str) or not project:
            raise CheckError("an install entry has no projectPath")
        project_path = Path(os.path.realpath(project))
        if project_path == cwd_path or project_path in cwd_path.parents:
            scoped.append((len(project_path.parts), entry))
    if not scoped:
        return user, False
    depth = max(depth for depth, _ in scoped)
    return [entry for size, entry in scoped if size == depth], True


def active_entry_version(entries, manifest: Path, marketplace: str, cwd: str | None = None):
    """The version of the Claude Code install that applies here, or None when that can't be told.

    A project- or local-scope entry applies when its projectPath is the working directory or one
    of its parents (the deepest one wins); otherwise the user-scope entry does. The answer is
    unknown rather than a guess when any entry can't be placed (an item that is not an object, or
    a non-user entry with no readable projectPath, even when another entry plainly applies),
    when one of the deepest applicable entries has no readable version (it is not skipped in
    favor of another), or when the deepest applicable entries name different versions (nothing
    says which one Claude Code loads, so the higher one is not taken). A shallower applicable
    entry never decides the answer, whatever its version.
    """
    label = "Claude Code"
    try:
        selected, scoped = applicable_claude_entries(entries, cwd)
        versions = [parse_version(str(entry["version"])) for entry in selected]
    except CheckError as exc:
        return None, f"{label} ({manifest}: dv@{marketplace}: {exc})"
    except (KeyError, ValueError):
        return None, f"{label} ({manifest}: the dv@{marketplace} entry has no readable version)"
    if scoped:
        if len(set(versions)) > 1:
            return None, (f"{label} ({manifest}: dv@{marketplace} entries for the same directory "
                          "name different versions)")
    if versions:
        return max(versions), label
    return None, f"{label} ({manifest} has no dv@{marketplace} entry for this directory)"


def read_claude_entries(manifest, plugin_id):
    data = json.loads(manifest.read_text(encoding="utf-8"))
    entries = (data.get("plugins", data) or {}).get(plugin_id)
    if entries is None:
        return []
    if isinstance(entries, dict):
        return [entries]
    if not isinstance(entries, list):
        raise CheckError(f"the {plugin_id} entry is not a list or an object")
    return entries


def read_installed(loaded: dict):
    """(version, client) for the install the loaded copy came from; version None if unknown."""
    home, marketplace = loaded["home"], loaded["marketplace"]
    if home is None:
        return None, "not an installed plugin"
    manifest = home / "plugins" / "installed_plugins.json"
    if is_file(manifest):
        try:
            entries = read_claude_entries(manifest, f"{PLUGIN}@{marketplace}")
            return active_entry_version(entries, manifest, marketplace)
        except (CheckError, OSError, ValueError, AttributeError, TypeError) as exc:
            return None, f"Claude Code ({manifest} unreadable: {exc})"
    cache = home / "plugins" / "cache" / marketplace / PLUGIN
    try:
        versions = []
        for child in cache.iterdir():
            if child.is_dir():
                try:
                    versions.append(parse_version(child.name))
                except ValueError:
                    continue
    except OSError as exc:
        return None, f"Codex ({cache} unreadable: {exc})"
    if not versions:
        return None, f"Codex (no version directory in {cache})"
    return max(versions), "Codex"


def plugin_listing(command, home_variable, home):
    try:
        result = subprocess.run(command, env={**os.environ, home_variable: str(home)},
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise CheckError(f"{command[0]} plugin list exited {result.returncode}")
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise CheckError(f"{command[0]} plugin list unreadable: {exc}") from exc


def one_install(entries, plugin_id):
    if not entries:
        raise CheckError(f"configured {plugin_id} install is missing")
    if len(entries) != 1:
        raise CheckError(f"configured {plugin_id} install is ambiguous")
    return entries[0]


def active_restart_script(client, home, marketplace):
    """Read the configured install and require its restart script to be readable."""
    if not home.is_absolute() or not re.fullmatch(r"[a-zA-Z0-9_-]+", marketplace):
        raise CheckError("expected an absolute client home and a marketplace name")
    plugin_id = f"{PLUGIN}@{marketplace}"
    try:
        if client == "claude":
            manifest = home / "plugins" / "installed_plugins.json"
            try:
                entries = read_claude_entries(manifest, plugin_id)
            except FileNotFoundError as exc:
                raise CheckError(f"Claude Code install registry is missing: {manifest}") from exc
            selected, _ = applicable_claude_entries(entries)
            entry = one_install(selected, plugin_id)
            root = Path(entry["installPath"])
            listing = plugin_listing(["claude", "plugin", "list", "--json"],
                                     "CLAUDE_CONFIG_DIR", home)
            configured = one_install([item for item in listing if item["id"] == plugin_id
                                      and item.get("installPath") == str(root)
                                      and item.get("scope") == entry.get("scope", "user")],
                                     plugin_id)
            if configured.get("enabled") is not True:
                raise CheckError(f"configured {plugin_id} install is disabled")
            version = parse_version(entry["version"])
            if parse_version(configured["version"]) != version:
                raise CheckError(f"configured {plugin_id} version disagrees with {manifest}")
        elif client == "codex":
            listing = plugin_listing(["codex", "plugin", "list", "--marketplace", marketplace,
                                      "--json"], "CODEX_HOME", home)
            entry = one_install([item for item in listing["installed"]
                                 if item["pluginId"] == plugin_id], plugin_id)
            if entry.get("installed") is not True or entry.get("enabled") is not True:
                raise CheckError(f"configured {plugin_id} install is disabled or missing")
            version = parse_version(entry["version"])
            root = home / "plugins" / "cache" / marketplace / PLUGIN / fmt(version)
        else:
            raise CheckError(f"unsupported restart client {client!r}")
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
        raise CheckError(f"{client} configured {plugin_id} install is unreadable: {exc}") from exc
    if not root.is_absolute():
        raise CheckError(f"configured {plugin_id} install path is relative: {root}")
    try:
        if not S_ISDIR(root.stat().st_mode):
            raise CheckError(f"configured {plugin_id} install path is not a directory: {root}")
    except FileNotFoundError as exc:
        raise CheckError(f"configured {plugin_id} install directory is missing: {root}") from exc
    except (OSError, ValueError) as exc:
        raise CheckError(f"configured {plugin_id} install directory is unreadable: {root}: {exc}") from exc
    script = root / "skills" / "director-mode" / "scripts" / "coordinator_restart.py"
    try:
        if not S_ISREG(script.stat().st_mode):
            raise CheckError(f"restart script is not a regular file: {script}")
        with script.open("rb") as source:
            source.read(1)
    except FileNotFoundError as exc:
        raise CheckError(f"restart script is missing: {script}") from exc
    except OSError as exc:
        raise CheckError(f"restart script is unreadable: {script}: {exc}") from exc
    return script, version


def coordinator_precheck(client, home, marketplace, ledger):
    try:
        if not Path(ledger).is_absolute():
            raise CheckError("expected an absolute restart ledger path")
        script, _ = active_restart_script(client, Path(home), marketplace)
        os.execv(sys.executable, [sys.executable, "-I", str(script), ledger, "due"])
    except (CheckError, OSError, ValueError) as exc:
        print(f"Coordinator restart held: {exc}", file=sys.stderr)
        return 2


def check(arg: str, repo: str = REPO, pr: int | None = None):
    """Returns (exit code, lines to print). pr: the session's own PR (--pr), or None."""
    try:
        loaded = read_loaded(arg)
    except CheckError as exc:
        return EXIT_NOT_VERIFIED, [
            f"{PREFIX} not verified: the loaded dv version can't be read ({exc}). Hold every "
            "dv-dependent action; rerun this check with the base directory the client gave "
            "when this skill loaded."]
    installed, client = read_installed(loaded)
    loaded_v = fmt(loaded["version"])
    installed_text = fmt(installed) if installed else "unknown"
    where = f"loaded from {loaded['path']} ({loaded['source']}; client: {client})"
    try:
        versions = read_releases(repo)
    except CheckError as exc:
        return EXIT_NOT_VERIFIED, [
            f"{PREFIX} not verified: loaded dv {loaded_v}, installed {installed_text}, latest "
            f"release unreadable ({exc}). Hold every dv-dependent action until a rerun of this "
            "check says current; work that doesn't depend on dv can continue.",
            where]
    latest = max(versions)
    latest_v = fmt(latest)
    if loaded["version"] > latest and loaded["home"] is not None:
        # An installed copy above every stable release isn't a released version (a merge whose
        # release hasn't published yet, a draft or pre-release, a local marketplace).
        return EXIT_NOT_VERIFIED, [
            f"{PREFIX} not verified: loaded dv {loaded_v} is ahead of the latest stable release "
            f"{latest_v} (installed {installed_text}), so it is not a released version. Hold "
            "every dv-dependent action until a rerun of this check says current (once its "
            "release is published); work that doesn't depend on dv can continue.",
            where]
    if loaded["home"] is not None and installed is not None and installed > latest:
        # The install a fresh session would load is not a released version, so neither "current"
        # nor "a fresh session picks up the update" can be said.
        return EXIT_NOT_VERIFIED, [
            f"{PREFIX} not verified: installed dv {installed_text} is ahead of the latest stable "
            f"release {latest_v}, so it is not a released version (loaded dv {loaded_v}). Hold "
            "every dv-dependent action until a rerun of this check says current (once its "
            "release is published); work that doesn't depend on dv can continue.",
            where]
    if loaded["version"] >= latest:
        ahead = "" if loaded["version"] == latest else " (development copy ahead of the latest release)"
        return EXIT_CURRENT, [
            f"{PREFIX} current: loaded dv {loaded_v}{ahead}, latest release {latest_v}, "
            f"installed {installed_text}.",
            where]
    if installed is not None and installed >= latest:
        fix = (f"The install is already at {installed_text}: a fresh session picks up the "
               "update (re-invoking the skill in this session does not).")
    elif installed is not None:
        fix = (f"The install itself is behind ({installed_text} < {latest_v}): update dv on "
               "this machine, then start a fresh session.")
    else:
        fix = ("The installed version is unknown: update dv on this machine if it is behind, "
               "then start a fresh session.")
    why_held = ""
    if loaded["version"] not in versions:
        # Nothing ties this copy to a release (a version never released, or one older than the
        # newest 100 releases read), so no newer release is counted as a patch or an own release.
        why_held = (f" Loaded dv {loaded_v} is not among the stable releases read, so no newer "
                   "release counts as a patch or as your own.")
    elif pr is not None:
        commit, why_not = own_release(loaded["version"], latest, versions, pr, repo)
        if commit:
            return EXIT_OWN_RELEASE, [
                f"{PREFIX} own-release: loaded dv {loaded_v}, latest release {latest_v} "
                f"(dv--v{latest_v}) is tagged at {commit}, PR {pr}'s merge commit, which moved "
                f"dv from the loaded version with no release between; installed "
                f"{installed_text}. {GO_ON} {fix}",
                where]
        why_held = f" Not PR {pr}'s own release: {why_not}."
    if loaded["version"] in versions and loaded["version"][:2] == latest[:2]:
        return EXIT_PATCH_BEHIND, [
            f"{PREFIX} patch-behind: loaded dv {loaded_v}, latest release {latest_v}, only patch "
            f"releases newer; installed {installed_text}. {GO_ON} {fix}",
            where]
    return EXIT_STALE, [
        f"{PREFIX} stale: loaded dv {loaded_v}, latest release {latest_v}, installed "
        f"{installed_text}. Hold every dv-dependent action.{STALE_EXCEPTIONS}{why_held} {fix}",
        where]


def main(argv) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return EXIT_CURRENT
    if argv[:1] == ["--coordinator-precheck"] and len(argv) == 5:
        return coordinator_precheck(*argv[1:])
    pr = None
    if len(argv) == 3 and argv[1] == "--pr" and PR_RE.fullmatch(argv[2]):
        pr = int(argv[2])
    elif len(argv) != 1:
        print(f"{PREFIX} not verified: {USAGE}. Hold every dv-dependent action.")
        return EXIT_NOT_VERIFIED
    code, lines = check(argv[0], pr=pr)
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
