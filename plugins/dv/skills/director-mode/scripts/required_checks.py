#!/usr/bin/env python3
"""dv:director-mode, "The recheck before every merge", gate 2 (CI): proves the repo's declared gates
passed at the reviewed head, and holds when the base branch configures any check requirement of
its own other than the one kind it can prove (below). Read-only: every call is `gh api <path>`
with no other flag, so gh sends a GET; there is no write, POST, PATCH or DELETE anywhere in this
file.

    python3 -I required_checks.py --repo <owner/repo> --pr <N> --head <40-hex sha> --base <branch>
                                  [--require NAME ...] [--strict <workflow path>=<job name> ...]

`--success-only` requires a nonempty gate list and exact success on each required job
and matching check run, including ordinary --require gates. Defaults below are unchanged.

`--head` is the reviewed head and `--base` the verified base branch: the PR must have both, or the
gate holds (a base changed at the same head is caught). `--require` (repeatable) names a gate the
repo declares in its AGENTS.md or CLAUDE.md (the skills repo: `validate`, `dry-run`); each must come
from GitHub Actions (app id 15368, slug `github-actions`, as villavicencio/skills PR 212's check
runs show). `--strict` (repeatable) names one job that must come from that workflow file (the
skills repo's release-notes gate: `.github/workflows/release-notes-gate.yml=pr-check`) and conclude
exactly `success`; skipped or neutral hold, and a same-name job from another workflow never counts.
It is a declared gate too, and a PASS line lists it as `<job> (strict)`. With no `--require` and no
`--strict` there is nothing to prove: a PASS line says `0 required check(s)`.

Scope. The gate evaluates the declared gates. It evaluates a check the base branch configures
only by matching it to one of them (VIL-1546). It reads classic protection and every rules page,
and passes only when that complete read shows no check requirement, or only requirements of the
provable kind, each proven. The provable kind is a required check (classic `checks[]`, or an
entry of a ruleset's `required_status_checks` rule) that:
  - names exactly one declared gate of this call (`--require` or `--strict`), by its exact name;
  - is pinned to GitHub Actions: classic `app_id` or ruleset `integration_id` 15368. One from any
    source (`app_id` null, -1 or another value, `integration_id` absent, null or another value,
    a classic `contexts` name with no `checks` entry) holds: GitHub's docs say any source lets
    anyone set the status and its author can only be checked by hand ("About protected
    branches");
  - doesn't require the branch to be up to date (classic `strict` exactly false, the rule's
    `strict_required_status_checks_policy` exactly false): the script doesn't prove that;
  - and is proven when that gate passes on the evidence below (for a `--strict` job, the trusted
    run and exactly `success`) and the PR's test merge commit (`merge_commit_sha`, read with the
    PR) has no check run and no commit status at all. GitHub requires a check on the test merge
    commit when that commit has a status and on the head commit otherwise (docs, "Troubleshooting
    required status checks"), so with none there the head, where the gate was proven, is the
    commit GitHub evaluates. Required check runs of GitHub Actions attach to the PR head (the
    pull_request_target run 48154715909 does). A test merge commit with any result holds.
A provable requirement whose gate is pending is NOT YET and whose gate failed is FAIL, as that
gate's own outcome; a held gate holds with CONFIGURED as well. Every other configured
requirement holds the merge with exactly `configured requirements: verify by hand`, even with
every declared gate green: classic `contexts` or `checks` of another kind, a
`required_status_checks` rule of another kind, a `workflows` (required workflows) rule,
`code_scanning`, `merge_queue` or `required_deployments`, any rule type this script can't
classify (unknown, untyped, or not an object), and a protection answer that can't be read as the
shapes it knows; so does a configuration that mixes one provable requirement with one that is
not. Verifying by hand is a diagnostic only: it does not clear the hold, which only a later
automated PASS clears. An unreadable protection answer (HTTP 403, a 404 other than `Branch not
protected`, 5xx, output that isn't JSON), an unreadable rules page, or a test merge commit that
can't be read (no `merge_commit_sha`, or its check runs or statuses unreadable) holds with its own
reason.

What it reads (all `gh api`, `{base}` the PR's base branch encoded as ONE path segment, so
`release/1.0` is `release%2F1.0`):
  - repos/{repo}/pulls/{N}: the base branch, the head, which must equal `--head`, and
    `merge_commit_sha`, which "before merging ... holds the SHA of the test merge commit" (docs,
    "Get a pull request");
  - repos/{repo}/branches/{base}/protection/required_status_checks. HTTP 404 with the message
    `Branch not protected` (gh exits 1 and prints `gh: Branch not protected (HTTP 404)`) reads as
    none; a 200 answer with empty `contexts` and `checks` is none too;
  - repos/{repo}/rules/branches/{base}, every page (100 a page);
  - repos/{repo}/actions/runs?head_sha={head}, every page: the complete inventory of the head's
    workflow runs, read independently of the check runs: `id`, `check_suite_id`, `path`, `event`,
    `created_at`, `run_attempt`, `status`, `head_sha`, `pull_requests[]` (number, base.ref,
    head.sha). GitHub returns at most 1,000 results for this search (docs, "List workflow runs for
    a repository"); a `total_count` that doesn't match what was read holds;
  - repos/{repo}/commits/{head}/check-runs, every page (GitHub's default filter=latest, which
    keeps the current attempt of a check within a check suite and still lists every suite):
    `id`, `name`, `status`, `conclusion`, `app.id`, `app.slug`, `check_suite.id`;
  - for each run that decides a declared gate, repos/{repo}/actions/runs/{run id}/attempts/
    {run_attempt}/jobs, every page: the jobs of its CURRENT attempt (`id`, `name`, `status`,
    `conclusion`, `run_attempt`, `check_run_url`). A job's id is its check run's id (verified on
    PR 212's runs and on run 47973258667). A rerun keeps the run and its check suite and makes new
    check runs, so the check-run list can still show an older attempt's green check (attempt 1 of
    run 47973258667 is hidden by filter=latest only once attempt 2's check runs exist);
  - repos/{repo}/commits/{head}/status, every page: the commit statuses (they can fail or delay
    the gate; a declared gate is a GitHub Actions job, so a status never satisfies one);
  - only when every configured requirement is a candidate of the provable kind and each names
    exactly one declared gate that doesn't hold, repos/{repo}/commits/{merge_commit_sha}/
    check-runs and .../status, every page: the test merge commit's check results, which must be
    none.

Evidence for a declared gate (GitHub Actions check runs only; evidence is per workflow file):
  - PR-eligible: GitHub evaluates a check made by a workflow job for a PR only when the run was
    triggered by `push`, `pull_request`, `pull_request_review`, `pull_request_target`,
    `deployment` or `deployment_status` (docs, "Troubleshooting required status checks"). A run
    from any other event (`workflow_dispatch`, `schedule`, ...) is never evidence, but it can
    still FAIL the gate or leave it NOT YET (it is a check at the head).
  - Newest suite, from the run inventory, not from the check runs: of a workflow file's eligible
    runs at the head only the newest decides, because GitHub "only evaluate[s] the latest check
    suite for each workflow". "Newest" is creation order, (`created_at`, then run `id`): a run's id,
    run_number and created_at agree on 300 runs of the skills repo, and a rerun keeps the run id,
    suite id and created_at and moves only `run_started_at` (run 47973258667, attempt 2), so a rerun
    of an older suite does not become the newest. GitHub doesn't document its own ordering; this is
    the one verified on those runs.
  - Current attempt: a check run is evidence only when it is proved to be a job of the deciding
    run's current attempt (`run_attempt` from the run inventory): the job must be in that
    attempt's jobs list and a check run of GitHub Actions with the same id must be listed. The
    attempt's own job decides: queued or in progress is NOT YET, failed is FAIL, so an old green
    check never passes after attempt 2 was queued or failed. No job of that name in the attempt yet
    is NOT YET while the run is incomplete and a HOLD once it finished; a jobs list that is
    unreadable, incomplete (`total_count`), ambiguous (a job of another attempt, a duplicate id, a
    `check_run_url` that isn't the job's) or a green job with no matching check run is a HOLD. A
    check run of an older attempt whose job ran again is ignored by the FAIL and NOT YET scan.
    Unverified: whether a "re-run failed jobs" attempt lists the jobs it carried over; if it
    doesn't, those jobs hold.
  - A newest run that holds no job of the required name yet (jobs register as the run progresses)
    is NOT YET while its run is queued, in progress, waiting or requested, and a HOLD once its run
    is completed without the job; it is never a pass on an older run. That needs the workflow to be
    known: a declared gate whose job no check run at the head carries yet (a first run still
    registering, or a job that only appears after `needs:` jobs finish) is a HOLD, not registered,
    except for a `--strict` job, whose workflow is given. NOT YET needs the job to have appeared
    in an earlier run of that workflow at the head.
  - A `--strict` job must come from that workflow path, and its run must be the trusted
    `pull_request_target` run for this PR: event exactly `pull_request_target`, its `head_sha` the
    reviewed head, and its `pull_requests[]` naming this PR number with `base.ref` the verified
    base and `head.sha` the reviewed head. Only such runs are candidates, the newest of them
    decides, and none holds. (Live run 48141868212 shows these fields.) The runner's GITHUB_SHA
    for a pull_request_target run is the base commit, but the REST run's `head_sha` (and
    `head_commit.id`) is the PR head: live runs 48154715909 and 48157801448 show it, and
    test_required_checks.py replays run 48154715909's record. For that workflow file
    only trusted runs are ranked: an untrusted run of it (another PR's pull_request_target run, a
    push run) never supersedes the trusted run's jobs and stays in the FAIL and NOT YET scan. A
    declared (non-strict) gate in the same file is judged on the newest eligible run, as any other.
  - Identity: the check run's app must be GitHub Actions (id 15368 and slug `github-actions`); a
    same-name result from another app never counts, and one with no readable app, or a slug that
    doesn't match, can't be verified and holds.

Outcomes (the first stdout line starts with the word; the line names the check or checks behind it):
  PASS      the complete read shows no configured requirement, or only provable ones, each proven
            (the line then names them after the gates), and every declared gate is present
            from GitHub Actions, current and PR-eligible, as `success`, `skipped` or `neutral`
            (GitHub counts all three as passing; a `--strict` job only `success`), and no check
            at the head failed
  NOT YET   no failure, but a check at the head (declared or not) is still `queued`,
            `in_progress`, `waiting`, `requested` or `pending`, or a declared gate's newest suite
            has no job yet while its run is incomplete (a provable configured requirement whose
            gate is pending is NOT YET this way)
  FAIL      any check run or status at the head that is current, declared or not, is `failure`,
            `cancelled`, `timed_out`, `action_required`, `startup_failure`, `stale` or `error`
  HOLD      `configured requirements: verify by hand` (any configured requirement but a proven one
            of the provable kind); or a declared gate is missing, only from
            another app, another workflow or runs GitHub doesn't evaluate, unverifiable, a
            `--strict` job that is skipped, neutral or without trusted provenance, or a newest
            suite that finished without it; or the evidence can't be established (the PR,
            protection, a rules page, the run inventory, check runs or statuses unreadable or
            incomplete; the test merge commit unknown or unreadable; a result in a state this
            script doesn't know; no result at all at the head); or the PR's head is not `--head`
            or its base not `--base`
  When several apply: FAIL, then HOLD, then NOT YET, then PASS, among what the script could read
  (an unreadable PR, a wrong head or base, or unreadable evidence holds before anything else is
  looked at). `configured requirements: verify by hand` is a HOLD: it beats NOT YET and PASS, and a
  FAIL beats it.

Exit codes: 0 PASS; 3 NOT YET; 4 FAIL; 5 HOLD (a crash inside the script prints `HOLD: unexpected
error` and exits 5 too). Exit 2 is a bad argument (`-h` included); exit 1 comes only from outside
the script (python missing or too old). Anything else is not a pass either: treat it as HOLD.
Only an exit 0 whose first line starts with `PASS` and names every declared gate it was given is a
pass: a PASS that doesn't name one means a `--require` or `--strict` was left out. Details of a
configured-requirement hold go to stderr as `diagnostic:` lines.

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
CONFIGURED = "configured requirements: verify by hand"
DIAGNOSTICS: list = []  # why a configured-requirement hold was made, for stderr

# the events whose workflow runs GitHub evaluates for a PR (docs, "Troubleshooting required status
# checks"); merge_group is for a merge queue's own ref, not a PR head
PR_EVENTS = {"push", "pull_request", "pull_request_review", "pull_request_target", "deployment",
             "deployment_status"}
# rule types that impose no check, workflow, result or merge-queue requirement; every other type
# (required_status_checks, workflows, code_scanning, merge_queue, required_deployments, unknown)
# is a configured requirement
HARMLESS_RULES = {"creation", "update", "deletion", "required_linear_history",
                  "required_signatures", "pull_request", "non_fast_forward",
                  "commit_message_pattern", "commit_author_email_pattern",
                  "committer_email_pattern", "branch_name_pattern", "tag_name_pattern",
                  "file_path_restriction", "max_file_path_length", "file_extension_restriction",
                  "max_file_size"}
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


def read_pages(path: str, key: str | None = None, extra: str = "") -> list:
    """Every page of a list read, 100 to a page: the list itself, or `key` of each page's object
    (check runs, statuses, workflow runs), whose `total_count` must then equal what was read.
    `extra` is a query prefix such as "head_sha=<sha>&"."""
    items: list = []
    for n in range(1, MAX_PAGES + 1):
        data = read_json(f"{path}?{extra}per_page={PER_PAGE}&page={n}")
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


def need(name: str, source: str, strict: str | None = None) -> dict:
    return {"name": name, "app": ACTIONS_APP[0], "slug": ACTIONS_APP[1], "source": source,
            "strict": strict}


def pinned(context, app, where: str, candidates: list, configured: list) -> None:
    """One required check of the base branch's configuration. It is a candidate for the provable
    kind only when it names a check and pins it to GitHub Actions; one from any source (no app
    named: classic `app_id` null, a ruleset entry without `integration_id`) or from another app
    is configured, and holds."""
    if not isinstance(context, str) or not context:
        configured.append(f"{where} requires a check whose name can't be read")
    elif isinstance(app, bool) or not isinstance(app, int):
        configured.append(f"{where} requires {context} from any source (no app named)")
    elif app != ACTIONS_APP[0]:
        configured.append(f"{where} requires {context} from app {app}, not GitHub Actions")
    else:
        candidates.append((context, where))


def required_checks_rule(rule: dict, candidates: list, configured: list) -> None:
    """A ruleset's required_status_checks rule: each entry is a candidate (`pinned`), and a rule
    that requires the branch to be up to date, or of a shape this script doesn't know, holds."""
    params = rule.get("parameters")
    entries = params.get("required_status_checks") if isinstance(params, dict) else None
    if not isinstance(entries, list) or not entries:
        configured.append("a required_status_checks rule of a shape this script doesn't know")
        return
    if params.get("strict_required_status_checks_policy") is not False:
        configured.append("a required_status_checks rule requires the branch to be up to date")
    for c in entries:
        c = c if isinstance(c, dict) else {}
        pinned(c.get("context"), c.get("integration_id"), "a required_status_checks rule",
               candidates, configured)


