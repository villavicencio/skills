#!/usr/bin/env python3
"""Decide and record unattended coordinator restarts: once a day and after a dv release.

    python3 -I coordinator_restart.py <ledger.json> <command> [options]

One ledger per role (a Head's Home Chat, or the Skills Director). Commands:

  init     Record the role's settings and its baseline (today's PT date and the dv the current
           chat loaded, `--loaded`) so turning the schedule on does not restart at once. The
           settings (`--release-source`, `--plugin-home`, `--daily-after`, `--handoff-ledger`
           for the Director, `--hold-while-director` for Skills Home) are saved in the ledger
           and every later command uses them; passing one to a later command is refused.
           Refused when the ledger exists.
  due      The precheck an hourly Orca automation runs before waking the role's runner. Exit 0
           when a restart is due or an earlier attempt needs reconciling, 3 when not due, 2
           when it cannot tell. Prints one JSON line with the reason. It never writes.
  begin    The outgoing side records one attempt (`--session` is the chat being replaced,
           `--by` the chat running the command, the same chat for a Head). It re-runs the due
           check, so a stale or repeated wake is refused. A second begin by the same pair for
           the same trigger returns the same attempt; anything else while one is pending is
           refused, so overlapping triggers cannot start a second successor.
  wake     Record the one-time Orca wake that will start the successor's first turn.
  abort    The `--by` chat of the pending attempt closes it when the replacement did not
           happen (its own chat is still the role's chat). The role keeps its owner.
  resume   Record the successor as the role's owner. `--session` is the successor; with
           `--bot` the command first asks Orca which chat is that bot's open Home Chat and
           refuses unless it is exactly `--session`; with `--handoff-ledger` it requires the
           Director checkpoint to be active with `--session` as owner. Repeating it with the
           same successor returns the same record; any other successor is refused.
  adopt    With no attempt pending, record the role's current chat as owner after a
           replacement made outside this tool (by hand, or an earlier dv). It verifies the chat
           the same way resume does.
  status   Print the ledger.

Every successful write prints the record. Errors print `Coordinator restart held: <reason>` and
exit 1 (2 for `due`). The tool serializes writers on one host; it calls Orca only for
`resume --bot` and GitHub only to read published releases.
"""

import argparse
from datetime import datetime, timedelta
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import dv_latest_check as dv  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")
ROLES = {"head-of-skills", "head-of-code-review", "skills-director"}
WAKE_GRACE = timedelta(minutes=15)
HISTORY = 20
ORCA_TIMEOUT_SECONDS = 30
ACTIVE_HANDOFF = {"frozen", "pending", "candidate"}
SETTINGS = ("release_source", "plugin_home", "daily_after", "handoff_ledger",
            "hold_while_director")
DEFAULTS = {"release_source": "dv", "daily_after": "05:00"}


