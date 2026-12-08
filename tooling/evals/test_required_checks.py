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

Cases (each name is printed with ok or FAIL): all green; pending (exit 3); fail, cancelled,
timed out (exit 4); a required check missing; a required check on page 2 of the rules; a check
run on page 2 of the check runs; an unreadable rules page (an error, not JSON, a short count);
a slash in the base name (the encoded path is what is read); a green same-name check from the
wrong app (ruleset and classic); an identity that can't be verified (no app on the run, a status
beside an app id, a malformed id); the protection 404 `Branch not protected` read as none;
any other protection error read as hold; the declared gates required with no rules and only from
GitHub Actions; a required context met by a commit status; the head not the reviewed head; no
result at all; precedence (fail, then hold, then not yet); a bad argument (-h included) exiting 2;
a crash inside the script exiting 5; the PASS line naming each declared gate; a --require name
with a comma and parentheses; and the script making no write.

Mutation checks: for each feature, a scratch copy of the script with that one line changed (paging
off, encoding off, the app match off, the unreadable-page hold off, an unknown app counted as a
match, any protection error read as none, the declared gates dropped) must make the cases that
cover the feature fail. A mutant whose line has moved fails the test, so the check can't go
vacuous.

Stdlib only, no network.

    python3 tooling/evals/test_required_checks.py [path/to/required_checks.py]
"""

from __future__ import annotations

import ast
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
ACTIONS = (15368, "github-actions")
OTHER = (999, "evil-app")
GATES = ("validate", "dry-run", "pr-check")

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


def go(script: Path, fixture: dict, *args: str, head: str = HEAD) -> dict:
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
        p = subprocess.run([sys.executable, "-I", str(script), "--repo", REPO, "--pr", PR,
                            "--head", head, *args], capture_output=True, text=True, env=env,
                           timeout=120)
        log = root / "log.jsonl"
        lines = log.read_text().splitlines() if log.exists() else []
        return {"code": p.returncode, "out": p.stdout.strip(), "err": p.stderr,
                "log": [json.loads(l) for l in lines]}
    finally:
        shutil.rmtree(root, ignore_errors=True)


def problems(r: dict, code: int, *has: str, hasnt: tuple = ()) -> list:
    """What differs from the expected exit code and words in the one-line summary."""
    out = []
    if r["code"] != code:
        out.append(f"exit {r['code']}, wanted {code}: {r['out']} {r['err'][-200:]}")
    out += [f"summary lacks {w!r}: {r['out']}" for w in has if w not in r["out"]]
    out += [f"summary has {w!r}: {r['out']}" for w in hasnt if w in r["out"]]
    if len(r["out"].splitlines()) > 1 and code != 2:
        out.append("more than one stdout line")
    out += [f"not a plain read: {a}" for a in r["log"]
            if len(a) != 2 or a[0] != "api" or a[1].startswith("-")]
    return out


# ------------------------------------------------------------------------------ fixtures


def run(name: str, conclusion: str = "success", status: str = "completed", app=ACTIONS) -> dict:
    return {"name": name, "status": status, "app": None if app is None else
            {"id": app[0], "slug": app[1]},
            "conclusion": conclusion if status == "completed" else None}


def rule(*entries) -> dict:
    """A required_status_checks rule; each entry (context, integration id or None)."""
    return {"type": "required_status_checks", "parameters": {"required_status_checks": [
        {"context": c} if i is None else {"context": c, "integration_id": i}
        for c, i in entries]}}


def classic(*entries) -> list:
    """Classic protection's answer; each entry (context, app id or None)."""
    return [0, json.dumps({"strict": True, "contexts": [c for c, _ in entries],
                           "checks": [{"context": c, "app_id": i} for c, i in entries]}), ""]


def filler_rules(n: int = 100) -> list:
    return [{"type": "deletion"} for _ in range(n)]


def paged(path: str, items: list, key: str | None = None, size: int = 100) -> dict:
    chunks = [items[i:i + size] for i in range(0, len(items), size)] or [[]]
    if len(chunks[-1]) == size:
        chunks.append([])  # the script stops at a short page
    return {f"{path}?per_page=100&page={n}": [0, json.dumps(
        c if key is None else {"total_count": len(items), key: c}), ""]
        for n, c in enumerate(chunks, 1)}