def read_requirements(repo: str, base: str) -> tuple:
    """Classic protection and every rules page: (holds, candidates). The holds are those of reads
    that failed, each with its own reason; a requirement that is configured and not a candidate,
    or evidence that is ambiguous, is added as CONFIGURED (once) and its details go to
    DIAGNOSTICS. A candidate is (check name, where it is required): a required check pinned to
    GitHub Actions that `prove_configured` may prove once the declared gates are judged."""
    holds: list = []
    configured: list = []
    candidates: list = []
    try:
        code, out, err = gh_api(f"repos/{repo}/branches/{base}/protection/required_status_checks")
        if code != 0:
            if NOT_PROTECTED not in err.splitlines():
                why = (err.strip().splitlines() or [f"exit {code}"])[0]
                holds.append(f"classic protection can't be read ({why[:120]})")
        else:
            try:
                data, readable = json.loads(out), True
            except ValueError:
                data, readable = None, False
                holds.append("classic protection answered something that is not JSON")
            if readable:  # a JSON `null` or list is a shape this script doesn't know
                contexts = data.get("contexts") if isinstance(data, dict) else None
                checks = data.get("checks") if isinstance(data, dict) else None
                if not isinstance(contexts, list) or not (checks is None
                                                          or isinstance(checks, list)):
                    configured.append("classic protection answered a shape this script "
                                      "doesn't know")
                elif contexts or checks:
                    if data.get("strict") is not False:
                        configured.append("classic protection requires the branch to be up to "
                                          "date")
                    names = set()
                    for c in checks or []:
                        c = c if isinstance(c, dict) else {}
                        names.add(c.get("context"))
                        pinned(c.get("context"), c.get("app_id"), "classic protection",
                               candidates, configured)
                    if any(not isinstance(x, str) or x not in names for x in contexts):
                        configured.append("classic protection requires a context with no "
                                          "checks entry (no app named)")
    except Unreadable as e:
        holds.append(f"classic protection can't be read ({e})")
    try:
        for rule in read_pages(f"repos/{repo}/rules/branches/{base}"):
            kind = rule.get("type") if isinstance(rule, dict) else None
            if not isinstance(kind, str) or not kind.strip():
                configured.append("a ruleset rule has no readable type")
            elif kind not in HARMLESS_RULES:
                if kind == "required_status_checks":
                    required_checks_rule(rule, candidates, configured)
                else:
                    configured.append(f"a ruleset rule of type {kind}")
    except Unreadable as e:
        holds.append(f"rules can't be read: {e}")
    if configured:
        DIAGNOSTICS.extend(dict.fromkeys(configured))
        holds.append(CONFIGURED)
        return holds, []
    return holds, candidates


