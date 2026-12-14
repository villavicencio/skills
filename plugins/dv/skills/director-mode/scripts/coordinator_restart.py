#!/usr/bin/env python3
"""Decide and record unattended coordinator restarts: once a day and after a dv release.

    python3 -I coordinator_restart.py <ledger.json> <command> [options]

One ledger per role (a Head's Home Chat, or the Skills Director). Commands:

  init     Record the role's settings and its baseline (today's PT date and the dv the current
           chat loaded, `--loaded`) so turning the schedule on does not restart at once. The
           settings (`--release-source`, `--plugin-home`, `--marketplace`, `--daily-after`,
           `--handoff-ledger` for the Director, `--hold-while-director` for Skills Home) are
           saved in the ledger
           and every later command uses them; passing one to a later command is refused.
           Refused when the ledger exists.
  due      The precheck an hourly Orca automation runs before waking the role's runner. Exit 0
           when a restart is due or an earlier attempt needs reconciling, 3 when not due, 2
           when it cannot tell. Prints one JSON line with the reason. It never writes. For a
           role with dv releases, neither a daily nor a release restart is due until the
           install the successor will load matches the newest published release, so a
           successor never starts on a dv that cannot pass the release check.
  begin    The outgoing side records one attempt (`--session` is the chat being replaced,
           `--by` the chat running the command, the same chat for a Head). It re-runs the due
           check, so a stale or repeated wake is refused, and saves the release the successor
           must load (`requires`). A role with dv releases passes `--loaded`, the dv the `--by`
           chat loaded, saved as `runner_loaded`: a Head may be behind the current release
           (the restart is how a stale Head reaches it), but the chat that rotates the
           Director must be on it, so a stale Skills Home restarts itself first. A second begin
           by the same pair for the same trigger returns the same attempt; anything else while
           one is pending is refused, so overlapping triggers cannot start a second successor.
  ready    Read-only check just before the replacement (a Head's `orca bot new-chat`, the
           Director successor's launch). Exit 0 only when the attempt is pending, `--by` began
           it, Skills Home's Director-rotation hold does not apply now (a rotation that began
           after this attempt holds the replacement), and, for a role with dv releases, the
           install equals the newest published release, so the successor will load the current
           dv even when a release came out after `begin`. For a Director attempt the launcher also passes `--loaded`: a
           launcher that a newer release made stale is held while the checkpoint is not yet
           reserved (abort, let the Director roll back, and restart Skills Home first); after
           the reservation it finishes that one attempt.
  wake     Record the one-time Orca wake that will start the successor's first turn.
  abort    The `--by` chat of the pending attempt closes it when the replacement did not
           happen (its own chat is still the role's chat). The role keeps its owner. A
           Director attempt is closed only while its checkpoint is still `active` or `frozen`
           with the outgoing Director as owner; once reserved, or unreadable, it is reconciled
           under the attempt instead.
  resume   Record the successor as the role's owner. `--session` is the successor; with
           `--bot` the command first asks Orca which chat is that bot's open Home Chat and
           refuses unless it is exactly `--session`; with `--handoff-ledger` it requires the
           Director checkpoint to be active with `--session` as owner. A role with dv releases
           passes `--loaded`, the dv the successor loaded: it must be the newest published
           stable release now (the current-release check; the attempt's `requires` is the
           floor it began with, and a release published since `begin` raises the bar), and an
           unreadable release list holds. Repeating it with
           the same successor checks the same things again (the attempt is the last one, the
           successor is the recorded owner, Orca or the checkpoint still shows it, and its
           `--loaded` is still the newest published release) and returns the same record; any
           other successor is refused.
  recover  A Head's successor that cannot resume because it loaded a dv older than the
           newest published release (a stale successor, whether or not it meets the attempt's
           `requires`) takes the role over under a fresh attempt once the install has caught
           up, so it can replace itself once more. It must be the one open Home Chat
           (`--bot`), `--loaded` must be below the newest published release, the
           install must equal that release, and the role must not be held
           for a Director rotation. The old outgoing chat is already replaced; the stale chat
           becomes the owner and the attempt's outgoing, and the old attempt ID stops
           resuming. Prints the new attempt. Not for the Director (its planned handoff has
           its own rollback) or for a role without dv releases.
  adopt    With no attempt pending, record the role's current chat as owner after a
           replacement made outside this tool (by hand, or an earlier dv). It verifies the chat
           the same way resume does, and records the chat's own baseline: today's PT date and,
           for a role with dv releases, the dv it loaded (`--loaded`), so the replacement is
           not restarted again for a date or release it already covers.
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
SETTINGS = ("release_source", "plugin_home", "plugin_client", "marketplace", "daily_after", "handoff_ledger",
            "hold_while_director")
DEFAULTS = {"release_source": "dv", "daily_after": "05:00", "marketplace": "villavicencio-skills"}
RESERVED = {"pending", "candidate"}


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
    require(args.plugin_home, "--plugin-home (the client's home, e.g. ~/.claude) is required")
    home = Path(args.plugin_home).expanduser()
    if args.plugin_client:
        try:
            _, version = dv.active_restart_script(args.plugin_client, home, args.marketplace)
        except dv.CheckError as error:
            raise Held(str(error)) from error
        return dv.fmt(version)
    loaded = {"home": home, "marketplace": args.marketplace}
    version, client = dv.read_installed(loaded)
    require(version is not None, f"installed dv unknown: {client}")
    return dv.fmt(version)


def read_json(path, what):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as error:
        raise Held(f"{what} unreadable: {error}")


def director_hold(path, raising=True):
    """Why the Head must not replace itself now, or None. Fails closed on anything unreadable.

    With raising=False an unreadable file is reported as the hold instead of raising."""
    if not path:
        return None
    if not raising:
        try:
            return director_hold(path)
        except Held as error:
            return str(error)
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
        started = datetime.fromisoformat(attempt["started_at"])
        if moment - started < WAKE_GRACE:
            return (False, f"attempt {attempt['id']} started {started.isoformat()}; its wake is due",
                    None, None)
        reason = f"reconcile attempt {attempt['id']}"
        hold = director_hold(args.hold_while_director, raising=False)
        if hold:
            # Reconciling stays allowed (an outgoing chat aborts, a successor resumes); replacing
            # does not, and `ready` refuses it.
            reason += f"; do not replace: {hold}"
        return True, reason, attempt["trigger"], attempt.get("requires")
    hold = director_hold(args.hold_while_director)
    if hold:
        return False, hold, None, None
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
        due, reason, trigger, requires = evaluate(ledger, args, moment)
        require(due and trigger, f"not due: {reason}")
        runner = runner_release(args, outgoing, by, requires)
        new = dict(ledger, attempt={
            "id": attempt_id(ledger["role"], outgoing, trigger, moment), "trigger": trigger,
            "requires": requires, "outgoing": outgoing, "by": by, "runner_loaded": runner,
            "started_at": moment.isoformat(), "wake": None})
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

    if name == "ready":
        return None, ready(ledger, args, pending)

    if name == "abort":
        require(pending and pending["id"] == args.attempt, "no such pending attempt")
        require(session_id(args.by) == pending["by"], "only the chat that began it can abort it")
        require(args.reason and args.reason.strip(), "say why the replacement did not happen")
        if ledger["role"] == "skills-director":
            unreserved_checkpoint(args, pending)
        new = dict(ledger, attempt=None)
        log(new, moment, "abort", attempt=pending["id"], reason=args.reason)
        return new, new

    require(name in {"resume", "adopt", "recover"}, f"unknown command {name}")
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
        # A replacement made outside this tool is its own baseline: today's date and the dv it
        # loaded. Keeping the old owner's values would restart it again at the next check.
        release = loaded_release(args, "the adopted chat loaded") or last["release"]
        new = dict(ledger, owner=successor, last={
            "pt_date": moment.astimezone(PT).date().isoformat(), "release": release,
            "session": successor, "attempt": None, "at": moment.isoformat()})
        log(new, moment, "adopt", previous=ledger["owner"], owner=successor, by=by,
            release=release)
        return new, new
    if name == "recover":
        return recover(ledger, args, moment, pending, successor)
    if not pending:
        require(last.get("attempt") == args.attempt, "no such attempt")
        require(last["session"] == successor,
                f"attempt {args.attempt} already resumed by another chat")
        # A repeat proves the chat is still the one owner, not merely that it once was.
        require(ledger["owner"] == successor, f"{successor} is no longer the role's owner")
        verify_successor(args, successor)
        if args.release_source == "dv":
            # A repeat is a fresh claim to the role: a release published since the first receipt
            # makes this chat stale, and an unreadable list proves nothing.
            current_release(args, loaded_release(args, "the successor loaded"), None)
        return None, ledger
    require(pending["id"] == args.attempt, f"pending attempt is {pending['id']}, not {args.attempt}")
    require(successor != pending["outgoing"], "the outgoing chat cannot be its own successor")
    verify_successor(args, successor)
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
    log(new, moment, "resume", attempt=pending["id"], successor=successor, by=by, loaded=loaded)
    return new, new


def current_release(args, loaded, required):
    """Hold unless `loaded` is the newest published stable dv release (and at least `required`)."""
    newest, have = max(published_releases(args)), dv.parse_version(loaded)
    require(have <= newest,
            f"successor loaded dv {loaded}, which is not a published stable dv release")
    require(have == newest and (not required or have >= dv.parse_version(required)),
            f"successor loaded dv {loaded}, but the current release is {dv.fmt(newest)}; "
            "once the install has it, the stale successor runs recover")


def unreserved_checkpoint(args, pending):
    """A Director attempt may be closed only while its checkpoint is unreserved and still names
    the outgoing Director; anything else is reconciled under the attempt."""
    state = read_json(args.config_handoff_ledger, "Director checkpoint")
    phase, owner = state.get("phase"), (state.get("owner") or {}).get("session")
    require(phase in {"active", "frozen"} and owner == pending["outgoing"],
            f"the Director checkpoint is {phase} with owner {owner}: the launch may be under "
            "way, so reconcile under this attempt instead of aborting it")


def runner_release(args, outgoing, by, requires):
    """The dv the chat running begin loaded, for a role with dv releases.

    A Head replacing itself may be stale: the restart is its route to the current release, and
    the coordinator restart guide limits what a stale Head does. The chat that rotates the
    Director launches and accepts a successor, so it must be on the current release."""
    if args.release_source != "dv":
        return None
    loaded = loaded_release(args, "the chat running begin loaded")
    have, newest = dv.parse_version(loaded), dv.parse_version(requires)
    require(have <= newest,
            f"{by} loaded dv {loaded}, which is not a published stable dv release")
    require(by == outgoing or have == newest,
            f"{by} loaded dv {loaded}, behind the current {requires}: a stale launcher does not "
            "begin a Director rotation; it restarts itself first")
    return loaded


def ready(ledger, args, pending):
    """Read-only: may the replacement step run now? Raises Held when not."""
    require(pending and pending["id"] == args.attempt, "no such pending attempt")
    require(session_id(args.by) == pending["by"], "only the chat that began it checks it")
    result = {"ready": True, "attempt": pending["id"]}
    hold = director_hold(args.hold_while_director)
    require(not hold, f"{hold}: abort this attempt and restart after the rotation")
    if args.release_source != "dv":
        return result
    published = published_release(args)
    installed = installed_release(args)
    require(installed == published, install_hold(published, installed))
    result.update(published=published, installed=installed)
    if pending["by"] == pending["outgoing"]:
        return result
    loaded = loaded_release(args, "the launcher loaded")
    require(dv.parse_version(loaded) <= dv.parse_version(published),
            f"the launcher loaded dv {loaded}, which is not a published stable dv release")
    if loaded != published:
        phase = read_json(args.config_handoff_ledger, "Director checkpoint").get("phase")
        require(phase in RESERVED,
                f"dv {published} came out after begin and the launcher loaded {loaded}; "
                f"the checkpoint is {phase}, not reserved: abort this attempt, let the Director "
                "roll back, and restart Skills Home first")
        result["finishing_reserved_attempt"] = phase
    return result


def loaded_release(args, what):
    """The dv a chat loaded (--loaded), required for a role with dv releases, else None."""
    if args.release_source == "dv" or args.loaded:
        require(args.loaded, f"--loaded (the dv {what}) is required")
        return dv.fmt(dv.parse_version(args.loaded))
    return None


def recover(ledger, args, moment, pending, successor):
    """A stale successor takes the role over under a fresh attempt once the install is current."""
    require(pending and pending["id"] == args.attempt, "no such pending attempt")
    require(ledger["role"] != "skills-director",
            "the Director recovers through its planned handoff, not here")
    require(args.release_source == "dv", "this role has no dv releases, so no stale successor")
    require(successor != pending["outgoing"],
            "the outgoing chat reconciles with abort, not recover")
    hold = director_hold(args.hold_while_director)
    require(not hold, hold)
    verify_successor(args, successor)
    loaded = loaded_release(args, "this chat loaded")
    published = published_release(args)
    require(dv.parse_version(loaded) < dv.parse_version(published),
            f"this chat loaded dv {loaded}, which is not behind the current {published}: "
            "resume it, or hold if it is ahead of the published list")
    installed = installed_release(args)
    require(installed == published, install_hold(published, installed))
    trigger = pending["trigger"]
    new = dict(ledger, owner=successor, attempt={
        "id": attempt_id(ledger["role"], successor, trigger, moment), "trigger": trigger,
        "requires": published, "outgoing": successor, "by": successor, "runner_loaded": loaded,
        "started_at": moment.isoformat(), "wake": None, "recovers": pending["id"]})
    log(new, moment, "recover", recovers=pending["id"], attempt=new["attempt"]["id"],
        previous=ledger["owner"], owner=successor, loaded=loaded, requires=published)
    return new, new["attempt"]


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
    parser.add_argument("command", choices=["init", "due", "begin", "ready", "wake", "abort",
                                            "resume", "recover", "adopt", "status"])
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
    except (Held, OSError, ValueError, KeyError, TypeError) as error:
        print(f"Coordinator restart held: {error}", file=sys.stderr)
        return 2 if args.command == "due" else 1


if __name__ == "__main__":
    sys.exit(main())
