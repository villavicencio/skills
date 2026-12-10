#!/usr/bin/env python3
"""Build a Skills merge compatibility certificate from the published Git objects.

The release workflow attests and publishes the result only after its validated main
commit is published. Running this script alone cannot publish a certificate.
"""

from __future__ import annotations

import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/dv/scripts"))

from merge_compatibility import (CERTIFICATE, CheckError, GitHub, Release, SHA_RE, Snapshot,
                                 build_certificate, digest, encode, read_certificate,
                                 read_json, verified_interval, version_key)

PLUGIN = "plugins/dv/"
MANIFEST = PLUGIN + ".claude-plugin/plugin.json"
PIN = "tooling/merge_compatibility_dotfiles.txt"
VERIFIER = PLUGIN + "scripts/merge_compatibility.py"
BUILDER = "tooling/certify_merge_compatibility.py"
DOTFILES = "https://github.com/villavicencio/dotfiles.git"
DOTFILES_RULES = (
    "bin/lib/mergewren-review.sh",
    "claude/CLAUDE.md",
    "codex/AGENTS.md",
    "docs/agents/code-review.md",
    "docs/agents/roles.md",
    "docs/reference/review-and-merge.md",
)
RULE_TREES = (
    ".github/workflows/",
    PLUGIN + "scripts/",
    PLUGIN + "skills/director-mode/",
    PLUGIN + "skills/manager-mode/",
    PLUGIN + "skills/closeout/",
    PLUGIN + "skills/handoff/",
)
RULE_FILES = ("AGENTS.md", "CLAUDE.md", "tooling/release_plugins.py", BUILDER, MANIFEST)
REQUIRED = (*RULE_FILES, PIN, VERIFIER, PLUGIN + "scripts/dv_latest_check.py",
            PLUGIN + "skills/director-mode/SKILL.md", ".github/workflows/release.yml",
            ".github/workflows/release-notes-gate.yml", ".github/workflows/validate.yml")
VERSION_SCRIPTS = {
    PLUGIN + f"skills/director-mode/scripts/{script}.py"
    for script in ("head_request_check", "head_decision_check", "head_wait", "owner_start_check")
}


class GitTrees:
    """Read committed paths and recorded modes. Never check out or execute historic code."""

    def __init__(self, path: Path, remote: str | None = None):
        self.path = path
        self.remote = remote
        if remote:
            self.git("init", "--bare", "-q")

    def git(self, *args: str) -> bytes:
        return subprocess.run(["git", "-C", str(self.path), "--no-replace-objects", *args],
                              check=True, capture_output=True, timeout=75).stdout

    @lru_cache(maxsize=None)
    def tree(self, sha: str) -> dict:
        if not SHA_RE.fullmatch(sha):
            raise CheckError("invalid commit identity for code snapshot")
        if self.remote:
            self.git("fetch", "--no-tags", "--depth=1", self.remote, sha)
        if self.git("rev-parse", f"{sha}^{{commit}}").strip() != sha.encode():
            raise CheckError("code snapshot does not identify a commit")
        tree = {}
        for entry in self.git("ls-tree", "-rz", sha).decode().split("\0"):
            if entry:
                info, path = entry.split("\t", 1)
                mode, kind, blob = info.split()
                tree[path] = (mode, kind, blob)
        return tree

    def file(self, sha: str, path: str) -> tuple[str, bytes]:
        mode, kind, blob = self.tree(sha).get(path, ("", "", ""))
        if kind != "blob" or mode not in ("100644", "100755"):
            raise CheckError(f"missing or nonregular compatibility dependency {path} at {sha}")
        return mode, self.git("cat-file", "blob", blob)


def normalise_version(path: str, raw: bytes, version: str) -> bytes:
    """Ignore only the release tool's generated version fields in the rule fingerprint."""
    if path == MANIFEST:
        pattern = rb'(?m)^(  "version": )"' + re.escape(version.encode()) + rb'"(?=,?$)'
    elif path.endswith("/SKILL.md"):
        # The release tool owns only the version field in skill frontmatter.
        parts = raw.split(b"\n---\n", 1)
        if len(parts) != 2 or not parts[0].startswith(b"---\n"):
            raise CheckError(f"invalid skill frontmatter in {path}")
        parts[0] = normalise_field(path, parts[0],
                                   rb'(?m)^(  version: )"' + re.escape(version.encode()) + rb'"$')
        return b"\n---\n".join(parts)
    elif path in VERSION_SCRIPTS:
        pattern = rb'(?m)^(VERSION = )"' + re.escape(version.encode()) + rb'"$'
    else:
        return raw
    return normalise_field(path, raw, pattern)


