#!/usr/bin/env python3
"""Two local end-to-end checks of the Skills claim with synthetic Orca responses."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

import test_owner_start_check as approvals
from test_plain_setup import StartCase

SCRIPT = approvals.REPO_ROOT / "plugins/dv/skills/director-mode/scripts/plain_setup.py"
OTHER = "161"

CLAIM_COMMANDS = r'''
from pathlib import Path
import subprocess, time
root = Path(state["root"])
runtime = "synthetic-runtime"
def result(value):
    print(json.dumps({"id": "mock", "ok": True, "result": value, "_meta": {"runtimeId": runtime}}))
    sys.exit(0)
def opt(flag):
    return a[a.index(flag) + 1]
def worktree(path):
    ident = {"id": "fixture-repo::" + path, "repoId": "fixture-repo", "path": path}
    if path != state["main"]:
        ident.update(instanceId="fixture-workspace", linkedLinearIssue=state["ticket"])
    return ident
def await_file(path):
    deadline = time.monotonic() + 12
    while not path.exists():
        if time.monotonic() >= deadline:
            sys.exit("fixture barrier timed out")
        time.sleep(0.02)
if a[:2] == ["orchestration", "worker-start"]:
    assert "--help" in a
    mode = os.environ.get("FIXTURE_LAUNCH_MODE")
    if mode == "unreadable":
        sys.exit(1)
    print("--keep-open --surface chat|terminal" if mode == "supervised" else "--keep-open")
    sys.exit(0)
if a[0] == "status":
    result({"runtime": {"runtimeId": runtime}})
if a[:2] == ["bot", "list"] and state["race"] and os.environ.get("FIXTURE_LAUNCH_MODE") != "supervised":
    (root / ("ready-" + os.environ["FIXTURE_ORIGIN"])).touch()
    await_file(root / "ready-local-a")
    await_file(root / "ready-local-b")
if a[:2] == ["worktree", "list"]:
    rows = [worktree(state["main"])]
    result({"worktrees": rows, "totalCount": len(rows), "truncated": False,
            "hostScope": {"omittedHostIds": []}})
if a[:2] == ["worktree", "show"]:
    result({"worktree": worktree(opt("--worktree")[5:])})
if a[:2] == ["worktree", "create"]:
    assert opt("--environment") == "local" and opt("--linear-issue") == state["ticket"]
    path = root / "ws" / opt("--name")
    subprocess.run(["git", "-C", state["main"], "worktree", "add", "-qb", "synthetic-start", str(path)],
                   check=True, capture_output=True, timeout=8)
    result({"worktree": worktree(str(path))})
if a[:2] == ["agent", "launch"]:
    assert opt("--environment") == "local"
    with (root / "assignment.json").open("x") as f:
        json.dump({"owner": "fixture-session", "ticket": state["ticket"],
                   "workspace": opt("--worktree")[5:]}, f)
    (root / "dispatched").touch()
    if state["interrupt"]:
        await_file(root / "receipt-release")
    path = opt("--worktree")[5:]
    launch = {"operationId": "fixture-op", "outcome": {"kind": "structured", "sessionId": "fixture-session"}}
    if state.get("omit_operation"):
        del launch["operationId"]
    if not state["interrupt"]:
        launch["worktreeId"] = "fixture-repo::" + path
    result(launch)
if a[:2] == ["agent", "list"]:
    path = opt("--worktree")[5:]
    assignment = json.loads((root / "assignment.json").read_text())
    visible = (root / "session-visible").exists() and assignment["workspace"] == path
    count = 2 if state.get("duplicate_session") else 1
    result({"agents": [{"orcaSessionId": "orca_session_id:fixture-session"}] * count if visible else [],
            "truncated": False, "hostScope": {"omittedHostIds": []}})
if a[:2] == ["agent", "show"]:
    assert a[2] == "orca_session_id:fixture-session" and (root / "assignment.json").exists()
    if state.get("hide_agent_show"):
        err("runtime_unavailable")
    result({"orcaSessionId": "fixture-session", "kind": "chat", "places": []})
if a[:2] == ["terminal", "list"]:
    path = opt("--worktree")[5:]
    rows = [{"handle": "fixture-terminal", "worktreePath": path}]
    if not state["interrupt"]:
        rows.append({"handle": "other-terminal", "worktreePath": path})
    result({"terminals": rows, "truncated": False, "totalCount": len(rows),
            "hostScope": {"omittedHostIds": []}})
'''


class ClaimCase(StartCase):
    def __init__(self, *, race=False, interrupt=False):
        super().__init__()
        self.fake.write_text(approvals.FAKE_ORCA.replace('for key in (" ".join',
                                                         CLAIM_COMMANDS + '\nfor key in (" ".join', 1))
        self.state = self.root / "state.json"
        items = {}
        for number in (approvals.ITEM, OTHER):
            items[number] = {"item": dict(approvals.item(number), uid=str(uuid.uuid4())),
                             "events": approvals.genuine()}
        self.state.write_text(json.dumps({"items": items, "bots": approvals.bots(), "root": str(self.root),
                                          "main": str(self.main), "ticket": approvals.TICKET,
                                          "race": race, "interrupt": interrupt}))
        subprocess.run(["git", "remote", "add", "origin", "https://github.com/villavicencio/skills.git"],
                       cwd=self.main, check=True)
        config = self.main / ".git" / "skills-start-authority.json"
        config.write_text(json.dumps({"schema": 1, "checkout": str(self.main), "runtimeId": "synthetic-runtime",
                                      "repoId": "fixture-repo"}))
        self.claims = self.main / ".git" / "skills-start-claims"

    def spawn(self, item, origin, *, launch_mode="ordinary", reconcile_only=False, answer=approvals.ANSWER):
        args = self.start_args("--owner-item", item, "--owner-answer", answer,
                               ticket=approvals.TICKET)
        args[0] = "claimed-start"
        if reconcile_only:
            args.append("--reconcile-only")
        env = dict(os.environ, **self.env(FAKE_ORCA_STATE=str(self.state), FIXTURE_ORIGIN=origin,
                                         FIXTURE_LAUNCH_MODE=launch_mode,
                                         ORCA_AGENT_SESSION_ID=approvals.DIRECTOR))
        return subprocess.Popen([sys.executable, "-I", str(SCRIPT), *args], cwd=self.main, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, umask=0o002)

    def record(self):
        return json.loads((self.claims / (approvals.TICKET + ".json")).read_text())

    def evidence(self, phase):
        record = self.record()
        assert record["phase"] == phase, record
        assignment = json.loads((self.root / "assignment.json").read_text())
        assert assignment["ticket"] == approvals.TICKET
        rows = list(self.ws.iterdir())
        durable = [p for p in self.claims.glob("*.json") if p.name == approvals.TICKET + ".json"]
        assert len(rows) == len(durable) == 1
        assert str(rows[0]) == assignment["workspace"] == record["worktree"]["path"]
        assert self.names().count("worktree create") == self.names().count("agent launch") == 1, self.calls()
        assert not (self.main / ".git" / "owner-starts").exists()
        print(json.dumps({"phase": phase, "claimCount": 1, "consumedApproval": record["authority"]["approval"],
                          "workspace": record["worktree"]["id"], "owner": assignment["owner"],
                          "operation": record.get("operationId"), "createCount": 1, "launchCount": 1}))


def finish(proc):
    try:
        body, _ = proc.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate(timeout=5)
        raise
    return proc.returncode, body


def await_mark(path, predicate=Path.exists):
    end = time.monotonic() + 10
    while not predicate(path):
        assert time.monotonic() < end, f"fixture marker timeout: {path.name}"
        time.sleep(0.02)


def competing_requests():
    case = ClaimCase(race=True)
    try:
        rc, body = finish(case.spawn(approvals.ITEM, "local-a", launch_mode="supervised"))
        assert rc == 2 and "supervised step 2a" in body, (rc, body)
        assert not case.claims.exists() or not list(case.claims.glob("*.json"))
        assert "worktree create" not in case.names() and "agent launch" not in case.names()
        procs = [case.spawn(approvals.ITEM, "local-a"), case.spawn(OTHER, "local-b")]
        results = [finish(proc) for proc in procs]
        assert sorted(rc for rc, _ in results) == [0, 2], results
        assert all((case.root / ("ready-local-" + suffix)).exists() for suffix in "ab")
        assert all("START: HELD" in body for rc, body in results if rc == 2), results
        assert all("START: started" in body for rc, body in results if rc == 0), results
        case.evidence("started")
    finally:
        case.close()


def interrupted_receipt():
    case = ClaimCase(interrupt=True)
    original = None
    try:
        rc, body = finish(case.spawn(approvals.ITEM, "local-a", reconcile_only=True))
        assert rc == 2 and "no original claim" in body, (rc, body)
        assert not list(case.claims.glob("*.json"))
        assert "worktree create" not in case.names() and "agent launch" not in case.names()
        original = case.spawn(approvals.ITEM, "local-a", launch_mode="unreadable")
        await_mark(case.root / "dispatched")
        for file in case.claims.iterdir():
            assert file.stat().st_mode & 0o777 == 0o600, file
        original.kill()
        assert finish(original)[0] < 0
        case.evidence("launching")
        for item in (approvals.ITEM, OTHER):
            rc, body = finish(case.spawn(item, "local-b"))
            assert rc == 2 and "START: HELD" in body, (rc, body)
        case.evidence("launching")
        (case.root / "receipt-release").touch()
        receipt = case.claims / (approvals.TICKET + ".launching.json")
        await_mark(receipt, lambda p: p.exists() and p.stat().st_size > 0)
        # Reconcile only after the original subprocess drops the inherited lock.
        deadline = time.monotonic() + 10
        while True:
            rc, body = finish(case.spawn(approvals.ITEM, "local-a", reconcile_only=True))
            if "claim is busy" not in body:
                break
            assert time.monotonic() < deadline
        assert rc == 2 and "not found in the claimed worktree" in body, (rc, body)
        case.evidence("launching")
        (case.root / "session-visible").touch()
        state = json.loads(case.state.read_text())
        original_state = case.state.read_bytes()
        record_path = case.claims / (approvals.TICKET + ".json")
        original_record = record_path.read_bytes()
        original_receipt = receipt.read_bytes()
        original_prompt = case.prompt.read_bytes()
        assignment = case.root / "assignment.json"
        original_assignment = assignment.read_bytes()

        def held(reason, *, normal=False, item=approvals.ITEM, answer=approvals.ANSWER):
            recorded = record_path.read_bytes()
            saved_receipt = receipt.read_bytes() if receipt.exists() else None
            prior_calls = len(case.calls())
            rc, body = finish(case.spawn(item, "local-a", reconcile_only=not normal, answer=answer))
            assert rc == 2 and reason in body, (rc, body)
            assert record_path.read_bytes() == recorded
            assert (receipt.read_bytes() if receipt.exists() else None) == saved_receipt
            assert assignment.read_bytes() == original_assignment
            assert list(case.ws.iterdir()) == [case.wt]
            mutations = [["worktree", "create"], ["agent", "launch"], ["terminal", "close"]]
            assert all(args[:2] not in mutations for args in case.calls()[prior_calls:])

        rejected = json.loads(original_state)
        for event in rejected["items"][approvals.ITEM]["events"]:
            if event["id"] == approvals.ANSWER:
                event["data"]["text"] = approvals.no()
        case.state.write_text(json.dumps(rejected))
        held("authority verifier did not verify")
        case.state.write_text(json.dumps(dict(state, raw="unrecognized item response")))
        held("authority verifier did not verify")
        unavailable = dict(state, fail=["bot item show"])
        case.state.write_text(json.dumps(unavailable))
        held("authority verifier did not verify", normal=True)
        held("different binding", item=OTHER)
        held("different binding", answer="e9999")
        case.prompt.write_bytes(original_prompt + b"changed")
        held("different binding")
        case.prompt.write_bytes(original_prompt)
        record = json.loads(original_record)
        record_path.write_text(json.dumps(dict(record, destination=dict(record["destination"], runtimeId="other"))))
        held("different binding")
        del record["model"]
        record_path.write_text(json.dumps(record))
        held("different binding")
        for phase in ("reserved", "creating", "created", "unknown"):
            record_path.write_text(json.dumps(dict(json.loads(original_record), phase=phase)))
            held("START: HELD")
            held("authority verifier did not verify", normal=True)
        record_path.write_bytes(original_record)
        corrupt = (
            None,
            b"not json",
            b'{"ok":false,"ok":true}',
            json.dumps(dict(json.loads(original_receipt), ok=False)).encode(),
        )
        for evidence in corrupt:
            receipt.unlink(missing_ok=True)
            if evidence is not None:
                receipt.write_bytes(evidence)
            held("original launch receipt")
            case.state.write_bytes(original_state)
            held("no exact structured launch", normal=True)
            case.state.write_text(json.dumps(unavailable))
        for mismatch in ({"worktreeId": "different"}, {"operationId": None},
                         {"outcome": {"kind": "terminal", "sessionId": "fixture-session"}}):
            payload = json.loads(original_receipt)
            payload["result"].update(mismatch)
            receipt.write_text(json.dumps(payload))
            held("original")
        payload = json.loads(original_receipt)
        payload["_meta"]["runtimeId"] = "other-runtime"
        receipt.write_text(json.dumps(payload))
        held("original launch receipt")
        receipt.write_bytes(original_receipt)
        create_path = case.claims / (approvals.TICKET + ".creating.json")
        original_create = create_path.read_bytes()
        record_path.write_text(json.dumps(dict(json.loads(original_record), phase="creating")))
        case.state.write_bytes(original_state)
        create_path.write_bytes(original_create.replace(b'"ok": true', b'"ok": false, "ok": true', 1))
        assert create_path.read_bytes() != original_create
        held("no exact new worktree", normal=True)
        create_path.write_bytes(original_create)
        record_path.write_text(json.dumps(dict(json.loads(original_record), claimedAt="corrupt")))
        case.state.write_text(json.dumps(unavailable))
        held("START: HELD")
        record_path.write_bytes(original_record)
        case.state.write_text(json.dumps(dict(unavailable, duplicate_session=True)))
        held("ambiguous in the claimed worktree")
        case.state.write_text(json.dumps(unavailable))
        rc, body = finish(case.spawn(approvals.ITEM, "local-a", reconcile_only=True))
        assert rc == 0 and "original Orca launch fixture-op, chat fixture-session" in body, (rc, body)
        assert body.splitlines()[-1].startswith("START: started worktree "), body
        assert "SHELL: close not confirmed; check the default shell" in body, body
        assert "terminal close" not in case.names(), case.calls()
        assert case.record()["shellStatus"] == "close not confirmed; check the default shell"
        started_record = record_path.read_bytes()
        payload = json.loads(original_receipt)
        payload["result"]["operationId"] = "different-operation"
        receipt.write_text(json.dumps(payload))
        held("disagrees with the recorded launch")
        receipt.write_bytes(original_receipt)
        rc, body = finish(case.spawn(approvals.ITEM, "local-a", reconcile_only=True))
        assert rc == 0 and "SHELL: close not confirmed; check the default shell" in body, (rc, body)
        assert record_path.read_bytes() == started_record
        held("authority verifier did not verify", normal=True)
        case.state.write_bytes(original_state)
        rc, body = finish(case.spawn(OTHER, "local-b"))
        assert rc == 2 and "different binding" in body, (rc, body)
        case.evidence("started")
    finally:
        (case.root / "receipt-release").touch(exist_ok=True)
        if original is not None and original.poll() is None:
            original.kill()
            finish(original)
        case.close()


def unresolved_reply_is_not_reported_as_failed(**changes):
    case = ClaimCase()
    try:
        state = json.loads(case.state.read_text())
        case.state.write_text(json.dumps(dict(state, **changes)))
        rc, body = finish(case.spawn(approvals.ITEM, "local-a"))
        assert rc == 1 and "LAUNCH: unresolved:" in body, (rc, body)
        assert "SHELL: left open: close not attempted" in body, body
        assert body.splitlines()[-1].endswith("session unknown: the launch is unresolved"), body
        assert "terminal close" not in case.names(), case.calls()
        case.evidence("launching")
    finally:
        case.close()


if __name__ == "__main__":
    competing_requests()
    interrupted_receipt()
    unresolved_reply_is_not_reported_as_failed(hide_agent_show=True)
    unresolved_reply_is_not_reported_as_failed(omit_operation=True)