def prove_configured(repo: str, candidates: list, verdicts: dict, merge) -> tuple:
    """The provable kind of configured requirement: (holds, the names proven). Each candidate must
    name exactly one declared gate of this call; that gate's own verdict decides (ok proves it; a
    pending or failed gate is already NOT YET or FAIL; a held one adds CONFIGURED). GitHub
    evaluates a required check on the head only when the PR's test merge commit has no status
    (docs, "Troubleshooting required status checks"), so that commit must have no check run and
    no commit status at all; with one it holds, and a test merge commit that can't be read holds
    with its own reason."""
    if not candidates:
        return [], []
    unproven = []
    for name, where in candidates:
        states = verdicts.get(name, [])
        if len(states) != 1:
            unproven.append(f"{where} requires {name}, which is not exactly one declared gate of "
                            "this call")
        elif states[0] == "hold":
            unproven.append(f"{where} requires {name}, and that declared gate holds")
    if unproven:
        DIAGNOSTICS.extend(dict.fromkeys(unproven))
        return [CONFIGURED], []
    if not isinstance(merge, str) or not re.fullmatch(r"[0-9a-f]{40}", merge):
        return ["the PR's test merge commit can't be read (merge_commit_sha "
                f"{str(merge)[:60]!r})"], []
    try:
        on_merge = read_pages(f"repos/{repo}/commits/{merge}/check-runs", "check_runs") \
            + read_pages(f"repos/{repo}/commits/{merge}/status", "statuses")
    except Unreadable as e:
        return [f"the test merge commit's check results can't be read: {e}"], []
    if on_merge:
        DIAGNOSTICS.append(f"the test merge commit {merge[:12]} has {len(on_merge)} check "
                           "result(s), so GitHub may require the configured checks there, not at "
                           "the head")
        return [CONFIGURED], []
    return [], sorted({name for name, _ in candidates})


