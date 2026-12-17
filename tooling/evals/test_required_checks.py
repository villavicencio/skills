#!/usr/bin/env python3
"""Runs dv:director-mode's required_checks.py (gate 2 of the pre-merge recheck) against a stand-in
`gh`, never GitHub.

The stand-in is the one pattern test_head_wait.py uses: a `gh` first on PATH that answers from
recorded fixtures (a JSON file mapping each API path to [exit code, stdout, stderr], shaped as
`gh api` answers: an HTTP error exits 1 with the JSON body on stdout and `gh: <message> (HTTP
<code>)` on stderr) and logs every argv. It refuses anything but a plain `gh api <path>`, so a
flag that would make a write (-X, -f, -F, --input) fails the run, and every case also checks the
log. Paths not in the fixture answer 404 Not Found, so a wrong path (an unencoded base, a page
that isn't asked for) shows as a hold, not a pass.

Cases (each name is printed with ok or FAIL):
  declared gates: all green; skipped by its own condition; pending; fail, cancelled, timed out;
  missing; on page 2 of the check runs; from the wrong app; an identity that can't be verified;
  met only by a commit status (never); the PASS line naming each gate; a comma in a gate's name;
  precedence (fail, then hold, then not yet);
  configured requirements other than the provable kind (each holds with exactly `configured
  requirements: verify by hand`, every declared gate green): classic contexts, classic checks[] of
  another name or app, a classic answer of a shape the script doesn't know, a
  required_status_checks rule of another kind (also on page 2 of the rules), a workflows rule,
  code_scanning, merge_queue and required_deployments rules, an unknown rule type, an untyped
  rule, a rule that is not an object; no requirement at all (no protection, no rules, an empty
  classic answer, harmless rule types): PASS; unreadable reads, each with its own reason (a rules
  page, protection 403, another 404, 5xx, output that isn't JSON); a slash in the base name (the
  encoded path is what is read); the head or the base not the given one;
  the head's workflow runs: a required job in a workflow run GitHub doesn't evaluate for a PR; the
  newest suite of a workflow decides, from the run inventory (a newer pending run is NOT YET; a
  newer run with no job yet is NOT YET while incomplete and a HOLD when finished; an old green
  suite never passes for it); a rerun of an older suite (same suite and run id, new attempt) does
  not become the newest and is judged on its current attempt; an inventory or a suite that can't
  be read;
  --strict: the real job from its workflow file, `success` exactly (skipped and neutral hold); a
  same-name job from another workflow; trusted provenance (event pull_request_target, this PR,
  the reviewed head, the verified base);
  bad arguments, a crash, and the script making no write;
  the provable kind of configured requirement (VIL-1546): a required check pinned to GitHub
  Actions that names exactly one declared gate, with the branch not required up to date, passes
  once that gate is proven and the test merge commit has no check result (a configured `pr-check`
  from classic protection, a ruleset or both; a configured `validate`); its gate pending is NOT
  YET, failed is FAIL, missing or held is a HOLD; it holds with exactly `configured requirements:
  verify by hand` for another check name, another app, any source, the up-to-date setting, a mix
  with another kind, a name declared twice, and a test merge commit with a check result; an
  unreadable rules page, protection answer or test merge commit holds with its own reason.

Mutation checks: for each feature, a scratch copy of the script with that one line (or two) changed
must make the cases that cover the feature fail, and the real script passes them. A mutant whose
line has moved fails the test, so the check can't go vacuous.

Stdlib only, no network.

    python3 tooling/evals/test_required_checks.py [path/to/required_checks.py]
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "scripts" / "required_checks.py"
REPO, PR = "acme/widgets", "7"
HEAD = "1234567890abcdef1234567890abcdef12345678"
MERGE = "fedcba9876543210fedcba9876543210fedcba98"  # the PR's test merge commit (merge_commit_sha)
ACTIONS = (15368, "github-actions")
OTHER = (999, "evil-app")
GATES = ("validate", "dry-run")
GATE_FILE = ".github/workflows/release-notes-gate.yml"
STRICT = ["--strict", f"{GATE_FILE}=pr-check"]  # the skills repo's release-notes gate
CONFIGURED = "configured requirements: verify by hand"

failures: list = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name + (f"\n     {detail}" if detail else ""))


# ------------------------------------------------------------------------------ the stand-in gh

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
argv = sys.argv[1:]
with open(os.environ["FAKE_GH_LOG"], "a") as fh:
    fh.write(json.dumps(argv) + "\n")
if len(argv) != 2 or argv[0] != "api":
    sys.stderr.write("fake gh: not a plain `gh api <path>` read\n")
    sys.exit(99)
with open(os.environ["FAKE_GH_FIXTURE"]) as fh:
    fixture = json.load(fh)
code, out, err = fixture.get(argv[1], [1, '{"message":"Not Found","status":"404"}',
                                       "gh: Not Found (HTTP 404)\n"])
sys.stdout.write(out)
sys.stderr.write(err)
sys.exit(code)
'''
NOT_PROTECTED = [1, '{"message":"Branch not protected","documentation_url":"x","status":"404"}',
                 "gh: Branch not protected (HTTP 404)\n"]


def go(script: Path, fixture: dict, *args: str, head: str = HEAD, base: str = "main",
       pr: str = PR) -> dict:
    """One run of the script with the stand-in gh. The result: code, out, err, log (argv lists)."""
    root = Path(tempfile.mkdtemp(prefix="rc-test-"))
    try:
        (root / "bin").mkdir()
        gh = root / "bin" / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        (root / "fixture.json").write_text(json.dumps(fixture))
        env = dict(os.environ, FAKE_GH_FIXTURE=str(root / "fixture.json"),
                   FAKE_GH_LOG=str(root / "log.jsonl"),
                   PATH=f"{root / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}")
        p = subprocess.run([sys.executable, "-I", str(script), "--repo", REPO, "--pr", pr,
                            "--head", head, "--base", base, *args], capture_output=True,
                           text=True, env=env, timeout=120)
        log = root / "log.jsonl"
        lines = log.read_text().splitlines() if log.exists() else []
        return {"code": p.returncode, "out": p.stdout.strip(), "err": p.stderr,
                "log": [json.loads(l) for l in lines]}
    finally:
        shutil.rmtree(root, ignore_errors=True)


def problems(r: dict, code: int, *has: str, hasnt: tuple = (), exact: str | None = None) -> list:
    """What differs from the expected exit code and words in the one-line summary."""
    out = []
    if r["code"] != code:
        out.append(f"exit {r['code']}, wanted {code}: {r['out']} {r['err'][-200:]}")
    out += [f"summary lacks {w!r}: {r['out']}" for w in has if w not in r["out"]]
    out += [f"summary has {w!r}: {r['out']}" for w in hasnt if w in r["out"]]
    if exact is not None and r["out"] != exact:
        out.append(f"summary is {r['out']!r}, not {exact!r}")
    if len(r["out"].splitlines()) > 1 and code != 2:
        out.append("more than one stdout line")
    out += [f"not a plain read: {a}" for a in r["log"]
            if len(a) != 2 or a[0] != "api" or a[1].startswith("-")]
    return out


# ------------------------------------------------------------------------------ fixtures


def iso(t: int) -> str:
    return f"2026-12-08T10:{t:02d}:00Z"


def run(name: str, conclusion: str = "success", status: str = "completed", app=ACTIONS,
        wf: str = "ci", event: str = "pull_request", t: int = 1, started: int | None = None,
        attempt: int = 1, links="ok") -> dict:
    """A check run. For a GitHub Actions run, `wf` is its workflow file (.github/workflows/<wf>.yml)
    and `event`, `t` (the workflow run's creation, in minutes), `started` (its latest attempt's
    start) and `attempt` describe its workflow run; the jobs of one wf, event and t share a check
    suite. `links` is the run's pull_requests: "ok" (this PR, the base, the head) or a list of
    (number, base, head)."""
    suite = int(hashlib.sha1(f"{wf}|{event}|{t}".encode()).hexdigest()[:7], 16)
    cid = 10 ** 9 + int(hashlib.sha1(f"{name}|{suite}|{attempt}".encode()).hexdigest()[:7], 16)
    return {"id": cid, "name": name, "status": status, "app": None if app is None else
            {"id": app[0], "slug": app[1]}, "check_suite": {"id": suite},
            "conclusion": conclusion if status == "completed" else None,
            "_wf": {"suite": suite, "wf": wf, "event": event, "t": t,
                    "started": t if started is None else started, "attempt": attempt,
                    "links": links, "status": None}}


def wfrun(wf: str = "ci", event: str = "pull_request", t: int = 1, status: str = "in_progress",
          started: int | None = None, attempt: int = 1, links="ok") -> dict:
    """A workflow run of the head's inventory that has no check run yet."""
    suite = int(hashlib.sha1(f"{wf}|{event}|{t}".encode()).hexdigest()[:7], 16)
    return {"suite": suite, "wf": wf, "event": event, "t": t,
            "started": t if started is None else started, "attempt": attempt, "links": links,
            "status": status}


def jobspec(name: str, status: str = "queued", conclusion=None, attempt: int = 2,
            wf: str = "ci", event: str = "pull_request", t: int = 1) -> dict:
    """A job of a workflow run's attempt that the check-run list doesn't show (as an attempt that
    was just queued, or whose check run `filter=latest` doesn't return)."""
    w = wfrun(wf, event, t)
    jid = 2 * 10 ** 9 + int(hashlib.sha1(f"{name}|{w['suite']}|{attempt}".encode()).hexdigest()[:7],
                            16)
    return {"suite": w["suite"], "job": {"id": jid, "name": name, "run_attempt": attempt,
                                         "status": status, "conclusion": conclusion,
                                         "check_run_url": f"https://api.github.com/x/check-runs/{jid}"}}


