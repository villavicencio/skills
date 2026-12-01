#!/usr/bin/env python3
"""Saved-handoff policy for metered agent chats: when to hand off, and whether to launch.

    python3 -I metered_chat_policy.py remind --chat <chat.json> [--seam] [--handoff <ref>] [--record-out <path>]
    python3 -I metered_chat_policy.py admit --harness <id> --provider <id> --chats <chats.json> [--predecessor <chat id>]
    python3 -I metered_chat_policy.py verify-pickup --record <record.json> --reply <reply.txt> --successor <chat id>

Every subcommand also takes `--config <path>` (default: metered_chat_policy.json beside this
script). Stdlib only. It reads only its config (that default, or the `--config` file) and the
files named on its command line: no chat store, no credentials, no network, no Orca call. The
one file it writes is remind's `--record-out`. It never closes, stops, moves or messages a
chat; every decision is printed for the caller to act on.

Lanes (the config). A metered lane is one harness and one provider with its own limits. The
shipped config has one lane, the OpenCode Go pilot (VIL-1367): harness `opencode` (Orca's agent
id), provider `opencode-go` (OpenCode's providerID), one active work chat, at most one idle,
handoff reminders at 100 assistant turns or 150,000 context tokens. These are pilot settings:
tune them, or add a lane for another harness or provider, in the config, not in this code. The
config is refused (exit 2) unless it is exactly
  {"version": 1, "lanes": [<lane>, ...]}  (the integer 1: not 1.0, not true)
with at least one lane, each with exactly these keys: `name` (unique), `harness`, `provider`
(the pair unique across lanes), `max_active` (integer >= 1), `max_idle` (integer >= 0),
`remind_assistant_turns` and `remind_context_tokens` (integers >= 1). Text values are
identifiers: non-empty UTF-8 text (no lone surrogate), no whitespace or control characters.
Booleans are not integers.

A chat id is an identifier too (the Orca session id, for example). A chat belongs to a lane
when its harness and provider equal the lane's. A chat whose provider is null is "provider
unknown": it may belong to any lane of its harness.

remind: should this chat hand off to a fresh chat? `--chat` is one JSON object:
  {"chat": <id>, "harness": <id>, "provider": <id or null>,
   "assistant_turns": <integer >= 0>, "context_tokens": <integer >= 0>}
`assistant_turns` counts the chat's assistant turns so far; `context_tokens` is the prompt size
of its latest assistant turn (for OpenCode, `$.tokens.input` plus `$.tokens.cache.read` plus
`$.tokens.cache.write` on its latest assistant `session_message` row, the fields VIL-1366's
fixture models, not checked against a live store; read them from a snapshot copy made as
tooling/opencode_usage_report.py's header describes). The caller supplies both; this script
counts nothing. Other keys are ignored. First line, exit 0:
  REMINDER: none ...      not on a metered lane, or below both thresholds
  REMINDER: due ...       a threshold is reached (count >= threshold), naming each one
then a HANDOFF line:
  HANDOFF: not needed       not on a metered lane
  HANDOFF: not yet          below both thresholds, not at a safe seam
  HANDOFF: allowed now      below both thresholds, at a safe seam (`--seam`): a normal seam
                            can hand off earlier
  HANDOFF: at the next safe seam   due, not at a seam
  HANDOFF: now              due, at a safe seam
A safe seam is the caller's word (`--seam`): a point where the chat's work is committed or
recorded and no step is half done. When HANDOFF is `allowed now`, `at the next safe seam` or
`now`, two more lines follow, then the pickup record below:
  NOTE: this chat keeps custody of its work until a person confirms the pickup; ...
  PICKUP RECORD: <the --record-out path, or "(printed below only)">
and the record is written to `--record-out` when given (a new file; an existing path is
refused, and a file this run created but couldn't finish writing is removed). `--handoff` puts
a reference to the saved handoff (a path or a message id: non-empty, no control characters) in
the record; verify-pickup refuses a record without one. `REMINDER: unknown ...` (exit 2) when
an input or the config can't be read or is malformed, the provider is null and a lane exists
for the harness, or the record can't be written.

The pickup record is a JSON object with exactly these keys (verify-pickup checks each one):
  {"kind": "dv-metered-pickup-record", "version": 1, "record_id": <32 hex digits>,
   "created_at": <UTC, YYYY-MM-DDTHH:MM:SSZ>, "lane": <name>,
   "handoff": <the --handoff value or null>,
   "predecessor": {"chat", "harness", "provider"}, "reason": <non-empty text>,
   "counts": {"assistant_turns", "context_tokens"},
   "thresholds": {"assistant_turns", "context_tokens"},
   "custody": "predecessor", "ack": "PICKUP <record_id> FROM <predecessor chat id>"}
where `version` is the integer 1, `created_at` a real date and time, `lane` an identifier,
`handoff` non-empty text with no control characters (null is refused by verify-pickup),
`predecessor` holds the chat's three identifiers, `counts` integers >= 0 and `thresholds`
integers >= 1. verify-pickup checks these types, ranges and formats, not the values `remind`
would compute (it does not recheck the lane against the config or the reason's wording). The
successor shows it read the record by putting `<ack> BY <its own chat id>` on a line of its
first reply. The predecessor keeps custody of the work until a person confirms the pickup;
verify-pickup is a check that person may run, not a transfer.

admit: may a new chat start on this harness and provider? `--chats` is a JSON list of the chats
the caller knows on this host, one object each:
  {"chat": <id>, "harness": <id>, "provider": <id or null>, "state": <state>}
with `state` one of `active` (running a turn), `idle` (holding work or custody, not running a
turn, such as a predecessor waiting for its successor's pickup, or a successor whose pickup no
person has confirmed yet) or
`settled` (finished; holds nothing, so it is not counted). Other keys are ignored, and so is
the state of a chat that can't be on the lane. The new chat is counted as active.
`--predecessor` names the chat this launch takes over from. The caller must not be the
predecessor (the script can't check who calls it): a predecessor that is still active gets
`ADMIT: wait`, so a caller that follows it starts the successor only once the predecessor is
idle, and the two don't run turns at once. First line:
  ADMIT: yes ...       exit 0  not on a metered lane, or the lane's limits hold after the launch
  ADMIT: wait ...      exit 1  the predecessor is active: launch after it goes idle; it keeps
                               custody and nothing interrupts it (an `ALSO OVER:` line follows
                               for each limit the launch would still break once it is idle)
  ADMIT: no ...        exit 1  after the launch the lane would have more active chats than
                               `max_active` or more idle chats than `max_idle` (a person decides
                               which chat to settle or close, by hand), or the predecessor is
                               `settled`: its work already passed to a successor, so a replayed
                               handoff can't start a second one
  ADMIT: unknown ...   exit 2  the input or the config can't be read or is malformed (two
                               entries with one chat id included), a chat that may be on the lane
                               has a missing or other state or a null provider, or the
                               predecessor is not a chat of the lane in the list
Precedence: unknown, then wait, then no, then yes. A caller that gets anything but `yes` starts
nothing; `dv:handoff` ("Metered chats") says what each reason means. Every admit result,
`unknown` and usage errors included, ends with the line
  CLOSES: nothing (this check never closes, stops or moves a chat)

verify-pickup: has the successor picked up? `--record` is the pickup record, `--reply` a file
holding the successor's first reply, `--successor` the successor's chat id as the caller knows
it, never taken from the reply's text. First line:
  CUSTODY: successor ...     exit 0  a line of the reply, stripped of surrounding whitespace, is
                                     exactly `<ack> BY <successor>`, and the successor is not the
                                     predecessor
  CUSTODY: predecessor ...   exit 1  no such line, or the successor is the predecessor
  CUSTODY: predecessor ...   exit 2  the record or reply can't be read, the record is
                                     malformed (a key missing or extra, or a value of the wrong
                                     type or out of range), it names no saved handoff (`handoff`
                                     null), or `--successor` is not an identifier
`CUSTODY: successor` means the ack checks out; custody passes only when a person confirms the
pickup. Nothing here closes the predecessor chat: it stays open until a person closes it.

Usage errors exit 2 with the first-line word of the subcommand named by the first argument
(`REMINDER: unknown`, `ADMIT: unknown` with its `CLOSES:` line, `CUSTODY: predecessor`), or with
`metered_chat_policy: unknown` when the first argument names no subcommand; `--help` exits 0.

Tests: python3 tooling/evals/test_metered_chat_policy.py
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import secrets
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().with_name("metered_chat_policy.json")
RECORD_KIND = "dv-metered-pickup-record"
STATES = ("active", "idle", "settled")
LANE_KEYS = {
    "name", "harness", "provider", "max_active", "max_idle",
    "remind_assistant_turns", "remind_context_tokens",
}
IDENT = re.compile(r"[^\s\x00-\x1f\x7f]+")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
CLOSES = "CLOSES: nothing (this check never closes, stops or moves a chat)"
FIRST_WORD = {
    "remind": "REMINDER: unknown",
    "admit": "ADMIT: unknown",
    "verify-pickup": "CUSTODY: predecessor",
}


class PolicyError(Exception):
    pass


@dataclass(frozen=True)
class Lane:
    name: str
    harness: str
    provider: str
    max_active: int
    max_idle: int
    remind_assistant_turns: int
    remind_context_tokens: int


def ident(value, what: str) -> str:
    if not isinstance(value, str) or not IDENT.fullmatch(value):
        raise PolicyError(f"{what} must be non-empty text with no whitespace or control characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise PolicyError(f"{what} must be UTF-8 text (it holds a lone surrogate)") from None
    return value


def is_one(value) -> bool:
    """The integer 1: not True, not 1.0 (both compare equal to 1 in Python)."""
    return type(value) is int and value == 1


def count(value, what: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise PolicyError(f"{what} must be an integer >= {minimum}")
    return value


def read_json(path: Path, what: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as exc:
        # RecursionError: JSON nested deeper than the parser allows (CPython 3.12's json does this).
        raise PolicyError(f"cannot read the {what} as JSON: {type(exc).__name__}: {exc}") from exc


def load_lanes(path: Path) -> list[Lane]:
    cfg = read_json(path, "config")
    if not isinstance(cfg, dict) or set(cfg) != {"version", "lanes"} or not is_one(cfg["version"]):
        raise PolicyError('config must be {"version": 1, "lanes": [...]}')
    if not isinstance(cfg["lanes"], list) or not cfg["lanes"]:
        raise PolicyError("config lanes must be a non-empty list")
    lanes: list[Lane] = []
    for i, raw in enumerate(cfg["lanes"]):
        where = f"config lane {i + 1}"
        if not isinstance(raw, dict) or set(raw) != LANE_KEYS:
            raise PolicyError(f"{where} must have exactly the keys {', '.join(sorted(LANE_KEYS))}")
        lane = Lane(
            name=ident(raw["name"], f"{where} name"),
            harness=ident(raw["harness"], f"{where} harness"),
            provider=ident(raw["provider"], f"{where} provider"),
            max_active=count(raw["max_active"], f"{where} max_active", 1),
            max_idle=count(raw["max_idle"], f"{where} max_idle", 0),
            remind_assistant_turns=count(raw["remind_assistant_turns"], f"{where} remind_assistant_turns", 1),
            remind_context_tokens=count(raw["remind_context_tokens"], f"{where} remind_context_tokens", 1),
        )
        if any(lane.name == o.name for o in lanes):
            raise PolicyError(f"{where} repeats the lane name {lane.name}")
        if any((lane.harness, lane.provider) == (o.harness, o.provider) for o in lanes):
            raise PolicyError(f"{where} repeats the harness and provider of another lane")
        lanes.append(lane)
    return lanes


def chat_fields(raw, where: str) -> tuple[str, str, str | None]:
    if not isinstance(raw, dict):
        raise PolicyError(f"{where} must be a JSON object")
    for key in ("chat", "harness", "provider"):
        if key not in raw:
            raise PolicyError(f"{where} has no {key}")
    provider = raw["provider"]
    if provider is not None:
        provider = ident(provider, f"{where} provider")
    return ident(raw["chat"], f"{where} chat"), ident(raw["harness"], f"{where} harness"), provider


def lane_of(lanes: list[Lane], harness: str, provider: str) -> Lane | None:
    for lane in lanes:
        if (lane.harness, lane.provider) == (harness, provider):
            return lane
    return None


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def cmd_remind(args) -> int:
    lanes = load_lanes(args.config)
    raw = read_json(args.chat, "chat record")
    chat, harness, provider = chat_fields(raw, "chat record")
    turns = count(raw.get("assistant_turns"), "chat record assistant_turns", 0)
    tokens = count(raw.get("context_tokens"), "chat record context_tokens", 0)
    if args.handoff is not None and (not args.handoff.strip() or CONTROL.search(args.handoff)):
        raise PolicyError("--handoff must be non-empty text with no control characters")
    if provider is None:
        if any(lane.harness == harness for lane in lanes):
            raise PolicyError(f"the provider is null and harness {harness} has a metered lane")
        lane = None
    else:
        lane = lane_of(lanes, harness, provider)
    if lane is None:
        print(f"REMINDER: none - harness {harness} with provider {provider or 'unknown'} "
              "is not on a metered lane")
        print("HANDOFF: not needed")
        return 0
    reached = []
    if turns >= lane.remind_assistant_turns:
        reached.append(f"{turns} assistant turns reach {lane.remind_assistant_turns}")
    if tokens >= lane.remind_context_tokens:
        reached.append(f"{tokens} context tokens reach {lane.remind_context_tokens}")
    status = (f"{turns} of {lane.remind_assistant_turns} assistant turns, "
              f"{tokens} of {lane.remind_context_tokens} context tokens (lane {lane.name})")
    if reached:
        first = f"REMINDER: due - {'; '.join(reached)} (lane {lane.name})"
        handoff = "HANDOFF: now (safe seam)" if args.seam else "HANDOFF: at the next safe seam"
        reason = "; ".join(reached)
    else:
        first = f"REMINDER: none - {status}"
        if not args.seam:
            print(first)
            print("HANDOFF: not yet")
            return 0
        handoff = "HANDOFF: allowed now (safe seam before the thresholds)"
        reason = "safe seam before the thresholds"
    record_id = secrets.token_hex(16)
    record = {
        "kind": RECORD_KIND,
        "version": 1,
        "record_id": record_id,
        "created_at": utc_now(),
        "lane": lane.name,
        "handoff": args.handoff,
        "predecessor": {"chat": chat, "harness": harness, "provider": provider},
        "reason": reason,
        "counts": {"assistant_turns": turns, "context_tokens": tokens},
        "thresholds": {"assistant_turns": lane.remind_assistant_turns,
                       "context_tokens": lane.remind_context_tokens},
        "custody": "predecessor",
        "ack": f"PICKUP {record_id} FROM {chat}",
    }
    text = json.dumps(record, indent=2) + "\n"
    if args.record_out is not None:
        try:
            fh = open(args.record_out, "x", encoding="utf-8")
        except OSError as exc:
            raise PolicyError(f"cannot create the pickup record as a new file: {exc}") from exc
        try:
            with fh:
                fh.write(text)
        except OSError as exc:
            try:
                Path(args.record_out).unlink()  # only the file this run created
            except OSError:
                pass
            raise PolicyError(f"cannot write the pickup record: {exc}") from exc
    print(first)
    print(handoff)
    print("NOTE: this chat keeps custody of its work until a person confirms the pickup; "
          "nothing closes or moves it")
    print(f"PICKUP RECORD: {args.record_out if args.record_out is not None else '(printed below only)'}")
    print(text, end="")
    return 0


def cmd_admit(args) -> int:
    lanes = load_lanes(args.config)
    harness = ident(args.harness, "--harness")
    provider = ident(args.provider, "--provider")
    if args.predecessor is not None:
        ident(args.predecessor, "--predecessor")
    chats = read_json(args.chats, "chat list")
    if not isinstance(chats, list):
        raise PolicyError("the chat list must be a JSON list")
    lane = lane_of(lanes, harness, provider)
    seen: set[str] = set()
    on_lane: dict[str, str] = {}
    for i, raw in enumerate(chats):
        where = f"chat list entry {i + 1}"
        chat, c_harness, c_provider = chat_fields(raw, where)
        if chat in seen:
            raise PolicyError(f"{where} repeats chat id {chat}")
        seen.add(chat)
        if lane is None or c_harness != lane.harness:
            continue
        if c_provider is None:
            raise PolicyError(f"{where} ({chat}) has a null provider and may be on lane {lane.name}")
        if c_provider != lane.provider:
            continue
        state = raw.get("state")
        if state not in STATES:
            raise PolicyError(f"{where} ({chat}) on lane {lane.name} has state {state!r}, "
                              f"not one of {', '.join(STATES)}")
        on_lane[chat] = state
    if lane is None:
        print(f"ADMIT: yes - harness {harness} with provider {provider} is not on a metered lane")
        print(CLOSES)
        return 0
    pred_state = None
    if args.predecessor is not None:
        if args.predecessor not in on_lane:
            raise PolicyError(f"predecessor {args.predecessor} is not a chat of lane {lane.name} in the list")
        pred_state = on_lane[args.predecessor]
    active = sum(1 for s in on_lane.values() if s == "active")
    idle = sum(1 for s in on_lane.values() if s == "idle")
    if pred_state == "active":  # counted as it must be at launch: idle (ADMIT: wait until then)
        active, idle = active - 1, idle + 1
    active += 1
    over = []
    if active > lane.max_active:
        over.append(f"{active} active chats after the launch, max_active {lane.max_active}")
    if idle > lane.max_idle:
        over.append(f"{idle} idle chats after the launch, max_idle {lane.max_idle}")
    counts = f"lane {lane.name}: {active} active and {idle} idle after the launch"
    refusals = list(over)
    if pred_state == "settled":
        refusals.insert(0, f"predecessor {args.predecessor} is settled: its work already passed to a "
                           "successor, so this launch would take over nothing")
    if pred_state == "active":
        print(f"ADMIT: wait - predecessor {args.predecessor} is active; launch after it goes idle. "
              "It keeps custody, and nothing interrupts it")
        for line in over:
            print(f"ALSO OVER: {line}")
        code = 1
    elif refusals:
        tail = ". A person decides which chat to settle or close, by hand" if over else ""
        print(f"ADMIT: no - {'; '.join(refusals)}{tail}")
        code = 1
    else:
        print(f"ADMIT: yes - {counts} (limits {lane.max_active} and {lane.max_idle})")
        code = 0
    print(CLOSES)
    return code


RECORD_KEYS = {"kind", "version", "record_id", "created_at", "lane", "handoff", "predecessor",
               "reason", "counts", "thresholds", "custody", "ack"}
PAIR_KEYS = {"assistant_turns", "context_tokens"}


def check_record(record) -> tuple[str, str, str]:
    """Check a pickup record against the schema remind writes; return (record_id, predecessor, ack)."""
    what = "the pickup record"
    if not isinstance(record, dict) or set(record) != RECORD_KEYS:
        raise PolicyError(f"{what} must have exactly the keys {', '.join(sorted(RECORD_KEYS))}")
    if record["kind"] != RECORD_KIND or not is_one(record["version"]):
        raise PolicyError(f"{what} is not a version 1 {RECORD_KIND}")
    record_id = record["record_id"]
    if not isinstance(record_id, str) or not re.fullmatch(r"[0-9a-f]{32}", record_id):
        raise PolicyError(f"{what}'s record_id is not 32 hex digits")
    created = record["created_at"]
    try:
        if not isinstance(created, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", created):
            raise ValueError(created)
        dt.datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise PolicyError(f"{what}'s created_at is not a real UTC time like 2030-01-15T17:00:00Z") from None
    ident(record["lane"], f"{what}'s lane")
    handoff = record["handoff"]
    if handoff is None:
        raise PolicyError(f"{what} names no saved handoff (handoff is null)")
    if not isinstance(handoff, str) or not handoff.strip() or CONTROL.search(handoff):
        raise PolicyError(f"{what}'s handoff must be non-empty text with no control characters")
    pred = record["predecessor"]
    if not isinstance(pred, dict) or set(pred) != {"chat", "harness", "provider"}:
        raise PolicyError(f"{what}'s predecessor must have exactly the keys chat, harness, provider")
    pred_chat = ident(pred["chat"], f"{what}'s predecessor chat")
    ident(pred["harness"], f"{what}'s predecessor harness")
    ident(pred["provider"], f"{what}'s predecessor provider")
    if not isinstance(record["reason"], str) or not record["reason"].strip():
        raise PolicyError(f"{what}'s reason must be non-empty text")
    for key, minimum in (("counts", 0), ("thresholds", 1)):
        pair = record[key]
        if not isinstance(pair, dict) or set(pair) != PAIR_KEYS:
            raise PolicyError(f"{what}'s {key} must have exactly the keys assistant_turns, context_tokens")
        for name in sorted(PAIR_KEYS):
            count(pair[name], f"{what}'s {key}.{name}", minimum)
    if record["custody"] != "predecessor":
        raise PolicyError(f'{what}\'s custody must be "predecessor"')
    ack = f"PICKUP {record_id} FROM {pred_chat}"
    if record["ack"] != ack:
        raise PolicyError(f"{what}'s ack does not match its record_id and predecessor")
    return record_id, pred_chat, ack


def cmd_verify(args) -> int:
    successor = ident(args.successor, "--successor")
    record_id, pred_chat, ack = check_record(read_json(args.record, "pickup record"))
    try:
        reply = Path(args.reply).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise PolicyError(f"cannot read the reply: {exc}") from exc
    if successor == pred_chat:
        print(f"CUSTODY: predecessor - the successor {successor} is the predecessor itself")
        return 1
    expected = f"{ack} BY {successor}"
    if any(line.strip() == expected for line in reply.splitlines()):
        print(f"CUSTODY: successor - {successor} acknowledged record {record_id} from {pred_chat}. "
              "The predecessor chat stays open until a person closes it")
        return 0
    print(f"CUSTODY: predecessor - the reply has no line '{expected}'")
    return 1


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise PolicyError(message)


def build_parser() -> argparse.ArgumentParser:
    p = Parser(prog="metered_chat_policy.py",
               description="Saved-handoff policy for metered agent chats (never closes or moves a chat).")
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=Parser)
    r = sub.add_parser("remind", help="should this chat hand off to a fresh chat?")
    r.add_argument("--chat", required=True, type=Path, help="JSON chat record")
    r.add_argument("--seam", action="store_true", help="the chat is at a safe seam now")
    r.add_argument("--handoff", help="reference to the saved handoff (path or message id)")
    r.add_argument("--record-out", type=Path, help="write the pickup record here (a new file)")
    a = sub.add_parser("admit", help="may a new chat start on this harness and provider?")
    a.add_argument("--harness", required=True)
    a.add_argument("--provider", required=True)
    a.add_argument("--chats", required=True, type=Path, help="JSON list of known chats")
    a.add_argument("--predecessor", help="chat id this launch takes over from")
    v = sub.add_parser("verify-pickup", help="has the successor picked up?")
    v.add_argument("--record", required=True, type=Path)
    v.add_argument("--reply", required=True, type=Path)
    v.add_argument("--successor", required=True)
    for s in (r, a, v):
        s.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    return p


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(errors="backslashreplace")  # no print can fail on an odd character
    word = FIRST_WORD.get(argv[0] if argv else "", "metered_chat_policy: unknown")
    try:
        args = build_parser().parse_args(argv)
        return {"remind": cmd_remind, "admit": cmd_admit, "verify-pickup": cmd_verify}[args.cmd](args)
    except PolicyError as exc:
        print(f"{word} - {exc}")
        if word.startswith("ADMIT:"):
            print(CLOSES)
        return 2


if __name__ == "__main__":
    sys.exit(main())
