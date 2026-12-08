#!/usr/bin/env python3
"""dv:director-mode, "The recheck before every merge", gate 2 (CI): reads, from GitHub itself, every
check the PR's base branch requires, then proves each one passed at the reviewed head from the
right app. Read-only: every call is `gh api <path>` with no other flag, so gh sends a GET; there
is no write, POST, PATCH or DELETE anywhere in this file.

    python3 -I required_checks.py --repo <owner/repo> --pr <N> --head <40-hex sha>
                                  [--require NAME ...]

`--head` is the reviewed head. `--require` (repeatable) names a gate the repo declares in its
AGENTS.md or CLAUDE.md (the skills repo: `validate`, `dry-run`, `pr-check`); each counts even
when the API shows no rule, and each must come from GitHub Actions (app id 15368, slug
`github-actions`, as the check runs of villavicencio/skills PR 212 show).

What it reads (all `gh api`, `{base}` the PR's base branch encoded as ONE path segment, so
`release/1.0` is `release%2F1.0`):
  - repos/{repo}/pulls/{N}: the base branch, and the head, which must equal `--head`;
  - repos/{repo}/branches/{base}/protection/required_status_checks: `contexts` and
    `checks[].{context,app_id}`. HTTP 404 with the message `Branch not protected` (gh exits 1 and
    prints `gh: Branch not protected (HTTP 404)`) reads as none; any other error holds;
  - repos/{repo}/rules/branches/{base}, every page (100 a page): the `context` and
    `integration_id` of every `required_status_checks` rule. Any page that can't be read holds;
  - repos/{repo}/commits/{head}/check-runs, every page: `name`, `status`, `conclusion`,
    `app.id`, `app.slug`;
  - repos/{repo}/commits/{head}/status, every page: the commit statuses. GitHub lets a required
    context be satisfied by a check run or by a commit status of that name (docs: "About
    protected branches", required status checks), and a classic `contexts` entry doesn't say
    which, so both are read. A status carries no app, so it satisfies only an entry with no app
    id; beside an entry with one it is an identity that can't be verified.

Identity: a classic `checks[].app_id` or a ruleset `integration_id` that is set matches only a
check run from that app; one that is not set (null, or -1 "any") matches any source by name. A
same-name result from another app never counts. A same-name run with no readable app, or an app
id that isn't a whole number, can't be verified and holds.

Outcomes (the first stdout line starts with the word; the line names the check or checks behind it):
  PASS      every required check is present from the right identity as `success`, `skipped` or
            `neutral` (GitHub counts all three as passing), and no check at the head failed
  NOT YET   no failure, but a check at the head (required or not) is still `queued`,
            `in_progress`, `waiting`, `requested` or `pending`
  FAIL      any check run or status at the head, required or not, is `failure`, `cancelled`,
            `timed_out`, `action_required`, `startup_failure`, `stale` or `error`
  HOLD      a required check is missing (not registered yet included), is only from another app,
            or has an identity that can't be verified; or the inventory can't be established (the
            PR, a rules page, the protection answer, the check runs or statuses unreadable or
            incomplete, a result in a state this script doesn't know, no result at all at the
            head); or the PR's head is not `--head`
  When several apply: FAIL, then HOLD, then NOT YET, then PASS.

Exit codes: 0 PASS; 3 NOT YET; 4 FAIL; 5 HOLD (a crash inside the script prints `HOLD: unexpected
error` and exits 5 too). Exit 2 is a bad argument (`-h` included); exit 1 comes only from outside
the script (python missing or too old). Anything else is not a pass either: treat it as HOLD.
Only an exit 0 whose first line starts with `PASS` is a pass, and its line names every `--require`
gate it was given: a PASS that doesn't name one means a `--require` was left out.

Stdlib only, Python 3.9 or later. Offline tests: tooling/evals/test_required_checks.py.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from urllib.parse import quote

GH = "gh"
CALL_TIMEOUT_S = 60
PER_PAGE = 100
MAX_PAGES = 30  # a list longer than this is not read in full: hold
ACTIONS_APP = (15368, "github-actions")  # id and slug of GitHub Actions' check runs
EXIT_PASS, EXIT_NOT_YET, EXIT_FAIL, EXIT_HOLD = 0, 3, 4, 5
NOT_PROTECTED = "gh: Branch not protected (HTTP 404)"

PENDING_STATUS = {"queued", "in_progress", "waiting", "requested", "pending"}
OK_CONCLUSION = {"success", "skipped", "neutral"}
FAIL_CONCLUSION = {"failure", "cancelled", "timed_out", "action_required", "startup_failure",
                   "stale"}


class Unreadable(Exception):
    """A read that can't be trusted: the gate holds."""


