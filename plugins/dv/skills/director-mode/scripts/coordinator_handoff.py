#!/usr/bin/env python3
"""Record a planned coordinator handoff. Orca operations and authority checks are external."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


SNAPSHOT_FIELDS = {"in_flight", "queue", "decisions", "pull_requests", "messages"}
IDENTITY_FIELDS = {"host", "runtime", "route", "session"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def identity(value):
    require(isinstance(value, dict) and set(value) == IDENTITY_FIELDS, "invalid Orca identity")
    require(all(isinstance(part, str) and part.strip() for part in value.values()),
            "incomplete Orca identity")
    require(value["session"].startswith("orca_session_id:")
            and value["session"] != "orca_session_id:", "missing chat session ID")
    return value


def digest(state):
    return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()


def read_successor(state, request):
    require(state is not None and state["phase"] in {"candidate", "active"},
            "wait for the launcher to record the successor")
    require(request["reservation_digest"] == state.get("reservation_digest")
            and isinstance(state.get("reservation_digest"), str),
            "kickoff reservation does not match the recorded launch")
    require(request["snapshot_digest"] == digest(state["snapshot"]),
            "kickoff snapshot does not match the checkpoint")
    candidate = identity(request["candidate"])
    require(candidate == state["candidate"], "this chat is not the recorded successor")
    require(state["phase"] != "active" or state["owner"] == candidate,
            "active owner is not the recorded successor")
    return state


def transition(state, request):
    action = request["action"]
    if action == "read":
        require(state is not None, "no coordinator state")
        return state

    if action == "read_successor":
        return read_successor(state, request)

    if action == "initialize":
        require(state is None, "state already exists")
        require(request["role"] == "skills-director", "only the Skills Director uses this ledger")
        return {"role": request["role"], "phase": "active", "owner": identity(request["owner"])}

    require(state is not None and request["expected"] == digest(state),
            "state changed or does not exist; reconcile before acting")
    phase = state["phase"]

    if action == "freeze":
        require(phase == "active" and request["owner"] == state["owner"],
                "only the exact active owner may checkpoint")
        snapshot = request["snapshot"]
        require(isinstance(snapshot, dict) and set(snapshot) == SNAPSHOT_FIELDS,
                "incomplete handoff snapshot")
        require(all(isinstance(value, list) for value in snapshot.values()),
                "snapshot fields must be lists")
        return {"role": state["role"], "phase": "frozen", "owner": state["owner"],
                "snapshot": snapshot, "trigger": request["trigger"]}

    if action == "rollback":
        require(phase == "frozen" and request["owner"] == state["owner"],
                "rollback requires the original owner before launch reservation")
        return dict(state, phase="active")

    if action == "reserve":
        require(phase == "frozen", "launch already reserved or owner active")
        launcher = identity(request["launcher"])
        require(launcher["session"] != state["owner"]["session"], "owner cannot launch itself")
        return dict(state, phase="pending", launcher=launcher)

    require(request.get("launcher") == state.get("launcher") and state.get("launcher"),
            "only the recorded launcher may reconcile")

    if action == "record":
        require(phase == "pending", "launch result already recorded or no reservation")
        candidate = identity(request["candidate"])
        require(all(candidate[key] == state["owner"][key] for key in ("host", "runtime", "route"))
                and candidate["session"] != state["owner"]["session"],
                "candidate is outside the reserved route or is the old owner")
        require(isinstance(request["receipt"], str) and request["receipt"].strip(),
                "missing launch receipt")
        return dict(state, phase="candidate", candidate=candidate, receipt=request["receipt"],
                    reservation_digest=digest(state))

    require(action == "accept", "unknown action")
    require(phase == "candidate" and request["candidate"] == state["candidate"],
            "no matching successor")
    require(request["snapshot_digest"] == digest(state["snapshot"]), "snapshot read-back differs")
    require(all(request.get(check) is True for check in (
        "old_owner_fenced", "exclusive_owner_verified", "loaded_version_current",
        "sources_reconciled",
    )), "successor checks incomplete")
    return dict(state, phase="active", owner=state["candidate"])


def run(path, request):
    """Serialize writers on one host and publish each complete record atomically."""
    with path.with_suffix(path.suffix + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads(path.read_text()) if path.exists() else None
        result = transition(state, request)
        if request["action"] not in {"read", "read_successor"}:
            result = dict(result, revision=1 if state is None else state["revision"] + 1)
            with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
                try:
                    json.dump(result, output, indent=2, sort_keys=True)
                    output.write("\n")
                    output.flush()
                    os.fsync(output.fileno())
                    os.replace(output.name, path)
                    directory = os.open(path.parent, os.O_RDONLY)
                    try:
                        os.fsync(directory)
                    finally:
                        os.close(directory)
                finally:
                    Path(output.name).unlink(missing_ok=True)
        return {"state": result, "digest": digest(result),
                "snapshot_digest": digest(result["snapshot"]) if "snapshot" in result else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state_file", type=Path)
    args = parser.parse_args()
    try:
        result = run(args.state_file, json.load(sys.stdin))
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Coordinator handoff held: {error}")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