def world(base: str = "main", prot=None, rules=(), runs=(), statuses=(), pr_head: str = HEAD) -> dict:
    """The recorded answers for a PR into `base`. prot: None is "Branch not protected", else the
    [exit, stdout, stderr] triple (`classic(...)` builds a good one)."""
    enc = quote(base, safe="")
    fx = {f"repos/{REPO}/pulls/{PR}": [0, json.dumps({"base": {"ref": base},
                                                       "head": {"sha": pr_head}}), ""],
          f"repos/{REPO}/branches/{enc}/protection/required_status_checks": prot or NOT_PROTECTED}
    fx.update(paged(f"repos/{REPO}/rules/branches/{enc}", list(rules)))
    fx.update(paged(f"repos/{REPO}/commits/{HEAD}/check-runs", list(runs), "check_runs"))
    fx.update(paged(f"repos/{REPO}/commits/{HEAD}/status", list(statuses), "statuses"))
    return fx


def req(*names: str) -> list:
    return [x for n in names for x in ("--require", n)]


# ------------------------------------------------------------------------------ the cases
# Each returns the problems it found (none: the case passes). `s` is the script under test.


def case_all_green(s):
    fx = world(prot=classic(("lint", ACTIONS[0])), rules=[rule(("build", None))],
               runs=[run("lint"), run("build"), run("extra", "skipped"), run("n", "neutral")])
    return problems(go(s, fx), 0, "PASS", "build", "lint")


def case_skipped_required(s):
    fx = world(rules=[rule(("deploy", None))], runs=[run("deploy", "skipped"), run("build")])
    return problems(go(s, fx), 0, "PASS", "deploy")


def case_pending(s):
    fx = world(rules=[rule(("build", None))], runs=[run("build", status="in_progress"),
                                                    run("lint")])
    out = problems(go(s, fx), 3, "NOT YET", "build")
    fx = world(rules=[rule(("build", None))], runs=[run("build"), run("slow", status="queued")])
    return out + problems(go(s, fx), 3, "NOT YET", "slow")


def case_fail(s):
    out = []
    for conclusion in ("failure", "cancelled", "timed_out"):
        fx = world(rules=[rule(("build", None))], runs=[run("build"), run("lint", conclusion)])
        out += problems(go(s, fx), 4, "FAIL", f"lint {conclusion}")
    fx = world(runs=[run("build")], statuses=[{"context": "ci/x", "state": "failure"}])
    return out + problems(go(s, fx), 4, "FAIL", "ci/x")


def case_missing(s):
    fx = world(rules=[rule(("build", None), ("deploy-check", None))], runs=[run("build")])
    return problems(go(s, fx), 5, "HOLD", "deploy-check", "not registered")


def case_rules_page2(s):
    fx = world(rules=filler_rules() + [rule(("p2-check", None))], runs=[run("build")])
    return problems(go(s, fx), 5, "HOLD", "p2-check")


def case_runs_page2(s):
    fillers = [run(f"filler-{i}") for i in range(100)]
    fx = world(rules=[rule(("needle", None))], runs=fillers + [run("needle")])
    out = problems(go(s, fx), 0, "PASS", "needle")
    fx = world(rules=[rule(("needle", None))], runs=fillers + [run("needle", "failure")])
    return out + problems(go(s, fx), 4, "FAIL", "needle")


def case_unreadable_page(s):
    out = []
    for broken in ([1, "", "gh: Server Error (HTTP 502)\n"], [0, "<html>not json", ""],
                   [0, json.dumps({"not": "a list"}), ""]):
        fx = world(rules=filler_rules(), runs=[run("build")])
        fx[f"repos/{REPO}/rules/branches/main?per_page=100&page=2"] = broken
        out += problems(go(s, fx), 5, "HOLD", "rules")
    fx = world(runs=[run("build")])
    fx[f"repos/{REPO}/rules/branches/main?per_page=100&page=1"] = [1, "", "gh: Forbidden (HTTP 403)\n"]
    out += problems(go(s, fx), 5, "HOLD", "rules")
    fx = world(runs=[run("build")] * 3)  # a check-run list that doesn't add up to its count
    fx[f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100&page=1"] = [0, json.dumps(
        {"total_count": 5, "check_runs": [run("build")]}), ""]
    return out + problems(go(s, fx), 5, "HOLD", "check-runs")


def case_slash_base(s):
    enc = "release%2F1.0"
    fx = world(base="release/1.0", prot=classic(("build", None)), runs=[run("build")])
    r = go(s, fx)
    paths = [a[1] for a in r["log"]]
    out = problems(r, 0, "PASS")
    for want in (f"repos/{REPO}/branches/{enc}/protection/required_status_checks",
                 f"repos/{REPO}/rules/branches/{enc}?per_page=100&page=1"):
        if want not in paths:
            out.append(f"never read {want}: {paths}")
    return out + [f"unencoded base read: {p}" for p in paths if "release/1.0" in p]


