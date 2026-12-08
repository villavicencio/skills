#!/usr/bin/env python3
"""Read-only compatibility gate for routine Skills feature merges."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from uuid import uuid4

# python -I deliberately omits the script directory.
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dv_latest_check import (CheckError, REPO, SHA_RE, fmt, parse_version,
                             read_json, read_tag_commit, run_gh)

CERTIFICATE = "dv-merge-compatibility.json"
SIGNER = f"{REPO}/.github/workflows/release.yml"
SCHEMA = 1
HEX = re.compile(r"[a-f0-9]{64}")
RECEIPT_ID = re.compile(r"[a-f0-9]{32}")
PHASES = ("pre-approval", "pre-merge")
RECEIPT_DIR = "dv-merge-compatibility"


@dataclass(frozen=True)
class Release:
    version: str
    release_id: int
    commit: str


@dataclass(frozen=True)
class Snapshot:
    plugin: str
    rules: str


@dataclass(frozen=True)
class Loaded:
    """Obtained from a trusted harness provider, never from CLI claims or the cache."""
    actor: str
    version: str
    snapshot: Snapshot


@dataclass(frozen=True)
class Pull:
    """Current provider-read PR identity, including the current default-branch base."""
    repo: str
    number: int
    head_repo: str
    branch: str
    base_branch: str
    head: str
    base: str
    open_feature: bool


@dataclass(frozen=True)
class MergeChecks:
    """Evidence already verified by the ordinary gates for this exact PR and actor."""
    pull: Pull
    actor: str
    exclusive_custody: bool
    approval_source: str | None = None
    approved_pull: Pull | None = None
    approval_receipt: str | None = None
    review_head: str | None = None
    review_base: str | None = None
    review_mergeable: bool = False
    required_checks_pass: bool = False
    threads_clear: bool = False


def encode(data) -> bytes:
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def version_key(version: str) -> tuple:
    key = parse_version(version)
    if fmt(key) != version:
        raise CheckError(f"noncanonical dv version {version!r}")
    return key


def verified_interval(certificate: dict, published: dict[str, int]) -> list[Release]:
    """Verify schema and exact stable membership through the newest published release."""
    try:
        stable = max(published, key=version_key)
        if (type(certificate["schema"]) is not int or certificate["schema"] != SCHEMA
                or certificate["repository"] != REPO
                or certificate["stable"] != stable):
            raise CheckError("certificate schema, repository or stable release does not match")
        versions = sorted((v for v in published if version_key(v) >= version_key(certificate["floor"])),
                          key=version_key)
        interval = certificate["interval"]
        if not versions or versions[0] != certificate["floor"]:
            raise CheckError("certificate floor is not a published stable version")
        if versions != [entry["version"] for entry in interval]:
            raise CheckError("certificate does not cover the complete published interval")
        if not HEX.fullmatch(certificate["rules"]):
            raise CheckError("certificate has no rule identity")
        releases = []
        for entry in interval:
            version = entry["version"]
            if (type(entry["release_id"]) is not int or entry["release_id"] != published[version]
                    or not SHA_RE.fullmatch(entry["commit"]) or not HEX.fullmatch(entry["plugin"])):
                raise CheckError(f"invalid published code identity for dv {version}")
            releases.append(Release(version, entry["release_id"], entry["commit"]))
        return releases
    except (KeyError, TypeError, ValueError) as exc:
        raise CheckError("invalid compatibility certificate") from exc


def build_certificate(history: list[Release], snapshot, previous: dict | None = None) -> dict:
    """Certify from actual tagged blobs, preserving a verified prior interval when possible.

    history contains the candidate and its predecessor, plus the prior certified interval
    on carry. The CI caller verifies that this is exactly the current published history
    within those bounds and verifies the predecessor certificate's signer.
    """
    newest = history[-1]
    current = snapshot(newest)
    if not HEX.fullmatch(current.plugin) or not HEX.fullmatch(current.rules):
        raise CheckError("candidate does not have a complete compatibility snapshot")
    interval = []
    if len(history) > 1 and snapshot(history[-2]).rules == current.rules:
        if previous is None:
            raise CheckError("unchanged predecessor has no verified compatibility certificate")
        predecessors = history[:-1]
        releases = verified_interval(previous, {r.version: r.release_id for r in predecessors})
        if releases != predecessors or previous["rules"] != current.rules:
            raise CheckError("published interval or rule identity changed since prior certification")
        for release, entry in zip(releases, previous["interval"]):
            old = snapshot(release)
            if old != Snapshot(entry["plugin"], current.rules):
                raise CheckError(f"published bytes do not match prior certification for dv {release.version}")
        interval.extend(previous["interval"])
    interval.append({**asdict(newest), "plugin": current.plugin})
    return {"schema": SCHEMA, "repository": REPO, "stable": newest.version,
            "floor": interval[0]["version"], "rules": current.rules, "interval": interval}


class GitHub:
    """Provider-authenticated GitHub read path shared by release CI and the verifier."""

    def __init__(self):
        if os.environ.get("DV_LATEST_CHECK_GH") or os.environ.get("GH_HOST", "github.com") != "github.com":
            raise CheckError("merge compatibility requires the canonical github.com provider")

    def published(self) -> dict[str, int]:
        pages = read_json(["api", "--paginate", "--slurp", f"repos/{REPO}/releases?per_page=100"],
                          "enumerating stable dv releases")
        published = {}
        try:
            if type(pages) is not list or any(type(page) is not list for page in pages):
                raise ValueError("bad release inventory pages")
            for page in pages:
                for release in page:
                    if type(release["draft"]) is not bool or type(release["prerelease"]) is not bool:
                        raise ValueError("bad release flags")
                    if release["draft"] or release["prerelease"]:
                        continue
                    tag = release["tag_name"]
                    if not tag.startswith("dv--v"):
                        continue
                    version = tag[len("dv--v"):]
                    version_key(version)
                    release_id = release["id"]
                    if version in published or type(release_id) is not int or release_id <= 0:
                        raise ValueError("ambiguous release identity")
                    published[version] = release_id
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise CheckError("stable dv release inventory is malformed or ambiguous") from exc
        if not published:
            raise CheckError("no published stable dv releases")
        return published

    def resolve(self, version: str, release_id: int) -> Release:
        return Release(version, release_id, read_tag_commit(f"dv--v{version}"))

    def certificate(self, version: str) -> bytes:
        with tempfile.TemporaryDirectory() as directory:
            artifact = str(Path(directory) / CERTIFICATE)
            run_gh(["release", "download", f"dv--v{version}", "--repo", REPO,
                    "--pattern", CERTIFICATE, "--dir", directory], "downloading compatibility certificate")
            run_gh(["attestation", "verify", artifact, "--repo", REPO, "--signer-workflow", SIGNER,
                    "--source-ref", "refs/heads/main", "--deny-self-hosted-runners"],
                   "verifying release CI attestation")
            return Path(artifact).read_bytes()


def read_certificate(raw: bytes) -> dict:
    try:
        result = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise CheckError("compatibility certificate is unreadable") from exc
    if type(result) is not dict or raw != encode(result):
        raise CheckError("compatibility certificate is not in canonical form")
    return result


class Receipts:
    """Append to the main checkout's Git directory, available to the next session."""

    def __init__(self, git_dir: Path):
        self.directory = git_dir / RECEIPT_DIR

    def write(self, result: dict) -> str:
        self.directory.mkdir(mode=0o700, exist_ok=True)
        ident = uuid4().hex
        with tempfile.NamedTemporaryFile(dir=self.directory, delete=False) as temp:
            pending = Path(temp.name)
            try:
                temp.write(encode(result))
                temp.flush()
                os.fsync(temp.fileno())
                os.link(pending, self.directory / f"{ident}.json")
            finally:
                pending.unlink()
        return ident

    def read(self, ident: str) -> dict:
        if not RECEIPT_ID.fullmatch(ident):
            raise CheckError("invalid pre-approval receipt identity")
        try:
            return read_certificate((self.directory / f"{ident}.json").read_bytes())
        except (CheckError, OSError) as exc:
            raise CheckError("pre-approval receipt is unreadable") from exc