def classify(status: str, conclusion) -> str:
    if status != "completed":
        return "pending" if status in PENDING_STATUS else "unknown"
    if conclusion in OK_CONCLUSION:
        return "ok"
    return "fail" if conclusion in FAIL_CONCLUSION else "unknown"


def run_evidence(r) -> dict:
    app = r.get("app") if isinstance(r, dict) else None
    ok_app = isinstance(app, dict) and isinstance(app.get("id"), int) \
        and not isinstance(app.get("id"), bool) and isinstance(app.get("slug"), str)
    if not isinstance(r, dict) or not isinstance(r.get("name"), str) \
            or not isinstance(r.get("status"), str):
        raise Unreadable("a check run has no readable name or status")
    status, conclusion = r["status"], r.get("conclusion")
    state = classify(status, conclusion)
    suite = r.get("check_suite")
    suite = suite.get("id") if isinstance(suite, dict) else None
    cid = r.get("id")
    return {"name": r["name"], "state": state, "kind": "check run",
            "what": conclusion if status == "completed" else status,
            "id": cid if isinstance(cid, int) and not isinstance(cid, bool) else None,
            "app": app["id"] if ok_app else None, "slug": app["slug"] if ok_app else None,
            "suite": suite if isinstance(suite, int) and not isinstance(suite, bool) else None}


