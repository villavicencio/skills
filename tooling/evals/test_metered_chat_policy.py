#!/usr/bin/env python3
"""Runs plugins/dv/scripts/metered_chat_policy.py on fixtures, never on a live chat or store.

The pilot fixtures (PILOT below) are made-up chat records on the OpenCode Go lane: one at the
assistant-turn threshold (100), one at the context-token threshold (150,000), one just below
both. They, the chat lists for admit, tuned configs, records and replies are written into a temp
directory. The script runs as a subprocess, as the skills run it (`python3 -I
metered_chat_policy.py ...`), except the record-write failure case, which runs its main() in
this process with the record file's write() made to fail.

Checked (each name below is printed with ok or FAIL):
  - the shipped config holds the pilot numbers (one lane: opencode / opencode-go, max_active 1,
    max_idle 1, reminders at 100 assistant turns or 150,000 context tokens)
  - remind: each pilot fixture that reaches a threshold gives REMINDER: due, the handoff at the
    next safe seam (or now, at a seam) and a pickup record written as a new file; both
    thresholds named when both are reached; below both, no seam: HANDOFF: not yet and no record
    written; below both at a seam: HANDOFF: allowed now with a record (a normal seam hands off
    earlier); the NOTE line that this chat keeps custody; a chat on no lane: HANDOFF: not
    needed; a null provider is unknown when its harness has a lane and not metered when it has
    none; an existing --record-out is refused and left unchanged; a record file this run created
    but couldn't finish writing is removed; malformed counts, a missing count, a missing chat or
    provider field and a --handoff with a newline are unknown; a tuned config moves the
    thresholds, and a second lane for another harness and provider works the same way
  - the pickup record is usable: its fields, its ack, and verify-pickup reporting CUSTODY:
    successor for a successor that quotes the ack with its own id, in a line naming that id and
    the record id
  - admit: an empty list admits; another active chat refuses (no); a handoff to a successor with
    the predecessor idle admits; a settled predecessor (a replayed handoff) refuses (no); a busy
    predecessor gives wait (exit 1), with an ALSO OVER line only when another limit would still
    break once it is idle; a second idle chat refuses; settled chats aren't counted; unknown
    state (an Orca state such as `waiting`, a missing state, a null state), a null provider on
    the lane's harness, a predecessor missing from the list or on another lane, a repeated chat
    id, a list that isn't a list and an unreadable list are unknown (exit 2); an option admit
    doesn't take (--caller-is-predecessor) is a usage error (unknown); a launch on no lane
    admits; every admit result, unknown and a usage error included, ends with the CLOSES:
    nothing line; the reasons dv:handoff quotes (settled predecessor, capacity, wait, missing
    predecessor, unknown state) are compared with the whole first line printed
  - verify-pickup: another successor's id, the predecessor as its own successor, the ack inside
    a longer line and no ack keep custody with the predecessor (exit 1); a record whose ack
    doesn't match, a record of another kind, a record with no saved handoff (null), an extra or
    missing key (top level, predecessor, counts), a negative count, a zero threshold, a custody
    other than "predecessor", a malformed or impossible created_at, a malformed record_id,
    version 1.0 or true, a missing reply and a successor id with a space are errors (exit 2),
    with custody still the predecessor's
  - config: a missing or extra key, max_active 0, a boolean count, a repeated lane name, a
    repeated harness and provider, version 2, 1.0 or true and no lanes are refused (unknown,
    exit 2)
  - nothing closes or moves a chat: the input files are unchanged after every subcommand, the
    script imports nothing that runs a process or opens a connection, and its source has no
    os.system, os.exec, os.kill, os.popen or os.spawn
  - parse errors give the documented first line and no traceback: malformed JSON (chat record,
    chat list, pickup record, config), an integer past Python's digit limit, a file that isn't
    UTF-8, JSON nested 100,000 deep (each input; CPython 3.12 raises RecursionError there), a
    RecursionError from the parser in process, a reply that isn't UTF-8, and a lone surrogate in
    a chat record, chat list, pickup record, --successor or --harness
  - usage: no subcommand and a missing argument exit 2 with a first line; --help exits 0

Stdlib only, no network.

    python3 tooling/evals/test_metered_chat_policy.py [path/to/metered_chat_policy.py]
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (
    REPO / "plugins" / "dv" / "scripts" / "metered_chat_policy.py")
CONFIG = SCRIPT.with_name("metered_chat_policy.json")
PILOT = {
    "pilot-turns-threshold.json": {"chat": "ses_pilot_turns", "harness": "opencode", "provider": "opencode-go",
                                   "assistant_turns": 100, "context_tokens": 98000},
    "pilot-context-threshold.json": {"chat": "ses_pilot_context", "harness": "opencode", "provider": "opencode-go",
                                     "assistant_turns": 41, "context_tokens": 150000},
    "pilot-below-thresholds.json": {"chat": "ses_pilot_below", "harness": "opencode", "provider": "opencode-go",
                                    "assistant_turns": 99, "context_tokens": 149999},
}
FIXTURES = Path()  # set in main() to the temp directory holding PILOT's files
CLOSES = "CLOSES: nothing (this check never closes, stops or moves a chat)"

failures: list = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  [{detail}]"))
    if not ok:
        failures.append(name)


def run(*args) -> tuple[int, list[str]]:
    p = subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)],
                       capture_output=True, text=True, timeout=30)
    return p.returncode, (p.stdout + p.stderr).splitlines()


def write(path: Path, obj) -> Path:
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding="utf-8")
    return path


def chat(cid, state, harness="opencode", provider="opencode-go"):
    return {"chat": cid, "harness": harness, "provider": provider, "state": state}


def lane(**over):
    base = {"name": "opencode-go", "harness": "opencode", "provider": "opencode-go",
            "max_active": 1, "max_idle": 1, "remind_assistant_turns": 100,
            "remind_context_tokens": 150000}
    base.update(over)
    return base


def test_shipped_config() -> None:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    check("shipped config holds the pilot numbers",
          cfg == {"version": 1, "lanes": [lane()]}, json.dumps(cfg))


def test_remind(tmp: Path) -> None:
    rec = tmp / "turns.json"
    code, out = run("remind", "--chat", FIXTURES / "pilot-turns-threshold.json",
                    "--record-out", rec, "--handoff", "msg_handoff_1")
    check("remind: turn threshold is due", code == 0 and out[0].startswith("REMINDER: due - 100 assistant turns reach 100"), out)
    check("remind: turn threshold hands off at the next safe seam", out[1:2] == ["HANDOFF: at the next safe seam"], out)
    check("remind: note line says this chat keeps custody",
          out[2:3] == ["NOTE: this chat keeps custody of its work until a person confirms the pickup; "
                       "nothing closes or moves it"], out)
    record = json.loads(rec.read_text(encoding="utf-8")) if rec.exists() else {}
    check("remind: pickup record written as a new file", rec.exists() and f"PICKUP RECORD: {rec}" in out, out)
    rid = record.get("record_id", "")
    check("pickup record: fields", record.get("kind") == "dv-metered-pickup-record"
          and record.get("version") == 1 and len(rid) == 32
          and record.get("lane") == "opencode-go" and record.get("handoff") == "msg_handoff_1"
          and record.get("predecessor") == {"chat": "ses_pilot_turns", "harness": "opencode", "provider": "opencode-go"}
          and record.get("counts") == {"assistant_turns": 100, "context_tokens": 98000}
          and record.get("thresholds") == {"assistant_turns": 100, "context_tokens": 150000}
          and record.get("custody") == "predecessor"
          and record.get("created_at", "").endswith("Z"), record)
    check("pickup record: ack", record.get("ack") == f"PICKUP {rid} FROM ses_pilot_turns", record)
    reply = write(tmp / "reply.txt", f"Picked up the handoff.\n{record.get('ack')} BY ses_successor\n")
    code, out = run("verify-pickup", "--record", rec, "--reply", reply, "--successor", "ses_successor")
    check("pickup record: verify-pickup reports CUSTODY: successor, naming it and the record",
          code == 0 and out[0].startswith(f"CUSTODY: successor - ses_successor acknowledged record {rid} "), out)

    rec2 = tmp / "context.json"
    code, out = run("remind", "--chat", FIXTURES / "pilot-context-threshold.json", "--seam", "--record-out", rec2)
    check("remind: context threshold is due, now at a seam",
          code == 0 and out[0].startswith("REMINDER: due - 150000 context tokens reach 150000")
          and out[1] == "HANDOFF: now (safe seam)" and rec2.exists(), out)

    both = write(tmp / "both.json", {"chat": "ses_b", "harness": "opencode", "provider": "opencode-go",
                                     "assistant_turns": 120, "context_tokens": 160000})
    code, out = run("remind", "--chat", both)
    check("remind: both thresholds named",
          code == 0 and "120 assistant turns reach 100; 160000 context tokens reach 150000" in out[0], out)

    rec3 = tmp / "below.json"
    code, out = run("remind", "--chat", FIXTURES / "pilot-below-thresholds.json", "--record-out", rec3)
    check("remind: below both, no seam: not yet, no record",
          code == 0 and out[0].startswith("REMINDER: none - 99 of 100 assistant turns, 149999 of 150000")
          and out[1:] == ["HANDOFF: not yet"] and not rec3.exists(), out)

    code, out = run("remind", "--chat", FIXTURES / "pilot-below-thresholds.json", "--seam", "--record-out", rec3)
    seam = json.loads(rec3.read_text(encoding="utf-8")) if rec3.exists() else {}
    check("remind: a normal seam hands off earlier",
          code == 0 and out[0].startswith("REMINDER: none")
          and out[1] == "HANDOFF: allowed now (safe seam before the thresholds)"
          and seam.get("reason") == "safe seam before the thresholds", out)

    other = write(tmp / "claude.json", {"chat": "ses_c", "harness": "claude", "provider": "anthropic",
                                        "assistant_turns": 500, "context_tokens": 900000})
    code, out = run("remind", "--chat", other)
    check("remind: no lane, not needed", code == 0 and out[1:] == ["HANDOFF: not needed"], out)

    for name, harness, want in (("lane", "opencode", 2), ("no lane", "claude", 0)):
        f = write(tmp / f"null-{harness}.json", {"chat": "ses_n", "harness": harness, "provider": None,
                                                  "assistant_turns": 1, "context_tokens": 1})
        code, out = run("remind", "--chat", f)
        first = "REMINDER: unknown" if want == 2 else "REMINDER: none"
        check(f"remind: null provider, harness with {name}", code == want and out[0].startswith(first), out)

    taken = write(tmp / "taken.json", "an earlier record\n")
    code, out = run("remind", "--chat", FIXTURES / "pilot-turns-threshold.json", "--record-out", taken)
    check("remind: existing record path refused and unchanged",
          code == 2 and out[0].startswith("REMINDER: unknown")
          and taken.read_text(encoding="utf-8") == "an earlier record\n", out)

    class FailingWrite:
        """A real file whose write() fails; closing and the with-block behave as usual."""

        def __init__(self, fh):
            self.fh = fh

        def write(self, _text):
            raise OSError(28, "No space left on device (simulated)")

        def close(self):
            self.fh.close()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.fh.close()
            return False

    def failing_open(path, mode="r", *a, **kw):
        fh = open(path, mode, *a, **kw)
        return FailingWrite(fh) if mode == "x" else fh

    spec = importlib.util.spec_from_file_location("metered_chat_policy", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclass needs its module registered
    spec.loader.exec_module(mod)
    mod.open = failing_open
    partial = tmp / "partial.json"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mod.main(["remind", "--chat", str(FIXTURES / "pilot-turns-threshold.json"),
                         "--record-out", str(partial)])
    out = buf.getvalue().splitlines()
    check("remind: a record that can't be written is removed",
          code == 2 and out[0].startswith("REMINDER: unknown - cannot write the pickup record")
          and not partial.exists(), out)

    bad_records = {
        "boolean turns": {"assistant_turns": True, "context_tokens": 1},
        "negative tokens": {"assistant_turns": 1, "context_tokens": -1},
        "missing tokens": {"assistant_turns": 1},
        "text turns": {"assistant_turns": "100", "context_tokens": 1},
        "real tokens": {"assistant_turns": 1, "context_tokens": 1.5},
        "missing provider": {"provider": "DROP", "assistant_turns": 1, "context_tokens": 1},
        "missing chat": {"chat": "DROP", "assistant_turns": 1, "context_tokens": 1},
    }
    for name, counts in bad_records.items():
        rec_obj = {"chat": "ses_x", "harness": "opencode", "provider": "opencode-go", **counts}
        rec_obj = {k: v for k, v in rec_obj.items() if v != "DROP"}
        f = write(tmp / "bad.json", rec_obj)
        code, out = run("remind", "--chat", f)
        check(f"remind: {name} is unknown", code == 2 and out[0].startswith("REMINDER: unknown"), out)
    code, out = run("remind", "--chat", FIXTURES / "pilot-turns-threshold.json", "--handoff", "a\nb")
    check("remind: --handoff with a newline is unknown", code == 2 and out[0].startswith("REMINDER: unknown"), out)

    tuned = write(tmp / "tuned.json", {"version": 1, "lanes": [
        lane(remind_assistant_turns=40),
        lane(name="codex-metered", harness="codex", provider="openai", remind_context_tokens=1000)]})
    code, out = run("remind", "--chat", FIXTURES / "pilot-context-threshold.json", "--config", tuned)
    check("remind: tuned config moves the turn threshold",
          code == 0 and "41 assistant turns reach 40" in out[0], out)
    codex = write(tmp / "codex.json", {"chat": "ses_k", "harness": "codex", "provider": "openai",
                                       "assistant_turns": 3, "context_tokens": 1000})
    code, out = run("remind", "--chat", codex, "--config", tuned)
    check("remind: a second lane for another harness and provider",
          code == 0 and out[0] == "REMINDER: due - 1000 context tokens reach 1000 (lane codex-metered)", out)


def admit(tmp: Path, chats, *extra, harness="opencode", provider="opencode-go"):
    f = chats if isinstance(chats, Path) else write(tmp / "chats.json", chats)
    code, out = run("admit", "--harness", harness, "--provider", provider, "--chats", f, *extra)
    return code, out


def test_admit(tmp: Path) -> None:
    def case(name, chats, want_code, want_first, *extra, exact=False, **kw):
        code, out = admit(tmp, chats, *extra, **kw)
        first_ok = bool(out) and (out[0] == want_first if exact else out[0].startswith(want_first))
        ok = code == want_code and first_ok and out[-1] == CLOSES
        check(f"admit: {name}", ok, out)
        return out

    case("empty list admits", [], 0, "ADMIT: yes - lane opencode-go: 1 active and 0 idle")
    case("another active chat refuses", [chat("ses_1", "active")], 1,
         "ADMIT: no - 2 active chats after the launch, max_active 1. "
         "A person decides which chat to settle or close, by hand", exact=True)
    case("successor with an idle predecessor admits", [chat("ses_p", "idle")], 0,
         "ADMIT: yes - lane opencode-go: 1 active and 1 idle", "--predecessor", "ses_p")
    out = case("busy predecessor waits", [chat("ses_p", "active")], 1,
               "ADMIT: wait - predecessor ses_p is active; launch after it goes idle. "
               "It keeps custody, and nothing interrupts it", "--predecessor", "ses_p", exact=True)
    check("admit: busy predecessor alone breaks no other limit",
          not any(line.startswith("ALSO OVER") for line in out), out)
    out = case("busy predecessor and another active chat", [chat("ses_p", "active"), chat("ses_2", "active")],
               1, "ADMIT: wait", "--predecessor", "ses_p")
    check("admit: wait names the other limit",
          "ALSO OVER: 2 active chats after the launch, max_active 1" in out, out)
    case("a second idle chat refuses", [chat("ses_p", "idle"), chat("ses_old", "idle")], 1,
         "ADMIT: no - 2 idle chats after the launch, max_idle 1. "
         "A person decides which chat to settle or close, by hand", "--predecessor", "ses_p", exact=True)
    case("settled predecessor refuses (a replayed handoff)", [chat("ses_p", "settled")], 1,
         "ADMIT: no - predecessor ses_p is settled: its work already passed to a successor, "
         "so this launch would take over nothing", "--predecessor", "ses_p", exact=True)
    case("settled chats are not counted", [chat("ses_p", "idle"), chat("ses_s1", "settled"), chat("ses_s2", "settled")],
         0, "ADMIT: yes", "--predecessor", "ses_p")
    case("other harnesses and providers are not counted",
         [chat("ses_c", "active", harness="claude", provider="anthropic"),
          chat("ses_z", "active", provider="opencode-zen"), chat("ses_q", "whatever", harness="codex", provider=None)],
         0, "ADMIT: yes")
    for name, state in (("an Orca state", "waiting"), ("a null state", None)):
        case(f"unknown state ({name})", [chat("ses_1", state)], 2,
             f"ADMIT: unknown - chat list entry 1 (ses_1) on lane opencode-go has state {state!r}, "
             "not one of active, idle, settled", exact=True)
    missing = chat("ses_1", "idle")
    del missing["state"]
    case("unknown state (missing)", [missing], 2, "ADMIT: unknown")
    case("null provider on the lane's harness", [chat("ses_1", "idle", provider=None)], 2, "ADMIT: unknown")
    case("predecessor missing from the list", [chat("ses_1", "idle")], 2,
         "ADMIT: unknown - predecessor ses_p is not a chat of lane opencode-go in the list",
         "--predecessor", "ses_p", exact=True)
    case("predecessor on another lane", [chat("ses_p", "idle", harness="claude", provider="anthropic")], 2,
         "ADMIT: unknown", "--predecessor", "ses_p")
    case("repeated chat id", [chat("ses_1", "idle"), chat("ses_1", "settled")], 2, "ADMIT: unknown")
    case("list that isn't a list", {"chats": []}, 2, "ADMIT: unknown")
    case("unreadable list", tmp / "absent.json", 2, "ADMIT: unknown")
    case("--caller-is-predecessor is not an option", [chat("ses_p", "active")], 2, "ADMIT: unknown",
         "--predecessor", "ses_p", "--caller-is-predecessor")
    case("launch on no lane admits", [chat("ses_1", "active"), chat("ses_2", "active")], 0,
         "ADMIT: yes - harness claude with provider anthropic is not on a metered lane",
         harness="claude", provider="anthropic")


def test_verify(tmp: Path) -> None:
    rec = tmp / "v-record.json"
    run("remind", "--chat", FIXTURES / "pilot-turns-threshold.json", "--handoff", "msg_handoff_2", "--record-out", rec)
    record = json.loads(rec.read_text(encoding="utf-8"))
    ack = record["ack"]

    def case(name, reply_text, successor, want_code, want_first, record_path=None):
        reply = write(tmp / "v-reply.txt", reply_text)
        code, out = run("verify-pickup", "--record", record_path or rec, "--reply", reply, "--successor", successor)
        check(f"verify-pickup: {name}", code == want_code and bool(out) and out[0].startswith(want_first), out)

    case("another successor's id", f"{ack} BY ses_other\n", "ses_successor", 1, "CUSTODY: predecessor")
    case("predecessor as its own successor", f"{ack} BY ses_pilot_turns\n", "ses_pilot_turns", 1, "CUSTODY: predecessor")
    case("ack inside a longer line", f"I saw {ack} BY ses_successor today\n", "ses_successor", 1, "CUSTODY: predecessor")
    case("no ack at all", "Picked up.\n", "ses_successor", 1, "CUSTODY: predecessor")
    bad = dict(record, ack=f"PICKUP {record['record_id']} FROM ses_someone_else")
    case("record ack mismatch", f"{ack} BY ses_successor\n", "ses_successor", 2, "CUSTODY: predecessor",
         write(tmp / "v-bad.json", bad))
    case("record of another kind", f"{ack} BY ses_successor\n", "ses_successor", 2, "CUSTODY: predecessor",
         write(tmp / "v-kind.json", dict(record, kind="something-else")))
    def changed(**over):
        r = json.loads(json.dumps(record))
        for key, value in over.items():
            if value == "DROP":
                del r[key]
            else:
                r[key] = value
        return write(tmp / "v-changed.json", r)

    line = f"{ack} BY ses_successor\n"
    pred_extra = dict(record["predecessor"], model="x")
    for name, over in (
        ("record with no saved handoff", {"handoff": None}),
        ("record with an extra key", {"note": "x"}),
        ("record missing its counts", {"counts": "DROP"}),
        ("record with a predecessor extra key", {"predecessor": pred_extra}),
        ("record with counts missing a key", {"counts": {"assistant_turns": 100}}),
        ("record with a negative count", {"counts": {"assistant_turns": -1, "context_tokens": 1}}),
        ("record with a zero threshold", {"thresholds": {"assistant_turns": 0, "context_tokens": 1}}),
        ("record with another custody", {"custody": "successor"}),
        ("record with a malformed created_at", {"created_at": "yesterday"}),
        ("record with a malformed record_id", {"record_id": "XYZ"}),
        ("record with version 1.0", {"version": 1.0}),
        ("record with version true", {"version": True}),
        ("record with an impossible created_at", {"created_at": "2030-99-99T99:99:99Z"}),
    ):
        case(name, line, "ses_successor", 2, "CUSTODY: predecessor", changed(**over))
    case("successor id with a space", f"{ack} BY ses successor\n", "ses successor", 2, "CUSTODY: predecessor")
    code, out = run("verify-pickup", "--record", rec, "--reply", tmp / "absent.txt", "--successor", "ses_successor")
    check("verify-pickup: missing reply", code == 2 and out[0].startswith("CUSTODY: predecessor"), out)


def test_config(tmp: Path) -> None:
    extra = lane()
    extra["notes"] = "x"
    missing = lane()
    del missing["max_idle"]
    configs = {
        "missing key": {"version": 1, "lanes": [missing]},
        "extra key": {"version": 1, "lanes": [extra]},
        "max_active 0": {"version": 1, "lanes": [lane(max_active=0)]},
        "boolean count": {"version": 1, "lanes": [lane(max_idle=True)]},
        "repeated lane name": {"version": 1, "lanes": [lane(), lane(provider="other")]},
        "repeated harness and provider": {"version": 1, "lanes": [lane(), lane(name="second")]},
        "version 2": {"version": 2, "lanes": [lane()]},
        "version 1.0": {"version": 1.0, "lanes": [lane()]},
        "version true": {"version": True, "lanes": [lane()]},
        "no lanes": {"version": 1, "lanes": []},
    }
    for name, cfg in configs.items():
        f = write(tmp / "cfg.json", cfg)
        code, out = run("remind", "--chat", FIXTURES / "pilot-below-thresholds.json", "--config", f)
        check(f"config: {name} refused", code == 2 and out[0].startswith("REMINDER: unknown"), out)


def test_nothing_moves(tmp: Path) -> None:
    chats = write(tmp / "n-chats.json", [chat("ses_p", "active"), chat("ses_2", "idle")])
    rec = tmp / "n-rec.json"
    run("remind", "--chat", FIXTURES / "pilot-turns-threshold.json", "--record-out", rec)
    reply = write(tmp / "n-reply.txt", "nothing\n")
    inputs = [chats, rec, reply, CONFIG, *sorted(FIXTURES.glob("*.json"))]
    before = [p.read_bytes() for p in inputs]
    admit(tmp, chats, "--predecessor", "ses_p")
    run("remind", "--chat", FIXTURES / "pilot-context-threshold.json")
    run("verify-pickup", "--record", rec, "--reply", reply, "--successor", "ses_s")
    check("nothing moves: input files unchanged", [p.read_bytes() for p in inputs] == before)
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    banned = {"subprocess", "socket", "urllib", "http", "shutil", "multiprocessing", "sqlite3"}
    check("nothing moves: no process, network or store module imported", not (imported & banned),
          sorted(imported & banned))
    source = SCRIPT.read_text(encoding="utf-8")
    check("nothing moves: no os.system, os.exec or os.kill",
          not any(s in source for s in ("os.system", "os.exec", "os.kill", "os.popen", "os.spawn")))


def run_raw(*args) -> tuple[int, list[str]]:
    """Like run(), but passes bytes arguments through as raw bytes (a non-UTF-8 argv)."""
    argv = [a if isinstance(a, bytes) else str(a) for a in args]
    p = subprocess.run([sys.executable, "-I", str(SCRIPT), *argv], capture_output=True, timeout=60)
    out = (p.stdout + p.stderr).decode("utf-8", "replace")
    return p.returncode, out.splitlines()


def test_parse_errors(tmp: Path) -> None:
    """Every parse error gives the documented first line, never a traceback."""
    def expect(name, code, out, want_code, want_first):
        ok = code == want_code and bool(out) and out[0].startswith(want_first) \
            and not any("Traceback" in line for line in out)
        check(f"parse errors: {name}", ok, out)

    deep_list = "[" * 100000 + "]" * 100000
    deep_obj = '{"a":' * 100000 + "1" + "}" * 100000
    huge_int = '{"chat": "ses_h", "harness": "opencode", "provider": "opencode-go", ' \
               '"assistant_turns": ' + "9" * 5000 + ', "context_tokens": 1}'
    record = tmp / "pe-record.json"
    run("remind", "--chat", FIXTURES / "pilot-turns-threshold.json", "--handoff", "msg_pe", "--record-out", record)
    ack = json.loads(record.read_text(encoding="utf-8"))["ack"]
    reply = write(tmp / "pe-reply.txt", f"{ack} BY ses_successor\n")

    # read_json, ValueError: malformed JSON and an integer past Python's digit limit.
    for name, text in (("malformed JSON", "{not json"), ("integer past the digit limit", huge_int)):
        f = write(tmp / "pe-value.json", text)
        code, out = run("remind", "--chat", f)
        expect(f"chat record, {name}", code, out, 2, "REMINDER: unknown - cannot read the chat record as JSON")
    f = write(tmp / "pe-value.json", "{not json")
    code, out = run("admit", "--harness", "opencode", "--provider", "opencode-go", "--chats", f)
    expect("chat list, malformed JSON", code, out, 2, "ADMIT: unknown - cannot read the chat list as JSON")
    code, out = run("verify-pickup", "--record", f, "--reply", reply, "--successor", "ses_successor")
    expect("pickup record, malformed JSON", code, out, 2, "CUSTODY: predecessor - cannot read the pickup record")
    code, out = run("remind", "--chat", FIXTURES / "pilot-below-thresholds.json", "--config", f)
    expect("config, malformed JSON", code, out, 2, "REMINDER: unknown - cannot read the config as JSON")

    # read_json, UnicodeDecodeError: bytes that aren't UTF-8.
    bad = tmp / "pe-bytes.json"
    bad.write_bytes(b'{"chat": "\xff"}')
    code, out = run("remind", "--chat", bad)
    expect("chat record, not UTF-8", code, out, 2, "REMINDER: unknown - cannot read the chat record as JSON")

    # read_json, RecursionError (or a shape error, where the parser copes with the depth).
    for name, args, first in (
        ("chat record", ("remind", "--chat", write(tmp / "pe-deep1.json", deep_obj)), "REMINDER: unknown"),
        ("chat list", ("admit", "--harness", "opencode", "--provider", "opencode-go", "--chats",
                       write(tmp / "pe-deep2.json", deep_list)), "ADMIT: unknown"),
        ("pickup record", ("verify-pickup", "--record", write(tmp / "pe-deep3.json", deep_obj), "--reply", reply,
                           "--successor", "ses_successor"), "CUSTODY: predecessor"),
        ("config", ("remind", "--chat", FIXTURES / "pilot-below-thresholds.json", "--config",
                    write(tmp / "pe-deep4.json", deep_obj)), "REMINDER: unknown"),
    ):
        code, out = run(*args)
        expect(f"{name}, nested 100,000 deep", code, out, 2, first)

    class DeepJson:
        """Stands in for the json module: load() fails as CPython 3.12 does on deep nesting."""
        def __init__(self, real):
            self.real = real

        def load(self, _fh):
            raise RecursionError("maximum recursion depth exceeded while decoding a JSON array")

        def __getattr__(self, name):
            return getattr(self.real, name)

    spec = importlib.util.spec_from_file_location("metered_chat_policy_pe", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    mod.json = DeepJson(json)
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            code = mod.main(["remind", "--chat", str(FIXTURES / "pilot-turns-threshold.json")])
        out = buf.getvalue().splitlines()
    except Exception as exc:  # an escaped error is the failure this case looks for
        code, out = None, [f"Traceback: {type(exc).__name__}: {exc}"]
    expect("RecursionError from the parser is unknown", code, out, 2,
           "REMINDER: unknown - cannot read the config as JSON: RecursionError")

    # The reply file, UnicodeDecodeError.
    bad_reply = tmp / "pe-reply-bytes.txt"
    bad_reply.write_bytes(b"\xff\xfe not UTF-8\n")
    code, out = run("verify-pickup", "--record", record, "--reply", bad_reply, "--successor", "ses_successor")
    expect("reply, not UTF-8", code, out, 2, "CUSTODY: predecessor - cannot read the reply")

    # Identifiers that can't be printed as UTF-8: a lone surrogate from JSON or from a non-UTF-8 argv.
    sur = write(tmp / "pe-sur.json", '{"chat": "\\ud800", "harness": "opencode", "provider": "opencode-go", '
                                     '"assistant_turns": 1, "context_tokens": 1}')
    code, out = run("remind", "--chat", sur)
    expect("chat record id with a lone surrogate", code, out, 2, "REMINDER: unknown - chat record chat must be UTF-8")
    sur_list = write(tmp / "pe-sur-list.json", '[{"chat": "\\ud800", "harness": "opencode", '
                                               '"provider": "opencode-go", "state": "bogus"}]')
    code, out = run("admit", "--harness", "opencode", "--provider", "opencode-go", "--chats", sur_list)
    expect("chat list id with a lone surrogate", code, out, 2, "ADMIT: unknown - chat list entry 1 chat must be UTF-8")
    rec = json.loads(record.read_text(encoding="utf-8"))
    sur_rec = tmp / "pe-sur-record.json"
    sur_rec.write_text(json.dumps(dict(rec, predecessor=dict(rec["predecessor"], chat="\ud800"))), encoding="utf-8")
    code, out = run("verify-pickup", "--record", sur_rec, "--reply", reply, "--successor", "ses_successor")
    expect("pickup record id with a lone surrogate", code, out, 2, "CUSTODY: predecessor - the pickup record's predecessor chat must be UTF-8")
    code, out = run_raw("verify-pickup", "--record", record, "--reply", reply, "--successor", b"\xff")
    expect("--successor that isn't UTF-8", code, out, 2, "CUSTODY: predecessor - --successor must be UTF-8")
    code, out = run_raw("admit", "--harness", b"\xff", "--provider", "opencode-go", "--chats", sur_list)
    expect("--harness that isn't UTF-8", code, out, 2, "ADMIT: unknown - --harness must be UTF-8")


def test_usage() -> None:
    code, out = run()
    check("usage: no subcommand", code == 2 and bool(out) and out[0].startswith("metered_chat_policy: unknown"), out)
    code, out = run("admit", "--harness")
    check("usage: missing argument", code == 2 and out[0].startswith("ADMIT: unknown") and out[-1] == CLOSES, out)
    code, out = run("verify-pickup")
    check("usage: verify-pickup without arguments", code == 2 and out[0].startswith("CUSTODY: predecessor"), out)
    code, out = run("--help")
    check("usage: --help exits 0", code == 0, out)


def main() -> int:
    global FIXTURES
    test_shipped_config()
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        FIXTURES = tmp / "pilot"
        FIXTURES.mkdir()
        for name, record in PILOT.items():
            write(FIXTURES / name, record)
        test_remind(tmp)
        test_admit(tmp)
        test_verify(tmp)
        test_config(tmp)
        test_nothing_moves(tmp)
        test_parse_errors(tmp)
    test_usage()
    if failures:
        print(f"\n{len(failures)} FAILED: {', '.join(failures)}")
        return 1
    print("\nall passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