def gh_api(path: str) -> tuple:
    """`gh api <path>` and nothing else (no method or field flag: a GET). (exit, stdout, stderr)."""
    try:
        p = subprocess.run([GH, "api", path], stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=CALL_TIMEOUT_S, check=False)
    except FileNotFoundError:
        raise Unreadable("gh is not on PATH")
    except subprocess.TimeoutExpired:
        raise Unreadable(f"gh api {path} gave no answer in {CALL_TIMEOUT_S} s")
    except OSError as e:
        raise Unreadable(f"gh could not start: {e}")
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def read_json(path: str):
    code, out, err = gh_api(path)
    if code != 0:
        why = (err.strip().splitlines() or [f"exit {code}"])[0]
        raise Unreadable(f"{path} can't be read ({why[:120]})")
    try:
        return json.loads(out)
    except ValueError:
        raise Unreadable(f"{path} answered something that is not JSON")


def read_pages(path: str, key: str | None = None) -> list:
    """Every page of a list read, 100 to a page: the list itself, or `key` of each page's object
    (check runs, statuses), whose `total_count` must then equal what was read."""
    items: list = []
    for n in range(1, MAX_PAGES + 1):
        data = read_json(f"{path}?per_page={PER_PAGE}&page={n}")
        page = data if key is None else (data.get(key) if isinstance(data, dict) else None)
        if not isinstance(page, list):
            raise Unreadable(f"{path} page {n} is not the list it should be")
        items.extend(page)
        if len(page) < PER_PAGE:
            if key is not None:
                total = data.get("total_count")
                if isinstance(total, bool) or total != len(items):
                    raise Unreadable(f"{path} gave {len(items)} of {total!r} results")
            return items
    raise Unreadable(f"{path} runs past {MAX_PAGES} pages")


def app_id(value, where: str):
    """A configured app or integration id: None for any source, else a positive whole number."""
    if value is None or value == -1:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise Unreadable(f"{where}: app id {value!r} can't be read")
    return value


def need(name, app, source: str, slug: str | None = None) -> dict:
    if not isinstance(name, str) or not name.strip():
        raise Unreadable(f"{source}: a required check has no readable name")
    return {"name": name, "app": app, "slug": slug, "source": source}


def classic_needs(base: str, repo: str) -> list:
    code, out, err = gh_api(f"repos/{repo}/branches/{base}/protection/required_status_checks")
    if code != 0:
        if NOT_PROTECTED in err.splitlines():
            return []
        why = (err.strip().splitlines() or [f"exit {code}"])[0]
        raise Unreadable(f"classic protection can't be read ({why[:120]})")
    try:
        data = json.loads(out)
    except ValueError:
        raise Unreadable("classic protection answered something that is not JSON")
    contexts, checks = (data.get("contexts"), data.get("checks")) if isinstance(data, dict) \
        else (None, None)
    if not isinstance(contexts, list) or not (checks is None or isinstance(checks, list)):
        raise Unreadable("classic protection answered a shape this script doesn't know")
    found, named = [], set()
    for c in checks or []:
        if not isinstance(c, dict):
            raise Unreadable("classic protection has a check that is not an object")
        found.append(need(c.get("context"), app_id(c.get("app_id"), "classic protection"),
                          "classic protection"))
        named.add(c.get("context"))
    found += [need(c, None, "classic protection") for c in contexts if c not in named]
    return found