def status_evidence(s) -> dict:
    if not isinstance(s, dict) or not isinstance(s.get("context"), str) \
            or not isinstance(s.get("state"), str):
        raise Unreadable("a commit status has no readable context or state")
    state = {"success": "ok", "pending": "pending", "failure": "fail", "error": "fail"}.get(
        s["state"], "unknown")
    return {"name": s["context"], "state": state, "kind": "commit status", "what": s["state"],
            "app": None, "slug": None, "suite": None, "wf": None, "eligible": True,
            "superseded": False, "id": None}


def run_record(w) -> dict:
    """One workflow run of the head's inventory, or Unreadable."""
    if not isinstance(w, dict):
        raise Unreadable("a workflow run is not an object")
    ints = all(isinstance(w.get(k), int) and not isinstance(w.get(k), bool)
               for k in ("id", "check_suite_id", "run_attempt"))
    strs = all(isinstance(w.get(k), str) and w[k] for k in ("path", "event", "created_at",
                                                            "status", "head_sha"))
    if not ints or not strs or w["run_attempt"] < 1:
        raise Unreadable("a workflow run at the head can't be read")
    links = []
    prs = w.get("pull_requests")
    for pr in prs if isinstance(prs, list) else []:  # null or empty: no link
        try:
            if isinstance(pr["number"], int) and not isinstance(pr["number"], bool):
                links.append((pr["number"], pr["base"]["ref"], pr["head"]["sha"]))
        except (KeyError, TypeError):
            pass  # an entry that can't be read links nothing
    return {"id": w["id"], "check_suite_id": w["check_suite_id"], "path": w["path"],
            "event": w["event"], "status": w["status"], "head_sha": w["head_sha"],
            "attempt": w["run_attempt"], "links": links, "eligible": w["event"] in PR_EVENTS,
            "order": (w["created_at"], w["id"])}  # creation order: a rerun doesn't move it