def inventory(runs: list, wfruns: list, base: str, pr: str = PR, jobs: list = ()) -> dict:
    """The head's workflow runs, as `actions/runs?head_sha=` answers: one per check suite of a
    GitHub Actions check run, plus the wfruns; and the jobs list of each run's current attempt (the
    highest attempt of its check runs and jobspecs)."""
    suites: dict = {}
    for r in runs:
        if r["app"] and r["app"]["id"] == ACTIONS[0]:
            w = dict(r["_wf"])
            done = r["status"] == "completed"
            prev = suites.get(w["suite"])
            w["status"] = "completed" if done and (prev is None or prev["status"] == "completed") \
                else "in_progress"
            w["attempt"] = max(w["attempt"], prev["attempt"] if prev else 1)
            suites[w["suite"]] = w
    for w in wfruns:
        suites[w["suite"]] = w
    for j in jobs:
        if j["suite"] in suites:
            suites[j["suite"]]["attempt"] = max(suites[j["suite"]]["attempt"],
                                                j["job"]["run_attempt"])
    attempt_jobs = {}
    for r in runs:
        if r["app"] and r["app"]["id"] == ACTIONS[0]:
            w = suites[r["_wf"]["suite"]]
            if r["_wf"]["attempt"] == w["attempt"]:
                attempt_jobs.setdefault(w["suite"], []).append({
                    "id": r["id"], "name": r["name"], "run_attempt": w["attempt"],
                    "status": r["status"], "conclusion": r["conclusion"],
                    "check_run_url": f"https://api.github.com/x/check-runs/{r['id']}"})
    for j in jobs:
        if j["job"]["run_attempt"] == suites[j["suite"]]["attempt"]:
            attempt_jobs.setdefault(j["suite"], []).append(j["job"])
    out = {}
    for w in suites.values():
        out.update(paged(f"repos/{REPO}/actions/runs/{w['suite'] + 1}/attempts/{w['attempt']}/jobs",
                         attempt_jobs.get(w["suite"], []), "jobs"))
    records = []
    for w in suites.values():
        links = [(int(pr), base, HEAD)] if w["links"] == "ok" else w["links"]
        records.append({
            "id": w["suite"] + 1, "check_suite_id": w["suite"],
            "path": f".github/workflows/{w['wf']}.yml", "event": w["event"],
            "created_at": iso(w["t"]), "run_started_at": iso(w["started"]),
            "run_attempt": w["attempt"], "status": w["status"], "head_sha": HEAD,
            "pull_requests": [{"number": n, "base": {"ref": b}, "head": {"sha": h}}
                              for n, b, h in links]})
    out.update(paged(f"repos/{REPO}/actions/runs", records, "workflow_runs",
                     extra=f"head_sha={HEAD}&"))
    return out


# The two shapes below follow GitHub's REST docs, fetched 2026-12-08 23:46 UTC:
# - a ruleset's required_status_checks rule ("Get all repository rulesets" and the create/update
#   ruleset sections of https://docs.github.com/en/rest/repos/rules; "Get rules for a branch" there
#   lists its rules as bare objects): `type` "required_status_checks", `parameters` with
#   `required_status_checks` (required; each item `context`, required string, and
#   `integration_id`, an optional integer, "The optional integration ID that this status check
#   must originate from"), `strict_required_status_checks_policy` (required boolean) and
#   `do_not_enforce_on_create` (boolean);
# - classic protection's answer ("Get status checks protection",
#   https://docs.github.com/en/rest/branches/branch-protection#get-status-checks-protection):
#   `contexts` (required, array of string) and `checks` (required, array of objects, each
#   `context`, required string, and `app_id`, required, integer or null), with `strict`.


def rule(*entries, strict: bool = False) -> dict:
    """A required_status_checks rule; each entry (context, integration id or None, which leaves
    the optional integration_id out)."""
    return {"type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": strict, "do_not_enforce_on_create": False,
        "required_status_checks": [{"context": c} if i is None else
                                   {"context": c, "integration_id": i} for c, i in entries]}}


def classic(*entries, contexts=None, strict=False) -> list:
    """Classic protection's answer; each entry (context, app id or None). `strict` is the
    "require branches to be up to date" setting; the string "absent" leaves the field out."""
    body = {"contexts": [c for c, _ in entries] if contexts is None else contexts,
            "checks": [{"context": c, "app_id": i} for c, i in entries]}
    if strict != "absent":
        body["strict"] = strict
    return [0, json.dumps(body), ""]


def filler_rules(n: int = 100) -> list:
    return [{"type": "deletion"} for _ in range(n)]


def paged(path: str, items: list, key: str | None = None, size: int = 100,
          extra: str = "") -> dict:
    chunks = [items[i:i + size] for i in range(0, len(items), size)] or [[]]
    if len(chunks[-1]) == size:
        chunks.append([])  # the script stops at a short page
    return {f"{path}?{extra}per_page=100&page={n}": [0, json.dumps(
        c if key is None else {"total_count": len(items), key: c}), ""]
        for n, c in enumerate(chunks, 1)}


def world(base: str = "main", prot=None, rules=(), runs=(), statuses=(), pr_head: str = HEAD,
          wfruns=(), pr: str = PR, jobs=(), merge=MERGE, merge_runs=(),
          merge_statuses=()) -> dict:
    """The recorded answers for a PR into `base`. prot: None is "Branch not protected", else the
    [exit, stdout, stderr] triple (`classic(...)` builds a good one). `merge` is the PR's
    merge_commit_sha (the test merge commit, docs "Get a pull request"), and merge_runs and
    merge_statuses the check runs and commit statuses on it (none by default)."""
    enc = quote(base, safe="")
    fx = {f"repos/{REPO}/pulls/{pr}": [0, json.dumps({"base": {"ref": base},
                                                       "head": {"sha": pr_head},
                                                       "merge_commit_sha": merge}), ""],
          f"repos/{REPO}/branches/{enc}/protection/required_status_checks": prot or NOT_PROTECTED}
    if isinstance(merge, str):
        fx.update(paged(f"repos/{REPO}/commits/{merge}/check-runs",
                        [{k: v for k, v in r.items() if k != "_wf"} for r in merge_runs],
                        "check_runs"))
        fx.update(paged(f"repos/{REPO}/commits/{merge}/status", list(merge_statuses), "statuses"))
    fx.update(paged(f"repos/{REPO}/rules/branches/{enc}", list(rules)))
    fx.update(paged(f"repos/{REPO}/commits/{HEAD}/check-runs",
                    [{k: v for k, v in r.items() if k != "_wf"} for r in runs], "check_runs"))
    fx.update(inventory(list(runs), list(wfruns), base, pr, list(jobs)))
    fx.update(paged(f"repos/{REPO}/commits/{HEAD}/status", list(statuses), "statuses"))
    return fx


def req(*names: str) -> list:
    return [x for n in names for x in ("--require", n)]


def green(*names: str) -> list:
    return [run(n) for n in names]


# ------------------------------------------------------------------------------ the cases
# Each returns the problems it found (none: the case passes). `s` is the script under test.


def case_all_green(s):
    fx = world(runs=green(*GATES) + [run("extra", "skipped"), run("n", "neutral")])
    return problems(go(s, fx, *req(*GATES)), 0, "PASS", "validate", "dry-run", "on main")


def case_skipped_declared(s):
    fx = world(runs=[run("deploy", "skipped"), run("build")])
    return problems(go(s, fx, *req("deploy")), 0, "PASS", "deploy")


def case_success_only(s):
    args = ("--success-only", *req("build"))
    out = problems(go(s, world(runs=[run("build")]), *args), 0, "PASS", "build")
    out += problems(go(s, world(runs=[run("build")]), "--success-only"), 2, hasnt=("PASS",))
    for conclusion in ("skipped", "neutral"):
        for field in ("jobs", "check_runs"):
            fx = world(runs=[run("build")])
            suffix = "/jobs?" if field == "jobs" else f"/commits/{HEAD}/check-runs?"
            key, = [k for k in fx if suffix in k]
            data = json.loads(fx[key][1])
            data[field][0]["conclusion"] = conclusion
            fx[key][1] = json.dumps(data)
            out += problems(go(s, fx, *args), 5, "HOLD", conclusion, hasnt=("PASS",))
    return out


def case_pending(s):
    fx = world(runs=[run("build", status="in_progress"), run("lint")])
    out = problems(go(s, fx, *req("build")), 3, "NOT YET", "build")
    fx = world(runs=[run("build"), run("slow", status="queued")])
    return out + problems(go(s, fx, *req("build")), 3, "NOT YET", "slow")


def case_fail(s):
    out = []
    for conclusion in ("failure", "cancelled", "timed_out"):
        fx = world(runs=[run("build"), run("lint", conclusion)])
        out += problems(go(s, fx, *req("build")), 4, "FAIL", f"lint {conclusion}")
    fx = world(runs=[run("build")], statuses=[{"context": "ci/x", "state": "failure"}])
    return out + problems(go(s, fx, *req("build")), 4, "FAIL", "ci/x")


def case_missing(s):
    fx = world(runs=[run("build")])
    return problems(go(s, fx, *req("build", "deploy-check")), 5, "HOLD", "deploy-check",
                    "not registered")