def rules_needs(base: str, repo: str) -> list:
    found = []
    for rule in read_pages(f"repos/{repo}/rules/branches/{base}"):
        if not isinstance(rule, dict):
            raise Unreadable("a ruleset rule is not an object")
        if rule.get("type") != "required_status_checks":
            continue
        params = rule.get("parameters")
        entries = params.get("required_status_checks") if isinstance(params, dict) else None
        if not isinstance(entries, list):
            raise Unreadable("a required_status_checks rule has no readable list")
        for e in entries:
            if not isinstance(e, dict):
                raise Unreadable("a required_status_checks entry is not an object")
            found.append(need(e.get("context"), app_id(e.get("integration_id"), "ruleset"),
                              "ruleset"))
    return found


def run_evidence(r) -> dict:
    app = r.get("app") if isinstance(r, dict) else None
    ok_app = isinstance(app, dict) and isinstance(app.get("id"), int) \
        and not isinstance(app.get("id"), bool) and isinstance(app.get("slug"), str)
    if not isinstance(r, dict) or not isinstance(r.get("name"), str) \
            or not isinstance(r.get("status"), str):
        raise Unreadable("a check run has no readable name or status")
    status, conclusion = r["status"], r.get("conclusion")
    if status != "completed":
        state = "pending" if status in PENDING_STATUS else "unknown"
    elif conclusion in OK_CONCLUSION:
        state = "ok"
    elif conclusion in FAIL_CONCLUSION:
        state = "fail"
    else:
        state = "unknown"
    return {"name": r["name"], "state": state, "kind": "check run",
            "what": conclusion if status == "completed" else status,
            "app": app["id"] if ok_app else None, "slug": app["slug"] if ok_app else None}


def status_evidence(s) -> dict:
    if not isinstance(s, dict) or not isinstance(s.get("context"), str) \
            or not isinstance(s.get("state"), str):
        raise Unreadable("a commit status has no readable context or state")
    state = {"success": "ok", "pending": "pending", "failure": "fail", "error": "fail"}.get(
        s["state"], "unknown")
    return {"name": s["context"], "state": state, "kind": "commit status", "what": s["state"],
            "app": None, "slug": None}


def judge(n: dict, runs: list, statuses: list) -> tuple:
    """One required check against the evidence at the head: (state, why). state is ok, pending or
    hold; a failure is caught for every check, required or not, by the caller."""
    named = [e for e in runs if e["name"] == n["name"]]
    by_status = [e for e in statuses if e["name"] == n["name"]]
    if n["app"] is None:
        good, unverified, wrong = named + by_status, [], []
    else:
        good, unverified, wrong = [], list(by_status), []
        for e in named:
            if e["app"] is None:
                unverified.append(e)
            elif e["app"] != n["app"]:
                wrong.append(e)
            elif n["slug"] is not None and e["slug"] != n["slug"]:
                unverified.append(e)
            else:
                good.append(e)
    if not good:
        if unverified:
            return "hold", f"{n['name']} ({n['source']}): same-name result whose identity can't " \
                           f"be verified, so app {n['app']} can't be shown"
        if wrong:
            apps = ", ".join(sorted({f"{e['slug']} {e['app']}" for e in wrong}))
            return "hold", f"{n['name']} ({n['source']}): only from another app ({apps}), " \
                           f"not app {n['app']}"
        return "hold", f"{n['name']} ({n['source']}): no result at the head (not registered)"
    states = {e["state"] for e in good}
    if "fail" in states:
        return "fail", n["name"]
    if "unknown" in states:
        return "hold", f"{n['name']} ({n['source']}): a result in a state this script doesn't know"
    return ("pending", n["name"]) if "pending" in states else ("ok", n["name"])