def attempt_jobs(repo: str, w: dict, ctx: dict) -> list:
    """The jobs of a workflow run's current attempt (every page of
    actions/runs/<id>/attempts/<run_attempt>/jobs), the one read that ties a check run to the
    attempt that made it: a job's id is its check run's id (check_run_url ends with it; verified on
    PR 212's runs and on the rerun 47973258667). Unreadable, incomplete or ambiguous: Unreadable."""
    if w["id"] not in ctx["jobs"]:
        found, ids = [], set()
        for j in read_pages(f"repos/{repo}/actions/runs/{w['id']}/attempts/{w['attempt']}/jobs",
                            "jobs"):
            j = j if isinstance(j, dict) else {}
            ok = isinstance(j.get("id"), int) and not isinstance(j.get("id"), bool) \
                and isinstance(j.get("name"), str) and isinstance(j.get("status"), str) \
                and j.get("run_attempt") == w["attempt"] \
                and isinstance(j.get("check_run_url"), str) \
                and j["check_run_url"].endswith(f"/{j.get('id')}")
            if not ok or j["id"] in ids:
                raise Unreadable(f"the jobs of run {w['id']} attempt {w['attempt']} can't be "
                                 "read as that attempt's jobs")
            ids.add(j["id"])
            found.append({"id": j["id"], "name": j["name"],
                          "state": classify(j["status"], j.get("conclusion")),
                          "what": j.get("conclusion") if j["status"] == "completed" else j["status"]})
        ctx["jobs"][w["id"]] = found
    return ctx["jobs"][w["id"]]


def trusted(w: dict, ctx: dict) -> bool:
    """The strict gate's provenance: the trusted pull_request_target run for this PR, the
    reviewed head and the verified base."""
    return w["event"] == "pull_request_target" and w["head_sha"] == ctx["head"] \
        and (ctx["pr"], ctx["base"], ctx["head"]) in w["links"]


def is_actions(e: dict) -> bool:
    return e["kind"] == "check run" and e["app"] == ACTIONS_APP[0]


def annotate(inventory: list, runs: list, strict_paths: set, ctx: dict) -> None:
    """Give each GitHub Actions check run its workflow run (`wf`), whether GitHub evaluates it for
    a PR (`eligible`) and whether a newer eligible run of the same workflow file supersedes it
    (`superseded`). The newest run of a file comes from the run inventory, not from the check runs,
    so a newer run with no job registered yet still supersedes. For a `--strict` workflow file only
    its trusted runs are ranked, so an untrusted newer run never hides the trusted run's jobs."""
    by_suite = {w["check_suite_id"]: w for w in inventory}
    if len(by_suite) != len(inventory):
        raise Unreadable("two workflow runs share a check suite")
    newest: dict = {}
    for w in inventory:
        w["ranked"] = w["eligible"] and (w["path"] not in strict_paths or trusted(w, ctx))
        if w["ranked"]:
            newest[w["path"]] = max(newest.get(w["path"], w["order"]), w["order"])
    for e in runs:
        e["wf"], e["eligible"], e["superseded"] = None, True, False
        if is_actions(e):
            w = by_suite.get(e["suite"])
            if w is None:
                raise Unreadable(f"check run {e['name']} belongs to a check suite that is not in "
                                 "the head's workflow runs")
            e["wf"], e["eligible"] = w, w["eligible"]
            e["superseded"] = w["ranked"] and w["order"] < newest[w["path"]]


def stale_attempt(e: dict, ctx: dict) -> bool:
    """A GitHub Actions check run of an older attempt: its run's current-attempt jobs were read, it
    is not one of them, and one of them has its name (the job ran again)."""
    jobs = ctx["jobs"].get(e["wf"]["id"]) if e["wf"] else None
    return jobs is not None and all(j["id"] != e["id"] for j in jobs) \
        and any(j["name"] == e["name"] for j in jobs)