def case_runs_page2(s):
    fillers = [run(f"filler-{i}") for i in range(100)]
    fx = world(runs=fillers + [run("needle")])
    out = problems(go(s, fx, *req("needle")), 0, "PASS", "needle")
    fx = world(runs=fillers + [run("needle", "failure")])
    return out + problems(go(s, fx, *req("needle")), 4, "FAIL", "needle")


def case_slash_base(s):
    enc = "release%2F1.0"
    fx = world(base="release/1.0", runs=[run("build")])
    r = go(s, fx, *req("build"), base="release/1.0")
    paths = [a[1] for a in r["log"]]
    out = problems(r, 0, "PASS")
    for want in (f"repos/{REPO}/branches/{enc}/protection/required_status_checks",
                 f"repos/{REPO}/rules/branches/{enc}?per_page=100&page=1"):
        if want not in paths:
            out.append(f"never read {want}: {paths}")
    return out + [f"unencoded base read: {p}" for p in paths if "release/1.0" in p]


def case_wrong_app(s):
    """A same-name check from another app never counts as a declared gate."""
    out = problems(go(s, world(runs=[run("build", app=(222, "other"))]), *req("build")), 5,
                   "HOLD", "build", "another app", hasnt=("PASS",))
    fx = world(runs=[run("build", app=(222, "other")), run("build", t=2)])
    return out + problems(go(s, fx, *req("build")), 0, "PASS", "build")


def case_unverifiable_identity(s):
    out = problems(go(s, world(runs=[run("build", app=None)]), *req("build")), 5, "HOLD",
                   "build", "can't be verified")
    fx = world(runs=[run("build", app=(15368, "not-actions"))])
    return out + problems(go(s, fx, *req("build")), 5, "HOLD", "build", "can't be verified")


def case_status_not_a_gate(s):
    """A commit status can fail or delay the gate but never satisfies a declared gate."""
    out = problems(go(s, world(runs=[run("lint")], statuses=[{"context": "build",
                                                              "state": "success"}]),
                      *req("build")), 5, "HOLD", "build", "not registered")
    fx = world(runs=[run("build")], statuses=[{"context": "ci/x", "state": "pending"}])
    return out + problems(go(s, fx, *req("build")), 3, "NOT YET", "ci/x")


def case_no_requirement_passes(s):
    """Nothing configured: no protection (404), no rules, an empty classic answer, harmless rules."""
    gates = green(*GATES)
    out = problems(go(s, world(runs=gates), *req(*GATES)), 0, "PASS", "validate", "dry-run")
    empty = [0, json.dumps({"strict": True, "contexts": [], "checks": []}), ""]
    out += problems(go(s, world(prot=empty, runs=gates), *req(*GATES)), 0, "PASS")
    harmless = [{"type": t} for t in ("deletion", "pull_request", "non_fast_forward",
                                      "required_signatures")]
    return out + problems(go(s, world(rules=harmless, runs=gates), *req(*GATES)), 0, "PASS")


def case_other_protection_error(s):
    """An unreadable protection answer holds with its own reason, not the configured one."""
    out = []
    for answer in ([1, '{"message":"Not Found"}', "gh: Not Found (HTTP 404)\n"],
                   [1, '{"message":"Branch not found"}', "gh: Branch not found (HTTP 404)\n"],
                   [1, '{"message":"Upgrade"}', "gh: Upgrade to GitHub Pro (HTTP 403)\n"],
                   [1, "", "gh: Server Error (HTTP 500)\n"], [0, "not json", ""]):
        fx = world(prot=answer, runs=green(*GATES))
        out += problems(go(s, fx, *req(*GATES)), 5, "HOLD", "classic protection",
                        hasnt=(CONFIGURED, "PASS"))
    return out


def case_unreadable_rules_page(s):
    """An unreadable rules page holds with its own reason (an error, not JSON, a wrong shape)."""
    out = []
    gates = green(*GATES)
    for broken in ([1, "", "gh: Server Error (HTTP 502)\n"], [0, "<html>not json", ""],
                   [0, json.dumps({"not": "a list"}), ""]):
        fx = world(rules=filler_rules(), runs=gates)
        fx[f"repos/{REPO}/rules/branches/main?per_page=100&page=2"] = broken
        out += problems(go(s, fx, *req(*GATES)), 5, "HOLD", "rules can't be read",
                        hasnt=("PASS",))
    fx = world(runs=gates)
    fx[f"repos/{REPO}/rules/branches/main?per_page=100&page=1"] = [1, "", "gh: Forbidden (HTTP 403)\n"]
    out += problems(go(s, fx, *req(*GATES)), 5, "HOLD", "rules can't be read")
    fx = world(runs=[run("build")] * 3)  # a check-run list that doesn't add up to its count
    fx[f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100&page=1"] = [0, json.dumps(
        {"total_count": 5, "check_runs": [run("build")]}), ""]
    return out + problems(go(s, fx, *req("build")), 5, "HOLD", "check-runs")


def hold_configured(s, **kw):
    """A configured requirement holds with exactly the one reason, every declared gate green."""
    r = go(s, world(runs=green(*GATES), **kw), *req(*GATES))
    return problems(r, 5, exact=f"HOLD: {CONFIGURED}") + \
        ([] if "diagnostic:" in r["err"] else ["no diagnostic on stderr"])


def case_classic_contexts(s):
    return hold_configured(s, prot=classic(("validate", None), ("lint", None))) + \
        hold_configured(s, prot=classic(contexts=["lint"]))


def case_classic_checks(s):
    # VIL-1546: classic(("validate", 15368)) alone used to be here. `validate` is a declared gate
    # of this call and the requirement names GitHub Actions, so it is now the provable kind
    # (case_configured_require_gate_proven); beside a second required check that is not a
    # declared gate (`lint`), it still holds
    return hold_configured(s, prot=classic(("lint", 111))) + \
        hold_configured(s, prot=classic(("validate", 15368), ("lint", 15368))) + \
        hold_configured(s, prot=classic(("lint", None), ("x", 222)))


def case_classic_ambiguous(s):
    return hold_configured(s, prot=[0, json.dumps(["not", "an object"]), ""]) + \
        hold_configured(s, prot=[0, json.dumps({"strict": True}), ""]) + \
        hold_configured(s, prot=[0, "null", ""])


def case_rsc_rule(s):
    out = hold_configured(s, rules=[rule(("lint", None))]) + \
        hold_configured(s, rules=[rule(("validate", 111))])
    # a required_status_checks rule on page 2 of the rules is read
    return out + hold_configured(s, rules=filler_rules() + [rule(("p2-check", None))])


def case_workflows_rule(s):
    rw = {"type": "workflows", "parameters": {"workflows": [{"path": ".github/workflows/x.yml",
                                                             "repository_id": 1}]}}
    return hold_configured(s, rules=[rw]) + hold_configured(s, rules=filler_rules() + [rw])


def case_other_requirement_rules(s):
    out = []
    for kind in ("code_scanning", "merge_queue", "required_deployments"):
        out += hold_configured(s, rules=[{"type": kind, "parameters": {}}])
    return out


def case_unknown_rule_type(s):
    return hold_configured(s, rules=[{"type": "frobnicate"}]) + \
        hold_configured(s, rules=[{"type": "workflows_v2", "parameters": {}}])


def case_untyped_rule(s):
    out = []
    for bad in ({"parameters": {}}, {"type": ""}, {"type": "  "}, {"type": 5}, {"type": None},
                "not an object", None):
        out += hold_configured(s, rules=[bad])
    return out


def case_declared_gates(s):
    """The declared gates with no rules at all: required, and only from GitHub Actions."""
    gates = green(*GATES)
    out = problems(go(s, world(runs=gates), *req(*GATES)), 0, "PASS", "dry-run", "validate")
    out += problems(go(s, world(runs=gates[:1] + [run("lint")]), *req(*GATES)), 5, "HOLD",
                    "dry-run", "not registered")
    wrong = [run("validate", app=OTHER), run("dry-run")]
    return out + problems(go(s, world(runs=wrong), *req(*GATES)), 5, "HOLD", "validate",
                          "another app")


def case_head_not_reviewed(s):
    fx = world(runs=[run("build")], pr_head="f" * 40)
    return problems(go(s, fx, *req("build")), 5, "HOLD", "not the reviewed head")


def case_base_changed(s):
    """The PR's base differs from the verified base at the same head: hold."""
    fx = world(base="release/2", runs=[run("build")])
    out = problems(go(s, fx, *req("build"), base="main"), 5, "HOLD", "base is release/2",
                   "verified base main", hasnt=("PASS",))
    return out + problems(go(s, world(runs=[run("build")]), *req("build"), base="main"), 0,
                          "PASS", "on main")


def case_no_result_at_all(s):
    return problems(go(s, world(), *req()), 5, "HOLD", "no check result")


def case_unknown_state(s):
    fx = world(runs=[run("build", "mystery")])
    return problems(go(s, fx, *req("build")), 5, "HOLD", "build")


def case_precedence(s):
    out = []
    # a failure beats a configured-requirement hold and a missing gate
    fx = world(prot=classic(contexts=["lint"]), runs=[run("bad", "failure"), run("build")])
    out += problems(go(s, fx, *req("build", "gone")), 4, "FAIL", "bad")
    # a hold (configured, or a missing gate) beats a pending check
    fx = world(prot=classic(contexts=["lint"]), runs=[run("build"), run("slow", status="queued")])
    out += problems(go(s, fx, *req("build")), 5, "HOLD", CONFIGURED)
    fx = world(runs=[run("slow", status="queued")])
    return out + problems(go(s, fx, *req("gone")), 5, "HOLD", "gone")