def case_wrong_app(s):
    out = []
    fx = world(rules=[rule(("build", 111))], runs=[run("build", app=(222, "other"))])
    out += problems(go(s, fx), 5, "HOLD", "build", "another app", hasnt=("PASS",))
    fx = world(prot=classic(("build", 111)), runs=[run("build", app=(222, "other"))])
    out += problems(go(s, fx), 5, "HOLD", "build", "another app", hasnt=("PASS",))
    fx = world(rules=[rule(("build", 111))], runs=[run("build", app=(111, "right")),
                                                   run("other", app=(222, "other"))])
    return out + problems(go(s, fx), 0, "PASS", "build")


def case_unverifiable_identity(s):
    out = []
    fx = world(rules=[rule(("build", 111))], runs=[run("build", app=None)])
    out += problems(go(s, fx), 5, "HOLD", "build", "can't be verified")
    fx = world(rules=[rule(("build", 111))], runs=[run("lint")],
               statuses=[{"context": "build", "state": "success"}])
    out += problems(go(s, fx), 5, "HOLD", "build", "can't be verified")
    for bad in ("111", 0, True, 1.5):
        fx = world(rules=[rule(("build", bad))], runs=[run("build", app=(111, "right"))])
        out += problems(go(s, fx), 5, "HOLD", "can't be read")
    return out


def case_status_context(s):
    out = []
    fx = world(prot=classic(("ci/legacy", None)), runs=[run("build")],
               statuses=[{"context": "ci/legacy", "state": "success"}])
    out += problems(go(s, fx), 0, "PASS", "ci/legacy")
    fx = world(prot=classic(("ci/legacy", None)), runs=[run("build")],
               statuses=[{"context": "ci/legacy", "state": "pending"}])
    return out + problems(go(s, fx), 3, "NOT YET", "ci/legacy")


def case_protection_404_is_none(s):
    fx = world(rules=[rule(("build", None))], runs=[run("build")])  # NOT_PROTECTED, one rule
    out = problems(go(s, fx), 0, "PASS", "build")
    fx = world(runs=[run("build")])  # nothing anywhere: the check runs alone, no rules
    return out + problems(go(s, fx), 0, "PASS")


def case_other_protection_error(s):
    out = []
    for answer in ([1, '{"message":"Not Found"}', "gh: Not Found (HTTP 404)\n"],
                   [1, '{"message":"Branch not found"}', "gh: Branch not found (HTTP 404)\n"],
                   [1, '{"message":"Upgrade"}', "gh: Upgrade to GitHub Pro (HTTP 403)\n"],
                   [1, "", "gh: Server Error (HTTP 500)\n"], [0, "not json", ""],
                   [0, json.dumps(["not", "an object"]), ""]):
        fx = world(prot=answer, runs=[run("build")])
        out += problems(go(s, fx), 5, "HOLD", "classic protection")
    return out


def case_declared_gates(s):
    gates = [run(g) for g in GATES]
    out = problems(go(s, world(runs=gates), *req(*GATES)), 0, "PASS", "pr-check", "validate")
    out += problems(go(s, world(runs=gates[:2] + [run("lint")]), *req(*GATES)), 5, "HOLD",
                    "pr-check", "not registered")
    wrong = [run("validate", app=OTHER), run("dry-run"), run("pr-check")]
    out += problems(go(s, world(runs=wrong), *req(*GATES)), 5, "HOLD", "validate", "another app")
    odd = [run("validate", app=(15368, "not-actions")), run("dry-run"), run("pr-check")]
    return out + problems(go(s, world(runs=odd), *req(*GATES)), 5, "HOLD", "validate",
                          "can't be verified")


def case_head_not_reviewed(s):
    fx = world(runs=[run("build")], pr_head="f" * 40)
    return problems(go(s, fx), 5, "HOLD", "not the reviewed head")


def case_no_result_at_all(s):
    return problems(go(s, world()), 5, "HOLD", "no check result")


def case_unknown_state(s):
    fx = world(runs=[run("build", "mystery")])
    return problems(go(s, fx), 5, "HOLD", "build")


def case_precedence(s):
    fx = world(rules=[rule(("gone", None))], runs=[run("bad", "failure"),
                                                   run("slow", status="queued")])
    out = problems(go(s, fx), 4, "FAIL", "bad")
    fx = world(rules=[rule(("gone", None))], runs=[run("slow", status="queued")])
    return out + problems(go(s, fx), 5, "HOLD", "gone")