def evaluate(repo: str, pr: str, head: str, declared: list) -> tuple:
    """(outcome, reasons): the outcome one of PASS, NOT YET, FAIL, HOLD."""
    holds, fails, pendings = [], [], []
    try:
        data = read_json(f"repos/{repo}/pulls/{pr}")
        base = data["base"]["ref"] if isinstance(data, dict) else None
        at = data["head"]["sha"]
    except (KeyError, TypeError):
        return "HOLD", ["the PR's base and head can't be read"]
    except Unreadable as e:
        return "HOLD", [str(e)]
    if not isinstance(base, str) or not base:
        return "HOLD", ["the PR's base branch can't be read"]
    if at != head:
        return "HOLD", [f"the PR's head is {at}, not the reviewed head {head}"]
    base = quote(base, safe="")  # one path segment: `/` is %2F

    needs = [need(g, ACTIONS_APP[0], "declared gate", ACTIONS_APP[1]) for g in declared]
    for read in (classic_needs, rules_needs):
        try:
            needs += read(base, repo)
        except Unreadable as e:
            holds.append(f"inventory: {e}")
    try:
        runs = [run_evidence(r) for r in read_pages(f"repos/{repo}/commits/{head}/check-runs",
                                                    "check_runs")]
        statuses = [status_evidence(s) for s in read_pages(f"repos/{repo}/commits/{head}/status",
                                                           "statuses")]
    except Unreadable as e:
        return "HOLD", holds + [f"evidence at the head: {e}"]
    if not runs and not statuses:
        holds.append("no check result at all at the head")
    for e in runs + statuses:
        label = f"{e['name']} {e['what']} ({e['kind']}" \
                + (f", {e['slug']}" if e["slug"] else "") + ")"
        if e["state"] == "fail":
            fails.append(label)
        elif e["state"] == "pending":
            pendings.append(label)
        elif e["state"] == "unknown":
            holds.append(f"{label}: a state this script doesn't know")
    green = []
    for n in needs:
        state, why = judge(n, runs, statuses)
        if state == "hold":
            holds.append(why)
        elif state == "ok":
            green.append(n["name"])
    if fails:
        return "FAIL", fails
    if holds:
        return "HOLD", list(dict.fromkeys(holds))
    if pendings:
        return "NOT YET", pendings
    inventory = ", ".join(sorted(set(green))) or "none"
    return "PASS", [f"{len(set(green))} required check(s) green at {head[:12]} ({inventory})"]


def main(argv: list) -> int:
    p = argparse.ArgumentParser(description="Gate 2: every required check, proved at the head.",
                                add_help=False)  # -h would exit 0
    p.add_argument("--repo", required=True)
    p.add_argument("--pr", required=True)
    p.add_argument("--head", required=True)
    p.add_argument("--require", action="append", default=[], metavar="NAME")
    a = p.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", a.repo) \
            or not re.fullmatch(r"[0-9]+", a.pr) or not re.fullmatch(r"[0-9a-f]{40}", a.head) \
            or not all(re.fullmatch(r"[ -~]{1,100}", r) for r in a.require):
        p.error("--repo owner/repo, --pr digits, --head a full lowercase sha, --require a name")
    outcome, reasons = evaluate(a.repo, a.pr, a.head, a.require)
    line = f"{outcome}: " + "; ".join(reasons)
    print(re.sub(r"[^\x20-\x7e]", "?", line)[:1500])
    return {"PASS": EXIT_PASS, "NOT YET": EXIT_NOT_YET, "FAIL": EXIT_FAIL}.get(outcome, EXIT_HOLD)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:  # a crash is a hold, never a pass
        print(f"HOLD: unexpected error ({type(e).__name__}: {str(e)[:200]})")
        sys.exit(EXIT_HOLD)