def case_event_not_evaluated(s):
    """A green run from a workflow_dispatch (manual) run is not evidence; the evaluated events are."""
    out = []
    manual = run("validate", event="workflow_dispatch")
    out += problems(go(s, world(runs=[manual]), *req("validate")), 5, "HOLD", "validate",
                    "workflow_dispatch", hasnt=("PASS",))
    out += problems(go(s, world(runs=[manual, run("validate", t=2)]), *req("validate")), 0,
                    "PASS")  # a manual run beside a real one changes nothing
    for event in ("push", "pull_request", "pull_request_target", "pull_request_review",
                  "deployment", "deployment_status"):
        out += problems(go(s, world(runs=[run("validate", event=event)]), *req("validate")), 0,
                        "PASS")
    for event in ("schedule", "merge_group", "workflow_run"):
        out += problems(go(s, world(runs=[run("validate", event=event)]), *req("validate")), 5,
                        "HOLD", event)
    # not evidence, but still a check at the head: it fails or delays the gate
    out += problems(go(s, world(runs=[run("validate"), run("x", "failure",
                                                           event="workflow_dispatch")]),
                       *req("validate")), 4, "FAIL", "x failure")
    return out + problems(go(s, world(runs=[run("validate"), run("x", status="queued",
                                                                 event="workflow_dispatch")]),
                             *req("validate")), 3, "NOT YET", "x queued")


def case_newest_suite_decides(s):
    """Of one workflow file's eligible runs at the head, only the newest decides."""
    out = []
    # a stale green run, a newer run still pending: NOT YET (nothing failed, nothing missing)
    fx = world(runs=[run("validate", t=1), run("validate", status="in_progress", t=2)])
    out += problems(go(s, fx, *req("validate")), 3, "NOT YET", "validate pending", hasnt=("PASS",))
    # an old failure, a newer green run: the old one is superseded
    fx = world(runs=[run("validate", "failure", t=1), run("validate", t=2)])
    out += problems(go(s, fx, *req("validate")), 0, "PASS", "validate")
    # an old green run, a newer failure
    fx = world(runs=[run("validate", t=1), run("validate", "failure", t=2)])
    out += problems(go(s, fx, *req("validate")), 4, "FAIL", "validate failed")
    # a manual run newer than the real one supersedes nothing
    fx = world(runs=[run("validate", t=1), run("other", event="workflow_dispatch", t=9)])
    out += problems(go(s, fx, *req("validate")), 0, "PASS", "validate")
    # two jobs of one suite share its order: both are current
    fx = world(runs=[run("validate", t=2), run("dry-run", t=2), run("dry-run", "failure", t=1)])
    out += problems(go(s, fx, *req("validate", "dry-run")), 0, "PASS", "dry-run")
    # another workflow's job of the same name is its own group: both are read
    fx = world(runs=[run("validate", wf="a", t=2), run("validate", "failure", wf="b", t=1)])
    return out + problems(go(s, fx, *req("validate")), 4, "FAIL")


def case_missing_job_window(s):
    """The newest run of the workflow has no job registered yet: never a pass on an older suite."""
    out = []
    old = run("validate", t=1)
    # the newer run is in the head's inventory only: incomplete, so NOT YET
    out += problems(go(s, world(runs=[old], wfruns=[wfrun(t=2, status="in_progress")]),
                       *req("validate")), 3, "NOT YET", "no such job yet", hasnt=("PASS",))
    out += problems(go(s, world(runs=[old], wfruns=[wfrun(t=2, status="queued")]),
                       *req("validate")), 3, "NOT YET")
    # it finished without the job: a HOLD
    out += problems(go(s, world(runs=[old], wfruns=[wfrun(t=2, status="completed")]),
                       *req("validate")), 5, "HOLD", "finished without it", hasnt=("PASS",))
    # a newer suite that holds another job but not this one
    fx = world(runs=[old, run("other", status="in_progress", t=2)])
    out += problems(go(s, fx, *req("validate")), 3, "NOT YET")
    # a newer run of another workflow file doesn't matter
    return out + problems(go(s, world(runs=[old], wfruns=[wfrun(wf="other", t=2)]),
                             *req("validate")), 0, "PASS")


def case_rerun_of_older_suite(s):
    """A rerun keeps its suite and run id and moves only its start: it stays older, and is judged on
    its current attempt."""
    out = []
    # the older suite was rerun (attempt 2, started later than the newer suite was created): the
    # newer suite is still the newest, so its failure decides
    rerun = run("validate", t=1, started=5, attempt=2)
    fx = world(runs=[rerun, run("validate", "failure", t=3)])
    out += problems(go(s, fx, *req("validate")), 4, "FAIL", "validate failed")
    # a lone suite whose attempt 2 passed (check runs are the latest attempt): PASS
    out += problems(go(s, world(runs=[rerun]), *req("validate")), 0, "PASS", "validate")
    # the newer suite pending still holds the gate back while the older one was rerun
    fx = world(runs=[rerun, run("validate", status="in_progress", t=3)])
    return out + problems(go(s, fx, *req("validate")), 3, "NOT YET")


def case_rerun_attempt_queued(s):
    """An old green check, its workflow run now on attempt 2 with the job queued: never a pass."""
    out = []
    old = run("validate", t=1, attempt=1)
    for status in ("queued", "in_progress", "waiting"):
        fx = world(runs=[old], jobs=[jobspec("validate", status=status, attempt=2)])
        out += problems(go(s, fx, *req("validate")), 3, "NOT YET", "validate pending",
                        hasnt=("PASS",))
    # attempt 2 has no job of that name yet, and its run is incomplete
    fx = world(runs=[old], wfruns=[wfrun(t=1, attempt=2, status="in_progress")])
    out += problems(go(s, fx, *req("validate")), 3, "NOT YET", "attempt 2", hasnt=("PASS",))
    # ...and finished without it: a hold
    fx = world(runs=[old], wfruns=[wfrun(t=1, attempt=2, status="completed")])
    return out + problems(go(s, fx, *req("validate")), 5, "HOLD", "finished without it")


def case_rerun_attempt_failed(s):
    """An old green check, attempt 2 of its run completed as a failure: FAIL, never a pass."""
    out = []
    old = run("validate", t=1, attempt=1)
    # the check-run list still shows only the old green one (the failed job is in attempt 2's list)
    fx = world(runs=[old], jobs=[jobspec("validate", "completed", "failure", attempt=2)])
    out += problems(go(s, fx, *req("validate")), 4, "FAIL", "validate failed", hasnt=("PASS",))
    # the failed attempt-2 check run is listed beside the old green one
    fx = world(runs=[old, run("validate", "failure", t=1, attempt=2)])
    return out + problems(go(s, fx, *req("validate")), 4, "FAIL", "validate", hasnt=("PASS",))


def case_rerun_attempt_green(s):
    """The normal rerun: attempt 2's job is green. An older attempt's check run, even a failed one
    the list still shows, is not the current attempt's."""
    out = problems(go(s, world(runs=[run("validate", t=1, attempt=2)]), *req("validate")), 0,
                   "PASS", "validate")
    fx = world(runs=[run("validate", "failure", t=1, attempt=1), run("validate", t=1, attempt=2)])
    return out + problems(go(s, fx, *req("validate")), 0, "PASS", "validate")


def case_attempt_jobs_unreadable(s):
    """The current attempt's jobs can't be read, are incomplete or ambiguous, or a job isn't tied to
    a check run: hold."""
    out = []
    r = run("validate", t=1)
    key = f"repos/{REPO}/actions/runs/{r['_wf']['suite'] + 1}/attempts/1/jobs?per_page=100&page=1"
    good_job = {"id": r["id"], "name": "validate", "run_attempt": 1, "status": "completed",
                "conclusion": "success", "check_run_url": f"https://api.github.com/x/{r['id']}"}
    bad = {
        "an error": [1, "", "gh: Server Error (HTTP 502)\n"],
        "not json": [0, "not json", ""],
        "incomplete (3 counted, 1 listed)": [0, json.dumps({"total_count": 3,
                                                           "jobs": [good_job]}), ""],
        "another attempt": [0, json.dumps({"total_count": 1, "jobs": [
            dict(good_job, run_attempt=2)]}), ""],
        "a duplicate id": [0, json.dumps({"total_count": 2, "jobs": [good_job, good_job]}), ""],
        "a check_run_url that isn't the job's": [0, json.dumps({"total_count": 1, "jobs": [
            dict(good_job, check_run_url="https://api.github.com/x/1")]}), ""],
        "no id": [0, json.dumps({"total_count": 1, "jobs": [{"name": "validate"}]}), ""],
    }
    for what, answer in bad.items():
        fx = world(runs=[r])
        fx[key] = answer
        out += [f"{what}: {x}" for x in problems(go(s, fx, *req("validate")), 5, "HOLD",
                                                  "current attempt's jobs", hasnt=("PASS",))]
    # a green job of the current attempt that is not shown as a check run of GitHub Actions
    fx = world(runs=[r], jobs=[jobspec("validate", "completed", "success", attempt=1)])
    return out + problems(go(s, fx, *req("validate")), 5, "HOLD", "can't be tied to one",
                          hasnt=("PASS",))