class Held(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Held(reason)


def session_id(value):
    text = str(value or "").strip()
    require(text.startswith("orca_session_id:") and len(text) > len("orca_session_id:"),
            f"{value!r} is not an orca_session_id: chat ID")
    return text


def bare(session):
    return session.split(":", 1)[1].lower()


def now_from(args):
    if args.now:
        moment = datetime.fromisoformat(args.now)
        require(moment.tzinfo is not None, "--now needs a UTC offset")
        return moment
    return datetime.now(tz=PT)


def published_release(args):
    """The highest published stable dv release, or the --published override in tests."""
    if args.published:
        return dv.fmt(dv.parse_version(args.published))
    try:
        return dv.fmt(max(dv.read_releases()))
    except dv.CheckError as error:
        raise Held(f"published release unreadable: {error}")


def installed_release(args):
    """The dv install the successor will load, from the client home it runs under."""
    if args.installed:
        return dv.fmt(dv.parse_version(args.installed))
    require(args.plugin_home, "--plugin-home (the client's home, e.g. ~/.claude) is required")
    loaded = {"home": Path(args.plugin_home).expanduser(), "marketplace": args.marketplace}
    version, client = dv.read_installed(loaded)
    require(version is not None, f"installed dv unknown: {client}")
    return dv.fmt(version)


def read_json(path, what):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as error:
        raise Held(f"{what} unreadable: {error}")


def director_hold(path):
    """Why the Head must not replace itself now, or None. Fails closed on anything unreadable."""
    if not path:
        return None
    director = read_json(path, "Director restart ledger")
    attempt = director.get("attempt")
    if attempt:
        return f"Director rotation {attempt['id']} is pending; restart after it settles"
    checkpoint = (director.get("config") or {}).get("handoff_ledger")
    if not checkpoint:
        return "the Director restart ledger names no checkpoint"
    phase = read_json(checkpoint, "Director checkpoint").get("phase")
    if phase != "active":
        return f"Director checkpoint is {phase}, not active; restart after it settles"
    return None


def evaluate(ledger, args, moment):
    """(due, reason, trigger). Pure apart from the release and install reads."""
    require(ledger is not None, "no ledger: run init when the schedule is turned on")
    attempt = ledger.get("attempt")
    if attempt:
        started = datetime.fromisoformat(attempt["started_at"])
        if moment - started < WAKE_GRACE:
            return False, f"attempt {attempt['id']} started {started.isoformat()}; its wake is due", None
        return True, f"reconcile attempt {attempt['id']}", attempt["trigger"]
    hold = director_hold(args.hold_while_director)
    if hold:
        return False, hold, None
    last = ledger["last"]
    today = moment.astimezone(PT)
    daily = None
    if today.date().isoformat() != last["pt_date"] and today.strftime("%H:%M") >= args.daily_after:
        daily = today.date().isoformat()
    release = None
    if args.release_source == "dv":
        published = published_release(args)
        if dv.parse_version(published) > dv.parse_version(last["release"]):
            installed = installed_release(args)
            if installed == published:
                release = published
            elif not daily:
                return False, f"dv {published} published, install is {installed}; waiting for the install", None
    if not daily and not release:
        return False, "not due", None
    trigger = {"daily": daily, "release": release}
    names = [f"daily {daily}" if daily else None, f"release {release}" if release else None]
    return True, " and ".join(n for n in names if n), trigger


def attempt_id(role, outgoing, trigger, moment):
    raw = json.dumps([role, outgoing, trigger, moment.isoformat()], sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def log(ledger, moment, event, **fields):
    entry = {"at": moment.isoformat(), "event": event, **fields}
    ledger["history"] = (ledger.get("history", []) + [entry])[-HISTORY:]


def orca_home(bot):
    orca = os.environ.get("COORDINATOR_RESTART_ORCA") or "orca"
    try:
        proc = subprocess.run([orca, "bot", "chats", "--bot", bot, "--json"], capture_output=True,
                              text=True, timeout=ORCA_TIMEOUT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Held(f"orca bot chats could not run: {error}")
    require(proc.returncode == 0, f"orca bot chats exited {proc.returncode}")
    try:
        data = json.loads(proc.stdout)
        chats = data.get("result", data)["chats"]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise Held("orca bot chats did not return a chat list")
    homes = [c for c in chats if isinstance(c, dict) and c.get("home") is True
             and c.get("homeOf") == "owner" and not c.get("closed")]
    require(len(homes) == 1, f"{bot} has {len(homes)} open owner Home Chats, not one")
    return str(homes[0].get("id", "")).lower()


def verify_successor(args, successor):
    require(bool(args.bot) != bool(args.handoff_ledger),
            "a Head names --bot; the Director's checkpoint comes from its ledger")
    if args.bot:
        require(orca_home(args.bot) == bare(successor),
                f"{successor} is not {args.bot}'s open Home Chat")
    if args.handoff_ledger:
        state = read_json(args.handoff_ledger, "Director checkpoint")
        require(state.get("phase") == "active" and
                (state.get("owner") or {}).get("session") == successor,
                "the Director checkpoint does not show this chat as the active owner")


def command(ledger, args, moment):
    """Return (new ledger or None for no write, printed result)."""
    name = args.command
    if name == "status":
        require(ledger is not None, "no ledger")
        return None, ledger

    if name == "init":
        require(ledger is None, "ledger already exists")
        require(args.role in ROLES, f"unknown role {args.role!r}")
        owner = session_id(args.session)
        config = {key: getattr(args, key) for key in SETTINGS if getattr(args, key)}
        config = {**DEFAULTS, **config}
        require(config["release_source"] in {"dv", "none"}, "--release-source is dv or none")
        require((args.role == "skills-director") == bool(config.get("handoff_ledger")),
                "the Director (and only the Director) names its --handoff-ledger")
        require(args.role == "head-of-skills" or not config.get("hold_while_director"),
                "only Skills Home holds for the Director rotation")
        if config["release_source"] == "dv":
            require(config.get("plugin_home"), "--plugin-home is required for dv releases")
            require(args.loaded, "--loaded (the dv the current chat loaded) is the baseline")
            release = dv.fmt(dv.parse_version(args.loaded))
        else:
            release = "0.0.0"
        new = {"role": args.role, "owner": owner, "attempt": None, "revision": 0,
               "config": config,
               "last": {"pt_date": moment.astimezone(PT).date().isoformat(), "release": release,
                        "session": owner, "attempt": None, "at": moment.isoformat()}}
        log(new, moment, "init", owner=owner, release=release)
        return new, new

    require(ledger is not None, "no ledger: run init when the schedule is turned on")
    require(args.role == ledger["role"], f"ledger is for {ledger['role']}, not {args.role}")

    if name == "begin":
        outgoing, by = session_id(args.session), session_id(args.by or args.session)
        require(outgoing == ledger["owner"], "only the role's recorded owner can be replaced")
        pending = ledger.get("attempt")
        if pending:
            require(pending["outgoing"] == outgoing and pending["by"] == by,
                    f"attempt {pending['id']} is pending for another chat; reconcile it first")
            return None, pending
        due, reason, trigger = evaluate(ledger, args, moment)
        require(due and trigger, f"not due: {reason}")
        new = dict(ledger, attempt={
            "id": attempt_id(ledger["role"], outgoing, trigger, moment), "trigger": trigger,
            "outgoing": outgoing, "by": by, "started_at": moment.isoformat(), "wake": None})
        log(new, moment, "begin", attempt=new["attempt"]["id"], trigger=trigger)
        return new, new["attempt"]

    pending = ledger.get("attempt")
    if name == "wake":
        require(pending and pending["id"] == args.attempt, "no such pending attempt")
        require(session_id(args.by) == pending["by"], "only the chat that began it records its wake")
        require(args.wake_id and args.wake_id.strip(), "missing wake automation ID")
        if pending["wake"] == args.wake_id:
            return None, pending
        require(pending["wake"] is None, f"attempt already has wake {pending['wake']}")
        new = dict(ledger, attempt=dict(pending, wake=args.wake_id))
        log(new, moment, "wake", attempt=pending["id"], wake=args.wake_id)
        return new, new["attempt"]

    if name == "abort":
        require(pending and pending["id"] == args.attempt, "no such pending attempt")
        require(session_id(args.by) == pending["by"], "only the chat that began it can abort it")
        require(args.reason and args.reason.strip(), "say why the replacement did not happen")
        new = dict(ledger, attempt=None)
        log(new, moment, "abort", attempt=pending["id"], reason=args.reason)
        return new, new

    require(name in {"resume", "adopt"}, f"unknown command {name}")
    successor = session_id(args.session)
    by = session_id(args.by or args.session)
    last = ledger["last"]
    if ledger["role"] == "skills-director":
        args.handoff_ledger = args.config_handoff_ledger
    if name == "adopt":
        require(not pending, f"attempt {pending and pending['id']} is pending; reconcile it first")
        verify_successor(args, successor)
        if ledger["owner"] == successor:
            return None, ledger
        new = dict(ledger, owner=successor)
        log(new, moment, "adopt", previous=ledger["owner"], owner=successor, by=by)
        return new, new
    if not pending:
        require(last.get("attempt") == args.attempt, "no such attempt")
        require(last["session"] == successor,
                f"attempt {args.attempt} already resumed by another chat")
        return None, ledger
    require(pending["id"] == args.attempt, f"pending attempt is {pending['id']}, not {args.attempt}")
    require(successor != pending["outgoing"], "the outgoing chat cannot be its own successor")
    verify_successor(args, successor)
    trigger = pending["trigger"]
    if args.release_source == "dv" or args.loaded:
        require(args.loaded, "--loaded (the dv the successor loaded) is required")
        loaded = dv.fmt(dv.parse_version(args.loaded))
    else:
        loaded = None
    if trigger.get("release"):
        require(loaded == trigger["release"],
                f"successor loaded dv {loaded}, the restart was for {trigger['release']}")
    new = dict(ledger, owner=successor, attempt=None, last={
        "pt_date": trigger.get("daily") or last["pt_date"],
        "release": max([last["release"], loaded], key=dv.parse_version)
        if args.release_source == "dv" else last["release"],
        "session": successor, "attempt": pending["id"], "at": moment.isoformat()})
    log(new, moment, "resume", attempt=pending["id"], successor=successor, by=by, loaded=loaded)
    return new, new


def settle(args, ledger):
    """Later commands take the role's settings from its ledger, never from the command line."""
    args.config_handoff_ledger = None
    if args.command == "init":
        return
    given = [key for key in SETTINGS if getattr(args, key)]
    require(not given or ledger is None,
            f"{', '.join('--' + k.replace('_', '-') for k in given)} is set at init")
    config = {**DEFAULTS, **((ledger or {}).get("config") or {})}
    for key in SETTINGS:
        setattr(args, key, config.get(key))
    args.config_handoff_ledger, args.handoff_ledger = args.handoff_ledger, None


def write(path, ledger):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
        try:
            json.dump(ledger, output, indent=2, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
            os.replace(output.name, path)
        finally:
            Path(output.name).unlink(missing_ok=True)


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ledger", type=Path)
    parser.add_argument("command", choices=["init", "due", "begin", "wake", "abort", "resume",
                                            "adopt", "status"])
    parser.add_argument("--role", default=None)
    parser.add_argument("--session")
    parser.add_argument("--by")
    parser.add_argument("--attempt")
    parser.add_argument("--wake-id")
    parser.add_argument("--reason")
    parser.add_argument("--bot")
    parser.add_argument("--handoff-ledger")
    parser.add_argument("--hold-while-director")
    parser.add_argument("--loaded")
    parser.add_argument("--release-source", choices=["dv", "none"])
    parser.add_argument("--plugin-home")
    parser.add_argument("--marketplace", default="villavicencio-skills")
    parser.add_argument("--daily-after", help="PT time a daily restart may start (default 05:00)")
    parser.add_argument("--now", help="ISO time with offset (tests)")
    parser.add_argument("--published", help=argparse.SUPPRESS)
    parser.add_argument("--installed", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse(sys.argv[1:] if argv is None else argv)
    path = args.ledger
    try:
        moment = now_from(args)
        if args.command == "due":
            ledger = json.loads(path.read_text()) if path.exists() else None
            settle(args, ledger)
            due, reason, trigger = evaluate(ledger, args, moment)
            print(json.dumps({"due": due, "reason": reason, "trigger": trigger}))
            return 0 if due else 3
        with path.with_suffix(path.suffix + ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            ledger = json.loads(path.read_text()) if path.exists() else None
            if args.role is None and ledger is not None:
                args.role = ledger["role"]
            settle(args, ledger)
            new, result = command(ledger, args, moment)
            if new is not None:
                new["revision"] = (ledger or {}).get("revision", 0) + 1
                write(path, new)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (Held, OSError, ValueError, KeyError, TypeError) as error:
        print(f"Coordinator restart held: {error}", file=sys.stderr)
        return 2 if args.command == "due" else 1


if __name__ == "__main__":
    sys.exit(main())
