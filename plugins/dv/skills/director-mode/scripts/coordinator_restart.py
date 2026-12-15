#!/usr/bin/env python3
"""Record daily and optional post-release restarts for a Head's Home Chat.

Commands: init (save config and baseline), due (read-only precheck), begin (record
one attempt), wake (record its one-time wake), ready (authorize one reset),
abort (reconcile a failed reset), resume (verify the new Home), recover (replace
a stale successor), adopt (baseline an external replacement), status.

See references/coordinator-restarts.md for the procedure.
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
ROLES = {"head-of-skills", "head-of-code-review"}
WAKE_GRACE = timedelta(minutes=15)
HISTORY = 20
ORCA_TIMEOUT_SECONDS = 30
SETTINGS = ("bot", "state_file", "release_source", "plugin_home", "plugin_client",
            "marketplace", "daily_after")
DEFAULTS = {"release_source": "none", "daily_after": "05:00", "marketplace": "villavicencio-skills"}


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


def published_releases(args):
    """Every published stable dv release read, or the --published override in tests."""
    if args.published:
        return [dv.parse_version(args.published)]
    try:
        return dv.read_releases()
    except dv.CheckError as error:
        raise Held(f"published release unreadable: {error}")


def published_release(args):
    """The highest published stable dv release."""
    return dv.fmt(max(published_releases(args)))


def installed_release(args):
    """The dv install the successor will load, from the client home it runs under."""
    if args.installed:
        return dv.fmt(dv.parse_version(args.installed))
    try:
        _, version = dv.active_restart_script(args.plugin_client, Path(args.plugin_home).expanduser(),
                                              args.marketplace)
    except dv.CheckError as error:
        raise Held(str(error)) from error
    return dv.fmt(version)


def state_digest(args):
    data = Path(args.state_file).read_bytes()
    require(data.strip(), "the saved Head state is empty")
    return hashlib.sha256(data).hexdigest()


def install_hold(published, installed):
    if dv.parse_version(installed) < dv.parse_version(published):
        return f"dv {published} published, install is {installed}; waiting for the install"
    return (f"install is {installed}, ahead of the newest published dv {published}; "
            "waiting for the published list")


def evaluate(ledger, args, moment):
    """(due, reason, trigger, requires). Pure apart from the release and install reads.

    `requires` is the dv release the successor must load, set when the role has dv releases and a
    new restart is due, and the one an attempt already pending recorded."""
    require(ledger is not None, "no ledger: run init when the schedule is turned on")
    attempt = ledger.get("attempt")
    if attempt:
        started = datetime.fromisoformat(attempt.get("ready_at") or attempt["started_at"])
        if moment - started < WAKE_GRACE:
            return (False, f"attempt {attempt['id']} started {started.isoformat()}; its wake is due",
                    None, None)
        return True, f"reconcile attempt {attempt['id']}", attempt["trigger"], attempt["requires"]
    last = ledger["last"]
    today = moment.astimezone(PT)
    daily = None
    if today.date().isoformat() != last["pt_date"] and today.strftime("%H:%M") >= args.daily_after:
        daily = today.date().isoformat()
    release = requires = None
    if args.release_source == "dv":
        published = published_release(args)
        newer = dv.parse_version(published) > dv.parse_version(last["release"])
        if daily or newer:
            require(dv.parse_version(published) >= dv.parse_version(last["release"]),
                    "published dv is below the last resumed release")
            # Any restart replaces the chat with one that loads the install: it must have the
            # published release, whatever the trigger, or the successor cannot pass the check.
            installed = installed_release(args)
            if installed != published:
                return False, install_hold(published, installed), None, None
            requires = published
            if newer:
                release = published
    if not daily and not release:
        return False, "not due", None, None
    trigger = {"daily": daily, "release": release}
    names = [f"daily {daily}" if daily else None, f"release {release}" if release else None]
    return True, " and ".join(n for n in names if n), trigger, requires


def attempt_id(role, outgoing, trigger, moment):
    raw = json.dumps([role, outgoing, trigger, moment.isoformat()], sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def log(ledger, moment, event, **fields):
    entry = {"at": moment.isoformat(), "event": event, **fields}
    ledger["history"] = (ledger.get("history", []) + [entry])[-HISTORY:]


def orca_list(command, field):
    orca = os.environ.get("COORDINATOR_RESTART_ORCA") or os.environ.get("ORCA_CLI_COMMAND") or "orca"
    label = "orca " + " ".join(command[:2])
    try:
        proc = subprocess.run([orca, *command, "--json"], capture_output=True,
                              text=True, timeout=ORCA_TIMEOUT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Held(f"{label} could not run: {error}") from error
    require(proc.returncode == 0, f"{label} exited {proc.returncode}")
    try:
        data = json.loads(proc.stdout)
        require(data["ok"] is True, f"{label} did not succeed")
        rows = data["result"][field]
        require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows),
                f"{label} did not return a valid {field} list")
        return rows
    except (ValueError, KeyError, TypeError) as error:
        raise Held(f"{label} did not return a valid {field} list") from error


def orca_home(bot):
    chats = orca_list(["bot", "chats", "--bot", bot], "chats")
    require(all(type(chat.get("home")) is bool and type(chat.get("closed")) is bool
                and (not chat["home"] or nonempty_text(chat.get("homeOf")))
                and nonempty_text(chat.get("id")) for chat in chats),
            "Orca returned incomplete chat identity data")
    homes = [chat for chat in chats if chat["home"] and chat["homeOf"] == "owner"
             and not chat["closed"]]
    require(len(homes) == 1, f"{bot} has {len(homes)} open owner Home Chats, not one")
    return homes[0]["id"].lower()


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def verify_retired_wake(pending):
    wake = pending["wake"]
    require(wake is None or nonempty_text(wake), "the pending wake ID is invalid")
    automations = orca_list(["automations", "list"], "automations")
    require(all(nonempty_text(row.get("id")) and nonempty_text(row.get("name"))
                for row in automations), "Orca returned incomplete wake data")
    ids = {row["id"] for row in automations}
    require(len(ids) == len(automations), "Orca returned ambiguous automation IDs")
    # The wake can have been created before its ID reached the ledger.
    name = f"Resume restart {pending['id']}"
    require(wake not in ids and all(row["name"] != name for row in automations),
            "the old restart wake is still listed; retire it before adoption")


def verify_home(args, session):
    require(orca_home(args.bot) == bare(session),
            f"{session} is not {args.bot}'s open Home Chat")


def new_attempt(ledger, args, moment, outgoing, trigger, requires, loaded):
    return {"id": attempt_id(ledger["role"], outgoing, trigger, moment), "trigger": trigger,
            "requires": requires, "outgoing": outgoing, "runner_loaded": loaded,
            "state_digest": state_digest(args), "started_at": moment.isoformat(), "wake": None,
            "ready_at": None}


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
        require(args.bot and args.bot.strip(), "init needs --bot")
        require(args.state_file and Path(args.state_file).is_absolute(),
                "init needs an absolute --state-file")
        verify_home(args, owner)
        state_digest(args)
        datetime.strptime(config["daily_after"], "%H:%M")
        require(len(config["daily_after"]) == 5, "--daily-after must be HH:MM")
        if config["release_source"] == "dv":
            require(config.get("plugin_home") and config.get("plugin_client"),
                    "--plugin-home and --plugin-client are required for dv releases")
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
        outgoing = session_id(args.session)
        require(outgoing == ledger["owner"], "only the role's recorded owner can restart")
        verify_home(args, outgoing)
        require(not ledger.get("attempt"), "an attempt is pending; reconcile it first")
        due, reason, trigger, requires = evaluate(ledger, args, moment)
        require(due and trigger, f"not due: {reason}")
        loaded = loaded_release(args, "the incumbent loaded")
        require(not requires or dv.parse_version(loaded) <= dv.parse_version(requires),
                "the incumbent's loaded dv is ahead of the published release")
        new = dict(ledger, attempt=new_attempt(ledger, args, moment, outgoing, trigger,
                                               requires, loaded))
        log(new, moment, "begin", attempt=new["attempt"]["id"], trigger=trigger)
        return new, new["attempt"]

    pending = ledger.get("attempt")
    if name in {"wake", "ready", "abort"}:
        require(pending and pending["id"] == args.attempt, "no such pending attempt")
        incumbent = session_id(args.session)
        require(incumbent == pending["outgoing"], "only the outgoing Home Chat can do this")
        verify_home(args, incumbent)
        if name == "wake":
            require(not pending["ready_at"], "reset already authorized; reconcile it first")
            require(args.wake_id and args.wake_id.strip(), "missing wake automation ID")
            if pending["wake"] == args.wake_id:
                return None, pending
            require(not pending["wake"], f"attempt already has wake {pending['wake']}")
            new = dict(ledger, attempt=dict(pending, wake=args.wake_id))
            return new, new["attempt"]
        if name == "ready":
            require(pending["wake"], "record the successor wake first")
            require(not pending["ready_at"], "reset already authorized; reconcile it first")
            verify_state(args, pending)
            required = pending["requires"]
            if args.release_source == "dv":
                published = published_release(args)
                installed = installed_release(args)
                require(published == installed, install_hold(published, installed))
                require(dv.parse_version(published) >= dv.parse_version(pending["requires"]),
                        "published dv is below the attempt's expected release")
                required = published
            new = dict(ledger, attempt=dict(pending, ready_at=moment.isoformat(), requires=required))
            return new, {"ready": True, "attempt": pending["id"]}
        require(args.reason and args.reason.strip(), "say why the replacement did not happen")
        if pending["ready_at"]:
            require(moment - datetime.fromisoformat(pending["ready_at"]) >= WAKE_GRACE,
                    "wait for the replacement to settle before aborting")
        new = dict(ledger, attempt=None)
        log(new, moment, "abort", attempt=pending["id"], reason=args.reason)
        return new, new

    require(name in {"resume", "adopt", "recover"}, f"unknown command {name}")
    successor = session_id(args.session)
    last = ledger["last"]
    if name == "adopt":
        require(not args.wake_id, "adoption checks the wake recorded in the ledger")
        if pending:
            require(args.attempt == pending["id"], f"name pending attempt {pending['id']}")
            require(pending["ready_at"] is None, "an authorized restart must use resume or recover")
            outgoing = session_id(pending["outgoing"])
            require(outgoing == ledger["owner"], "pending attempt names a different incumbent")
            require(bare(successor) != bare(outgoing),
                    "the outgoing Home Chat reconciles with abort")
        else:
            require(args.attempt is None, "no pending attempt to adopt")
        release = loaded_release(args, "the adopted chat loaded") or last["release"]
        if args.release_source == "dv":
            current_release(args, release, last["release"], subject="adopted chat")
        if pending:
            verify_retired_wake(pending)
            verify_state(args, pending)
        verify_home(args, successor)
        if bare(ledger["owner"]) == bare(successor):
            return None, ledger
        # An external replacement is its own baseline and does not complete a restart attempt.
        new = dict(ledger, owner=successor, attempt=None, last={
            "pt_date": moment.astimezone(PT).date().isoformat(), "release": release,
            "session": successor, "attempt": None, "at": moment.isoformat()})
        log(new, moment, "adopt", previous=ledger["owner"], owner=successor,
            release=release, reconciled_attempt=args.attempt)
        return new, new
    if name == "recover":
        return recover(ledger, args, moment, pending, successor)
    if not pending:
        require(last.get("attempt") == args.attempt, "no such attempt")
        require(last["session"] == successor,
                f"attempt {args.attempt} already resumed by another chat")
        # A repeat proves the chat is still the one owner, not merely that it once was.
        require(ledger["owner"] == successor, f"{successor} is no longer the role's owner")
        verify_home(args, successor)
        if args.release_source == "dv":
            # A repeat is a fresh claim to the role: a release published since the first receipt
            # makes this chat stale, and an unreadable list proves nothing.
            current_release(args, loaded_release(args, "the successor loaded"), last["release"])
        return None, ledger
    require(pending["id"] == args.attempt, f"pending attempt is {pending['id']}, not {args.attempt}")
    require(successor != pending["outgoing"], "the outgoing chat cannot be its own successor")
    verify_home(args, successor)
    require(pending["ready_at"], "the restart was never authorized")
    verify_state(args, pending)
    trigger = pending["trigger"]
    loaded = loaded_release(args, "the successor loaded")
    if args.release_source == "dv":
        # The current-release check stays in force: a release published since begin raises the
        # bar, and a successor that loaded an older one (even one that met the original
        # `requires`) does no Head work until it recovers or a current successor resumes.
        current_release(args, loaded, pending.get("requires") or trigger.get("release"))
    new = dict(ledger, owner=successor, attempt=None, last={
        "pt_date": trigger.get("daily") or last["pt_date"],
        "release": max([last["release"], loaded], key=dv.parse_version)
        if args.release_source == "dv" else last["release"],
        "session": successor, "attempt": pending["id"], "at": moment.isoformat()})
    log(new, moment, "resume", attempt=pending["id"], successor=successor, loaded=loaded)
    return new, new


def current_release(args, loaded, required, *, subject="successor"):
    """Hold unless `loaded` is the newest published stable dv release (and at least `required`)."""
    newest, have = max(published_releases(args)), dv.parse_version(loaded)
    require(have <= newest,
            f"{subject} loaded dv {loaded}, which is not a published stable dv release")
    require(have == newest and (not required or have >= dv.parse_version(required)),
            f"{subject} loaded dv {loaded}, but the current release is {dv.fmt(newest)}")


def verify_state(args, pending):
    require(state_digest(args) == pending["state_digest"],
            "the saved Head state changed after begin")


def loaded_release(args, what):
    """The dv a chat loaded (--loaded), required for a role with dv releases, else None."""
    if args.release_source == "dv" or args.loaded:
        require(args.loaded, f"--loaded (the dv {what}) is required")
        return dv.fmt(dv.parse_version(args.loaded))
    return None


def recover(ledger, args, moment, pending, successor):
    """A stale successor takes the role over under a fresh attempt once the install is current."""
    require(pending and pending["id"] == args.attempt, "no such pending attempt")
    require(pending["ready_at"], "the restart was never authorized")
    verify_state(args, pending)
    require(args.release_source == "dv", "this role has no dv releases, so no stale successor")
    require(successor != pending["outgoing"],
            "the outgoing chat reconciles with abort, not recover")
    verify_home(args, successor)
    loaded = loaded_release(args, "this chat loaded")
    published = published_release(args)
    require(dv.parse_version(loaded) < dv.parse_version(published),
            f"this chat loaded dv {loaded}, which is not behind the current {published}: "
            "resume it, or hold if it is ahead of the published list")
    installed = installed_release(args)
    require(installed == published, install_hold(published, installed))
    trigger = pending["trigger"]
    require(dv.parse_version(published) >= dv.parse_version(pending["requires"]),
            "published dv is below the attempt's expected release")
    attempt = new_attempt(ledger, args, moment, successor, trigger, published, loaded)
    new = dict(ledger, owner=successor, attempt=attempt)
    log(new, moment, "recover", recovers=pending["id"], attempt=new["attempt"]["id"],
        previous=ledger["owner"], owner=successor, loaded=loaded, requires=published)
    return new, new["attempt"]


def settle(args, ledger):
    """Later commands take the role's settings from its ledger, never from the command line."""
    if args.command == "init":
        return
    if ledger is not None:
        require(ledger.get("role") in ROLES, "the ledger is not for a supported Head")
    given = [key for key in SETTINGS if getattr(args, key)]
    require(not given or ledger is None,
            f"{', '.join('--' + k.replace('_', '-') for k in given)} is set at init")
    config = {**DEFAULTS, **((ledger or {}).get("config") or {})}
    for key in SETTINGS:
        setattr(args, key, config.get(key))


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
    parser.add_argument("command", choices=["init", "due", "begin", "ready", "wake", "abort",
                                            "resume", "recover", "adopt", "status"])
    parser.add_argument("--role", default=None)
    parser.add_argument("--session")
    parser.add_argument("--attempt")
    parser.add_argument("--wake-id")
    parser.add_argument("--reason")
    parser.add_argument("--bot")
    parser.add_argument("--state-file")
    parser.add_argument("--loaded")
    parser.add_argument("--release-source", choices=["dv", "none"])
    parser.add_argument("--plugin-home")
    parser.add_argument("--plugin-client", choices=["claude", "codex"])
    parser.add_argument("--marketplace")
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
            due, reason, trigger, requires = evaluate(ledger, args, moment)
            print(json.dumps({"due": due, "reason": reason, "trigger": trigger,
                              "requires": requires}))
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
    except (Held, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"Coordinator restart held: {error}", file=sys.stderr)
        return 2 if args.command == "due" else 1


if __name__ == "__main__":
    sys.exit(main())