def case_bad_arguments(s):
    out = []
    for args in (("--repo", "nope", "--pr", "x", "--head", "abc"), ("-h",), ("--repo", REPO)):
        p = subprocess.run([sys.executable, "-I", str(s), *args], capture_output=True, text=True,
                           timeout=60)
        if p.returncode != 2 or p.stdout.startswith("PASS"):
            out.append(f"{args}: exit {p.returncode}: {p.stdout}")
    return out


def case_crash_holds(s):
    """A shape the script doesn't expect (an unhashable context) crashes inside it: HOLD, exit 5."""
    fx = world(prot=[0, json.dumps({"contexts": [["not", "a", "name"]], "checks": []}), ""],
               runs=[run("build")])
    return problems(go(s, fx), 5, "HOLD", "unexpected error")


def case_declared_gate_named_in_pass(s):
    """The PASS line names every declared gate, so a Director can see a `--require` left out."""
    r = go(s, world(runs=[run(g) for g in GATES]), *req(*GATES))
    return problems(r, 0, "PASS", *GATES)


def case_name_with_comma(s):
    """A check name with a comma and parentheses, as a matrix job has, is a valid --require."""
    name = "test (3.11, ubuntu)"
    return problems(go(s, world(runs=[run(name)]), *req(name)), 0, "PASS", name)


CASES = {
    "all green: PASS, exit 0": case_all_green,
    "a required check skipped by its own condition counts": case_skipped_required,
    "a pending check: NOT YET, exit 3": case_pending,
    "failure, cancelled and timed_out anywhere (a status too): FAIL, exit 4": case_fail,
    "a required check missing: HOLD, exit 5": case_missing,
    "a required check on page 2 of the rules is read": case_rules_page2,
    "a check run on page 2 of the check runs is read": case_runs_page2,
    "an unreadable rules page holds": case_unreadable_page,
    "a slash in the base name is read as one encoded path segment": case_slash_base,
    "a green same-name check from the wrong app doesn't count": case_wrong_app,
    "an identity that can't be verified holds": case_unverifiable_identity,
    "a required context met by a commit status": case_status_context,
    "the protection 404 `Branch not protected` reads as none": case_protection_404_is_none,
    "any other protection error holds": case_other_protection_error,
    "the declared gates are required with no rules, and only from GitHub Actions": case_declared_gates,
    "a head that isn't the reviewed head holds": case_head_not_reviewed,
    "no check result at all at the head holds": case_no_result_at_all,
    "a state the script doesn't know holds": case_unknown_state,
    "fail beats hold, hold beats not yet": case_precedence,
    "a bad argument (-h included) exits 2 and never passes": case_bad_arguments,
    "a crash inside the script is a HOLD, exit 5": case_crash_holds,
    "the PASS line names every declared gate": case_declared_gate_named_in_pass,
    "a --require name with a comma and parentheses is accepted": case_name_with_comma,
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
# Each: (what is turned off, the exact old text, the new text, the cases that must then fail).

MUTANTS = (
    ("paging off (stop after page 1)", "        if len(page) < PER_PAGE:", "        if True:",
     ("a required check on page 2 of the rules is read",
      "a check run on page 2 of the check runs is read")),
    ("encoding off (the base used as given)", 'base = quote(base, safe="")', "base = base",
     ("a slash in the base name is read as one encoded path segment",)),
    ("app match off (a same-name check from any app counts)",
     '            elif e["app"] != n["app"]:', "            elif False:",
     ("a green same-name check from the wrong app doesn't count",)),
    ("unreadable-page hold off (a page that can't be read reads as empty)",
     '        raise Unreadable(f"{path} can\'t be read ({why[:120]})")', "        return []",
     ("an unreadable rules page holds",)),
    ("identity check off (a run with no app counts as the right app)",
     '            if e["app"] is None:\n                unverified.append(e)',
     '            if e["app"] is None:\n                good.append(e)',
     ("an identity that can't be verified holds",)),
    ("protection errors all read as none", "        if NOT_PROTECTED in err.splitlines():",
     "        if True:", ("any other protection error holds",)),
    ("declared gates dropped",
     '    needs = [need(g, ACTIONS_APP[0], "declared gate", ACTIONS_APP[1]) for g in declared]',
     "    needs = []",
     ("the declared gates are required with no rules, and only from GitHub Actions",)),
)


def test_mutants(s: Path) -> None:
    text = s.read_text()
    root = Path(tempfile.mkdtemp(prefix="rc-mutant-"))
    try:
        for what, old, new, expect in MUTANTS:
            if text.count(old) != 1:
                check(f"mutant ({what}): its line is in the script exactly once", False, old)
                continue
            mutant = root / "required_checks.py"
            mutant.write_text(text.replace(old, new))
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