def judge(n: dict, runs: list, ctx: dict) -> tuple:
    """One declared gate against the evidence at the head: (state, why), the state ok, pending,
    fail or hold."""
    where = f"{n['name']} ({n['source']})"
    good, unverified, wrong = [], [], []
    for e in runs:
        if e["name"] != n["name"]:
            continue
        if e["app"] is None:
            unverified.append(e)
        elif e["app"] != n["app"]:
            wrong.append(e)
        elif e["slug"] != n["slug"]:
            unverified.append(e)
        else:
            good.append(e)
    if not good:
        if unverified:
            return "hold", f"{where}: same-name result whose identity can't be verified, so " \
                           f"GitHub Actions can't be shown"
        if wrong:
            apps = ", ".join(sorted({f"{e['slug']} {e['app']}" for e in wrong}))
            return "hold", f"{where}: only from another app ({apps}), not GitHub Actions"
        if not n["strict"]:
            return "hold", f"{where}: no result at the head (not registered)"
    paths = [n["strict"]] if n["strict"] else sorted({e["wf"]["path"] for e in good
                                                      if e["eligible"]})
    if not paths:
        events = ", ".join(sorted({e["wf"]["event"] for e in good}))
        return "hold", f"{where}: only from workflow runs GitHub doesn't evaluate for a PR " \
                       f"(event {events})"
    results = []
    for path in paths:
        pool = [w for w in ctx["runs"] if w["path"] == path
                and (trusted(w, ctx) if n["strict"] else w["eligible"])]
        if not pool:
            other = sorted({e["wf"]["path"] for e in good if e["wf"]["path"] != path})
            if other:
                results.append(("hold", f"{where}: only from another workflow ({', '.join(other)})"
                                        f", not {path}"))
            else:
                results.append(("hold", f"{where}: no run of {path} for PR {ctx['pr']} at the "
                                        f"reviewed head on base {ctx['base']} as a "
                                        "pull_request_target run"))
            continue
        newest = max(pool, key=lambda w: w["order"])
        try:  # only a job of the newest run's CURRENT attempt is evidence
            jobs = [j for j in attempt_jobs(ctx["repo"], newest, ctx) if j["name"] == n["name"]]
        except Unreadable as e:
            results.append(("hold", f"{where}: the current attempt's jobs can't be read ({e})"))
            continue
        if not jobs:  # its jobs register as it runs: not yet while incomplete, else missing
            if newest["status"] in PENDING_STATUS:
                results.append(("pending", f"{where}: the newest run of {path} has no such job yet "
                                           f"in attempt {newest['attempt']}"))
            else:
                results.append(("hold", f"{where}: the newest run of {path} finished without it "
                                        f"in attempt {newest['attempt']}"))
            continue
        members = {e["id"]: e for e in good if e["suite"] == newest["check_suite_id"]}
        states = {j["state"] for j in jobs}
        if "fail" in states:
            results.append(("fail", f"{n['name']} failed ({n['source']})"))
        elif "unknown" in states:
            results.append(("hold", f"{where}: a result in a state this script doesn't know"))
        elif "pending" in states:
            results.append(("pending", f"{n['name']} pending ({n['source']})"))
        elif any(members.get(j["id"]) is None for j in jobs):
            results.append(("hold", f"{where}: a job of attempt {newest['attempt']} is not shown as "
                                    "a check run of GitHub Actions, so it can't be tied to one"))
        else:
            checks = [members[j["id"]] for j in jobs]
            if "fail" in {c["state"] for c in checks}:
                results.append(("fail", f"{n['name']} failed ({n['source']})"))
            elif {c["state"] for c in checks} != {"ok"}:
                results.append(("hold" if "unknown" in {c["state"] for c in checks} else "pending",
                                f"{where}: its check run is not complete and green"))
            elif (n["strict"] or ctx["success_only"]) and any(x["what"] != "success" for x in jobs + checks):
                what = sorted({x["what"] for x in jobs + checks if x["what"] != "success"})[0]
                results.append(("hold", f"{where}: concluded {what}, and a strict check needs "
                                        "success"))
            else:
                results.append(("ok", n["name"] + (" (strict)" if n["strict"] else "")))
    for state in ("fail", "hold", "pending"):
        for s, why in results:
            if s == state:
                return s, why
    return results[0]


