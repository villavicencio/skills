"""Disposable Git, release provider and merge evidence tests. No live service calls."""

from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tooling"))

from certify_merge_compatibility import (BUILDER, DOTFILES_RULES, GitTrees, MANIFEST, PIN, PLUGIN,
                                         PublishedCode, REQUIRED, VERIFIER, VERSION_SCRIPTS, certify)
from merge_compatibility import (CERTIFICATE, REPO, SIGNER, CheckError, GitHub, Loaded,
                                 MergeChecks, Pull, Receipts, Release, Snapshot, encode, verify)


class ReleaseProvider:
    def __init__(self):
        self.releases = {}
        self.certificates = {}

    def publish(self, release):
        self.releases[release.version] = release

    def published(self):
        return {v: r.release_id for v, r in self.releases.items()}

    def resolve(self, version, release_id):
        release = self.releases[version]
        if release.release_id != release_id:
            raise CheckError("release replaced")
        return release

    def certificate(self, version):
        if version not in self.certificates:
            raise CheckError("no CI attestation for release")
        return encode(self.certificates[version])


class GitFixture:
    def __init__(self, path):
        self.path = path
        path.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.path), *args], check=True,
                              capture_output=True, text=True, timeout=15).stdout.strip()

    def write(self, path, body):
        target = self.path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "Fixture")
        return self.git("rev-parse", "HEAD")


class CertificateTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        directory = Path(workspace.name)
        self.skills = GitFixture(directory / "skills")
        self.dotfiles = GitFixture(directory / "dotfiles")
        for path in DOTFILES_RULES:
            self.dotfiles.write(path, f"baseline contents for {path}\n")
        self.dotfiles_commit = self.dotfiles.commit()
        for path in REQUIRED:
            self.skills.write(path, f"baseline contents for {path}\n")
        self.skills.write(PIN, self.dotfiles_commit + "\n")
        self.provider = ReleaseProvider()
        self.code = PublishedCode(GitTrees(self.skills.path), GitTrees(self.dotfiles.path))

    def publish(self, version):
        self.skills.write(MANIFEST, json.dumps({"name": "dv", "version": version}, indent=2))
        self.skills.write(PLUGIN + "skills/director-mode/SKILL.md",
                          f'---\nmetadata:\n  version: "{version}"\n---\n\nRequire owner approval.\n')
        for script in VERSION_SCRIPTS:
            self.skills.write(script, f'VERSION = "{version}"\nprint(VERSION)\n')
        release = Release(version, len(self.provider.releases) + 1, self.skills.commit())
        self.provider.publish(release)
        return release

    def certify(self, release):
        certificate = certify(self.provider, self.code.snapshot, release.version, release.commit)
        self.provider.certificates[release.version] = certificate
        return certificate

    def test_carry_certifies_every_actual_release_and_version_fields(self):
        one = self.publish("1.0.0")
        first = self.certify(one)
        # The old code only reappears in an unrelated documentation edit, which is outside
        # the tool and policy closure. Full plugin identity still changes at each version.
        self.skills.write("README.md", "Unrelated document\n")
        two = self.publish("1.0.1")
        self.certify(two)
        three = self.publish("1.1.0")
        current = self.certify(three)
        self.assertEqual(current["rules"], first["rules"])
        self.assertEqual(current["floor"], one.version)
        self.assertEqual([(e["version"], e["commit"]) for e in current["interval"]],
                         [(r.version, r.commit) for r in (one, two, three)])
        self.assertEqual(len({e["plugin"] for e in current["interval"]}), 3)
        self.assertIsNone(certify(self.provider, self.code.snapshot, three.version, two.commit))

    def test_changed_executable_dependency_advances_floor(self):
        old = self.publish("1.0.0")
        self.certify(old)
        self.skills.write(PLUGIN + "scripts/dv_latest_check.py", "changed freshness behavior\n")
        new = self.publish("1.0.1")
        certificate = self.certify(new)
        self.assertEqual(certificate["floor"], new.version)
        self.assertEqual([entry["commit"] for entry in certificate["interval"]], [new.commit])

    def test_changed_external_instruction_or_helper_advances_floor(self):
        old = self.publish("1.0.0")
        self.certify(old)
        self.dotfiles.write("bin/lib/mergewren-review.sh", "changed review parser\n")
        self.dotfiles.write("docs/agents/code-review.md", "changed policy for review threads\n")
        self.skills.write(PIN, self.dotfiles.commit() + "\n")
        new = self.publish("1.0.1")
        self.assertEqual(self.certify(new)["floor"], new.version)

    def test_same_rules_with_missing_predecessor_certificate_hold(self):
        self.publish("1.0.0")
        latest = self.publish("1.0.1")
        with self.assertRaisesRegex(CheckError, "no CI attestation"):
            self.certify(latest)

    def test_first_certificate_excludes_a_pre_verifier_release(self):
        paths = (BUILDER, PIN, VERIFIER)
        payloads = {path: (self.skills.path / path).read_text() for path in paths}
        for path in paths:
            (self.skills.path / path).unlink()
        self.publish("0.9.0")
        for path, payload in payloads.items():
            self.skills.write(path, payload)
        first = self.publish("1.0.0")
        certificate = self.certify(first)
        self.assertEqual(certificate["floor"], first.version)
        self.assertEqual([row["commit"] for row in certificate["interval"]], [first.commit])

    def test_missing_interval_or_changed_object_refuses_to_carry(self):
        one = self.publish("1.0.0")
        self.certify(one)
        two = self.publish("1.0.1")
        previous = self.certify(two)
        three = self.publish("1.0.2")
        previous["interval"][0]["commit"] = two.commit
        with self.assertRaisesRegex(CheckError, "identity changed"):
            self.certify(three)
        previous["interval"].pop(0)
        with self.assertRaisesRegex(CheckError, "complete published interval"):
            self.certify(three)

    def test_manifest_mismatch_fails_when_stable_tag_points_at_other_version(self):
        one = self.publish("1.0.0")
        latest = Release("1.0.1", 2, one.commit)
        self.provider.publish(latest)
        with self.assertRaisesRegex(CheckError, "does not carry dv"):
            self.certify(latest)

    def test_missing_required_dependency_is_a_hold(self):
        self.skills.write(PLUGIN + "scripts/dv_latest_check.py", "baseline")
        (self.skills.path / (PLUGIN + "scripts/dv_latest_check.py")).unlink()
        latest = self.publish("1.0.0")
        with self.assertRaisesRegex(CheckError, "missing compatibility dependency"):
            self.certify(latest)


class MergeTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.receipts = Receipts(Path(workspace.name))
        self.provider = ReleaseProvider()
        self.supported = Release("1.0.0", 2, "a" * 40)
        self.stable = Release("1.0.1", 3, "b" * 40)
        self.provider.publish(Release("0.9.0", 1, "c" * 40))
        self.provider.publish(self.supported)
        self.provider.publish(self.stable)
        self.certificate = {
            "schema": 1, "repository": REPO, "stable": self.stable.version,
            "floor": self.supported.version, "rules": "b" * 64,
            "interval": [
                {"version": r.version, "commit": r.commit, "release_id": r.release_id,
                 "plugin": fingerprint * 64}
                for r, fingerprint in ((self.supported, "a"), (self.stable, "c"))
            ],
        }
        self.provider.certificates[self.stable.version] = self.certificate
        self.loaded = Loaded("director-fixture", self.supported.version, Snapshot("a" * 64, "b" * 64))
        self.pull = Pull(REPO, 42, REPO, "feat/vil-123-fixture", "main",
                         "1" * 40, "2" * 40, True)
        self.checks = MergeChecks(self.pull, self.loaded.actor, True, review_head=self.pull.head,
                                  review_base=self.pull.base, review_mergeable=True,
                                  required_checks_pass=True, threads_clear=True)

    def pre_approval(self):
        result, receipt = verify("pre-approval", 42, self.loaded, self.checks,
                                 self.provider, self.receipts)
        self.assertTrue(result["compatible"], result)
        self.checks = replace(self.checks, approval_source="authenticated-original",
                              approved_pull=self.pull, approval_receipt=receipt)
        return receipt

    def test_older_certified_session_reaches_gates_with_exact_approval(self):
        before = self.pre_approval()
        result, receipt = verify("pre-merge", 42, self.loaded, self.checks, self.provider,
                                 self.receipts, before)
        self.assertTrue(result["compatible"], result)
        saved = self.receipts.read(receipt)
        self.assertEqual(saved["proof"]["floor"], self.supported.version)
        self.assertEqual(saved["proof"]["loaded_release"]["commit"], self.supported.commit)
        self.assertEqual(saved["loaded"]["actor"], "director-fixture")
        self.assertEqual(saved["approval_source"], "authenticated-original")
        self.assertEqual(saved["review_head"], self.pull.head)
        self.assertEqual(saved["review_base"], self.pull.base)

    def test_below_floor_or_unverified_holds_both_seams(self):
        before = self.pre_approval()
        for phase in ("pre-approval", "pre-merge"):
            for loaded, reason in (
                (replace(self.loaded, version="0.9.0"), "below the certified floor"),
                (replace(self.loaded, version="1.0.5"), "absent from the interval"),
                (replace(self.loaded, snapshot=Snapshot("f" * 64, "b" * 64)), "do not match"),
                (replace(self.loaded, snapshot=Snapshot("a" * 64, "f" * 64)), "do not match"),
                (None, "no verified session-loaded"),
            ):
                with self.subTest(phase=phase, loaded=loaded):
                    result, _ = verify(phase, 42, loaded, self.checks, self.provider,
                                       self.receipts, before)
                    self.assertFalse(result["compatible"])
                    self.assertIn(reason, result["reason"])

    def test_missing_stale_incomplete_or_retagged_certificate_holds_both_seams(self):
        before = self.pre_approval()
        cases = (
            ({"certificates": {}}, "no CI attestation"),
            ({"certificates": {self.stable.version: {**self.certificate, "stable": "1.0.0"}}},
             "does not match"),
            ({"certificates": {self.stable.version: {**self.certificate, "interval":
                                                    self.certificate["interval"][1:]}}},
             "complete published interval"),
            ({"releases": {**self.provider.releases, self.supported.version:
                           replace(self.supported, commit="f" * 40)}}, "tag identity changed"),
        )
        for phase in ("pre-approval", "pre-merge"):
            for drift, reason in cases:
                with self.subTest(phase=phase, reason=reason), patch.multiple(self.provider, **drift):
                    result, _ = verify(phase, 42, self.loaded, self.checks, self.provider,
                                       self.receipts, before)
                    self.assertFalse(result["compatible"])
                    self.assertIn(reason, result["reason"])

    def test_fresh_compatible_certificate_still_holds_if_proof_drifted_after_approval(self):
        before = self.pre_approval()
        new = Release("1.0.2", 4, "d" * 40)
        self.provider.publish(new)
        self.provider.certificates[new.version] = {**self.certificate, "stable": new.version,
            "interval": self.certificate["interval"] + [
                {"version": new.version, "commit": new.commit, "release_id": new.release_id,
                 "plugin": "d" * 64}]}
        result, receipt = verify("pre-merge", 42, self.loaded, self.checks, self.provider,
                                 self.receipts, before)
        self.assertFalse(result["compatible"])
        self.assertIn("proof changed", result["reason"])
        reopened = Receipts(self.receipts.directory.parent).read(receipt)
        self.assertEqual(reopened["prior"], before)
        self.assertEqual(reopened["proof"]["stable"], new.version)

    def test_independent_gates_still_hold_a_certified_session(self):
        before = self.pre_approval()
        for change, reason in (
            ({"exclusive_custody": False}, "exclusive merge custody"),
            ({"actor": "wrong-director"}, "exclusive merge custody"),
            ({"approval_source": None}, "owner approval"),
            ({"approval_receipt": "1" * 32}, "owner approval"),
            ({"approved_pull": None}, "owner approval"),
            ({"approved_pull": replace(self.pull, head="3" * 40)}, "owner approval"),
            ({"approved_pull": replace(self.pull, base="3" * 40)}, "owner approval"),
            ({"review_head": "3" * 40}, "reviewed head or base"),
            ({"review_base": "3" * 40}, "reviewed head or base"),
            ({"review_mergeable": False}, "MergeWren"),
            ({"required_checks_pass": False}, "required checks"),
            ({"threads_clear": False}, "review threads"),
            ({"pull": replace(self.pull, base="3" * 40)}, "base or compatibility proof"),
        ):
            with self.subTest(reason=reason):
                result, _ = verify("pre-merge", 42, self.loaded, replace(self.checks, **change),
                                   self.provider, self.receipts, before)
                self.assertFalse(result["compatible"])
                self.assertIn(reason, result["reason"])

    def test_excluded_pr_routes_hold(self):
        for change in ({"branch": "release/dv-v1.2.3"}, {"repo": "someone/other"},
                       {"head_repo": "someone/fork"}, {"open_feature": False}):
            result, _ = verify("pre-approval", 42, self.loaded,
                               replace(self.checks, pull=replace(self.pull, **change)),
                               self.provider, self.receipts)
            self.assertIn("outside", result["reason"])

    def test_main_entry_point_never_accepts_claimed_loaded_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            worktree = GitFixture(Path(directory) / "skills")
            worktree.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
            command = [sys.executable, "-I", str(ROOT / PLUGIN / "scripts/merge_compatibility.py")]
            for phase in ("pre-approval", "pre-merge"):
                check = subprocess.run([*command, phase, "42"], cwd=worktree.path,
                                       capture_output=True, text=True)
                self.assertEqual(check.returncode, 1)
                self.assertIn("no verified session-loaded", check.stdout)
                receipt = check.stdout.strip().split()[-1]
                saved = Receipts(worktree.path / ".git").read(receipt)
                self.assertFalse(saved["compatible"])
                self.assertEqual(saved["phase"], phase)


class AttestationTests(unittest.TestCase):
    def test_certificate_requires_canonical_ci_signature(self):
        def gh(args, _):
            if args[:2] == ["release", "download"]:
                Path(args[args.index("--dir") + 1], CERTIFICATE).write_bytes(b"unverified artifact")
                return ""
            self.assertEqual(args[:2], ["attestation", "verify"])
            self.assertEqual(args[args.index("--signer-workflow") + 1], SIGNER)
            self.assertEqual(args[args.index("--source-ref") + 1], "refs/heads/main")
            self.assertIn("--deny-self-hosted-runners", args)
            raise CheckError("invalid CI signature")

        with patch("merge_compatibility.run_gh", side_effect=gh):
            with self.assertRaisesRegex(CheckError, "invalid CI signature"):
                GitHub().certificate("1.0.0")


if __name__ == "__main__":
    unittest.main()