def verify(phase: str, pr: int, loaded: Loaded | None, checks: MergeChecks | None,
           published_code, receipts: Receipts, prior: str | None = None,
           session: str | None = None) -> tuple[dict, str]:
    """Verify both seams; success is eligibility to continue through the existing gates."""
    result = {"schema": SCHEMA, "phase": phase, "pr": pr, "session_hint": session,
              "checked_at": datetime.now(timezone.utc).isoformat(),
              "loaded": asdict(loaded) if loaded else None,
              "pull": asdict(checks.pull) if checks else None,
              "review_head": checks.review_head if checks else None,
              "review_base": checks.review_base if checks else None,
              "approval_source": checks.approval_source if checks else None,
              "prior": prior, "compatible": False, "proof": None}
    try:
        if phase not in PHASES:
            raise CheckError("unknown merge seam")
        if loaded is None:
            raise CheckError("harness has no verified session-loaded instruction and code identity")
        if checks is None:
            raise CheckError("current merge evidence is unavailable")
        pull = checks.pull
        if (not pull.open_feature or pull.repo != REPO or pull.head_repo != REPO
                or pull.number != pr or pull.base_branch != "main"
                or not pull.branch or pull.branch.startswith("release/")
                or not SHA_RE.fullmatch(pull.head) or not SHA_RE.fullmatch(pull.base)):
            raise CheckError("target is outside the routine Skills feature-merge scope")
        if not loaded.actor or checks.actor != loaded.actor or checks.exclusive_custody is not True:
            raise CheckError("acting session lacks verified exclusive merge custody")
        published = published_code.published()
        stable = max(published, key=version_key)
        result["proof"] = {"stable": stable, "certificate": None, "floor": None, "release": None}
        proof = result["proof"]
        raw = published_code.certificate(stable)
        proof["certificate"] = digest(raw)
        certificate = read_certificate(raw)
        releases = verified_interval(certificate, published)
        proof["floor"] = certificate["floor"]
        proof["release"] = asdict(releases[-1])
        for release in releases:
            if published_code.resolve(release.version, release.release_id) != release:
                raise CheckError(f"published tag identity changed for dv {release.version}")
        if published_code.published() != published:
            raise CheckError("published release inventory changed during verification")
        entry = next((row for row in certificate["interval"] if row["version"] == loaded.version),
                     None)
        if entry is None:
            raise CheckError("loaded version is below the certified floor or absent from the interval")
        proof["loaded_release"] = next(asdict(r) for r in releases if r.version == loaded.version)
        if loaded.snapshot != Snapshot(entry["plugin"], certificate["rules"]):
            raise CheckError("loaded instruction, dependency or plugin bytes do not match certification")

        if phase == "pre-merge":
            if not prior:
                raise CheckError("pre-approval compatibility receipt is missing")
            earlier = receipts.read(prior)
            if (earlier.get("schema") != SCHEMA or earlier.get("phase") != "pre-approval"
                    or earlier.get("compatible") is not True
                    or any(earlier.get(field) != result[field] for field in ("loaded", "pull", "proof"))):
                raise CheckError("actor, head, base or compatibility proof changed after pre-approval")
            if (not isinstance(checks.approval_source, str) or not checks.approval_source
                    or checks.approved_pull != pull
                    or checks.approval_receipt != prior):
                raise CheckError("exact owner approval is missing or unverifiable")
        if checks.review_head != pull.head or checks.review_base != pull.base:
            raise CheckError("reviewed head or base is stale")
        if checks.review_mergeable is not True:
            raise CheckError("MergeWren did not pass the reviewed diff")
        if checks.required_checks_pass is not True:
            raise CheckError("required checks did not pass")
        if checks.threads_clear is not True:
            raise CheckError("review threads are unresolved or unverifiable")
        result.update(compatible=True, reason="certified; continue through all ordinary merge gates")
    except (CheckError, OSError, TypeError, ValueError) as exc:
        result["reason"] = str(exc)
    return result, receipts.write(result)


