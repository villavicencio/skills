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


def bare_session(value):
    text = value.strip().lower()
    return text.split(":", 1)[1] if text.startswith("orca_session_id:") else text


def owed_merges_settled(pull_requests, owner):
    """Hold the freeze while a pending PR still needs the incumbent as its Merger.

    Each entry records one pending PR: `key` is `<owner>/<repo>#<N>@<full head>` and `merger` is
    the Merger session its custody record names, or `none` when no custody record names one.
    Freezing fences the incumbent and the successor gets no authority to merge a PR another
    session's record holds, so an entry naming the incumbent, an entry whose Merger can't be
    read, or one PR listed with two different Mergers holds the freeze. The incumbent merges or
    disposes of such a PR through a route it already has, then freezes with the record that
    route left; nothing here moves custody."""
    mergers = {}
    for entry in pull_requests:
        require(isinstance(entry, dict), "pull_requests entry is not a record: ownership unreadable")
        key, merger = entry.get("key"), entry.get("merger")
        require(isinstance(key, str) and "#" in key and key.strip(),
                "pull_requests entry has no readable PR key: ownership unreadable")
        require(isinstance(merger, str) and merger.strip()
                and merger.strip().lower() != "unknown",
                f"{key} has no readable Merger: read its custody record before freezing")
        pr = key.split("@", 1)[0].strip().lower()
        merger = merger.strip()
        require(mergers.setdefault(pr, merger) == merger,
                f"{pr} is listed with different Mergers: reconcile its custody before freezing")
        require(bare_session(merger) != bare_session(owner["session"]),
                f"{key} still needs this Director as its Merger: merge it or use its record's "
                "authorized disposition before freezing")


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
        owed_merges_settled(snapshot["pull_requests"], state["owner"])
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