def case_inventory_unreadable(s):
    """The head's workflow runs can't be read, or don't cover a check run: hold."""
    out = []
    key = f"repos/{REPO}/actions/runs?head_sha={HEAD}&per_page=100&page=1"
    for answer in ([1, "", "gh: Server Error (HTTP 502)\n"], [0, "not json", ""],
                   [0, json.dumps({"total_count": 3, "workflow_runs": []}), ""],
                   [0, json.dumps({"total_count": 1, "workflow_runs": [{"id": 1}]}), ""]):
        fx = world(runs=[run("validate")])
        fx[key] = answer
        out += problems(go(s, fx, *req("validate")), 5, "HOLD", "evidence at the head")
    # a workflow run of another commit in the head's list
    fx = world(runs=[run("validate")])
    body = json.loads(fx[key][1])
    body["workflow_runs"][0]["head_sha"] = "e" * 40
    fx[key] = [0, json.dumps(body), ""]
    out += problems(go(s, fx, *req("validate")), 5, "HOLD", "another commit")
    # an Actions check run whose suite is not in the inventory
    fx = world(runs=[run("validate")])
    fx[key] = [0, json.dumps({"total_count": 0, "workflow_runs": []}), ""]
    out += problems(go(s, fx, *req("validate")), 5, "HOLD", "not in the head's workflow runs")
    bare = {k: v for k, v in run("validate").items() if k not in ("check_suite", "_wf")}
    fx = world(runs=[run("validate")])
    fx[f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100&page=1"] = [0, json.dumps(
        {"total_count": 1, "check_runs": [bare]}), ""]
    return out + problems(go(s, fx, *req("validate")), 5, "HOLD", "not in the head's workflow runs")


def real(name="pr-check", conclusion="success", **kw):
    """The release-notes job of the trusted workflow run."""
    kw.setdefault("wf", "release-notes-gate")
    kw.setdefault("event", "pull_request_target")
    return run(name, conclusion, **kw)


def case_strict_gate(s):
    """--strict: the real job from its workflow file, `success` exactly."""
    out = problems(go(s, world(runs=[real(), run("validate")]), *STRICT, *req("validate")), 0,
                   "PASS", "pr-check (strict)")
    # a same-name green job from another workflow beside the real one doesn't matter
    out += problems(go(s, world(runs=[real(), run("pr-check")]), *STRICT), 0, "PASS")
    for c in ("skipped", "neutral"):
        out += problems(go(s, world(runs=[real(conclusion=c), run("validate")]), *STRICT), 5,
                        "HOLD", "pr-check", c, "strict check needs success", hasnt=("PASS",))
    # the same job as a generic gate: skipped still passes
    return out + problems(go(s, world(runs=[real(conclusion="skipped")]), *req("pr-check")), 0,
                          "PASS")


def case_strict_wrong_workflow(s):
    """A same-name Actions job from another workflow, the real job absent: hold."""
    fx = world(runs=[run("pr-check", wf="validate"), run("validate")])
    out = problems(go(s, fx, *STRICT), 5, "HOLD", "pr-check", "another workflow", "validate.yml",
                   hasnt=("PASS",))
    fx = world(runs=[real(app=OTHER)])
    return out + problems(go(s, fx, *STRICT), 5, "HOLD", "pr-check", "another app")


def case_strict_unexpected_trigger(s):
    """The job from the right file but an unexpected trigger is not the trusted run."""
    out = []
    for event in ("pull_request", "push", "workflow_dispatch", "pull_request_review"):
        out += problems(go(s, world(runs=[real(event=event)]), *STRICT), 5, "HOLD", "pr-check",
                        "pull_request_target run", hasnt=("PASS",))
    # a trusted run beside an untrusted newer one: the untrusted one is not a candidate
    fx = world(runs=[real(t=1), real(event="pull_request", t=2)])
    out += problems(go(s, fx, *STRICT), 0, "PASS", "pr-check (strict)")
    # ...and it doesn't hide a failing job of the trusted run either
    fx = world(runs=[real(t=1), real("other", "failure", t=1), real(event="pull_request", t=2)])
    return out + problems(go(s, fx, *STRICT), 4, "FAIL", "other failure")


def case_strict_mismatched_pr(s):
    """The run isn't linked to this PR, the reviewed head and the verified base: hold."""
    out = []
    other_pr = [(99, "main", HEAD)]
    other_base = [(int(PR), "develop", HEAD)]
    other_head = [(int(PR), "main", "e" * 40)]
    for links in (other_pr, other_base, other_head, [], [(99, "main", HEAD), (int(PR), "x", HEAD)]):
        out += problems(go(s, world(runs=[real(links=links)]), *STRICT), 5, "HOLD", "pr-check",
                        "for PR 7", hasnt=("PASS",))
    # a link whose number is `true` (== 1 in Python) is not PR 1
    fx = world(runs=[real(links=[(True, "main", HEAD)])], pr="1")
    out += problems(go(s, fx, *STRICT, pr="1"), 5, "HOLD", "for PR 1", hasnt=("PASS",))
    fx = world(runs=[real(links=[(1, "main", HEAD)])], pr="1")
    out += problems(go(s, fx, *STRICT, pr="1"), 0, "PASS", "pr-check (strict)")
    # linked to this PR among others: fine
    fx = world(runs=[real(links=[(99, "main", HEAD), (int(PR), "main", HEAD)])])
    return out + problems(go(s, fx, *STRICT), 0, "PASS", "pr-check (strict)")


# The live release-notes run 48154715909 of villavicencio/skills PR 212 at head 99e14a8, copied from
# the REST API (the fields the script reads), with its pr-check job and check run. The runner's
# GITHUB_SHA for a pull_request_target run is the base commit, but the run's head_sha and
# head_commit.id are the PR head, and pull_requests[] links the PR, its head and its base.
REAL_HEAD = "99e14a8d090c395af93b9c1f82bc7768a161d115"
REAL_TARGET_RUN = {
    "id": 48154715909, "event": "pull_request_target", "head_sha": REAL_HEAD,
    "head_commit": {"id": REAL_HEAD}, "path": ".github/workflows/release-notes-gate.yml",
    "check_suite_id": 130180871411, "run_attempt": 1, "status": "completed",
    "conclusion": "success", "created_at": "2026-12-08T20:31:21Z",
    "run_started_at": "2026-12-08T20:31:21Z", "run_number": 119,
    "pull_requests": [{
        "number": 212, "id": 5718053489,
        "head": {"ref": "fix/vil-1219-recover-merge-ready-handoff", "sha": REAL_HEAD},
        "base": {"ref": "main", "sha": "48929ca8befc6368e7de9f4d3e73208697164afb"}}]}
REAL_CHECK_RUN = {
    "id": 147790853433, "name": "pr-check", "status": "completed", "conclusion": "success",
    "started_at": "2026-12-08T20:31:24Z", "completed_at": "2026-12-08T20:31:28Z",
    "app": {"id": 15368, "slug": "github-actions"}, "check_suite": {"id": 130180871411}}
REAL_JOB = {
    "id": 147790853433, "run_id": 48154715909, "name": "pr-check", "run_attempt": 1,
    "status": "completed", "conclusion": "success", "workflow_name": "release-notes-gate",
    "head_sha": REAL_HEAD,
    "check_run_url": "https://api.github.com/repos/villavicencio/skills/check-runs/147790853433"}


def case_strict_live_run_record(s):
    """The strict gate is proved from a REAL pull_request_target run's record: its head_sha is the PR
    head (not the base commit), so the trusted run is found and the gate passes (the evidence for
    MergeWren finding #8)."""
    fx = {f"repos/{REPO}/pulls/212": [0, json.dumps({"base": {"ref": "main"},
                                                      "head": {"sha": REAL_HEAD}}), ""],
          f"repos/{REPO}/branches/main/protection/required_status_checks": NOT_PROTECTED}
    fx.update(paged(f"repos/{REPO}/rules/branches/main", []))
    fx.update(paged(f"repos/{REPO}/commits/{REAL_HEAD}/check-runs", [REAL_CHECK_RUN], "check_runs"))
    fx.update(paged(f"repos/{REPO}/commits/{REAL_HEAD}/status", [], "statuses"))
    fx.update(paged(f"repos/{REPO}/actions/runs", [REAL_TARGET_RUN], "workflow_runs",
                    extra=f"head_sha={REAL_HEAD}&"))
    fx.update(paged(f"repos/{REPO}/actions/runs/48154715909/attempts/1/jobs", [REAL_JOB], "jobs"))
    out = problems(go(s, fx, *STRICT, head=REAL_HEAD, pr="212"), 0, "PASS", "pr-check (strict)")
    # the same record with a head_sha that is not the PR head (a base commit) is not the trusted run
    base_run = dict(REAL_TARGET_RUN, head_sha="48929ca8befc6368e7de9f4d3e73208697164afb")
    fx.update(paged(f"repos/{REPO}/actions/runs", [base_run], "workflow_runs",
                    extra=f"head_sha={REAL_HEAD}&"))
    return out + problems(go(s, fx, *STRICT, head=REAL_HEAD, pr="212"), 5, "HOLD")


def case_strict_window(s):
    """The newest trusted run of the strict workflow has no job yet: not an older suite's pass."""
    out = []
    old = real(t=1)
    out += problems(go(s, world(runs=[old], wfruns=[wfrun(wf="release-notes-gate",
                                                           event="pull_request_target", t=2)]),
                       *STRICT), 3, "NOT YET", "no such job yet", hasnt=("PASS",))
    fx = world(runs=[old], wfruns=[wfrun(wf="release-notes-gate", event="pull_request_target",
                                         t=2, status="completed")])
    return out + problems(go(s, fx, *STRICT), 5, "HOLD", "finished without it")