def main_git_dir() -> Path:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True,
                              timeout=10).stdout.strip()

    root = Path(git("rev-parse", "--show-toplevel"))
    git_dir = Path(git("rev-parse", "--absolute-git-dir"))
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
    if (git_dir != common or root / ".git" != git_dir or git("branch", "--show-current") != "main"
            or git("remote", "get-url", "origin") not in (
                f"https://github.com/{REPO}.git", f"git@github.com:{REPO}.git")):
        raise CheckError("compatibility is limited to the Skills main checkout on main")
    return git_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("pr", type=int)
    parser.add_argument("--prior", help="pre-approval decision receipt")
    args = parser.parse_args()
    try:
        receipts = Receipts(main_git_dir())
        # Claude Code's base directory, Codex's skill path and OpenCode's registry can identify
        # an install, but they cannot attest the instruction bytes in this running context.
        # There is deliberately no caller-supplied digest, actor or gate-evidence flag.
        result, receipt = verify(args.phase, args.pr, None, None, None, receipts, args.prior,
                                 session=os.environ.get("ORCA_AGENT_SESSION_ID"))
        outcome = "compatible" if result["compatible"] else "hold"
        print(f"dv-merge-compatibility: {outcome}: {result['reason']}; receipt {receipt}")
        return 0 if result["compatible"] else 1
    except (CheckError, OSError, subprocess.SubprocessError) as exc:
        print(f"dv-merge-compatibility: hold: {exc}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