def evaluate(repo: str, pr: str, head: str, base_expected: str, declared: list,
             strict: list, success_only: bool = False) -> tuple:
    """(outcome, reasons): the outcome one of PASS, NOT YET, FAIL, HOLD."""
    holds, fails, pendings = [], [], []
    try:
        data = read_json(f"repos/{repo}/pulls/{pr}")
        base = data["base"]["ref"] if isinstance(data, dict) else None
        at = data["head"]["sha"]
        merge = data.get("merge_commit_sha")  # the test merge commit, before the merge
    except (KeyError, TypeError):
        return "HOLD", ["the PR's base and head can't be read"]
    except Unreadable as e:
        return "HOLD", [str(e)]
    if not isinstance(base, str) or not base:
        return "HOLD", ["the PR's base branch can't be read"]
    if at != head:
        return "HOLD", [f"the PR's head is {at}, not the reviewed head {head}"]
    if base != base_expected:
        return "HOLD", [f"the PR's base is {base}, not the verified base {base_expected}"]
    base = quote(base, safe="")  # one path segment: `/` is %2F

    needs = [need(g, "declared gate") for g in declared]
    needs += [need(job, "strict gate", path) for path, job in strict]
    read_holds, candidates = read_requirements(repo, base)
    holds += read_holds
    try:
        inventory = [run_record(w) for w in read_pages(f"repos/{repo}/actions/runs",
                                                       "workflow_runs", f"head_sha={head}&")]
        runs = [run_evidence(r) for r in read_pages(f"repos/{repo}/commits/{head}/check-runs",
                                                    "check_runs")]
        statuses = [status_evidence(s) for s in read_pages(f"repos/{repo}/commits/{head}/status",
                                                           "statuses")]
        if any(w["head_sha"] != head for w in inventory):
            raise Unreadable("a workflow run in the head's list is for another commit")
        ctx = {"runs": inventory, "pr": int(pr), "head": head, "base": base_expected,
               "repo": repo, "jobs": {}, "success_only": success_only}
        annotate(inventory, runs, {path for path, _ in strict}, ctx)
    except Unreadable as e:
        return "HOLD", list(dict.fromkeys(holds + [f"evidence at the head: {e}"]))
    if not runs and not statuses:
        holds.append("no check result at all at the head")
    green, verdicts = [], {}
    for n in needs:  # reads each deciding run's current-attempt jobs into ctx["jobs"]
        state, why = judge(n, runs, ctx)
        {"fail": fails, "hold": holds, "pending": pendings, "ok": green}[state].append(why)
        verdicts.setdefault(n["name"], []).append(state)
    proof_holds, proven = prove_configured(repo, candidates, verdicts, merge)
    holds += proof_holds
    for e in runs + statuses:
        if e["superseded"] or stale_attempt(e, ctx):  # an older run, or an older attempt, of a
            continue                                   # workflow whose newer one decides
        label = f"{e['name']} {e['what']} ({e['kind']}" \
                + (f", {e['slug']}" if e["slug"] else "") + ")"
        if e["state"] == "fail":
            fails.append(label)
        elif e["state"] == "pending":
            pendings.append(label)
        elif e["state"] == "unknown":
            holds.append(f"{label}: a state this script doesn't know")
    if fails:
        return "FAIL", list(dict.fromkeys(fails))
    if holds:
        return "HOLD", list(dict.fromkeys(holds))
    if pendings:
        return "NOT YET", list(dict.fromkeys(pendings))
    inventory_names = ", ".join(sorted(set(green))) or "none"
    return "PASS", [f"{len(set(green))} required check(s) green at {head[:12]} on {base_expected} "
                    f"({inventory_names})"] + \
        ([f"{len(proven)} configured requirement(s) proven by those gates "
          f"({', '.join(proven)})"] if proven else [])


def main(argv: list) -> int:
    p = argparse.ArgumentParser(description="Gate 2: the declared gates, proved at the head.",
                                add_help=False)  # -h would exit 0
    p.add_argument("--repo", required=True)
    p.add_argument("--pr", required=True)
    p.add_argument("--head", required=True)
    p.add_argument("--base", required=True)
    p.add_argument("--require", action="append", default=[], metavar="NAME")
    p.add_argument("--strict", action="append", default=[], metavar="WORKFLOW_PATH=JOB")
    p.add_argument("--success-only", action="store_true")
    a = p.parse_args(argv)
    if a.success_only and not (a.require or a.strict):
        p.error("--success-only needs at least one gate")
    strict = [x.split("=", 1) for x in a.strict]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", a.repo) \
            or not re.fullmatch(r"[0-9]+", a.pr) or not re.fullmatch(r"[0-9a-f]{40}", a.head) \
            or not re.fullmatch(r"[ -~]{1,255}", a.base) \
            or not all(re.fullmatch(r"[ -~]{1,100}", r) and r.strip() for r in a.require) \
            or not all(len(x) == 2 and re.fullmatch(r"[A-Za-z0-9_./-]{1,200}", x[0])
                       and re.fullmatch(r"[ -~]{1,100}", x[1]) and x[1].strip()
                       for x in strict):
        p.error("--repo owner/repo, --pr digits, --head a full lowercase sha, --base a branch, "
                "--require a name, --strict <workflow path>=<job name>")
    outcome, reasons = evaluate(a.repo, a.pr, a.head, a.base, a.require, strict, a.success_only)
    for d in DIAGNOSTICS:
        print(f"diagnostic: {d}", file=sys.stderr)
    line = f"{outcome}: " + "; ".join(reasons)
    print(re.sub(r"[^\x20-\x7e]", "?", line)[:1500])
    return {"PASS": EXIT_PASS, "NOT YET": EXIT_NOT_YET, "FAIL": EXIT_FAIL}.get(outcome, EXIT_HOLD)


def guarded(argv: list) -> int:
    try:
        return main(argv)
    except Exception as e:  # a crash is a hold, never a pass
        print(f"HOLD: unexpected error ({type(e).__name__}: {str(e)[:200]})")
        return EXIT_HOLD


if __name__ == "__main__":
    sys.exit(guarded(sys.argv[1:]))