def case_bad_arguments(s):
    out = []
    base = ("--repo", REPO, "--pr", PR, "--head", HEAD, "--base", "main")
    for args in (("--repo", "nope", "--pr", "x", "--head", "abc"), ("-h",), ("--repo", REPO),
                 (*base, "--require", " "), (*base, "--strict", f"{GATE_FILE}= "),
                 (*base, "--strict", "no-equals-sign")):
        p = subprocess.run([sys.executable, "-I", str(s), *args], capture_output=True, text=True,
                           timeout=60)
        if p.returncode != 2 or p.stdout.startswith("PASS"):
            out.append(f"{args}: exit {p.returncode}: {p.stdout}")
    return out


def case_crash_holds(s):
    """A crash inside the script prints HOLD and exits 5 (here `evaluate` raises)."""
    code = ("import importlib.util, sys\n"
            "spec = importlib.util.spec_from_file_location('rc', sys.argv[1])\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "m.evaluate = lambda *a: 1 / 0\n"
            "sys.exit(m.guarded(sys.argv[2:]))\n")
    p = subprocess.run([sys.executable, "-I", "-c", code, str(s), "--repo", REPO, "--pr", PR,
                        "--head", HEAD, "--base", "main"], capture_output=True, text=True,
                       timeout=60)
    return [] if p.returncode == 5 and p.stdout.startswith("HOLD: unexpected error") else \
        [f"exit {p.returncode}: {p.stdout} {p.stderr[-200:]}"]


def case_declared_gate_named_in_pass(s):
    """The PASS line names every declared gate, so a Director can see a flag left out."""
    r = go(s, world(runs=green(*GATES) + [real()]), *req(*GATES), *STRICT)
    return problems(r, 0, "PASS", *GATES, "pr-check (strict)")


def case_name_with_comma(s):
    """A check name with a comma and parentheses, as a matrix job has, is a valid --require."""
    name = "test (3.11, ubuntu)"
    return problems(go(s, world(runs=[run(name)]), *req(name)), 0, "PASS", name)


# ------------------------------------------------------------------ VIL-1546: the provable kind
# A configured requirement counts as proven only when it names exactly one declared gate of the
# call, pinned to GitHub Actions (app 15368), the branch need not be up to date (strict off), the
# gate itself passes, and the PR's test merge commit has no check result (GitHub then evaluates
# the head; docs, "Troubleshooting required status checks"). Everything else holds as before.

ALL = (*req(*GATES), *STRICT)


def all_green():
    return green(*GATES) + [real()]


def hold_configured_all(s, **kw):
    """Every declared gate, the strict one included, green: the configuration still holds."""
    r = go(s, world(runs=all_green(), **kw), *ALL)
    return problems(r, 5, exact=f"HOLD: {CONFIGURED}") + \
        ([] if "diagnostic:" in r["err"] else ["no diagnostic on stderr"])


def case_configured_strict_gate_proven(s):
    """A configured `pr-check` (classic, a ruleset, both, a ruleset on page 2) passes once the
    strict gate is proven from its trusted pull_request_target run."""
    out = []
    pin = ("pr-check", ACTIONS[0])
    for where, kw in (("classic", {"prot": classic(pin)}), ("ruleset", {"rules": [rule(pin)]}),
                      ("both", {"prot": classic(pin), "rules": [rule(pin)]}),
                      ("ruleset on page 2", {"rules": filler_rules() + [rule(pin)]})):
        r = go(s, world(runs=all_green(), **kw), *ALL)
        out += [f"{where}: {x}" for x in problems(r, 0, "PASS", "pr-check (strict)", *GATES,
                                                   "configured requirement", hasnt=(CONFIGURED,))]
    return out


def case_configured_require_gate_proven(s):
    """A configured `validate` (app 15368), a --require gate, passes when the gate is proven."""
    out = problems(go(s, world(runs=green(*GATES), prot=classic(("validate", ACTIONS[0]))),
                      *req(*GATES)), 0, "PASS", "validate", "configured requirement")
    fx = world(runs=green(*GATES), rules=[rule(("validate", ACTIONS[0]), ("dry-run", ACTIONS[0]))])
    return out + problems(go(s, fx, *req(*GATES)), 0, "PASS", "validate", "dry-run")


def case_configured_gate_not_green(s):
    """A provable requirement never passes on its own: its gate pending is NOT YET, failed is FAIL,
    missing or held is a HOLD."""
    out = []
    pin = {"prot": classic(("pr-check", ACTIONS[0]))}
    fx = world(runs=green(*GATES) + [real(status="in_progress")], **pin)
    out += problems(go(s, fx, *ALL), 3, "NOT YET", "pr-check", hasnt=("PASS",))
    fx = world(runs=green(*GATES) + [real(conclusion="failure")], **pin)
    out += problems(go(s, fx, *ALL), 4, "FAIL", "pr-check", hasnt=("PASS",))
    fx = world(runs=green(*GATES), **pin)
    out += problems(go(s, fx, *ALL), 5, "HOLD", "pr-check", hasnt=("PASS",))
    fx = world(runs=green(*GATES) + [real(conclusion="skipped")], **pin)
    return out + problems(go(s, fx, *ALL), 5, "HOLD", "strict check needs success",
                          hasnt=("PASS",))


def case_configured_other_name(s):
    """A configured check that is not a declared gate of the call holds."""
    return hold_configured_all(s, prot=classic(("lint", ACTIONS[0]))) + \
        hold_configured_all(s, rules=[rule(("lint", ACTIONS[0]))]) + \
        hold_configured_all(s, rules=[rule(("PR-CHECK", ACTIONS[0]))])


def case_configured_other_app(s):
    """A declared gate's name required from another app holds."""
    return hold_configured_all(s, prot=classic(("validate", 111))) + \
        hold_configured_all(s, rules=[rule(("pr-check", 222))])


def case_configured_any_source(s):
    """A requirement that names no app (any source: classic app_id null or -1, a classic context
    with no checks entry, a ruleset entry without integration_id or with it null) holds."""
    null_id = rule(("validate", ACTIONS[0]))
    null_id["parameters"]["required_status_checks"][0]["integration_id"] = None
    return hold_configured_all(s, prot=classic(("validate", None))) + \
        hold_configured_all(s, prot=classic(("validate", -1))) + \
        hold_configured_all(s, prot=classic(("validate", ACTIONS[0]),
                                            contexts=["validate", "dry-run"])) + \
        hold_configured_all(s, rules=[rule(("pr-check", None))]) + \
        hold_configured_all(s, rules=[null_id])


def case_configured_up_to_date(s):
    """A provable check with "require branches to be up to date" on (or not readable) holds."""
    pin = ("validate", ACTIONS[0])
    return hold_configured_all(s, prot=classic(pin, strict=True)) + \
        hold_configured_all(s, prot=classic(pin, strict="absent")) + \
        hold_configured_all(s, rules=[rule(pin, strict=True)])


def case_configured_mixed(s):
    """One provable requirement beside one that isn't: holds."""
    rw = {"type": "workflows", "parameters": {"workflows": [{"path": ".github/workflows/x.yml",
                                                             "repository_id": 1}]}}
    pin = ("pr-check", ACTIONS[0])
    return hold_configured_all(s, prot=classic(pin), rules=[rule(("lint", ACTIONS[0]))]) + \
        hold_configured_all(s, rules=[rule(pin), rw]) + \
        hold_configured_all(s, prot=classic(pin, ("lint", ACTIONS[0])))


def case_configured_gate_named_twice(s):
    """A requirement that names two declared gates of the call (a --require and a --strict of the
    same name) is not exactly one: holds."""
    r = go(s, world(runs=all_green(), prot=classic(("pr-check", ACTIONS[0]))), *ALL,
           *req("pr-check"))
    return problems(r, 5, exact=f"HOLD: {CONFIGURED}")


def case_configured_merge_commit_results(s):
    """The test merge commit has a check result: GitHub may require the check there, so the head's
    proof doesn't cover it: holds."""
    pin = {"prot": classic(("pr-check", ACTIONS[0]))}
    return hold_configured_all(s, merge_statuses=[{"context": "pr-check", "state": "success"}],
                               **pin) + \
        hold_configured_all(s, merge_runs=[run("anything", app=(222, "other"))], **pin)


def case_configured_unreadable_beside_provable(s):
    """An unreadable read holds with its own reason, never PASS, even when every requirement that
    could be read is the provable kind: a rules page, the protection answer, the test merge
    commit (unknown, or its results unreadable)."""
    out = []
    pin = ("pr-check", ACTIONS[0])
    fx = world(runs=all_green(), prot=classic(pin), rules=filler_rules())
    fx[f"repos/{REPO}/rules/branches/main?per_page=100&page=2"] = [1, "", "gh: Server Error (HTTP 502)\n"]
    out += problems(go(s, fx, *ALL), 5, "HOLD", "rules can't be read", hasnt=("PASS", CONFIGURED))
    fx = world(runs=all_green(), rules=[rule(pin)],
               prot=[1, '{"message":"Upgrade"}', "gh: Upgrade to GitHub Pro (HTTP 403)\n"])
    out += problems(go(s, fx, *ALL), 5, "HOLD", "classic protection", hasnt=("PASS", CONFIGURED))
    for merge in (None, "not-a-sha"):
        fx = world(runs=all_green(), prot=classic(pin), merge=merge)
        out += problems(go(s, fx, *ALL), 5, "HOLD", "test merge commit",
                        hasnt=("PASS", CONFIGURED))
    fx = world(runs=all_green(), prot=classic(pin))
    fx[f"repos/{REPO}/commits/{MERGE}/status?per_page=100&page=1"] = [1, "", "gh: Server Error (HTTP 500)\n"]
    return out + problems(go(s, fx, *ALL), 5, "HOLD", "test merge commit",
                          hasnt=("PASS", CONFIGURED))