def normalise_field(path: str, raw: bytes, pattern: bytes) -> bytes:
    normalized, count = re.subn(pattern, rb'\g<1><published-version>', raw)
    if count != 1:
        raise CheckError(f"cannot identify the generated version field in {path}")
    return normalized


class PublishedCode:
    def __init__(self, skills: GitTrees, dotfiles: GitTrees):
        self.skills = skills
        self.dotfiles = dotfiles

    @lru_cache(maxsize=None)
    def snapshot(self, release: Release) -> Snapshot:
        skills = self.skills
        sha = release.commit
        paths = skills.tree(sha)
        manifest = json.loads(skills.file(sha, MANIFEST)[1])
        if manifest["name"] != "dv" or manifest["version"] != release.version:
            raise CheckError(f"published commit {sha} does not carry dv {release.version}")
        if all(path not in paths for path in (VERIFIER, BUILDER, PIN)):
            # The pre-verifier release cannot belong to a certified interval.
            return Snapshot("", "")
        for path in REQUIRED:
            if path not in paths:
                raise CheckError(f"missing compatibility dependency {path} at {sha}")
        plugin, rules = {}, {}
        for path in paths:
            in_plugin = path.startswith(PLUGIN)
            covered = path in RULE_FILES or path.startswith(RULE_TREES)
            if not in_plugin and not covered:
                continue
            mode, raw = skills.file(sha, path)
            if in_plugin:
                plugin[path] = [mode, digest(raw)]
            if covered:
                rules[path] = [mode, digest(normalise_version(path, raw, release.version))]
        dotfiles_sha = skills.file(sha, PIN)[1].decode("ascii").strip()
        for path in DOTFILES_RULES:
            mode, raw = self.dotfiles.file(dotfiles_sha, path)
            rules[f"dotfiles/{path}"] = [mode, digest(raw)]
        return Snapshot(digest(encode(plugin)), digest(encode(rules)))


def certify(provider, snapshot, version: str, validated_sha: str) -> dict | None:
    """Certify only the current stable version at the validated, actually published commit."""
    published = provider.published()
    versions = sorted(published, key=version_key)
    if versions[-1] != version:
        return None
    newest = provider.resolve(version, published[version])
    if newest.commit != validated_sha:
        return None
    if not snapshot(newest).rules:
        raise CheckError("validated release does not contain the compatibility verifier")
    history, previous = [newest], None
    if len(versions) > 1:
        predecessor_version = versions[-2]
        predecessor = provider.resolve(predecessor_version, published[predecessor_version])
        history.insert(0, predecessor)
        if snapshot(predecessor).rules == snapshot(newest).rules:
            previous = read_certificate(provider.certificate(predecessor_version))
            certified = verified_interval(previous, {v: published[v] for v in versions[:-1]})
            history = [provider.resolve(row.version, row.release_id) for row in certified] + [newest]
    result = build_certificate(history, snapshot, previous)
    if provider.published() != published or any(
        provider.resolve(row.version, row.release_id) != row for row in history
    ):
        raise CheckError("release inventory or tag identities changed during certification")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha", required=True, help="main commit validated by release CI")
    parser.add_argument("--out", required=True, type=Path, help="new directory for the CI artifact")
    args = parser.parse_args()
    try:
        checked_out = GitTrees(ROOT)
        if checked_out.git("rev-parse", "HEAD").decode().strip() != args.sha:
            raise CheckError("publisher checkout does not match the validated commit")
        version = json.loads(checked_out.file(args.sha, MANIFEST)[1])["version"]
        provider = GitHub()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            skills = source / "skills.git"
            dotfiles = source / "dotfiles.git"
            skills.mkdir()
            dotfiles.mkdir()
            code = PublishedCode(GitTrees(skills, "https://github.com/villavicencio/skills.git"),
                                 GitTrees(dotfiles, DOTFILES))
            certificate = certify(provider, code.snapshot, version, args.sha)
        if certificate is None:
            print("No certificate due for this checkout's published dv release.")
            return 0

        tag = f"dv--v{version}"
        assets = read_json(["release", "view", tag, "--repo", certificate["repository"],
                            "--json", "assets"], "checking for a published certificate asset")
        if any(asset["name"] == CERTIFICATE for asset in assets["assets"]):
            if provider.certificate(version) != encode(certificate):
                raise CheckError("published certificate differs; refusing to replace it")
            print(f"{tag} already has its attested certificate.")
            return 0
        args.out.mkdir(mode=0o700)
        (args.out / CERTIFICATE).write_bytes(encode(certificate))
        (args.out / "tag").write_text(tag + "\n", encoding="utf-8")
        print(f"Certified {tag} from floor {certificate['floor']}.")
    except (CheckError, KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Compatibility certification held: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