CASES = {
    "success-only requires both job and check success": case_success_only,
    "all green declared gates: PASS, exit 0": case_all_green,
    "a declared gate skipped by its own condition counts": case_skipped_declared,
    "a pending check: NOT YET, exit 3": case_pending,
    "failure, cancelled and timed_out anywhere (a status too): FAIL, exit 4": case_fail,
    "a declared gate missing: HOLD, exit 5": case_missing,
    "a check run on page 2 of the check runs is read": case_runs_page2,
    "a slash in the base name is read as one encoded path segment": case_slash_base,
    "a green same-name check from the wrong app doesn't count": case_wrong_app,
    "an identity that can't be verified holds": case_unverifiable_identity,
    "a commit status never satisfies a declared gate": case_status_not_a_gate,
    "no configured requirement: the declared gates alone pass": case_no_requirement_passes,
    "any other protection error holds with its own reason": case_other_protection_error,
    "an unreadable rules page holds with its own reason": case_unreadable_rules_page,
    "configured classic contexts hold: configured requirements, verify by hand":
        case_classic_contexts,
    "configured classic checks[] of another kind hold (another name or app, unpinned)": case_classic_checks,
    "a classic answer of an unknown shape holds as configured": case_classic_ambiguous,
    "a required_status_checks rule of another kind holds (on page 2 too)": case_rsc_rule,
    "a workflows rule holds": case_workflows_rule,
    "code_scanning, merge_queue and required_deployments rules hold": case_other_requirement_rules,
    "an unknown rule type holds": case_unknown_rule_type,
    "an untyped or non-object rule holds": case_untyped_rule,
    "the declared gates are required with no rules, and only from GitHub Actions":
        case_declared_gates,
    "a head that isn't the reviewed head holds": case_head_not_reviewed,
    "a base changed at the same head holds": case_base_changed,
    "no check result at all at the head holds": case_no_result_at_all,
    "a state the script doesn't know holds": case_unknown_state,
    "fail beats hold, hold (configured included) beats not yet": case_precedence,
    "a green run from a workflow run GitHub doesn't evaluate for a PR is not evidence":
        case_event_not_evaluated,
    "of one workflow's runs only the newest decides": case_newest_suite_decides,
    "a newest run with no job yet is not a pass on an older suite": case_missing_job_window,
    "a rerun of an older suite stays older and is judged on its current attempt":
        case_rerun_of_older_suite,
    "an old green check with its rerun attempt queued is NOT YET, never a pass":
        case_rerun_attempt_queued,
    "an old green check with its rerun attempt failed is FAIL, never a pass":
        case_rerun_attempt_failed,
    "a rerun attempt's green job passes, and an older attempt's check run doesn't count":
        case_rerun_attempt_green,
    "the current attempt's jobs unreadable, incomplete, ambiguous or untied hold":
        case_attempt_jobs_unreadable,
    "a workflow-run inventory that can't be read or doesn't cover a check run holds":
        case_inventory_unreadable,
    "--strict: the real job from its workflow file, success exactly": case_strict_gate,
    "--strict: a same-name job from another workflow, the real one absent, holds":
        case_strict_wrong_workflow,
    "--strict: an unexpected trigger is not the trusted run": case_strict_unexpected_trigger,
    "--strict: a run for another PR, head or base is not the trusted run":
        case_strict_mismatched_pr,
    "--strict: a newest trusted run with no job yet is not an older suite's pass": case_strict_window,
    "--strict: a real pull_request_target run record (head_sha is the PR head) proves the gate":
        case_strict_live_run_record,
    "a bad argument (-h included) exits 2 and never passes": case_bad_arguments,
    "a crash inside the script is a HOLD, exit 5": case_crash_holds,
    "the PASS line names every declared gate": case_declared_gate_named_in_pass,
    "a --require name with a comma and parentheses is accepted": case_name_with_comma,
    "a configured pr-check passes once the strict gate is proven (classic, ruleset, both)":
        case_configured_strict_gate_proven,
    "a configured --require gate (validate, app 15368) passes once the gate is proven":
        case_configured_require_gate_proven,
    "a provable requirement whose gate is pending, failed, missing or held never passes":
        case_configured_gate_not_green,
    "a configured check that is not a declared gate holds": case_configured_other_name,
    "a declared gate's name required from another app holds": case_configured_other_app,
    "a requirement from any source (no app named) holds": case_configured_any_source,
    "a provable check with branches required up to date holds": case_configured_up_to_date,
    "a provable requirement beside one that isn't holds": case_configured_mixed,
    "a requirement that names two declared gates holds": case_configured_gate_named_twice,
    "a test merge commit with a check result holds": case_configured_merge_commit_results,
    "an unreadable read beside a provable requirement holds with its own reason":
        case_configured_unreadable_beside_provable,
}


def test_read_only(s: Path) -> None:
    """The script's only external call is `gh api <path>`: no other gh flag or subcommand, no
    HTTP verb, no field, no file input, and no module that makes a request of its own."""
    tree = ast.parse(s.read_text())
    doc = ast.get_docstring(tree, clean=False)
    words = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
             and isinstance(n.value, str) and n.value != doc}
    banned = {"-X", "--method", "-f", "-F", "--field", "--raw-field", "--input", "POST", "PATCH",
              "PUT", "DELETE", "-H", "--header"}
    imports = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imports |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    calls = [ast.unparse(n.args[0]) for n in ast.walk(tree) if isinstance(n, ast.Call)
             and ast.unparse(n.func) == "subprocess.run"]
    check("read-only: no write flag or HTTP verb appears in the script, it imports no HTTP "
          "client, and its one subprocess call is [GH, 'api', path]",
          not (banned & words) and not ({"urllib.request", "http.client", "requests", "socket"}
                                        & imports) and calls == ["[GH, 'api', path]"],
          f"{banned & words} {imports} {calls}")


# ------------------------------------------------------------------------------ the mutants
# Each: (what is turned off, [(exact old text, new text), ...], the cases that must then fail).

CLASSIC_CASES = ("configured classic contexts hold: configured requirements, verify by hand",
                 "configured classic checks[] of another kind hold (another name or app, unpinned)")
MUTANTS = (
    ("paging off (stop after page 1)",
     [("        if len(page) < PER_PAGE:", "        if True:")],
     ("a required_status_checks rule of another kind holds (on page 2 too)",
      "a check run on page 2 of the check runs is read")),
    ("encoding off (the base used as given)", [('base = quote(base, safe="")', "base = base")],
     ("a slash in the base name is read as one encoded path segment",)),
    ("app match off (a same-name check from any app counts)",
     [('        elif e["app"] != n["app"]:', "        elif False:"),
      ('        elif e["slug"] != n["slug"]:\n            unverified.append(e)',
       '        elif False:\n            unverified.append(e)')],
     ("a green same-name check from the wrong app doesn't count",)),
    ("unreadable-rules hold off (a rules page that can't be read is ignored)",
     [('        holds.append(f"rules can\'t be read: {e}")', "        pass")],
     ("an unreadable rules page holds with its own reason",
      "an unreadable read beside a provable requirement holds with its own reason")),
    ("identity check off (a run with no app counts as GitHub Actions)",
     [('        if e["app"] is None:\n            unverified.append(e)',
       '        if e["app"] is None:\n            good.append(e)')],
     ("an identity that can't be verified holds",)),
    ("protection errors all read as none",
     [("            if NOT_PROTECTED not in err.splitlines():", "            if False:")],
     ("any other protection error holds with its own reason",
      "an unreadable read beside a provable requirement holds with its own reason")),
    ("declared gates dropped",
     [('    needs = [need(g, "declared gate") for g in declared]', "    needs = []")],
     ("the declared gates are required with no rules, and only from GitHub Actions",)),
    ("classic requirements left out (contexts, checks)",
     [("                elif contexts or checks:", "                elif False:")], CLASSIC_CASES),
    ("classic unknown shape left out",
     [('                    configured.append("classic protection answered a shape this script "\n'
       '                                      "doesn\'t know")', "                    pass")],
     ("a classic answer of an unknown shape holds as configured",)),
    ("required_status_checks rules left out",
     [("            elif kind not in HARMLESS_RULES:",
       '            elif kind not in HARMLESS_RULES and kind != "required_status_checks":')],
     ("a required_status_checks rule of another kind holds (on page 2 too)",)),
    ("workflows rules left out",
     [("            elif kind not in HARMLESS_RULES:",
       '            elif kind not in HARMLESS_RULES and kind != "workflows":')],
     ("a workflows rule holds",)),
    ("code_scanning, merge_queue and required_deployments rules left out",
     [("            elif kind not in HARMLESS_RULES:",
       '            elif kind not in HARMLESS_RULES and kind not in ("code_scanning", "merge_queue",'
       ' "required_deployments"):')],
     ("code_scanning, merge_queue and required_deployments rules hold",)),
    ("unknown rule types left out",
     [("            elif kind not in HARMLESS_RULES:",
       '            elif kind in ("required_status_checks", "workflows", "code_scanning", '
       '"merge_queue", "required_deployments"):')],
     ("an unknown rule type holds",)),
    ("untyped rules left out",
     [('                configured.append("a ruleset rule has no readable type")',
       "                pass")],
     ("an untyped or non-object rule holds",)),
    ("event check off (a manual run counts as evidence)",
     [('"eligible": w["event"] in PR_EVENTS,', '"eligible": True,')],
     ("a green run from a workflow run GitHub doesn't evaluate for a PR is not evidence",)),
    ("run inventory taken from the check runs only (a newest run with no job yet is invisible)",
     [('        annotate(inventory, runs, {path for path, _ in strict}, ctx)',
       '        inventory = [w for w in inventory if w["check_suite_id"] in '
       '{e["suite"] for e in runs}]\n        ctx["runs"] = inventory\n'
       '        annotate(inventory, runs, {path for path, _ in strict}, ctx)')],
     ("a newest run with no job yet is not a pass on an older suite",
      "--strict: a newest trusted run with no job yet is not an older suite's pass")),
    ("newest run not decided (an older run still counts)",
     [('            e["superseded"] = w["ranked"] and w["order"] < newest[w["path"]]',
       '            e["superseded"] = False')],
     ("of one workflow's runs only the newest decides",)),
    ("creation order off (the latest attempt's start orders the runs)",
     [('"order": (w["created_at"], w["id"])}', '"order": (w["run_started_at"], w["id"])}')],
     ("a rerun of an older suite stays older and is judged on its current attempt",)),
    ("strict workflow ranking off (an untrusted newer run hides the trusted run's other jobs)",
     [('        w["ranked"] = w["eligible"] and (w["path"] not in strict_paths or trusted(w, ctx))',
       '        w["ranked"] = w["eligible"]')],
     ("--strict: an unexpected trigger is not the trusted run",)),
    ("link number type check off (a boolean `true` is PR 1)",
     [('            if isinstance(pr["number"], int) and not isinstance(pr["number"], bool):',
       "            if True:")],
     ("--strict: a run for another PR, head or base is not the trusted run",)),
    ("classic null answer left out (a JSON null reads as none)",
     [("            if readable:  # a JSON `null` or list is a shape this script doesn't know",
       "            if data is not None:")],
     ("a classic answer of an unknown shape holds as configured",)),
    ("workflow runs of another commit accepted",
     [('        if any(w["head_sha"] != head for w in inventory):', "        if False:")],
     ("a workflow-run inventory that can't be read or doesn't cover a check run holds",)),
    ("attempt jobs not used (every check run of the suite counts, as before)",
     [('            jobs = [j for j in attempt_jobs(ctx["repo"], newest, ctx) if j["name"] == n["name"]]',
       '            jobs = [{"id": e["id"], "name": e["name"], "state": e["state"], '
       '"what": e["what"]} for e in good if e["suite"] == newest["check_suite_id"]]')],
     ("an old green check with its rerun attempt queued is NOT YET, never a pass",
      "an old green check with its rerun attempt failed is FAIL, never a pass")),
    ("unreadable attempt jobs read as green",
     [('            results.append(("hold", f"{where}: the current attempt\'s jobs can\'t be read ({e})"))',
       '            results.append(("ok", n["name"]))')],
     ("the current attempt's jobs unreadable, incomplete, ambiguous or untied hold",)),
    ("jobs list total_count not checked",
     [('                    raise Unreadable(f"{path} gave {len(items)} of {total!r} results")',
       "                    return items")],
     ("the current attempt's jobs unreadable, incomplete, ambiguous or untied hold",)),
    ("job-to-check-run membership not required",
     [('        elif any(members.get(j["id"]) is None for j in jobs):', "        elif False:"),
      ('            checks = [members[j["id"]] for j in jobs]',
       '            checks = [members.get(j["id"], j) for j in jobs]')],
     ("the current attempt's jobs unreadable, incomplete, ambiguous or untied hold",)),
    ("older attempts' check runs counted",
     [('    return jobs is not None and all(j["id"] != e["id"] for j in jobs) \\',
       '    return False and all(j["id"] != e["id"] for j in jobs) \\')],
     ("a rerun attempt's green job passes, and an older attempt's check run doesn't count",)),
    ("base check off (the PR's base isn't compared)", [("    if base != base_expected:",
                                                         "    if False:")],
     ("a base changed at the same head holds",)),
    ("strict workflow identity off (a same-name job from any workflow counts)",
     [('    paths = [n["strict"]] if n["strict"] else sorted(',
       '    paths = [n["strict"]] if False else sorted('),
      ('                and (trusted(w, ctx) if n["strict"] else w["eligible"])]',
       '                and w["eligible"]]')],
     ("--strict: a same-name job from another workflow, the real one absent, holds",)),
    ("strict success off (skipped and neutral count)",
     [('            elif (n["strict"] or ctx["success_only"]) and any(x["what"] != "success" for x in jobs + checks):',
       "            elif False:")],
     ("--strict: the real job from its workflow file, success exactly",
      "a provable requirement whose gate is pending, failed, missing or held never passes")),
    ("strict trigger check off (any eligible event is the trusted run)",
     [('    return w["event"] == "pull_request_target" and w["head_sha"] == ctx["head"] \\',
       '    return w["head_sha"] == ctx["head"] \\')],
     ("--strict: an unexpected trigger is not the trusted run",)),
    ("strict PR linkage off (the run needn't be linked to this PR, head and base)",
     [('        and (ctx["pr"], ctx["base"], ctx["head"]) in w["links"]', "        and True")],
     ("--strict: a run for another PR, head or base is not the trusted run",)),
    # VIL-1546: the provable kind of configured requirement. Each mutant changes an exit code.
    ("provable kind off (every configured requirement holds, as before VIL-1546)",
     [("        candidates.append((context, where))",
       '        configured.append(f"{where} requires {context}")')],
     ("a configured pr-check passes once the strict gate is proven (classic, ruleset, both)",
      "a configured --require gate (validate, app 15368) passes once the gate is proven",
      "a provable requirement whose gate is pending, failed, missing or held never passes")),
    ("requirement name not matched (any configured check counts as a declared gate)",
     [('        states = verdicts.get(name, [])', '        states = verdicts.get(name, ["ok"])')],
     ("a configured check that is not a declared gate holds",)),
    ("requirement app not matched (a check required from another app counts)",
     [("    elif app != ACTIONS_APP[0]:", "    elif False:")],
     ("a declared gate's name required from another app holds",)),
    ("any source accepted (a requirement that names no app counts)",
     [("    elif isinstance(app, bool) or not isinstance(app, int):", "    elif False:"),
      ("    elif app != ACTIONS_APP[0]:", "    elif app is not None and app != ACTIONS_APP[0]:")],
     ("a requirement from any source (no app named) holds",)),
    ("up-to-date setting ignored (strict protection counts)",
     [('                    if data.get("strict") is not False:', "                    if False:"),
      ('    if params.get("strict_required_status_checks_policy") is not False:',
       "    if False:")],
     ("a provable check with branches required up to date holds",)),
    ("one provable requirement clears the others",
     [("    if configured:", "    if configured and not candidates:")],
     ("a provable requirement beside one that isn't holds",)),
    ("exactly one gate not required (a name declared twice counts)",
     [("        if len(states) != 1:", "        if not states:")],
     ("a requirement that names two declared gates holds",)),
    ("test merge commit not checked (the head's proof always covers it)",
     [("    if on_merge:", "    if False:")],
     ("a test merge commit with a check result holds",)),
    ("test merge commit unreadable read as having no result",
     [("        return [f\"the test merge commit's check results can't be read: {e}\"], []",
       "        on_merge = []")],
     ("an unreadable read beside a provable requirement holds with its own reason",)),
    ("NOT YET dropped (a pending gate behind a configured requirement passes)",
     [('    if pendings:\n        return "NOT YET"', '    if False:\n        return "NOT YET"')],
     ("a provable requirement whose gate is pending, failed, missing or held never passes",)),
    ("FAIL dropped (a failed gate behind a configured requirement passes)",
     [('    if fails:\n        return "FAIL"', '    if False:\n        return "FAIL"')],
     ("a provable requirement whose gate is pending, failed, missing or held never passes",)),
)


def test_mutants(s: Path) -> None:
    text = s.read_text()
    root = Path(tempfile.mkdtemp(prefix="rc-mutant-"))
    try:
        for what, edits, expect in MUTANTS:
            mutated, ok = text, True
            for old, new in edits:
                if mutated.count(old) != 1:
                    check(f"mutant ({what}): its line is in the script exactly once", False, old)
                    ok = False
                    break
                mutated = mutated.replace(old, new)
            if not ok:
                continue
            mutant = root / "required_checks.py"
            mutant.write_text(mutated)
            for name in expect:
                found = CASES[name](mutant)
                check(f"mutant ({what}): `{name}` fails without it", bool(found),
                      "the case still passes with the feature off")
            # the unmutated script passes the same cases (guards a mutant that breaks everything)
            for name in expect:
                found = CASES[name](s)
                check(f"mutant ({what}): `{name}` passes with it", not found, "; ".join(found))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main() -> int:
    global SCRIPT
    if len(sys.argv) > 1:
        SCRIPT = Path(sys.argv[1]).resolve()
    for name, fn in CASES.items():
        found = fn(SCRIPT)
        check(name, not found, "\n     ".join(found))
    test_read_only(SCRIPT)
    test_mutants(SCRIPT)
    print()
    if failures:
        print(f"{len(failures)} failure(s):")
        for f in failures:
            print(" - " + f)
        return 1
    print("all required_checks checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
