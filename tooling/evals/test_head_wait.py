#!/usr/bin/env python3
"""Runs dv:director-mode's head_wait.py against a fake `orca`, never the real one.

The fake keeps a bot's items, their links and events, automations, sessions and sent messages in
a JSON file under a lock, and answers with Orca's JSON envelopes (shapes read from Orca 1.4.277:
`bot item show|list|link|comment|set`, `automations create|edit|show`, `orchestration
send|request-show`, `agent show`). A link is added only if the item lacks it, under the lock, and
a second caller gets `unchanged`, as Orca does; events come 50 to a page. Faults make a chosen
call fail, answer something that isn't Orca's JSON, land and then error, hide a link's event from
one read (Orca's show reads the events before the item), or pause until the test releases it.

Two ways in:
  - in-process: the script's `_exec` is replaced, so its envelope parsing runs on the fake's
    bytes, a timeout can be raised, and its clock, pauses and budget can be changed;
  - subprocess: `python3 -I head_wait.py ...` with the fake first on PATH, for argv lists, the
    inert text round trip and runs that overlap in time (a paused run can also be killed).

Checked (each name below is printed with ok or FAIL):
  marker outcomes for reserve and claim (event id, unchanged, item_closed, the cap message, each
  refused code, items_unavailable, an unknown code, empty, non-JSON, a non-zero exit with no
  envelope, ok with a non-zero exit, a timeout, orca missing); claim refused with no W<k> marker;
  arm: ARMED, TAKEN with nothing else written, k from both marker kinds, BLOCKED cases, values
  refused before any call (the deadline gap and the owner's session among them), create
  verification mismatches closing unarmed with the claim before the UNARMED line, the Waiting
  write refused or overtaken or after a change or too close, an unreadable Waiting result read
  back, and one whose read-back fails too (ARM UNCLEAR, landed or not, with the wake's own check
  and close after it, its wake counted as the wait's, and a carry's Carried line), UNCHECKED,
  SPENT and UNREADABLE; the successor gate (a closed marker alone never lets W<k+1> arm; a
  paused winner blocks it until its closing record lands); close: one claim winner among
  concurrent closes, one send, the send only inside the winning run after its Re-send line
  and a fresh read, every reason the fresh check stops a send (the snooze rule, an earlier unclear
  send under the same key here or along the carry), an unclear send recorded with request-show run
  once, the winner's time window; notice rules; retire RETIRED, GONE, UNVERIFIED, and REFUSED
  for a wake no line of the wait names; close-unarmed --wake-id only for the wait's own wake;
  reconcile note, the 15-minute rule, --final unarmed, DUPLICATE and UNCHECKED; close-unarmed's
  second read;
  rewake's outcomes, each rewake hold with no create call, two rewakes that each read seven
  claims of which exactly one creates, and an uncertain create counting against the limit; the
  first read's tries and the spent budget; items past one page of events;
  a read missing a marker's event, once and three times; FULL with the Wait blocked line,
  carrying to a fresh item; restart is read-only and lists each finding, done and canceled items
  included, and an item list cut at its page limit is INCOMPLETE; argv lists only, every value
  checked before the first call, and free text reaching Orca byte for byte without running; a
  cleanup failure after a send; a merge handoff's wait (a PR key, VIL-1219): a missed
  acknowledgement re-sent once to the record's Merger, no second re-send under that key (on the
  item or along a carry) while a new reviewed head's key gets its own one, another Merger at the
  same reviewed head held and never re-sent to (with or without an earlier re-send), the re-send
  stopped unless `gh pr view` reads the PR OPEN at the key's commit (a changed head, merged,
  closed or unreadable: not settled, no send), a Merger or Manager with no Orca address arming a
  timed recheck (`none`, only under a PR key) that never sends, a queued re-send's
  `recipient_delivery_held` warning recorded, a hold closing not settled with the next wait armed,
  either session closed stopping the send, two overlapping wakes sending once, no merge in the
  script and gh only as one read-only `pr view`, and the handoff's lines named alike in
  dv:director-mode and dv:manager-mode; under a PR key, an owner address that isn't exactly
  `orca_session_id:<owner session>` (a ListAgents name, a `from` address, a bare id) refused at
  arm and held at the re-send, each with zero sends, a question key's alias owner still arming,
  and no fallback to a ListAgents name or `from` address left in either skill for a record whose
  Merger reads `unknown`; and (Q3 round 3, a sentence check over prose) every dv:manager-mode
  sentence that sends a merge handoff again naming the repeat send or `orca_session_id:` and no
  SendMessage, `from` address, uds socket or ListAgents name outside a never or no, the exact
  repeat command in step 4, and dv:director-mode taking that mail's type and subject as a
  handoff; and (VIL-1555) the Head's copy of the record sent as `--chat new --type handoff`, since
  Orca refuses `--chat new` to a bot with `merge_ready`, its body naming the one thing he takes
  over and that the record's Merger keeps the merge, in dv:manager-mode step 3 and named alike in
  dv:director-mode. The fake gh answers `pr view` from the fake's state.

Stdlib only, no network.

    python3 tooling/evals/test_head_wait.py [path/to/head_wait.py]
"""

from __future__ import annotations

import ast
import contextlib
import fcntl
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "scripts" / "head_wait.py"
BOT_NAME, BOT_ID = "Head of Skills", "d2a3a17d-217b-4549-be5e-3d7a5d0cfdc4"
CHAT = "2269cda5-b698-4d56-bae1-44a588c295cf"
OWNER_S, WAIT_S = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
OWNER_ADDR = f"orca_session_id:{OWNER_S}"
KEY = f"VIL-1218/{WAIT_S}/Q3"

failures: list = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name + (f"\n     {detail}" if detail else ""))


# ------------------------------------------------------------------------------ the fake


def iso_ms(t: float) -> int:
    return int(t * 1000)


class FakeOrca:
    """Orca's item, automation, mail and agent calls over a JSON state file."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.state_path = root / "state.json"
        self.log_path = root / "log.jsonl"
        self.lock_path = root / "state.lock"

    # -- state

    def init(self, items: dict | None = None) -> None:
        state = {"items": {}, "events": [], "next_event": 100, "automations": {},
                 "sessions": {OWNER_S: True, WAIT_S: True}, "messages": [], "faults": [],
                 "requests": {}}
        self.save(state)
        for n, spec in (items or {}).items():
            self.add_item(n, **spec)

    def load(self) -> dict:
        return json.loads(self.state_path.read_text())

    def save(self, state: dict) -> None:
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state))
        os.replace(tmp, self.state_path)

    @contextlib.contextmanager
    def locked(self):
        with open(self.lock_path, "a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                state = self.load()
                yield state
                self.save(state)
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def add_item(self, n: int, status: str = "in_progress", links: int = 0, bot: str = BOT_ID,
                 name: str = BOT_NAME) -> None:
        with self.locked() as st:
            st["items"][str(n)] = {"number": n, "status": status, "wait": None,
                                   "snoozedUntil": None, "owner": {"botId": bot, "name": name},
                                   "links": [{"kind": "file", "ref": f"/tmp/dummy-{n}-{i}"}
                                             for i in range(links)], "version": 1}

    def event(self, st: dict, n: int, kind: str, data: dict, actor_bot: str = BOT_ID,
              chat: str = CHAT, at: float | None = None) -> str:
        st["next_event"] += 1
        eid = f"e{st['next_event']}"
        st["events"].append({"id": eid, "item": n, "kind": kind,
                             "actor": {"kind": "bot", "botId": actor_bot, "chatId": chat},
                             "data": data, "at": iso_ms(at if at is not None else time.time())})
        st["items"][str(n)]["version"] += 1
        return eid

    def fixture_link(self, n: int, ref: str, actor_bot: str = BOT_ID, at: float | None = None):
        with self.locked() as st:
            st["items"][str(n)]["links"].append({"kind": "file", "ref": ref})
            return self.event(st, n, "linked", {"links": ["file:" + ref]}, actor_bot, at=at)

    def fixture_comment(self, n: int, text: str, person: bool = False,
                        actor_bot: str = BOT_ID) -> str:
        with self.locked() as st:
            eid = self.event(st, n, "commented", {"text": text}, actor_bot)
            if person:  # the item's owner, a person, writing in the app
                st["events"][-1]["actor"] = {"kind": "owner"}
            return eid

    def fixture_status(self, n: int, status: str) -> None:
        with self.locked() as st:
            item = st["items"][str(n)]
            self.event(st, n, "status", {"from": item["status"], "to": status})
            item["status"] = status
            if status != "waiting":
                item["wait"] = None

    def set_fields(self, n: int, **fields) -> None:
        with self.locked() as st:
            st["items"][str(n)].update(fields)

    def fault(self, match: list, mode: str, times: int = 1, **extra) -> None:
        with self.locked() as st:
            st["faults"].append({"match": match, "mode": mode, "times": times, **extra})

    def log(self) -> list:
        if not self.log_path.exists():
            return []
        return [json.loads(l) for l in self.log_path.read_text().splitlines() if l.strip()]

    def comments(self, n: int) -> list:
        return [e for e in self.load()["events"] if e["item"] == n and e["kind"] == "commented"]

    def item(self, n: int) -> dict:
        return self.load()["items"][str(n)]

    def refs(self, n: int) -> list:
        return [l["ref"] for l in self.item(n)["links"]]

    # -- calls

    def gh(self, argv: list) -> tuple:
        """gh, argv without the leading gh: only `pr view <N> --repo=<owner/repo> --json
        state,headRefOid`, answered from state["prs"]["<owner/repo>#<N>"]. Logged apart from
        orca's calls."""
        with self.locked() as st:
            with open(self.root / "gh-log.jsonl", "a") as fh:
                fh.write(json.dumps(argv) + "\n")
            if st.get("gh_fail"):
                return 1, b""
            if (len(argv) != 6 or argv[:2] != ["pr", "view"] or not argv[3].startswith("--repo=")
                    or argv[4:] != ["--json", "state,headRefOid"]):
                return 99, f"fake gh: unknown command {argv}".encode()
            pr = st.get("prs", {}).get(f"{argv[3][len('--repo='):]}#{argv[2]}")
            if pr is None:
                return 1, b""
            return 0, json.dumps(pr).encode()

    def gh_log(self) -> list:
        path = self.root / "gh-log.jsonl"
        if not path.exists():
            return []
        return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]

    def exec(self, argv: list) -> tuple:
        """argv without the leading orca. Returns (exit code, stdout bytes)."""
        if argv[:2] == ["pr", "view"]:  # in-process runs send gh here too (Case.inproc)
            return self.gh(argv)
        fault = self.take_fault(argv)
        if fault and fault["mode"] == "pause":
            flag = Path(fault["flag"])
            (flag.parent / (flag.name + f".waiting.{os.getpid()}.{threading.get_ident()}")) \
                .write_text("")
            deadline = time.time() + 30
            while not flag.exists() and time.time() < deadline:
                time.sleep(0.05)
            fault = None
        if fault and fault["mode"] == "timeout":
            raise subprocess.TimeoutExpired(["orca"] + argv, 60)
        with self.locked() as st:
            with open(self.log_path, "a") as fh:
                fh.write(json.dumps(argv) + "\n")
            if fault:
                mode = fault["mode"]
                if mode == "garbage":
                    return 0, b"not json at all"
                if mode == "empty":
                    return 0, b""
                if mode == "exit1":
                    return 1, b""
                if mode == "ok-exit1":
                    return 1, json.dumps({"ok": True, "result": {"eventId": "e1"}}).encode()
                if mode == "ok-noevent":
                    return 0, json.dumps({"ok": True, "result": {"item": {}}}).encode()
                if mode == "nocode":
                    return 1, json.dumps({"ok": False, "error": {"message": "x"}}).encode()
                if mode == "error":
                    return 1, self.err(fault["code"], fault.get("message", "stubbed"),
                                       fault.get("data"))
                if mode == "after-error":
                    code, out = self.dispatch(st, argv, fault)
                    return 1, self.err(fault["code"], fault.get("message", "after the write"))
            return self.dispatch(st, argv, fault)

    def take_fault(self, argv: list) -> dict | None:
        with self.locked() as st:
            for f in st["faults"]:
                if f["times"] <= 0 or argv[:len(f["match"])] != f["match"]:
                    continue
                if f.get("ref") and f["ref"] not in argv:
                    continue
                if f.get("skip", 0) > 0:
                    f["skip"] -= 1
                    continue
                if f.get("text_prefix"):
                    path = argv[argv.index("--text-file") + 1] if "--text-file" in argv else None
                    if not path or not Path(path).read_text().startswith(f["text_prefix"]):
                        continue
                f["times"] -= 1
                return dict(f)
        return None

    @staticmethod
    def ok(result: dict) -> bytes:
        return json.dumps({"id": str(uuid.uuid4()), "ok": True, "result": result,
                           "_meta": {"runtimeId": "fake"}}, indent=2).encode()

    @staticmethod
    def err(code: str, message: str, data: dict | None = None) -> bytes:
        error = {"code": code, "message": message}
        if data:
            error["data"] = data
        return json.dumps({"id": str(uuid.uuid4()), "ok": False, "error": error,
                           "_meta": {"runtimeId": "fake"}}, indent=2).encode()

    @staticmethod
    def flag(argv: list, name: str) -> str | None:
        return argv[argv.index(name) + 1] if name in argv else None

    def view(self, st: dict, n: int) -> dict:
        return dict(st["items"][str(n)])

    def dispatch(self, st: dict, argv: list, fault: dict | None) -> tuple:
        f = lambda name: self.flag(argv, name)
        head = argv[:3]
        if head == ["bot", "item", "show"]:
            n = f("--id")
            if n not in st["items"]:
                return 1, self.err("not_found", f"No item {n} on this computer.")
            after = f("--after")
            low = int(after[1:]) if after else 0
            evs = [e for e in st["events"] if e["item"] == int(n) and int(e["id"][1:]) > low]
            if fault and fault["mode"] == "hide-link":  # Orca reads events before the item
                evs = [e for e in evs if not (e["kind"] == "linked"
                                              and "file:" + fault["hide"] in e["data"]["links"])]
            if fault and fault["mode"] == "hide-comment":
                evs = [e for e in evs if not (e["kind"] == "commented"
                                              and e["data"]["text"].startswith(fault["hide"]))]
            page = [{k: v for k, v in e.items() if k != "item"} for e in evs[:50]]
            result = {"item": self.view(st, int(n)), "events": page}
            if len(evs) > 50:
                result["nextCursor"] = page[-1]["id"]
            return 0, self.ok(result)
        if head == ["bot", "item", "list"]:
            wanted = [s.replace("-", "_") for s in (f("--status") or "").split(",")]
            items = [self.view(st, int(k)) for k in st["items"]
                     if st["items"][k]["status"] in wanted]
            result = {"botId": BOT_ID, "botName": BOT_NAME, "items": items, "counts": {}}
            size = st.get("list_page")  # set by a test: pages of this many, newest number first
            if size:
                items.sort(key=lambda i: -i["number"])
                if f("--cursor"):
                    items = [i for i in items if i["number"] < int(f("--cursor").split(":")[1])]
                result["items"] = items[:size]
                if len(items) > size:
                    result["nextCursor"] = f"1:{items[size - 1]['number']}"
            return 0, self.ok(result)
        if head[:3] in (["bot", "item", "link"], ["bot", "item", "comment"],
                        ["bot", "item", "set"]):
            n = f("--id")
            if n not in st["items"]:
                return 1, self.err("not_found", f"No item {n} on this computer.")
            item = st["items"][n]
            closed = item["status"] in ("done", "canceled")
            if head[2] == "link":
                if closed:
                    return 1, self.err("item_closed", f"Item {n} is {item['status']}.")
                ref = f("--ref")
                if any(l["ref"] == ref for l in item["links"]):
                    return 0, self.ok({"item": self.view(st, int(n)), "eventId": None,
                                       "unchanged": True})
                if len(item["links"]) >= 50:
                    return 1, self.err("invalid_argument", "An item takes up to 50 links.")
                item["links"].append({"kind": "file", "ref": ref})
                eid = self.event(st, int(n), "linked", {"links": ["file:" + ref]})
                return 0, self.ok({"item": self.view(st, int(n)), "eventId": eid})
            if head[2] == "comment":
                text = Path(f("--text-file")).read_text(encoding="utf-8")
                if len(text) > 8000:
                    return 1, self.err("invalid_argument", "text is too long")
                eid = self.event(st, int(n), "commented", {"text": text})
                return 0, self.ok({"item": self.view(st, int(n)), "eventId": eid})
            # set
            status = f("--status")
            if status == "waiting" and item["status"] == "needs_you":
                return 1, self.err("invalid_argument", f"Item {n} waits on your owner's answer. "
                                   "It stays Needs you; put the wait in a comment.")
            if closed:
                return 1, self.err("item_closed", f"Item {n} is {item['status']}.")
            note = Path(f("--note-file")).read_text().strip()
            comment = Path(f("--comment-file")).read_text() if f("--comment-file") else None
            eid = None
            if comment:
                eid = self.event(st, int(n), "commented", {"text": comment})
            sid = self.event(st, int(n), "status", {"from": item["status"], "to": "waiting",
                                                    "note": note})
            item["status"] = "waiting"
            item["wait"] = {"text": note, "at": iso_ms(time.time()) + int(sid[1:])}
            return 0, self.ok({"item": self.view(st, int(n)), "eventId": sid})
        if argv[:2] == ["automations", "create"]:
            bot = f("--bot")
            if bot != BOT_NAME:
                return 1, self.err("invalid_argument", f"No bot named {bot}.")
            by = f("--by")
            import datetime as _dt
            by_ms = int(_dt.datetime.fromisoformat(by).timestamp() * 1000)
            if by_ms <= iso_ms(time.time()):
                return 1, self.err("invalid_argument", "--by must be a time in the future")
            aid = str(uuid.uuid4())
            auto = {"id": aid, "name": f("--name"), "prompt": f("--prompt"), "enabled": True,
                    "once": {"by": by_ms}, "bot": {"botId": BOT_ID, "runsIn": "chat"},
                    "on": None, "nextRunAt": None}
            if fault and fault["mode"] == "mutate":
                for k, v in fault["fields"].items():
                    auto[k] = v
            st["automations"][aid] = auto
            return 0, self.ok({"automation": auto})
        if argv[:2] in (["automations", "edit"], ["automations", "show"]):
            aid = f("--id")
            if aid not in st["automations"]:
                return 1, self.err("runtime_error", "Automation not found.")
            if argv[1] == "edit" and "--disabled" in argv and not (fault and
                                                                    fault["mode"] == "noop"):
                st["automations"][aid]["enabled"] = False
            return 0, self.ok({"automation": st["automations"][aid], "owner": None})
        if argv[:2] == ["orchestration", "send"]:
            body = Path(f("--body-file")).read_text(encoding="utf-8")
            msg = "msg_" + uuid.uuid4().hex[:12]
            st["messages"].append({"id": msg, "to": f("--to"), "subject": f("--subject"),
                                   "type": f("--type"), "body": body})
            result = {"messageId": msg}
            if st.get("send_warnings"):  # Orca 1.4.277 appends a held delivery to `warnings`
                result["warnings"] = st["send_warnings"]
            return 0, json.dumps({"ok": True, "result": result}).encode()
        if argv[:2] == ["orchestration", "request-show"]:
            return 0, self.ok({"state": "absent"})
        if argv[:2] == ["agent", "show"]:
            sid = argv[2].split(":", 1)[-1]
            if not st["sessions"].get(sid):
                return 1, self.err("agent_unknown", f"No agent {argv[2]} on this Orca.")
            return 0, self.ok({"orcaSessionId": sid, "places": [{"state": "done"}]})
        return 99, f"fake orca: unknown command {argv}".encode()


FAKE_MAIN = r'''#!/usr/bin/env python3
import os, sys
sys.path.insert(0, os.environ["FAKE_ORCA_DIR"])
from test_head_wait import FakeOrca
from pathlib import Path
code, out = FakeOrca(Path(os.environ["FAKE_ORCA_ROOT"])).exec(sys.argv[1:])
sys.stdout.write(out.decode())
sys.exit(code)
'''
FAKE_GH = FAKE_MAIN.replace(".exec(sys.argv[1:])", ".gh(sys.argv[1:])")


# ------------------------------------------------------------------------------ harness


def load_module():
    spec = importlib.util.spec_from_file_location("head_wait_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


HW = None  # the script as a module, loaded by main() (the fake imports this file too)


class Case:
    """A temp root with the fake, a scratch dir for the Head's files and a bin/ with orca."""

    def __init__(self, items: dict | None = None) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="hw-test-"))
        self.files = self.root / "scratch"
        self.files.mkdir()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        orca = self.bin / "orca"
        orca.write_text(FAKE_MAIN)
        orca.chmod(0o755)
        gh = self.bin / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.fake = FakeOrca(self.root)
        self.fake.init(items)

    def close(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def env(self) -> dict:
        env = dict(os.environ)
        env["PATH"] = f"{self.bin}{os.pathsep}{env.get('PATH', '')}"
        env["FAKE_ORCA_DIR"] = str(Path(__file__).resolve().parent)
        env["FAKE_ORCA_ROOT"] = str(self.root)
        return env

    def run(self, *args: str) -> tuple:
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True,
                           text=True, env=self.env(), timeout=120)
        return p.returncode, p.stdout.strip(), p.stderr

    def popen(self, *args: str) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, "-I", str(SCRIPT), *args], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env=self.env())

    @contextlib.contextmanager
    def inproc(self):
        """Run the script's functions here, with _exec answered by the fake."""
        saved = HW._exec
        HW._exec = lambda argv, timeout: self.fake.exec(argv[1:])
        try:
            yield HW
        finally:
            HW._exec = saved

    def write(self, n: int, k: int, part: str, text: str) -> str:
        path = self.files / f"item-{n}-W{k}-{part}.txt"
        path.write_bytes(text.encode("utf-8"))
        return str(path)

    def arm_args(self, n: int, k: int, target_s: float = 900, deadline_s: float = 1800,
                 record: str | None = None, **over) -> list:
        import datetime as _dt
        def stamp(sec):
            t = _dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(seconds=sec)
            t = t.replace(second=0, microsecond=0) + _dt.timedelta(minutes=1)
            return t.strftime("%Y-%m-%dT%H:%M:00+00:00")
        values = {"item": str(n), "wait": f"W{k}", "target": stamp(target_s),
                  "deadline": stamp(deadline_s), "owner": OWNER_ADDR, "owner-session": OWNER_S,
                  "waiting-session": WAIT_S, "ticket": "VIL-1218", "key": KEY,
                  "record-file": record or self.write(n, k, "record", "Waits on: the answer.\n")}
        values.update(over)
        out = ["arm"]
        for k_, v in values.items():
            if v is not None:
                out += [f"--{k_}", v]
        return out

    def arm(self, n: int, k: int, **over) -> tuple:
        return self.run(*self.arm_args(n, k, **over))

    def close_wait(self, n: int, k: int, case: str = "settled", trigger: str = "wake",
                   text: str | None = None, body: str | None = None, *extra: str) -> list:
        args = ["close", "--item", str(n), "--wait", f"W{k}", "--trigger", trigger, "--case",
                case, "--text-file", self.write(n, k, "disposition", text or (
                    "Evidence: the owner answered under the key; the session resumed.\n"
                    "Blocker: none\nNext check: none: settled\n"))]
        if body is not None:
            args += ["--body-file", self.write(n, k, "body", body)]
        return args + list(extra)


def calls(log: list, *prefix: str) -> list:
    return [c for c in log if c[:len(prefix)] == list(prefix)]


def paused_arm(c: Case, n: int, k: int, **over) -> tuple:
    """An arm stopped at its fresh read, after the reservation, the record and the wake."""
    flag = c.root / f"go-arm-{n}-{k}"
    c.fake.fault(["bot", "item", "show"], "pause", skip=1, flag=str(flag))
    x = c.popen(*c.arm_args(n, k, **over))
    return x, flag, wait_for_waiters(flag, 1)


def cut_arm(c: Case, n: int, k: int) -> bool:
    """An arm killed before its Waiting write: W<k>, a record and a wake, no Armed line."""
    x, flag, paused = paused_arm(c, n, k)
    x.kill()
    x.communicate(timeout=30)
    flag.write_text("")  # the fake's own process finishes its read and exits
    return paused


def in_main(hw, argv: list) -> tuple:
    """Run main() in-process; returns (exit code, stdout)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = hw.main(argv)
    return code, buf.getvalue().strip()


def record_line(n: int, k: int, target: str = "2099-01-01T00:00:00+00:00",
                deadline: str = "2099-01-01T01:00:00+00:00") -> str:
    return (f"Wait record, item {n} W{k}. Owner: {OWNER_ADDR} (session {OWNER_S}). Waiting work: "
            f"session {WAIT_S}. Ticket: VIL-1218. Key: {KEY}. Wake target: {target}. Deadline: "
            f"{deadline} (later). Item at arm: in_progress, wait none.\nWaits on: the answer.\n")


def wait_for_waiters(flag: Path, count: int, timeout: float = 20) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if len(list(flag.parent.glob(flag.name + ".waiting.*"))) >= count:
            return True
        time.sleep(0.05)
    return False


# ------------------------------------------------------------------------------ tests


def test_static() -> None:
    src = SCRIPT.read_text()
    tree = ast.parse(src)
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = ast.unparse(node.func) if hasattr(ast, "unparse") else ""
            if fn in ("os.system", "os.popen", "subprocess.Popen", "subprocess.call",
                      "subprocess.check_output", "subprocess.check_call", "eval", "exec"):
                bad.append(fn)
            if fn == "subprocess.run":
                if any(kw.arg == "shell" for kw in node.keywords):
                    bad.append("subprocess.run(shell=...)")
                if node.args and isinstance(node.args[0], (ast.Constant, ast.JoinedStr)):
                    bad.append("subprocess.run(str)")
    check("static: no shell, os.system, popen or eval; subprocess.run takes a list",
          not bad and src.count("subprocess.run(") == 1, str(bad))
    sends = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and n.value == "send"]
    check("static: one orchestration send call site, inside send_once",
          len(sends) == 1 and src.count("send_once(") == 2, str(len(sends)))
    plugin = json.loads((REPO_ROOT / "plugins/dv/.claude-plugin/plugin.json").read_text())
    check("version: the script's VERSION matches plugin.json", HW.VERSION == plugin["version"],
          f"{HW.VERSION} vs {plugin['version']}")


def test_outcomes() -> None:
    """reserve and claim map each Orca answer to the design's outcome words."""
    cases = [
        ("event id", None, "RESERVED", "CLAIMED"),
        ("unchanged", "pre-link", "TAKEN", "NOT CLAIMED"),
        ("item_closed", {"mode": "error", "code": "item_closed"}, "CLOSED", "CLOSED"),
        ("cap", {"mode": "error", "code": "invalid_argument",
                 "message": "An item takes up to 50 links."}, "FULL", "FULL"),
        ("not_found", {"mode": "error", "code": "not_found", "message": "No item."},
         "REFUSED", "REFUSED"),
        ("not_found after the write", {"mode": "error", "code": "not_found",
                                       "message": "The item is gone."}, "UNCLEAR", "UNCLEAR"),
        ("not_owner", {"mode": "error", "code": "not_owner"}, "REFUSED", "REFUSED"),
        ("items_read_only", {"mode": "error", "code": "items_read_only"}, "REFUSED", "REFUSED"),
        ("other invalid_argument", {"mode": "error", "code": "invalid_argument",
                                    "message": "An empty link."}, "REFUSED", "REFUSED"),
        ("items_unavailable", {"mode": "error", "code": "items_unavailable"},
         "UNCLEAR", "UNCLEAR"),
        ("unknown code", {"mode": "error", "code": "weird_code"}, "UNCLEAR", "UNCLEAR"),
        ("empty output", {"mode": "empty"}, "UNCLEAR", "UNCLEAR"),
        ("not JSON", {"mode": "garbage"}, "UNCLEAR", "UNCLEAR"),
        ("non-zero exit, no envelope", {"mode": "exit1"}, "UNCLEAR", "UNCLEAR"),
        ("ok with exit 1", {"mode": "ok-exit1"}, "UNCLEAR", "UNCLEAR"),
        ("ok with no event id", {"mode": "ok-noevent"}, "UNCLEAR", "UNCLEAR"),
        ("error with no code", {"mode": "nocode"}, "UNCLEAR", "UNCLEAR"),
        ("timeout", {"mode": "timeout"}, "UNCLEAR", "UNCLEAR"),
    ]
    for label, fault, want_reserve, want_claim in cases:
        for closed, want in ((False, want_reserve), (True, want_claim)):
            c = Case({7: {}})
            try:
                ref = f"head-wait/item-7/W1{'-closed' if closed else ''}"
                if closed:
                    c.fake.fixture_link(7, "head-wait/item-7/W1")
                if fault == "pre-link":
                    c.fake.fixture_link(7, ref)
                elif fault:
                    c.fake.fault(["bot", "item", "link"], fault["mode"], ref=ref,
                                 **{k: v for k, v in fault.items() if k != "mode"})
                with c.inproc() as hw:
                    word, _ = hw.link_marker(7, 1, closed)
                check(f"outcome: {'claim' if closed else 'reserve'} on {label} -> {want}",
                      word == want, word)
            finally:
                c.close()
    saved_orca = HW.ORCA
    HW.ORCA = "/nonexistent/orca-missing"
    try:
        word, _ = HW.link_marker(7, 1, True)
    finally:
        HW.ORCA = saved_orca
    check("outcome: orca missing -> REFUSED (nothing could have landed)", word == "REFUSED", word)
    c = Case({7: {}})
    try:
        code, out, _ = c.run("claim", "--item", "7", "--wait", "W1")
        check("claim: refused when the item has no W1 marker, and nothing is linked",
              out.startswith("REFUSED") and not calls(c.fake.log(), "bot", "item", "link"), out)
    finally:
        c.close()


def test_arm() -> None:
    c = Case({7: {}})
    try:
        code, out, _ = c.arm(7, 1)
        item = c.fake.item(7)
        autos = list(c.fake.load()["automations"].values())
        armed = [e for e in c.fake.comments(7) if e["data"]["text"].startswith("Armed, item 7 W1:")]
        check("arm: ARMED, Waiting with a W1 note, one enabled wake, an Armed line",
              code == 0 and out.startswith("ARMED item 7 W1") and item["status"] == "waiting"
              and item["wait"]["text"].startswith("W1 wake ") and len(autos) == 1
              and autos[0]["enabled"] and len(armed) == 1, out)
        check("arm: B1, the wake is not linked to the item (two marker links only)",
              c.fake.refs(7) == ["head-wait/item-7/W1"], str(c.fake.refs(7)))
        create = calls(c.fake.log(), "automations", "create")[0]
        check("arm: the create is an argv list with the fixed name and prompt and no --on/--item",
              create[create.index("--name") + 1] == "Item 7 W1" and "--on" not in create
              and "--item" not in create and create[create.index("--bot") + 1] == BOT_NAME
              and "Head's wake for a waiting item" in create[create.index("--prompt") + 1],
              str(create))
        code, out, _ = c.arm(7, 2)
        check("arm: a second wait is BLOCKED while W1 is open, nothing written",
              out.startswith("BLOCKED") and "W1 is open" in out
              and len(calls(c.fake.log(), "bot", "item", "link")) == 1, out)
    finally:
        c.close()

    c = Case({7: {}})
    try:
        c.fake.fixture_link(7, "head-wait/item-7/W1")
        code, out, _ = c.run(*c.arm_args(7, 1))
        check("arm: expected key already reserved -> BLOCKED (next is W1 open), nothing written",
              out.startswith("BLOCKED") and not calls(c.fake.log(), "bot", "item", "comment"), out)
    finally:
        c.close()

    # k from both marker kinds; a stray W3-closed counts past it
    c = Case({7: {}})
    try:
        c.fake.fixture_link(7, "head-wait/item-7/W1")
        c.fake.fixture_link(7, "head-wait/item-7/W1-closed")
        c.fake.fixture_comment(7, "UNARMED, item 7 W1: manual; wake none.\nOrca: x")
        c.fake.fixture_link(7, "head-wait/item-7/W3-closed")
        code, out, _ = c.run("check", "--item", "7")
        check("arm: k is one more than the highest marker of either kind (W4)",
              out == "IDLE item 7: no open wait; the next is W4", out)
        code, out, _ = c.arm(7, 2)
        check("arm: a stale expected key is BLOCKED", out.startswith("BLOCKED")
              and "next wait on this item is W4" in out, out)
        code, out, _ = c.arm(7, 4)
        check("arm: W4 arms past a stray W3-closed", out.startswith("ARMED item 7 W4"), out)
    finally:
        c.close()

    # TAKEN: reserved between the read and the reservation
    c = Case({7: {}})
    try:
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "link"], "pause", ref="head-wait/item-7/W1", flag=str(flag))
        x = c.popen(*c.arm_args(7, 1))
        ok = wait_for_waiters(flag, 1)
        c.fake.fixture_link(7, "head-wait/item-7/W1")
        flag.write_text("")
        out, _ = x.communicate(timeout=60)
        log = c.fake.log()
        check("arm: TAKEN when another run reserved W1 after this run's read; no record, no "
              "automation, no W2", ok and out.startswith("TAKEN item 7 W1")
              and not calls(log, "bot", "item", "comment") and not calls(log, "automations")
              and "head-wait/item-7/W2" not in c.fake.refs(7), out)
    finally:
        c.close()

    # concurrent arms: one ARMED, one TAKEN
    c = Case({7: {}})
    try:
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "link"], "pause", times=2, ref="head-wait/item-7/W1",
                     flag=str(flag))
        x, y = c.popen(*c.arm_args(7, 1)), c.popen(*c.arm_args(7, 1))
        both = wait_for_waiters(flag, 2)
        flag.write_text("")
        outs = sorted(p.communicate(timeout=90)[0].split("\n")[0] for p in (x, y))
        autos = c.fake.load()["automations"]
        check("arm: two concurrent arms of W1 give one ARMED and one TAKEN, one record, one wake",
              both and outs[0].startswith("ARMED") and outs[1].startswith("TAKEN")
              and len([e for e in c.fake.comments(7) if e["data"]["text"].startswith(
                  "Wait record")]) == 1 and len(autos) == 1, str(outs))
    finally:
        c.close()

    import datetime as _dt
    base = (_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(hours=2)).replace(
        second=0, microsecond=0)
    at = lambda minutes: (base + _dt.timedelta(minutes=minutes)).strftime(
        "%Y-%m-%dT%H:%M:00+00:00")
    for label, kwargs, want in (
            ("a target in the past", {"target_s": -600, "deadline_s": 600}, "BLOCKED"),
            ("a deadline before the target", {"target_s": 1800, "deadline_s": 600}, "REFUSED"),
            ("a deadline one minute after the target", {"target": at(0), "deadline": at(1)},
             "REFUSED"),
            ("a deadline four minutes after the target", {"target": at(0), "deadline": at(4)},
             "REFUSED: --deadline must be at least 5 minutes after --target"),
            ("a deadline 4:59 after the target (the time pattern takes whole minutes)",
             {"target": at(0), "deadline": at(4)[:17] + "59+00:00"}, "REFUSED"),
            ("an --owner naming another session than --owner-session",
             {"owner": "orca_session_id:" + WAIT_S}, "REFUSED")):
        c = Case({7: {}})
        try:
            code, out, _ = c.arm(7, 1, **kwargs)
            check(f"arm: {label} -> {want} before any Orca call", out.startswith(want)
                  and not c.fake.log(), out)
        finally:
            c.close()
    c = Case({7: {}})
    try:
        code, out, _ = c.arm(7, 1, target=at(0), deadline=at(5))
        check("arm: a deadline exactly five minutes after the target arms",
              out.startswith("ARMED"), out)
    finally:
        c.close()

    for label, status in (("Needs you", "needs_you"), ("done", "done")):
        c = Case({7: {"status": status}})
        try:
            code, out, _ = c.arm(7, 1)
            check(f"arm: an item that reads {label} is BLOCKED, nothing written",
                  out.startswith("BLOCKED") and not calls(c.fake.log(), "bot", "item", "link"),
                  out)
        finally:
            c.close()

    c = Case({7: {"links": 49}})
    try:
        code, out, _ = c.arm(7, 1)
        check("arm: 49 links -> BLOCKED (a wait needs 2 free)", out.startswith("BLOCKED")
              and "49 links" in out, out)
    finally:
        c.close()
    c = Case({7: {"links": 48}})
    try:
        code, out, _ = c.arm(7, 1)
        check("arm: 48 links -> ARMED (49 after)", out.startswith("ARMED")
              and len(c.fake.item(7)["links"]) == 49, out)
    finally:
        c.close()

    # create verification mismatches close unarmed, with the claim before the UNARMED line
    mismatches = [("disabled", {"enabled": False}), ("once.by off", {"once": {"by": 1}}),
                  ("another bot", {"bot": {"botId": "other"}}),
                  ("an event trigger", {"on": [{"source": "github"}]})]
    for label, fields in mismatches:
        c = Case({7: {}})
        try:
            c.fake.fault(["automations", "create"], "mutate", fields=fields)
            code, out, _ = c.arm(7, 1)
            evs = c.fake.load()["events"]
            claim = [e for e in evs if e["kind"] == "linked"
                     and e["data"]["links"] == ["file:head-wait/item-7/W1-closed"]]
            unarmed = [e for e in evs if e["kind"] == "commented"
                       and e["data"]["text"].startswith("UNARMED, item 7 W1: verify;")]
            auto = list(c.fake.load()["automations"].values())[0]
            check(f"arm: a wake read back with {label} closes unarmed: claim, then UNARMED, "
                  "wake retired, status unchanged",
                  out.startswith("UNARMED item 7 W1") and claim and unarmed
                  and int(claim[0]["id"][1:]) < int(unarmed[0]["id"][1:])
                  and auto["enabled"] is False and c.fake.item(7)["status"] == "in_progress", out)
        finally:
            c.close()

    c = Case({7: {}})
    try:
        c.fake.fault(["automations", "create"], "error", code="invalid_argument",
                     message="No bot named Nobody.")
        code, out, _ = c.arm(7, 1)
        un = [e["data"]["text"] for e in c.fake.comments(7) if e["data"]["text"].startswith(
            "UNARMED")]
        check("arm: a refused create closes unarmed naming Orca's error, wake none",
              out.startswith("UNARMED item 7 W1: create") and un and "wake none." in un[0]
              and "No bot named Nobody." in un[0] and not c.fake.load()["automations"], out)
    finally:
        c.close()
    c = Case({7: {}})
    try:
        c.fake.fault(["automations", "create"], "garbage")
        code, out, _ = c.arm(7, 1)
        un = [e["data"]["text"] for e in c.fake.comments(7) if e["data"]["text"].startswith(
            "UNARMED")]
        check("arm: an unreadable create closes unarmed with wake unknown",
              out.startswith("UNARMED") and un and "wake unknown." in un[0], out)
    finally:
        c.close()

    # the Waiting step, with the arm held at its fresh read
    c = Case({7: {}})
    try:
        x, flag, paused = paused_arm(c, 7, 1)
        c.fake.fixture_link(7, "head-wait/item-7/W1-closed")
        flag.write_text("")
        out, _ = x.communicate(timeout=60)
        check("waiting: W1-closed linked before the Waiting write -> OVERTAKEN, no Waiting write, "
              "no UNARMED", paused and out.startswith("OVERTAKEN item 7 W1")
              and x.returncode == 3 and not calls(c.fake.log(), "bot", "item", "set")
              and not [e for e in c.fake.comments(7) if e["data"]["text"].startswith("UNARMED")],
              out)
    finally:
        c.close()

    for label, change, want_status, want in (
            ("set Needs you between create and Waiting", "needs_you", "needs_you",
             "UNARMED item 7 W1: item-changed"),
            ("marked done between create and Waiting", "done", "done", "CLOSED item 7 W1")):
        c = Case({7: {}})
        try:
            x, flag, paused = paused_arm(c, 7, 1)
            c.fake.fixture_status(7, change)
            flag.write_text("")
            out, _ = x.communicate(timeout=60)
            autos = list(c.fake.load()["automations"].values())
            linked = "head-wait/item-7/W1-closed" in c.fake.refs(7)
            check(f"waiting: item {label} -> {want.split()[0]}, no Waiting write, status stays, "
                  "wake retired", paused and out.startswith(want)
                  and c.fake.item(7)["status"] == want_status and len(autos) == 1
                  and autos[0]["enabled"] is False and linked == (change != "done")
                  and not calls(c.fake.log(), "bot", "item", "set"), out)
        finally:
            c.close()

    # what the read after the Waiting write finds
    c = Case({7: {}})
    try:
        c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", skip=2)
        code, out, _ = c.arm(7, 1)
        check("arm: a failed read after the Waiting write -> UNCHECKED (exit 1), not ARMED",
              code == 1 and out.startswith("UNCHECKED item 7 W1: Waiting written")
              and c.fake.item(7)["status"] == "waiting", out)
    finally:
        c.close()
    c = Case({7: {}})
    try:
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "show"], "pause", skip=2, flag=str(flag))
        x = c.popen(*c.arm_args(7, 1))
        paused = wait_for_waiters(flag, 1)
        c.fake.fixture_link(7, "head-wait/item-7/W1-closed")
        flag.write_text("")
        out, _ = x.communicate(timeout=60)
        check("arm: W1-closed linked right after the Waiting write -> SPENT (exit 3), not ARMED",
              paused and x.returncode == 3 and out.startswith("SPENT item 7 W1"), out)
    finally:
        c.close()

    c = Case({7: {}})
    try:
        c.fake.fault(["bot", "item", "show"], "error", code="not_found",
                     message="No item 7 on this computer.")
        code, out, _ = c.arm(7, 1)
        check("arm: an item it can't read -> UNREADABLE (exit 1), nothing written",
              code == 1 and out.startswith("UNREADABLE item 7 W1")
              and not calls(c.fake.log(), "bot", "item", "link"), out)
    finally:
        c.close()

    c = Case({7: {}})
    try:
        c.fake.fault(["bot", "item", "set"], "error", code="invalid_argument",
                     message="Item 7 waits on your owner's answer. It stays Needs you.")
        code, out, _ = c.arm(7, 1)
        check("waiting: Orca refusing the Waiting write -> closed unarmed",
              out.startswith("UNARMED item 7 W1: waiting") and "It stays Needs you" in out, out)
    finally:
        c.close()
    c = Case({7: {}})
    try:
        c.fake.fault(["bot", "item", "set"], "after-error", code="items_unavailable")
        code, out, _ = c.arm(7, 1)
        check("waiting: a Waiting write that errors after landing reads back as ARMED",
              out.startswith("ARMED item 7 W1"), out)
    finally:
        c.close()
    c = Case({7: {}})
    try:
        c.fake.fault(["bot", "item", "set"], "error", code="items_unavailable")
        code, out, _ = c.arm(7, 1)
        check("waiting: an unclear Waiting write that did not land -> closed unarmed",
              out.startswith("UNARMED item 7 W1: waiting")
              and c.fake.item(7)["status"] == "in_progress", out)
    finally:
        c.close()
    c = Case({7: {}})
    try:
        c.fake.fault(["bot", "item", "comment"], "error", code="items_unavailable",
                     text_prefix="Wait record")
        code, out, _ = c.arm(7, 1)
        check("arm: a record that doesn't post -> closed unarmed, no automation",
              out.startswith("UNARMED item 7 W1: record") and not c.fake.load()["automations"],
              out)
    finally:
        c.close()


def armed_case(n: int = 7, **items) -> Case:
    c = Case({n: items})
    code, out, _ = c.arm(n, 1)
    assert out.startswith("ARMED"), out
    return c


def test_close() -> None:
    c = armed_case()
    try:
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        check("check: an armed wait reads OPEN with its record, owner and wake",
              code == 0 and out.startswith("OPEN item 7 W1") and OWNER_ADDR in out, out)
        code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body="The question, as asked.\n",
                                           text="Evidence: no answer.\nBlocker: no answer yet\n"
                                                "Next check: W2 at the next target\n"))
        msgs = c.fake.load()["messages"]
        texts = [e["data"]["text"] for e in c.fake.comments(7)]
        log = c.fake.log()
        resend_idx = next((i for i, a in enumerate(log) if a[:3] == ["bot", "item", "comment"]
                           and Path(a[a.index("--text-file") + 1]).name == "resend.txt"), 10 ** 9)
        send_idx = next((i for i, a in enumerate(log) if a[:2] == ["orchestration", "send"]), -1)
        show_idx = [i for i, a in enumerate(log) if a[:2] == ["agent", "show"]] or [10 ** 9]
        check("close: re-sent from the winning run: one send to the record's owner, fixed "
              "subject, Re-send line first, fresh checks before it",
              code == 0 and out.startswith("CLAIMED item 7 W1: re-sent") and len(msgs) == 1
              and msgs[0]["to"] == OWNER_ADDR
              and msgs[0]["subject"] == "Re-sent by the Head: item 7 W1"
              and resend_idx < send_idx and len(show_idx) == 2 and max(show_idx) < resend_idx
              and any(t.startswith("Wake disposition, item 7 W1: re-sent.") for t in texts), out)
        check("close: the re-sent body starts with the record's key and ticket",
              msgs[0]["body"].startswith(f"Re-sent by the Head: item 7 W1. Key: {KEY}. Ticket: "
                                         "VIL-1218.") if msgs else False)
        code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body="Again.\n",
                                           text="Evidence: x\nBlocker: x\nNext check: x\n"))
        check("close: a repeated close (late wake, replayed notice) gets NOT CLAIMED, sends "
              "nothing, writes nothing", out.startswith("NOT CLAIMED")
              and len(c.fake.load()["messages"]) == 1
              and len(c.fake.comments(7)) == len(texts), out)
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        check("check: a stale wake's first step sees CLOSED and stops", code == 3
              and out.startswith("CLOSED item 7 W1: closing record"), out)
        code, out, _ = c.arm(7, 2)
        check("arm: W2 arms after W1's verified disposition", out.startswith("ARMED item 7 W2"),
              out)
    finally:
        c.close()

    # a done item: the wake's check and its claim both stop, nothing written
    c = armed_case()
    try:
        c.fake.fixture_status(7, "done")
        n_events = len(c.fake.load()["events"])
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        code2, out2, _ = c.run(*c.close_wait(7, 1, "no-follow-up", "wake",
                                             "Evidence: done\nBlocker: none\nNext check: none\n"))
        check("close: on a done item the check reads CLOSED and the claim is CLOSED; no event, "
              "no send", out.startswith("CLOSED item 7 W1: the item is done")
              and out2.startswith("CLOSED item 7 W1") and not c.fake.load()["messages"]
              and len(c.fake.load()["events"]) == n_events, out + " | " + out2)
    finally:
        c.close()

    # concurrent closes: one claim winner, one send
    c = armed_case()
    try:
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "link"], "pause", times=2,
                     ref="head-wait/item-7/W1-closed", flag=str(flag))
        args = c.close_wait(7, 1, "re-sent", body="Q.\n",
                            text="Evidence: e\nBlocker: b\nNext check: n\n")
        x, y = c.popen(*args), c.popen(*args)
        both = wait_for_waiters(flag, 2)
        flag.write_text("")
        outs = sorted(p.communicate(timeout=90)[0].split("\n")[0] for p in (x, y))
        disp = [e for e in c.fake.comments(7) if e["data"]["text"].startswith("Wake disposition")]
        check("close: two overlapping closes give one CLAIMED, one NOT CLAIMED, one disposition, "
              "one send", both and outs[0].startswith("CLAIMED")
              and outs[1].startswith("NOT CLAIMED") and len(disp) == 1
              and len(c.fake.load()["messages"]) == 1, str(outs))
    finally:
        c.close()

    # the fresh check stops a send
    stops = [
        ("Orca's snooze ahead", lambda c: c.fake.set_fields(7, snoozedUntil=int(
            (time.time() + 3600) * 1000)), "no follow-up"),
        ("a Snoozed until line with an ISO time ahead", lambda c: c.fake.fixture_comment(
            7, "Snoozed until 2099-01-01T00:00:00Z: holiday"), "no follow-up"),
        ("an undated Snoozed until line after the record", lambda c: c.fake.fixture_comment(
            7, "Snoozed until 23:00 PT Nov 26 / 07:00 UTC Nov 27: waiting on David"),
         "no follow-up"),
        ("Needs you", lambda c: c.fake.fixture_status(7, "needs_you"), "no follow-up"),
        ("the owner session closed", lambda c: c.fake.save(
            {**c.fake.load(), "sessions": {OWNER_S: False, WAIT_S: True}}), "not settled"),
        ("the waiting session closed", lambda c: c.fake.save(
            {**c.fake.load(), "sessions": {OWNER_S: True, WAIT_S: False}}), "not settled"),
        ("the Re-send line not posting", lambda c: c.fake.fault(
            ["bot", "item", "comment"], "error", code="invalid_argument", text_prefix="Re-send"),
         "not settled"),
    ]
    for label, setup, want in stops:
        c = armed_case()
        try:
            setup(c)
            code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body="Q.\n",
                                               text="Evidence: e\nBlocker: b\nNext check: n\n"))
            disp = [e["data"]["text"] for e in c.fake.comments(7)
                    if e["data"]["text"].startswith("Wake disposition")]
            check(f"close: {label} stops the re-send; first word NOT SENT; recorded as {want}",
                  out.startswith("NOT SENT item 7 W1") and not c.fake.load()["messages"] and disp
                  and disp[0].startswith(f"Wake disposition, item 7 W1: {want}.")
                  and "Planned: re-sent" in disp[0], out)
        finally:
            c.close()

    c = armed_case()
    try:
        c.fake.fixture_comment(7, "Snoozed until 2000-01-01T00:00:00Z: long over")
        code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body="Q.\n",
                                           text="Evidence: e\nBlocker: b\nNext check: n\n"))
        check("close: an expired dated snooze line does not stop the send",
              len(c.fake.load()["messages"]) == 1, out)
    finally:
        c.close()

    # an unclear send: request-show once, never sent again
    c = armed_case()
    try:
        req = str(uuid.uuid4())
        c.fake.fault(["orchestration", "send"], "error", code="delivery_unknown",
                     message="lost", data={"orchestrationRequestId": req})
        code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body="Q.\n",
                                           text="Evidence: e\nBlocker: b\nNext check: n\n"))
        log = c.fake.log()
        disp = [e["data"]["text"] for e in c.fake.comments(7)
                if e["data"]["text"].startswith("Wake disposition")]
        check("close: an unclear send prints SEND UNCLEAR, runs request-show once, records the "
              "request id, and the case is not settled with blocker re-send unclear",
              out.startswith("SEND UNCLEAR item 7 W1") and code == 1
              and len(calls(log, "orchestration", "send")) == 1
              and len(calls(log, "orchestration", "request-show")) == 1
              and disp and disp[0].startswith("Wake disposition, item 7 W1: not settled.")
              and req in disp[0] and "Blocker: re-send unclear." in disp[0], out)
        code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body="Q.\n",
                                           text="Evidence: e\nBlocker: b\nNext check: n\n"))
        check("close: no second send for that wait", out.startswith("NOT CLAIMED")
              and len(calls(c.fake.log(), "orchestration", "send")) == 1, out)
    finally:
        c.close()

    c = armed_case()
    try:
        c.fake.fault(["orchestration", "send"], "timeout")
        with c.inproc() as hw:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                hw.main(c.close_wait(7, 1, "re-sent", body="Q.\n",
                                     text="Evidence: e\nBlocker: b\nNext check: n\n"))
        disp = [e["data"]["text"] for e in c.fake.comments(7)
                if e["data"]["text"].startswith("Wake disposition")]
        check("close: a send that times out is not settled with no request id, not repeated",
              disp and "no request id printed. Not sent again." in disp[0]
              and not calls(c.fake.log(), "orchestration", "request-show"), buf.getvalue())
    finally:
        c.close()

    # the winner's time window
    c = armed_case()
    try:
        with c.inproc() as hw:
            real_now, real_mono = hw.now_s, hw.mono
            shift = {"s": 0.0}
            hw.now_s = lambda: real_now() + shift["s"]
            hw.mono = lambda: real_mono() + shift["s"]
            saved = hw._exec

            def exec_and_jump(argv, timeout):
                out = saved(argv, timeout)
                if argv[1:4] == ["bot", "item", "link"] and argv[-2].endswith("W1-closed"):
                    shift["s"] = 400.0
                return out
            hw._exec = exec_and_jump
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    hw.main(c.close_wait(7, 1, "re-sent", body="Q.\n",
                                         text="Evidence: e\nBlocker: b\nNext check: n\n"))
            finally:
                hw.now_s, hw.mono, hw._exec = real_now, real_mono, saved
        texts = [e["data"]["text"] for e in c.fake.comments(7)]
        check("close: a winner past its 5-minute window sends nothing and posts nothing",
              buf.getvalue().startswith("UNCLEAR item 7 W1: claimed, but out of time")
              and not c.fake.load()["messages"]
              and not any(t.startswith(("Wake disposition", "Re-send")) for t in texts),
              buf.getvalue())
    finally:
        c.close()

    # notice rules
    c = armed_case()
    try:
        n_before = len(c.fake.log())
        code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", "notice", None, "Q.\n"))
        check("notice: re-sent is refused before any call", code == 2
              and "notice closes only as" in out and len(c.fake.log()) == n_before, out)
        n_before = len(c.fake.log())
        code, out, _ = c.run(*c.close_wait(7, 1, "not-settled", "notice",
                                           "Evidence: e\nBlocker: wake gone\nNext check: n\n"))
        check("notice: not settled is refused while the wake is enabled",
              out.startswith("REFUSED") and "enabled" in out
              and not calls(c.fake.log()[n_before:], "bot", "item", "link"), out)
        code, out, _ = c.run(*c.close_wait(7, 1, "settled", "notice"))
        wake = list(c.fake.load()["automations"].values())[0]
        check("notice: settled -> CLAIMED, disposition, then the wake RETIRED, no send",
              out.startswith("CLAIMED item 7 W1: settled") and "RETIRED" in out
              and wake["enabled"] is False and not c.fake.load()["messages"], out)
    finally:
        c.close()
    c = armed_case()
    try:
        auto = list(c.fake.load()["automations"])[0]
        st = c.fake.load()
        del st["automations"][auto]
        c.fake.save(st)
        code, out, _ = c.run(*c.close_wait(7, 1, "not-settled", "notice",
                                           "Evidence: e\nBlocker: wake gone\nNext check: n\n"))
        check("notice: not settled once the wake is gone", out.startswith(
            "CLAIMED item 7 W1: not settled"), out)
    finally:
        c.close()

    # sections required
    c = armed_case()
    try:
        n_before = len(c.fake.log())
        code, out, _ = c.run(*c.close_wait(7, 1, "not-settled", "wake", "Evidence: only\n"))
        check("close: a disposition other than settled needs Blocker and Next check lines",
              code == 2 and "Blocker:" in out and len(c.fake.log()) == n_before, out)
    finally:
        c.close()


def test_successor_gate() -> None:
    """Correction 1: a closed marker alone never lets the next wait arm."""
    c = armed_case()
    try:
        code, out, _ = c.run("claim", "--item", "7", "--wait", "W1")
        code2, out2, _ = c.arm(7, 2)
        check("gate: a claim with no closing record (a stopped winner) blocks W2",
              out.startswith("CLAIMED") and out2.startswith("BLOCKED")
              and "no closing record" in out2, out2)
        code, out, _ = c.run("reconcile", "--item", "7", "--wait", "W1", "--text-file",
                             c.write(7, 1, "reconcile", "Evidence: chat X stopped.\n"))
        code2, out2, _ = c.arm(7, 2)
        check("gate: a reconcile note is evidence only and W2 stays blocked",
              out.startswith("NOTED") and out2.startswith("BLOCKED"), out + " | " + out2)
        code, out, _ = c.run("reconcile", "--item", "7", "--wait", "W1", "--text-file",
                             c.write(7, 1, "final", "Evidence: e\nBlocker: b\nNext check: n\n"),
                             "--final", "not-settled")
        check("reconcile: --final refused while the winner may still post (15 minutes)",
              out.startswith("REFUSED") and "may still post" in out, out)
        st = c.fake.load()
        for e in st["events"]:
            if e["kind"] == "linked" and e["data"]["links"] == ["file:head-wait/item-7/W1-closed"]:
                e["at"] -= 16 * 60 * 1000
        c.fake.save(st)
        code, out, _ = c.run("reconcile", "--item", "7", "--wait", "W1", "--text-file",
                             c.write(7, 1, "final", "Evidence: e\nBlocker: b\nNext check: n\n"),
                             "--final", "not-settled")
        code2, out2, _ = c.arm(7, 2)
        check("reconcile: after 15 minutes the reconciled disposition lands, and W2 arms",
              out.startswith("RECONCILED") and out2.startswith("ARMED item 7 W2"),
              out + " | " + out2)
        code, out, _ = c.run("reconcile", "--item", "7", "--wait", "W1", "--text-file",
                             c.write(7, 1, "final", "Evidence: e\n"), "--final", "settled")
        check("reconcile: no second closing record", out.startswith("REFUSED")
              and "already has its closing record" in out, out)
    finally:
        c.close()

    # a paused winner blocks W2 until its closing record lands
    c = armed_case()
    try:
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "comment"], "pause", text_prefix="Wake disposition",
                     flag=str(flag))
        x = c.popen(*c.close_wait(7, 1, "settled", "notice"))
        paused = wait_for_waiters(flag, 1)
        code, during, _ = c.arm(7, 2)
        flag.write_text("")
        out, _ = x.communicate(timeout=60)
        code, after, _ = c.arm(7, 2)
        check("gate: a winner paused before its disposition blocks W2; once its record lands W2 "
              "arms", paused and during.startswith("BLOCKED") and out.startswith("CLAIMED")
              and after.startswith("ARMED item 7 W2"), f"{during} | {out} | {after}")
    finally:
        c.close()

    # a stale notice suspended after its read (T6a); an intervening Needs you (T6b) stays
    for label, between in (("W2 armed", "arm"), ("Needs you set", "needs_you")):
        c = armed_case()
        try:
            code, read, _ = c.run("check", "--item", "7", "--wait", "W1")
            c.run(*c.close_wait(7, 1, "settled", "look"))
            if between == "arm":
                c.arm(7, 2)
            else:
                c.fake.fixture_status(7, "needs_you")
            before = c.fake.load()
            code, out, _ = c.run(*c.close_wait(7, 1, "settled", "notice"))
            after = c.fake.load()
            item = after["items"]["7"]
            check(f"stale notice ({label} in between): NOT CLAIMED, and the item, its links and "
                  "its sends are unchanged", read.startswith("OPEN") and out.startswith(
                      "NOT CLAIMED") and item == before["items"]["7"]
                  and after["messages"] == before["messages"]
                  and len(after["events"]) == len(before["events"]), out)
        finally:
            c.close()

    # an unverified retire after the closing record does not block W2
    c = armed_case()
    try:
        c.fake.fault(["automations", "edit"], "error", code="runtime_error",
                     message="connection reset")
        code, out, _ = c.run(*c.close_wait(7, 1, "settled", "notice"))
        code_close = code
        code2, out2, _ = c.arm(7, 2)
        code = code_close
        lines = [e["data"]["text"] for e in c.fake.comments(7)
                 if e["data"]["text"].startswith("Retire unverified, item 7 W1:")]
        check("retire: a notice's retire that fails starts the line RETIRE UNVERIFIED (exit 1), "
              "posts a Retire unverified line, and W2 still arms",
              out.startswith("RETIRE UNVERIFIED item 7 W1") and code == 1 and lines
              and out2.startswith("ARMED item 7 W2"), out + " | " + out2)
    finally:
        c.close()


def test_retire() -> None:
    c = armed_case()
    try:
        wake = list(c.fake.load()["automations"])[0]
        code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", wake)
        check("retire: RETIRED on a read-back of enabled false", code == 0
              and out.startswith("RETIRED item 7 W1"), out)
        st = c.fake.load()
        del st["automations"][wake]
        c.fake.save(st)
        code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", wake)
        check("retire: GONE only on exactly Automation not found.", out.startswith("GONE"), out)
    finally:
        c.close()
    for label, fault in (("another show/edit error", {"mode": "error", "code": "runtime_error",
                                                      "message": "Automation not found. Retry"}),
                         ("an unreadable result", {"mode": "garbage"}),
                         ("a result with no automation", {"mode": "ok-noevent"}),
                         ("a read-back still enabled", {"mode": "noop"})):
        c = armed_case()
        try:
            wake = list(c.fake.load()["automations"])[0]
            c.fake.fault(["automations", "edit"], fault["mode"],
                         **{k: v for k, v in fault.items() if k != "mode"})
            code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", wake)
            lines = [e for e in c.fake.comments(7)
                     if e["data"]["text"].startswith("Retire unverified, item 7 W1:")]
            check(f"retire: {label} -> UNVERIFIED with a visible line", code == 1
                  and out.startswith("UNVERIFIED") and len(lines) == 1, out)
        finally:
            c.close()


def test_full() -> None:
    """Correction 3: FULL is a visible blocker that carries work to a fresh item."""
    c = Case({7: {"links": 47}, 8: {}})
    try:
        code, out, _ = c.arm(7, 1)
        c.fake.fixture_link(7, "/tmp/late-1")
        c.fake.fixture_link(7, "/tmp/late-2")
        code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body="Q.\n",
                                           text="Evidence: e\nBlocker: b\nNext check: n\n"))
        st = c.fake.load()
        blocked = [e for e in c.fake.comments(7) if e["data"]["text"].startswith(
            "Wait blocked, item 7 W1:")]
        wake = list(st["automations"].values())[0]
        check("full: capacity used between reserve and claim -> FULL, a Wait blocked line, the "
              "wake retired, nothing sent, no disposition, status untouched",
              out.startswith("FULL item 7 W1") and len(blocked) == 1 and not st["messages"]
              and wake["enabled"] is False and st["items"]["7"]["status"] == "waiting"
              and not [e for e in c.fake.comments(7)
                       if e["data"]["text"].startswith("Wake disposition")], out)
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        check("full: check reports the blocked wait as BLOCKED, not carried", out.startswith(
            "BLOCKED item 7 W1") and "not carried" in out, out)
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        check("full: restart lists the uncovered wait", "ITEM 7 W1: blocked at the link cap" in out
              and "not carried" in out, out)
        code, out, _ = c.arm(8, 1, **{"carried-from": "7/W1"})
        rec = [e["data"]["text"] for e in c.fake.comments(8) if e["data"]["text"].startswith(
            "Wait record")]
        carried = [e["data"]["text"] for e in c.fake.comments(7) if e["data"]["text"].startswith(
            "Carried, item 7 W1: to item 8 W1")]
        check("full: carrying to a fresh item arms it, its record names item 7 W1, and item 7 "
              "gets a Carried line after the arm is verified",
              out.startswith("ARMED item 8 W1") and rec and "Carried from: item 7 W1." in rec[0]
              and f"Key: {KEY}." in rec[0] and len(carried) == 1, out)
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        check("full: restart then shows it carried", "ITEM 7 W1: blocked at the link cap" in out
              and "carried (" in out, out)
        check("full: no item was completed or canceled",
              {i["status"] for i in c.fake.load()["items"].values()} <= {"waiting",
                                                                         "in_progress"})
    finally:
        c.close()


def test_restart() -> None:
    c = Case({7: {}, 8: {}, 9: {}})
    try:
        c.arm(7, 1)  # 7: open, then its wake disabled by hand
        st = c.fake.load()
        for a in st["automations"].values():
            a["enabled"] = False
        c.fake.save(st)
        c.fake.fixture_link(8, "head-wait/item-8/W1")  # reserved with no record
        c.arm(9, 1)
        c.run("claim", "--item", "9", "--wait", "W1")  # closed with no line, Waiting on it
        before = c.fake.load()
        n_log = len(c.fake.log())
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        new = c.fake.log()[n_log:]
        writes = [a for a in new if a[:3] in (["bot", "item", "link"], ["bot", "item", "comment"],
                                               ["bot", "item", "set"])
                  or a[:2] in (["automations", "edit"], ["automations", "create"],
                               ["orchestration", "send"])]
        after = c.fake.load()
        check("restart: read-only (no write call, every item's version unchanged)",
              not writes and all(after["items"][k]["version"] == before["items"][k]["version"]
                                 for k in after["items"]), str(writes))
        for want in ("ITEM 7 W1: open, and its wake is disabled", "ITEM 8 W1: reserved with no "
                     "record", "ITEM 9 W1: closed with no closing record",
                     "ITEM 9: Waiting names W1, which is closed (a spent wake)"):
            check(f"restart: lists {want!r}", want in out, out)
    finally:
        c.close()
    c = Case({7: {}})
    try:
        c.arm(7, 1)
        c.run(*c.close_wait(7, 1, "settled", "look"))
        c.arm(7, 2)
        st = c.fake.load()
        st["items"]["7"]["wait"]["text"] = "W1 wake 0000abcd by later; record e1"
        c.fake.save(st)
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        check("restart: flags a Waiting note naming a spent and superseded wait",
              "ITEM 7: Waiting names W1, which is closed (a spent wake), superseded by W2" in out,
              out)
    finally:
        c.close()


def test_text_and_values() -> None:
    c = Case({7: {}})
    try:
        pwned = c.root / "pwned"
        nasty = (f"Waits on: $(touch {pwned}) and `touch {pwned}`; 'single' \"double\" "
                 "back\\slash\nsecond line\n" + "caf" + chr(0xE9) + " " + chr(0x1F600) + "\n")
        record = c.write(7, 1, "record", nasty)
        code, out, _ = c.arm(7, 1, record=record)
        rec = [e["data"]["text"] for e in c.fake.comments(7) if e["data"]["text"].startswith(
            "Wait record")][0]
        header = rec.split("\n", 1)[0]
        check("text: the record is the script's header, a newline, then the file byte for byte",
              out.startswith("ARMED") and rec == header + "\n" + nasty, repr(rec[-80:]))
        code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body=nasty,
                                           text="Evidence: " + nasty + "Blocker: b\n"
                                                "Next check: n\n"))
        msg = c.fake.load()["messages"][0]["body"]
        disp = [e["data"]["text"] for e in c.fake.comments(7)
                if e["data"]["text"].startswith("Wake disposition")][0]
        check("text: the re-sent body and the disposition carry the file bytes unchanged",
              msg.endswith("\n\n" + nasty) and disp.endswith(
                  "\nEvidence: " + nasty + "Blocker: b\nNext check: n\n"), repr(msg[-60:]))
        argv_text = json.dumps(c.fake.log())
        check("text: nothing ran, and no free text reached an argument list",
              not pwned.exists() and "touch" not in argv_text and "single" not in argv_text,
              argv_text[:200])
    finally:
        c.close()

    refusals = [
        ("--item 6;id", {"item": "6;id"}),
        ("a target with $(...)", {"target": "$(id)"}),
        ("an owner with a backtick", {"owner": "orca_session_id:`id`"}),
        ("an owner starting with -", {"owner": "-x"}),
        ("a key that isn't a key", {"key": "VIL-1/x/Q1;rm"}),
        ("a session that isn't a uuid", {"owner-session": "abc"}),
        ("a relative record path", {"record-file": "item-7-W1-record.txt"}),
        ("a record file named for another wait", {"record-file": "WRONG"}),
        ("a time with seconds", {"target": "2099-01-01T00:00:30+00:00"}),
    ]
    for label, over in refusals:
        c = Case({7: {}})
        try:
            if over.get("record-file") == "WRONG":
                over = {"record-file": c.write(7, 2, "record", "x\n")}
            code, out, err = c.arm(7, 1, **over)
            check(f"values: {label} is refused before any Orca call", code == 2
                  and (out.startswith("REFUSED") or "expected one argument" in err)
                  and not c.fake.log(), out or err)
        finally:
            c.close()
    c = Case({7: {}})
    try:
        link = c.files / "item-7-W1-link.txt"
        os.symlink("/etc/hosts", link)
        code, out, _ = c.arm(7, 1, **{"record-file": str(link)})
        bad = c.files / "item-7-W1-bad.txt"
        bad.write_bytes(b"\xff\xfe not utf-8")
        code2, out2, _ = c.arm(7, 1, **{"record-file": str(bad)})
        check("values: a symlinked or non-UTF-8 record file is refused before any call",
              code == 2 and code2 == 2 and not c.fake.log(), out + " | " + out2)
    finally:
        c.close()
    code = subprocess.run([sys.executable, "-I", str(SCRIPT), "--version"], capture_output=True,
                          text=True)
    check("version: --version prints the dv version", code.stdout.strip() ==
          f"head_wait.py dv {HW.VERSION}", code.stdout)


def test_more() -> None:
    """Paths the first review found untested."""
    # more reasons the fresh check stops a send
    for label, setup in (
            ("the item closed and reopened after the record",
             lambda c: (c.fake.fixture_status(7, "done"), c.fake.fixture_status(7, "in_progress"))),
            ("a Re-send line already there", lambda c: c.fake.fixture_comment(
                7, "Re-send, item 7 W1: to x at 2026-01-01T00:00:00Z.")),
            ("the fresh read failing", lambda c: c.fake.fault(
                ["bot", "item", "show"], "error", code="items_unavailable", skip=1, times=5))):
        c = armed_case()
        try:
            setup(c)
            code, out, _ = c.run(*c.close_wait(7, 1, "re-sent", body="Q.\n",
                                               text="Evidence: e\nBlocker: b\nNext check: n\n"))
            check(f"close: {label} stops the re-send (NOT SENT, no message)",
                  out.startswith("NOT SENT item 7 W1") and not c.fake.load()["messages"], out)
        finally:
            c.close()

    # STOPPED: a closing record lands between the claim and the fresh read
    c = armed_case()
    try:
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "show"], "pause", skip=1, flag=str(flag))
        x = c.popen(*c.close_wait(7, 1, "settled", "wake"))
        paused = wait_for_waiters(flag, 1)
        c.fake.fixture_comment(7, "Wake disposition, item 7 W1: settled (reconciled). x")
        flag.write_text("")
        out, _ = x.communicate(timeout=60)
        disp = [e for e in c.fake.comments(7) if e["data"]["text"].startswith("Wake disposition")]
        check("close: a closing record already there after the claim -> STOPPED, nothing posted",
              paused and out.startswith("STOPPED item 7 W1") and len(disp) == 1, out)
    finally:
        c.close()

    # target too close at the Waiting write: the clock moves on after the create
    c = Case({7: {}})
    try:
        with c.inproc() as hw:
            real, saved = hw.now_s, hw._exec
            shift = {"s": 0.0}
            hw.now_s = lambda: real() + shift["s"]

            def exec_and_jump(argv, timeout):
                out = saved(argv, timeout)
                if argv[1:3] == ["automations", "create"]:
                    shift["s"] = 150.0
                return out
            hw._exec = exec_and_jump
            try:
                code, out = in_main(hw, c.arm_args(7, 1, target_s=120, deadline_s=600))
            finally:
                hw.now_s, hw._exec = real, saved
        check("waiting: a target under a minute away closes unarmed (target-too-close), no "
              "Waiting write", out.startswith("UNARMED item 7 W1: target-too-close")
              and not calls(c.fake.log(), "bot", "item", "set"), out)
    finally:
        c.close()

    # close-unarmed and reconcile --final unarmed
    c = Case({7: {}})
    try:
        c.run("reserve", "--item", "7", "--wait", "W1")
        code, out, _ = c.run("close-unarmed", "--item", "7", "--wait", "W1", "--step",
                             "reservation-without-record")
        texts = [e["data"]["text"] for e in c.fake.comments(7)]
        log = c.fake.log()
        link_at = next(i for i, a in enumerate(log) if a[:3] == ["bot", "item", "link"]
                       and a[a.index("--ref") + 1].endswith("W1-closed"))
        code2, out2, _ = c.run("check", "--item", "7")
        check("close-unarmed: a reservation with no record, read twice -> UNARMED line; the item "
              "is idle again", out.startswith("UNARMED item 7 W1: reservation-without-record")
              and len(calls(log[:link_at], "bot", "item", "show")) == 2
              and any(t.startswith("UNARMED, item 7 W1: reservation-without-record; wake none.")
                      for t in texts) and out2.startswith("IDLE item 7: no open wait; the next is "
                                                          "W2"), out + " | " + out2)
    finally:
        c.close()
    c = Case({7: {}})
    try:  # an arm's record lands between close-unarmed's two reads
        c.run("reserve", "--item", "7", "--wait", "W1")
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "show"], "pause", skip=1, flag=str(flag))
        x = c.popen("close-unarmed", "--item", "7", "--wait", "W1", "--step",
                    "reservation-without-record")
        paused = wait_for_waiters(flag, 1)
        c.fake.fixture_comment(7, record_line(7, 1))
        flag.write_text("")
        out, _ = x.communicate(timeout=60)
        check("close-unarmed: a record that lands before its second read -> REFUSED, nothing "
              "linked", paused and out.startswith("REFUSED item 7 W1: it has a record")
              and "head-wait/item-7/W1-closed" not in c.fake.refs(7), out)
    finally:
        c.close()
    c = armed_case()
    try:
        code, out, _ = c.run("close-unarmed", "--item", "7", "--wait", "W1", "--step", "manual")
        check("close-unarmed: refused on an armed wait (it has an Armed line)",
              out.startswith("REFUSED") and "Armed line" in out
              and "head-wait/item-7/W1-closed" not in c.fake.refs(7), out)
    finally:
        c.close()
    c = Case({7: {}})
    try:
        c.run("reserve", "--item", "7", "--wait", "W1")
        c.run("claim", "--item", "7", "--wait", "W1")
        st = c.fake.load()
        for e in st["events"]:
            if e["kind"] == "linked" and e["data"]["links"] == ["file:head-wait/item-7/W1-closed"]:
                e["at"] -= 16 * 60 * 1000
        c.fake.save(st)
        f = c.write(7, 1, "final", "Evidence: the reserving chat ended with no record.\n")
        code, out, _ = c.run("reconcile", "--item", "7", "--wait", "W1", "--text-file", f,
                             "--final", "settled")
        code2, out2, _ = c.run("reconcile", "--item", "7", "--wait", "W1", "--text-file", f,
                               "--final", "unarmed")
        code3, out3, _ = c.run(*c.arm_args(7, 2))
        check("reconcile: no disposition without a record; --final unarmed closes it; W2 arms",
              out.startswith("REFUSED") and out2.startswith("RECONCILED item 7 W1: unarmed")
              and out3.startswith("ARMED item 7 W2"), f"{out} | {out2} | {out3}")
    finally:
        c.close()

    # notice rules: no Armed line, or a wake whose enabled can't be read
    c = Case({7: {}})
    try:
        paused = cut_arm(c, 7, 1)
        code, out, _ = c.run(*c.close_wait(7, 1, "not-settled", "notice",
                                           "Evidence: e\nBlocker: wake gone\nNext check: n\n"))
        check("notice: not settled refused when the wait has no Armed line",
              paused and out.startswith("REFUSED")
              and "no Armed, Arm unclear or Rewake line" in out, out)
    finally:
        c.close()
    c = armed_case()
    try:
        st = c.fake.load()
        for a in st["automations"].values():
            a["enabled"] = "yes"
        c.fake.save(st)
        code, out, _ = c.run(*c.close_wait(7, 1, "not-settled", "notice",
                                           "Evidence: e\nBlocker: wake gone\nNext check: n\n"))
        check("notice: not settled refused when the wake's enabled can't be read",
              out.startswith("REFUSED") and "unreadable" in out, out)
    finally:
        c.close()

    # retire past a winner's window isn't tried
    c = armed_case()
    try:
        with c.inproc() as hw:
            clock = hw.Clock()
            clock.wall -= 400
            sc = hw.Scratch()
            try:
                line = hw.retire(7, 1, list(c.fake.load()["automations"])[0], sc, clock)
            finally:
                sc.close()
        check("retire: inside a run past its window it isn't tried, and says so",
              line.startswith("UNVERIFIED") and "not tried" in line
              and not calls(c.fake.log(), "automations", "edit"), line)
    finally:
        c.close()

    # FULL twice posts one Wait blocked line
    c = Case({7: {"links": 47}})
    try:
        c.arm(7, 1)
        c.fake.fixture_link(7, "/tmp/late-1")
        c.fake.fixture_link(7, "/tmp/late-2")
        args = c.close_wait(7, 1, "settled", "notice")
        c.run(*args)
        code, out, _ = c.run(*args)
        blocked = [e for e in c.fake.comments(7) if e["data"]["text"].startswith("Wait blocked")]
        check("full: a second FULL run posts no second Wait blocked line", len(blocked) == 1
              and "already there" in out, out)
    finally:
        c.close()

    # carried-from is checked against the old wait
    for label, over, setup, want in (
            ("an old wait that isn't blocked", {}, "open", "has no Wait blocked line"),
            ("another key than the old record", {"key": f"VIL-1218/{WAIT_S}/Q9"}, "full",
             "key differs"),
            ("another owner than the old record", {"owner": "skills-manager"}, "full",
             "owner differs")):
        c = Case({7: {"links": 47}, 8: {}})
        try:
            c.arm(7, 1)
            if setup == "full":
                c.fake.fixture_link(7, "/tmp/late-1")
                c.fake.fixture_link(7, "/tmp/late-2")
                c.run(*c.close_wait(7, 1, "settled", "notice"))
            over = dict(over, **{"carried-from": "7/W1"})
            code, out, _ = c.arm(8, 1, **over)
            check(f"carry: refused from {label}", out.startswith("BLOCKED item 8 W1")
                  and want in out and not c.fake.refs(8), out)
        finally:
            c.close()
    c = Case({7: {"links": 49}, 8: {}})
    try:
        code, out, _ = c.arm(7, 1)
        code2, out2, _ = c.arm(8, 1, **{"carried-from": "7/W1"})
        carried = [e for e in c.fake.comments(7) if e["data"]["text"].startswith("Carried")]
        check("carry: allowed from the next wait of an item at the cap (arm there BLOCKED)",
              out.startswith("BLOCKED") and out2.startswith("ARMED item 8 W1") and carried,
              out + " | " + out2)
    finally:
        c.close()

    # restart: more findings
    c = Case({7: {"links": 46}})
    try:
        c.arm(7, 1)
        st = c.fake.load()
        for e in st["events"]:
            if e["kind"] == "commented" and e["data"]["text"].startswith("Wait record"):
                head, rest = e["data"]["text"].split("\n", 1)
                import re as _re
                head = _re.sub(r"Deadline: \S+ ", "Deadline: 2020-01-01T00:00:00+00:00 ", head)
                e["data"]["text"] = head + "\n" + rest
        c.fake.save(st)
        c.fake.fixture_link(7, "/tmp/another-link")
        c.fake.fixture_link(7, "head-wait/item-7/W5-closed")
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        for want in ("ITEM 7 W1: open past its deadline 2020-01-01T00:00:00+00:00",
                     "ITEM 7 W5: W5-closed is linked with no W5 (a stray marker)",
                     "ITEM 7: 1 free link slot(s) of Orca's 50"):
            check(f"restart: lists {want!r}", want in out, out)
    finally:
        c.close()
    c = armed_case()
    try:
        st = c.fake.load()
        st["items"]["7"]["wait"]["text"] = "W1 wake 0000abcd by later; record e1"
        c.fake.save(st)
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        check("restart: a Waiting note naming another wake than W1's Armed wake is flagged",
              "ITEM 7: Waiting names wake 0000abcd, not W1's armed wake" in out, out)
    finally:
        c.close()

    # outcome lines instead of crashes
    c = Case({7: {}})
    try:
        d = c.files / "item-7-W1-dir.txt"
        d.mkdir()
        code, out, _ = c.arm(7, 1, **{"record-file": str(d)})
        check("values: a record path that is a directory is REFUSED, not a crash", code == 2
              and out.startswith("REFUSED") and not c.fake.log(), out)
    finally:
        c.close()


def test_recheck() -> None:
    """Paths the second review found untested."""
    c = Case({7: {}})
    try:
        paused = cut_arm(c, 7, 1)
        code, out, _ = c.run("close-unarmed", "--item", "7", "--wait", "W1", "--step", "manual")
        texts = [e["data"]["text"] for e in c.fake.comments(7)]
        check("close-unarmed: a recorded wait with no Armed line (an arm cut off before Waiting) "
              "closes with --step manual", paused and out.startswith("UNARMED item 7 W1: manual")
              and any(t.startswith("UNARMED, item 7 W1: manual; wake none.") for t in texts)
              and "head-wait/item-7/W1-closed" in c.fake.refs(7), out)
    finally:
        c.close()

    c = Case({7: {"links": 49}, 8: {}})
    try:
        c.fake.set_fields(7, owner={"botId": "another-bot", "name": BOT_NAME})
        code, out, _ = c.arm(8, 1, **{"carried-from": "7/W1"})
        check("carry: refused from another bot's item", out.startswith("BLOCKED item 8 W1")
              and "belongs to another bot" in out and not c.fake.refs(8), out)
    finally:
        c.close()

    c = armed_case()
    try:
        st = c.fake.load()
        for e in st["events"]:
            if e["kind"] == "commented" and e["data"]["text"].startswith("Wait record"):
                e["data"]["text"] = e["data"]["text"].replace("Deadline: 20", "Deadline: 29", 1)
                head = e["data"]["text"].split("\n", 1)[0]
                import re as _re
                e["data"]["text"] = _re.sub(r"Deadline: \d{4}-\d{2}", "Deadline: 2026-13", head) + \
                    "\n" + e["data"]["text"].split("\n", 1)[1]
        c.fake.save(st)
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        code2, out2, _ = c.run(*c.close_wait(7, 1, "settled", "look"))
        check("record: a record line whose time isn't a real date counts as no record",
              out.startswith("OPEN item 7 W1: reserved with no record")
              and out2.startswith("REFUSED"), out + " | " + out2)
    finally:
        c.close()

    c = Case({7: {}})
    try:
        with c.inproc() as hw:
            saved = hw.read_item
            hw.read_item = lambda n, tries=1: (_ for _ in ()).throw(ValueError("bad stamp"))
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    rc = hw.main(["check", "--item", "7"])
            except Exception as e:  # the catch-all missing: a crash, not an outcome line
                rc = f"crashed: {type(e).__name__}"
            finally:
                hw.read_item = saved
        check("main: an unexpected error prints an UNCLEAR outcome line, exit 1",
              rc == 1 and buf.getvalue().startswith("UNCLEAR: check stopped on ValueError"),
              buf.getvalue())
    finally:
        c.close()

    c = Case({7: {}, 8: {}})
    try:
        c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", ref="8",
                     times=10)
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        check("restart: an unreadable item makes the first line INCOMPLETE RESTART, exit 1",
              code == 1 and out.startswith("INCOMPLETE RESTART") and "ITEM 8: unreadable" in out,
              out)
    finally:
        c.close()


RESENT = dict(body="Q.\n", text="Evidence: e\nBlocker: b\nNext check: n\n")


def claims(c: Case, count: int, n: int = 7, k: int = 1) -> None:
    for _ in range(count):
        c.fake.fixture_comment(n, f"Rewake claim, item {n} W{k}: {uuid.uuid4()}.")


def spent_case() -> Case:
    """W1 armed on item 7, its wake gone (Orca deleted it after its run); the log starts empty."""
    c = armed_case()
    st = c.fake.load()
    st["automations"] = {}
    c.fake.save(st)
    c.fake.log_path.unlink()
    return c


def resent(c: Case, n: int, k: int) -> list:
    return c.close_wait(n, k, "re-sent", **RESENT)


def test_fix_round1() -> None:
    """Paths fix round 1 found: snooze, per-key sends, paging, reads, rewake, budget."""
    # M2: the latest Snoozed until line decides, whenever it was posted
    for label, lines, sends in (
            ("an undated line posted before the arm stops the send",
             ["Snoozed until 23:00 PT Nov 26 / 07:00 UTC Nov 27: waiting on David"], 0),
            ("an Unsnoozed line after it lets the send go",
             ["Snoozed until 23:00 PT Nov 26: waiting on David", "Unsnoozed: David answered"], 1),
            ("a later expired dated line ends it",
             ["Snoozed until tonight", "Snoozed until 2000-01-01T00:00:00Z: over"], 1),
            ("a line with a past date and no time zone still holds",
             ["Snoozed until 2020-01-01T00:00: no zone"], 0),
            ("a person's line counts", ["person:Snoozed until Monday: away"], 0),
            ("a person's Unsnoozed line ends the Head's line",
             ["Snoozed until Monday: away", "person:Unsnoozed: back"], 1),
            ("another bot's Unsnoozed line doesn't end it",
             ["Snoozed until Monday: away", "otherbot:Unsnoozed: back"], 0)):
        c = Case({7: {}})
        try:
            for line in lines:
                who, _, text = line.partition(":") if line.startswith(("person:", "otherbot:")) \
                    else ("", "", line)
                c.fake.fixture_comment(7, text, who == "person",
                                       "another-bot" if who == "otherbot" else BOT_ID)
            c.arm(7, 1)
            code, out, _ = c.run(*resent(c, 7, 1))
            msgs = len(c.fake.load()["messages"])
            check(f"snooze: {label}", msgs == sends and out.startswith(
                "CLAIMED item 7 W1: re-sent" if sends else "NOT SENT item 7 W1"), out)
        finally:
            c.close()

    # M3: no send under a key while an earlier wait under it may have sent
    c = armed_case()
    try:
        c.fake.fault(["orchestration", "send"], "after-error", code="delivery_unknown")
        code, out, _ = c.run(*resent(c, 7, 1))
        c.arm(7, 2)
        code2, out2, _ = c.run(*resent(c, 7, 2))
        disp = [e["data"]["text"] for e in c.fake.comments(7)
                if e["data"]["text"].startswith("Wake disposition, item 7 W2")]
        check("per key: W1's unclear send stops W2's re-send under the same key",
              out.startswith("SEND UNCLEAR") and out2.startswith("NOT SENT item 7 W2")
              and len(c.fake.load()["messages"]) == 1 and disp
              and disp[0].startswith("Wake disposition, item 7 W2: not settled.")
              and "no Sent receipt" in disp[0], out2)
    finally:
        c.close()
    for label, key, sends in (("W1 sent with a receipt", KEY, 2),
                              ("W1's unclear send was under another key",
                               f"VIL-1218/{WAIT_S}/Q4", 2)):
        c = armed_case()
        try:
            if key == KEY:
                c.run(*resent(c, 7, 1))
            else:
                c.fake.fault(["orchestration", "send"], "after-error", code="delivery_unknown")
                c.run(*resent(c, 7, 1))
            c.arm(7, 2, key=key)
            code, out, _ = c.run(*resent(c, 7, 2))
            check(f"per key: W2 re-sends when {label}", out.startswith("CLAIMED item 7 W2")
                  and len(c.fake.load()["messages"]) == sends, out)
        finally:
            c.close()
    c = Case({7: {"links": 47}, 8: {}})
    try:
        c.arm(7, 1)
        c.fake.fault(["orchestration", "send"], "after-error", code="delivery_unknown")
        c.run(*resent(c, 7, 1))
        code, out, _ = c.arm(7, 2)
        code2, out2, _ = c.arm(8, 1, **{"carried-from": "7/W2"})
        code3, out3, _ = c.run(*resent(c, 8, 1))
        check("per key: a wait carried from an item whose earlier wait sent unclear doesn't send",
              out.startswith("BLOCKED") and out2.startswith("ARMED item 8 W1")
              and out3.startswith("NOT SENT item 8 W1") and "item 7 W1" in out3
              and len(c.fake.load()["messages"]) == 1, f"{out} | {out2} | {out3}")
    finally:
        c.close()

    # M1: two reconciliations at once: the later prints DUPLICATE
    c = armed_case()
    try:
        c.run("claim", "--item", "7", "--wait", "W1")
        st = c.fake.load()
        for e in st["events"]:
            if e["kind"] == "linked" and e["data"]["links"] == ["file:head-wait/item-7/W1-closed"]:
                e["at"] -= 16 * 60 * 1000
        c.fake.save(st)
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "comment"], "pause", times=2, text_prefix="Wake disposition",
                     flag=str(flag))
        args = ("reconcile", "--item", "7", "--wait", "W1", "--text-file",
                c.write(7, 1, "final", "Evidence: e\nBlocker: b\nNext check: n\n"), "--final",
                "not-settled")
        x, y = c.popen(*args), c.popen(*args)
        both = wait_for_waiters(flag, 2)
        flag.write_text("")
        outs = sorted(p.communicate(timeout=60)[0].split("\n")[0] for p in (x, y))
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        first = min((e for e in c.fake.comments(7) if e["data"]["text"].startswith(
            "Wake disposition")), key=lambda e: int(e["id"][1:]))
        check("reconcile: two --final runs at once give one RECONCILED and one DUPLICATE; the "
              "first record counts", both and outs[0].startswith("DUPLICATE item 7 W1")
              and outs[1].startswith("RECONCILED item 7 W1")
              and out == f"CLOSED item 7 W1: closing record {first['id']}", f"{outs} | {out}")
        code, out, _ = c.arm(7, 2)
        check("reconcile: the next wait arms after a duplicate", out.startswith("ARMED item 7 W2"),
              out)
    finally:
        c.close()
    c = armed_case()
    try:
        c.run("claim", "--item", "7", "--wait", "W1")
        st = c.fake.load()
        for e in st["events"]:
            if e["kind"] == "linked" and e["data"]["links"] == ["file:head-wait/item-7/W1-closed"]:
                e["at"] -= 16 * 60 * 1000
        c.fake.save(st)
        c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", skip=1)
        code, out, _ = c.run("reconcile", "--item", "7", "--wait", "W1", "--text-file",
                             c.write(7, 1, "final", "Evidence: e\nBlocker: b\nNext check: n\n"),
                             "--final", "not-settled")
        check("reconcile: a failed read after the post -> UNCHECKED (exit 1)", code == 1
              and out.startswith("UNCHECKED item 7 W1"), out)
    finally:
        c.close()

    # M4: events past the first page
    for fillers, label in ((49, "the record on page 2, its marker on page 1"),
                           (60, "every W1 line on page 2")):
        c = Case({7: {}})
        try:
            for i in range(fillers):
                c.fake.fixture_comment(7, f"Note {i}.")
            code, out, _ = c.arm(7, 1)
            code2, out2, _ = c.run("check", "--item", "7", "--wait", "W1")
            code3, out3, _ = c.run(*c.close_wait(7, 1, "settled", "look"))
            code4, out4, _ = c.arm(7, 2)
            pages = [a for a in calls(c.fake.log(), "bot", "item", "show") if "--after" in a]
            check(f"paging: {label}: arm, check, close and the next arm read every page",
                  out.startswith("ARMED") and out2.startswith("OPEN item 7 W1: record")
                  and out3.startswith("CLAIMED item 7 W1: settled")
                  and out4.startswith("ARMED item 7 W2") and pages, f"{out2} | {out4}")
        finally:
            c.close()

    # Low 6: a show whose events miss a marker's link event is read again
    c = armed_case()
    try:
        c.fake.fault(["bot", "item", "show"], "hide-link", hide="head-wait/item-7/W1")
        n_log = len(c.fake.log())
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        shows = calls(c.fake.log()[n_log:], "bot", "item", "show")
        check("read: a marker link seen before its event is read again, so W1 reads OPEN with its "
              "record", out.startswith("OPEN item 7 W1: record") and len(shows) == 2, out)
    finally:
        c.close()

    # H1(a): a command's first read tries 3 times on an error that can pass
    for label, times, code_, want, sleeps in (
            ("two failures, then the read", 2, "items_unavailable", "OPEN item 7 W1", [15, 45]),
            ("three failures", 3, "items_unavailable", "UNREADABLE item 7: ", [15, 45]),
            ("an error that can't pass", 3, "not_found", "UNREADABLE item 7: ", [])):
        c = armed_case()
        try:
            c.fake.fault(["bot", "item", "show"], "error", code=code_, times=times,
                         message="No item 7 on this computer." if code_ == "not_found" else "x")
            slept = []
            with c.inproc() as hw:
                saved = hw.pause
                hw.pause = slept.append
                try:
                    code, out = in_main(hw, ["check", "--item", "7", "--wait", "W1"])
                finally:
                    hw.pause = saved
            check(f"retry: check on {label} -> {want.split()[0]}, pauses {sleeps}",
                  out.startswith(want) and slept == sleeps
                  and (code == 0) == want.startswith("OPEN"), out)
        finally:
            c.close()

    # H1: the budget: no Orca call starts once it is spent
    c = armed_case()
    try:
        with c.inproc() as hw:
            saved = hw.RUN_BUDGET_S
            hw.RUN_BUDGET_S = 59  # less than one call's 60 s
            n_log = len(c.fake.log())
            try:
                code, out = in_main(hw, ["check", "--item", "7", "--wait", "W1"])
            finally:
                hw.RUN_BUDGET_S = saved
        check("budget: a spent budget starts no Orca call and says so", code == 1
              and out.startswith("UNREADABLE item 7") and "are spent" in out
              and len(c.fake.log()) == n_log, out)
    finally:
        c.close()

    # H1(b): rewake
    c = armed_case()
    try:
        refs = c.fake.refs(7)
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: a wait whose wake is still due -> COVERED, nothing made", code == 0
              and out.startswith("COVERED item 7 W1") and len(c.fake.load()["automations"]) == 1,
              out)
        old = list(c.fake.load()["automations"])[0]
        st = c.fake.load()
        del st["automations"][old]  # the one-time wake ran and Orca deleted it
        c.fake.save(st)
        start = time.time()
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        autos = c.fake.load()["automations"]
        new = list(autos.values())[0] if autos else {}
        lines = [e["data"]["text"] for e in c.fake.comments(7)
                 if e["data"]["text"].startswith("Rewake, item 7 W1: wake ")]
        by = new.get("once", {}).get("by", 0) / 1000
        check("rewake: a wait whose wake is gone -> REWOKEN: one enabled one-time wake about 16 "
              "minutes out, a Rewake line, no link", code == 0
              and out.startswith("REWOKEN item 7 W1")
              and new.get("enabled") is True and start + 960 <= by <= start + 960 + 61
              and new.get("on") is None and len(lines) == 1 and new["id"] in lines[0]
              and c.fake.refs(7) == refs, out)
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        check("rewake: check names the new wake", f"wake {new.get('id')} at " in out, out)
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        check("rewake: restart sees the wait covered and the note not superseded",
              "ITEM 7" not in out, out)
        code, out, _ = c.run(*c.close_wait(7, 1, "settled", "notice"))
        check("rewake: a notice that settles the wait retires the rewake's wake",
              out.startswith("CLAIMED item 7 W1: settled") and f"RETIRED item 7 W1: wake "
              f"{new.get('id')}" in out and c.fake.load()["automations"][new["id"]]["enabled"]
              is False, out)
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: a wait with its closing record -> CLOSED, nothing made", code == 3
              and out.startswith("CLOSED item 7 W1: closing record"), out)
    finally:
        c.close()
    c = armed_case()
    try:  # the wake's own run: its target has passed and the wake still exists
        with c.inproc() as hw:
            real = hw.now_s
            hw.now_s = lambda: real() + 3600
            try:
                code, out = in_main(hw, ["rewake", "--item", "7", "--wait", "W1"])
            finally:
                hw.now_s = real
        check("rewake: inside the wake's own run (its target passed) -> REWOKEN", code == 0
              and out.startswith("REWOKEN item 7 W1"), out)
    finally:
        c.close()
    c = armed_case()
    try:  # a winner that stopped after its claim, its wake spent: the rewake reconciles later
        c.run("claim", "--item", "7", "--wait", "W1")
        st = c.fake.load()
        st["automations"] = {}
        c.fake.save(st)
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: a closed wait with no closing record and no wake -> REWOKEN",
              out.startswith("REWOKEN item 7 W1"), out)
    finally:
        c.close()
    for label, setup, want, code_ in (
            ("a create Orca refuses", lambda c: c.fake.fault(
                ["automations", "create"], "error", code="invalid_argument", message="no"),
             "UNCOVERED item 7 W1: no fresh wake", 1),
            ("a create read back disabled", lambda c: c.fake.fault(
                ["automations", "create"], "mutate", fields={"enabled": False}),
             "UNCOVERED item 7 W1: no fresh wake (verify", 1),
            ("a Rewake line that doesn't post", lambda c: c.fake.fault(
                ["bot", "item", "comment"], "error", code="invalid_argument",
                text_prefix="Rewake, item"),
             "UNRECORDED item 7 W1", 1),
            ("an item it can't read", lambda c: c.fake.fault(
                ["bot", "item", "show"], "error", code="not_found", message="No item 7."),
             "UNCOVERED item 7 W1: the item can't be read", 1),
            ("the most rewakes already", lambda c: claims(c, 8),
             "UNCOVERED item 7 W1: it has 8 rewake claims", 1)):
        c = armed_case()
        try:
            st = c.fake.load()
            st["automations"] = {}
            c.fake.save(st)
            setup(c)
            code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
            autos = c.fake.load()["automations"]
            check(f"rewake: {label} -> {want.split(':')[0]}", code == code_
                  and out.startswith(want) and all(not a["enabled"] for a in autos.values())
                  == (not want.startswith("UNRECORDED")), out)
        finally:
            c.close()
    c = Case({7: {}})
    try:
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: no W1 marker -> NO WAIT, nothing made", code == 3
              and out.startswith("NO WAIT item 7 W1") and not c.fake.load()["automations"], out)
        c.run("reserve", "--item", "7", "--wait", "W1")
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: a wait reserved with no record -> REFUSED to close-unarmed, nothing made",
              code == 3 and out.startswith("REFUSED item 7 W1: reserved with no record")
              and "close-unarmed" in out and not c.fake.load()["automations"], out)
    finally:
        c.close()
    c = armed_case()
    try:
        c.fake.fixture_status(7, "done")
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: a done item -> CLOSED, nothing made", code == 3
              and out.startswith("CLOSED item 7 W1: the item is done")
              and len(c.fake.load()["automations"]) == 1, out)
    finally:
        c.close()
    c = Case({7: {"links": 47}})
    try:
        c.arm(7, 1)
        c.fake.fixture_link(7, "/tmp/late-1")
        c.fake.fixture_link(7, "/tmp/late-2")
        c.run(*c.close_wait(7, 1, "settled", "notice"))
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: a wait blocked at the cap -> BLOCKED, nothing made", code == 3
              and out.startswith("BLOCKED item 7 W1") and len(c.fake.load()["automations"]) == 1,
              out)
    finally:
        c.close()
    c = armed_case()
    try:
        code, out, _ = c.run("check", "--item", "7")
        check("check: an item with an open wait, no --wait -> OPEN, exit 0", code == 0
              and out.startswith("OPEN item 7 W1: record"), out)
    finally:
        c.close()

    test_fix_round2()

    # Low 9: a cleanup error after a send doesn't replace the outcome line
    c = armed_case()
    try:
        with c.inproc() as hw:
            saved = hw._exec

            def exec_and_litter(argv, timeout):
                out = saved(argv, timeout)
                if argv[1:3] == ["orchestration", "send"]:
                    sub = Path(argv[argv.index("--body-file") + 1]).parent / "sub"
                    sub.mkdir()
                    (sub / "x").write_text("x")
                return out
            hw._exec = exec_and_litter
            try:
                code, out = in_main(hw, resent(c, 7, 1))
            finally:
                hw._exec = saved
        check("cleanup: a scratch directory that won't unlink after the send leaves the CLAIMED "
              "line", code == 0 and out.startswith("CLAIMED item 7 W1: re-sent"), out)
    finally:
        c.close()

    # Low 1 and Low 8
    c = Case({7: {}})
    try:
        bad = [c.run(name, "--item", "7", "--wait", "W1")[0] for name in ("record", "create",
                                                                           "waiting")]
        code, out, _ = c.run(*c.close_wait(7, 1, "settled", "look"))
        check("commands: record, create and waiting are gone (usage error, no Orca call)",
              bad == [2, 2, 2] and len(c.fake.log()) == 1, str(bad))
        check("exit: a REFUSED after a read exits 3, not 2", code == 3
              and out.startswith("REFUSED item 7 W1: no W1 marker"), out)
    finally:
        c.close()


def test_fix_round2() -> None:
    """Fix round 2: rewake holds like a re-send, and its limit holds when runs overlap."""
    for label, setup, why in (
            ("Needs you", lambda c: c.fake.fixture_status(7, "needs_you"),
             "the item reads Needs you"),
            ("Orca's snooze ahead", lambda c: c.fake.set_fields(
                7, snoozedUntil=int((time.time() + 3600) * 1000)), "Orca's snooze is ahead"),
            ("a Snoozed until line", lambda c: c.fake.fixture_comment(
                7, "Snoozed until 23:00 PT Nov 28 / 07:00 UTC Nov 29: away"),
             "a Snoozed until line e")):
        c = spent_case()
        try:
            setup(c)
            n_log = len(c.fake.log())
            code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
            new = c.fake.log()[n_log:]
            check(f"rewake held: {label} -> HELD saying why, no automations create call",
                  code == 3 and out.startswith(f"HELD item 7 W1: {why}") and "no wake made" in out
                  and not calls(new, "automations", "create")
                  and not calls(new, "bot", "item", "comment"), out)
        finally:
            c.close()

    for label, setup, why in (
            ("a snooze line", lambda c: c.fake.fixture_comment(
                7, "Snoozed until 23:00 PT Nov 28 / 07:00 UTC Nov 29: away"),
             "a Snoozed until line e"),
            ("Needs you", lambda c: c.fake.fixture_status(7, "needs_you"),
             "the item reads Needs you"),
            ("the item closed", lambda c: c.fake.fixture_status(7, "done"), "the item is done"),
            ("a closing record", lambda c: (
                c.fake.fixture_link(7, "head-wait/item-7/W1-closed"), c.fake.fixture_comment(
                    7, "Wake disposition, item 7 W1: settled. Trigger: look.")),
             "closing record e")):
        c = spent_case()
        try:  # the first read is clear; the hold lands while the claim is being posted
            flag = c.root / "go"
            c.fake.fault(["bot", "item", "comment"], "pause", text_prefix="Rewake claim",
                         flag=str(flag))
            x = c.popen("rewake", "--item", "7", "--wait", "W1")
            paused = wait_for_waiters(flag, 1)
            setup(c)
            flag.write_text("")
            out, _ = x.communicate(timeout=60)
            lines = [e for e in c.fake.comments(7)
                     if e["data"]["text"].startswith("Rewake claim, item 7 W1:")]
            word = "HELD" if why.startswith(("a Snoozed", "the item reads")) else "CLOSED"
            check(f"rewake after its claim: {label} -> {word}, the claim posted and spent, no "
                  "automations create call", paused and x.returncode == 3 and len(lines) == 1
                  and out.startswith(f"{word} item 7 W1: {why}") and "claim is spent" in out
                  and not calls(c.fake.log(), "automations", "create"), out)
        finally:
            c.close()

    c = spent_case()
    try:  # two callers each read seven claims; exactly one creates
        claims(c, 7)
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "comment"], "pause", times=2, text_prefix="Rewake claim",
                     flag=str(flag))
        x = c.popen("rewake", "--item", "7", "--wait", "W1")
        y = c.popen("rewake", "--item", "7", "--wait", "W1")
        both = wait_for_waiters(flag, 2)
        flag.write_text("")
        outs = sorted(p.communicate(timeout=60)[0].split("\n")[0] for p in (x, y))
        made = calls(c.fake.log(), "automations", "create")
        lines = [e for e in c.fake.comments(7)
                 if e["data"]["text"].startswith("Rewake claim, item 7 W1:")]
        check("rewake limit: two callers that each read seven claims -> exactly one creates "
              "(REWOKEN), the other NOT CLAIMED", both and len(made) == 1 and len(lines) == 9
              and outs[0].startswith("NOT CLAIMED item 7 W1") and outs[1].startswith(
                  "REWOKEN item 7 W1"), str(outs))
        st = c.fake.load()
        st["automations"] = {}  # that wake ran too
        c.fake.save(st)
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake limit: after that, a later caller makes nothing", code == 1
              and out.startswith("UNCOVERED item 7 W1: it has 9 rewake claims and gets at most 8")
              and len(calls(c.fake.log(), "automations", "create")) == 1, out)
    finally:
        c.close()

    c = spent_case()
    try:  # an uncertain create still counts against the limit
        claims(c, 7)
        c.fake.fault(["automations", "create"], "timeout")
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        n_log = len(c.fake.log())
        code2, out2, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake limit: a create with no answer counts (its claim), so the next caller "
              "makes nothing", out.startswith("UNCOVERED item 7 W1: no fresh wake")
              and "counts" in out and out2.startswith("UNCOVERED item 7 W1: it has 8 rewake")
              and not calls(c.fake.log()[n_log:], "automations", "create"), out + " | " + out2)
    finally:
        c.close()

    for label, fault, want, creates in (
            ("a claim that lands and then errors is found by its nonce",
             dict(mode="after-error", code="items_unavailable"), "REWOKEN item 7 W1", 1),
            ("an unclear claim the read after doesn't show",
             dict(mode="error", code="items_unavailable"), "UNCOVERED item 7 W1: the rewake "
             "claim's answer was unclear (items_unavailable: stubbed) and the read after it "
             "doesn't show it; no wake made, and the claim counts if it landed", 0),
            ("a claim Orca refuses", dict(mode="error", code="invalid_argument",
                                          message="no"), "UNCOVERED item 7 W1: the rewake "
             "claim did not post", 0)):
        c = spent_case()
        try:
            c.fake.fault(["bot", "item", "comment"], fault.pop("mode"), text_prefix="Rewake claim",
                         **fault)
            code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
            check(f"rewake claim: {label} -> {want.split(' item')[0]}", out.startswith(want)
                  and len(calls(c.fake.log(), "automations", "create")) == creates, out)
        finally:
            c.close()
    c = spent_case()
    try:  # a read after the claim that doesn't show it: its place is unknown
        c.fake.fault(["bot", "item", "show"], "hide-comment", hide="Rewake claim", skip=1)
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake claim: a read after the claim that doesn't show it -> UNCOVERED, nothing "
              "created", code == 1 and out.startswith("UNCOVERED item 7 W1: claim e")
              and "doesn't show it" in out
              and not calls(c.fake.log(), "automations", "create"), out)
    finally:
        c.close()
    c = spent_case()
    try:  # an item closed and reopened after the record doesn't hold: a wake closes the wait
        c.fake.fixture_status(7, "done")
        c.fake.fixture_status(7, "in_progress")
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: an item closed and reopened after the record isn't held (REWOKEN)",
              out.startswith("REWOKEN item 7 W1"), out)
    finally:
        c.close()
    c = spent_case()
    try:  # a wait at the limit says so now, even under a hold
        claims(c, 8)
        c.fake.fixture_comment(7, "Snoozed until 23:00 PT Nov 28: away")
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: a wait at the limit under a hold -> UNCOVERED now, not HELD", code == 1
              and out.startswith("UNCOVERED item 7 W1: it has 8 rewake claims"), out)
    finally:
        c.close()
    c = armed_case()
    try:  # a hold with a wake still due reads COVERED
        c.fake.fixture_comment(7, "Snoozed until 23:00 PT Nov 28: away")
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake: a hold with the wake still due -> COVERED, not HELD", code == 0
              and out.startswith("COVERED item 7 W1"), out)
    finally:
        c.close()
    c = spent_case()
    try:
        c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", skip=1)
        code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
        check("rewake claim: a failed read after the claim -> UNCOVERED, nothing created",
              code == 1 and out.startswith("UNCOVERED item 7 W1: claim e")
              and not calls(c.fake.log(), "automations", "create"), out)
    finally:
        c.close()


def wake_named(c: Case, name: str) -> str:
    return [a for a, v in c.fake.load()["automations"].items() if v["name"] == name][0]


def test_review_round1() -> None:
    """MergeWren round 1 on PR 130: retire and close-unarmed act only on this wait's wake;
    restart covers done and canceled items and never reads a cut list as complete; a marker
    link that keeps missing its event is a failed read."""
    # 6723c70#1: retire refuses a wake no line of this wait names, with no automations edit
    c = Case({7: {}, 8: {}})
    try:
        c.arm(7, 1)
        c.arm(8, 1)
        mine, other = wake_named(c, "Item 7 W1"), wake_named(c, "Item 8 W1")
        for label, wake in (("another item's wake", other), ("an unknown id", str(uuid.uuid4()))):
            n_log = len(c.fake.log())
            code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", wake)
            check(f"retire: {label} -> REFUSED, exit 3, no automations edit",
                  code == 3 and out.startswith("REFUSED item 7 W1") and "nothing edited" in out
                  and not calls(c.fake.log()[n_log:], "automations", "edit")
                  and c.fake.load()["automations"][other]["enabled"] is True, out)
        code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", mine)
        check("retire: the wait's own Armed wake still retires", code == 0
              and out.startswith("RETIRED item 7 W1"), out)
    finally:
        c.close()
    c = Case({7: {}})
    try:  # a wake named only by the UNARMED and Retire unverified lines of a failed arm
        c.fake.fault(["automations", "create"], "mutate", fields={"enabled": "yes"})
        c.fake.fault(["automations", "edit"], "noop")
        code, out, _ = c.arm(7, 1)
        wake = list(c.fake.load()["automations"])[0]
        code2, out2, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", wake)
        check("retire: a wake named by the wait's UNARMED line retires by hand after an "
              "unverified retire", out.startswith("UNARMED item 7 W1") and "UNVERIFIED" in out
              and code2 == 0 and out2.startswith("RETIRED item 7 W1"), f"{out} | {out2}")
    finally:
        c.close()
    c = Case({7: {}})
    try:  # the UNARMED line alone names it: its retire was confirmed, so no Retire unverified line
        c.fake.fault(["automations", "create"], "mutate", fields={"enabled": "yes"})
        code, out, _ = c.arm(7, 1)
        wake = list(c.fake.load()["automations"])[0]
        code2, out2, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", wake)
        check("retire: a wake named only by the wait's UNARMED line is the wait's",
              out.startswith("UNARMED item 7 W1") and not [
                  e for e in c.fake.comments(7)
                  if e["data"]["text"].startswith("Retire unverified")]
              and code2 == 0 and out2.startswith("RETIRED item 7 W1"), f"{out} | {out2}")
    finally:
        c.close()
    c = Case({7: {}})
    try:  # which lines count: this wait's, the item's bot's, after the reservation
        early = str(uuid.uuid4())
        c.fake.fixture_comment(7, f"UNARMED, item 7 W1: manual; wake {early}.\nOrca: x")
        c.arm(7, 1)
        ids = {name: str(uuid.uuid4()) for name in ("mine", "w2", "bot")}
        c.fake.fixture_comment(7, f"Retire unverified, item 7 W1: wake {ids['mine']}.\nOrca: x")
        c.fake.fixture_comment(7, f"Retire unverified, item 7 W2: wake {ids['w2']}.\nOrca: x")
        c.fake.fixture_comment(7, f"Retire unverified, item 7 W1: wake {ids['bot']}.\nOrca: x",
                               actor_bot="another-bot")
        code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", ids["mine"])
        check("retire: a wake named only by the wait's Retire unverified line is the wait's (GONE: "
              "the edit ran)", code == 0 and out.startswith("GONE item 7 W1"), out)
        for label, wake in (("W2's line", ids["w2"]), ("another bot's line", ids["bot"]),
                            ("a line before the reservation", early)):
            n_log = len(c.fake.log())
            code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", wake)
            check(f"retire: a wake named only by {label} -> REFUSED, no automations edit",
                  code == 3 and out.startswith("REFUSED item 7 W1")
                  and not calls(c.fake.log()[n_log:], "automations", "edit"), out)
    finally:
        c.close()
    c = armed_case()
    try:
        c.fake.fault(["bot", "item", "show"], "error", code="not_found",
                     message="No item 7 on this computer.")
        n_log = len(c.fake.log())
        code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id",
                             list(c.fake.load()["automations"])[0])
        check("retire: an item it can't read -> UNREADABLE, exit 1, no automations edit",
              code == 1 and out.startswith("UNREADABLE item 7 W1")
              and not calls(c.fake.log()[n_log:], "automations", "edit"), out)
    finally:
        c.close()

    # The sweep: close-unarmed --wake-id acts only on a wake Orca shows for this wait
    c = Case({7: {}, 8: {}})
    try:
        c.arm(8, 1)
        paused = cut_arm(c, 7, 1)
        other, cut = wake_named(c, "Item 8 W1"), wake_named(c, "Item 7 W1")
        n_log = len(c.fake.log())
        code, out, _ = c.run("close-unarmed", "--item", "7", "--wait", "W1", "--step", "manual",
                             "--wake-id", other)
        new = c.fake.log()[n_log:]
        check("close-unarmed: --wake-id of another item's wake -> REFUSED, nothing linked, "
              "posted or edited", paused and code == 3 and out.startswith("REFUSED item 7 W1")
              and not calls(new, "bot", "item", "link") and not calls(new, "bot", "item", "comment")
              and not calls(new, "automations", "edit")
              and c.fake.load()["automations"][other]["enabled"] is True, out)
        code, out, _ = c.run("close-unarmed", "--item", "7", "--wait", "W1", "--step", "manual",
                             "--wake-id", cut)
        check("close-unarmed: --wake-id of the cut arm's own wake -> UNARMED and RETIRED",
              out.startswith("UNARMED item 7 W1") and "RETIRED" in out
              and c.fake.load()["automations"][cut]["enabled"] is False, out)
    finally:
        c.close()
    c = Case({7: {}})
    try:  # another bot's automation with W1's prompt, a gone id, and a show that fails
        paused = cut_arm(c, 7, 1)
        st = c.fake.load()
        forged = str(uuid.uuid4())
        st["automations"][forged] = {
            "id": forged, "name": "Item 7 W1", "enabled": True, "once": {"by": 1}, "on": None,
            "prompt": HW.wake_prompt(7, 1, "2099-01-01T00:00:00+00:00"),
            "bot": {"botId": "another-bot", "runsIn": "chat"}}
        c.fake.save(st)
        cut = [a for a in c.fake.load()["automations"] if a != forged][0]
        for label, wake, fault, want, exit_ in (
                ("another bot's wake with W1's prompt", forged, None, "REFUSED", 3),
                ("a gone wake", str(uuid.uuid4()), None, "REFUSED", 3),
                ("a show that fails", cut, "items_unavailable", "UNREADABLE", 1)):
            if fault:
                c.fake.fault(["automations", "show"], "error", code=fault, message="x")
            n_log = len(c.fake.log())
            code, out, _ = c.run("close-unarmed", "--item", "7", "--wait", "W1", "--step",
                                 "manual", "--wake-id", wake)
            new = c.fake.log()[n_log:]
            check(f"close-unarmed: --wake-id, {label} -> {want}, exit {exit_}, nothing written",
                  paused and code == exit_ and out.startswith(f"{want} item 7 W1")
                  and not calls(new, "bot", "item", "link")
                  and not calls(new, "bot", "item", "comment")
                  and not calls(new, "automations", "edit"), out)
    finally:
        c.close()

    # 6723c70#2: restart reads done and canceled items that show a marker
    c = Case({7: {}, 8: {}, 9: {}, 10: {}})
    try:
        for n in (7, 8, 9):
            c.arm(n, 1)
        c.run("claim", "--item", "7", "--wait", "W1")  # claimed, no closing record
        c.run(*c.close_wait(9, 1, "settled", "look"))  # its closing record
        for n, status in ((7, "done"), (8, "canceled"), (9, "done"), (10, "done")):
            c.fake.fixture_status(n, status)
        n_log = len(c.fake.log())
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        shown = {a[4] for a in calls(c.fake.log()[n_log:], "bot", "item", "show")}
        check("restart: a done item's claimed wait with no closing record is listed",
              code == 0 and out.startswith("RESTART") and
              "ITEM 7 W1: the item is done; W1 is closed with no closing record" in out, out)
        check("restart: a canceled item's reserved wait with no closing record is listed",
              "ITEM 8 W1: the item is canceled; W1 was never closed, so it has no closing record"
              in out, out)
        check("restart: a done item whose wait has its closing record adds nothing, and a done "
              "item with no marker isn't read", "ITEM 9" not in out and "10" not in shown
              and {"7", "8", "9"} <= shown, f"{out} | {sorted(shown)}")
    finally:
        c.close()

    c = Case({7: {"links": 47}, 8: {}})
    try:  # a done item's blocked wait and a canceled item's stray marker
        c.arm(7, 1)
        c.fake.fixture_link(7, "/tmp/late-1")
        c.fake.fixture_link(7, "/tmp/late-2")
        c.run(*c.close_wait(7, 1, "re-sent", body="Q.\n",
                            text="Evidence: e\nBlocker: b\nNext check: n\n"))
        c.fake.fixture_link(8, "head-wait/item-8/W1-closed")
        c.fake.fixture_status(7, "done")
        c.fake.fixture_status(8, "canceled")
        code, out, _ = c.run("restart", "--bot", BOT_NAME)
        check("restart: a done item's blocked wait and a canceled item's stray marker are listed",
              code == 0 and "ITEM 7 W1: the item is done; W1 is blocked at the link cap (" in out
              and "not carried to a fresh item" in out
              and "ITEM 8 W1: W1-closed is linked with no W1 (a stray marker)" in out, out)
    finally:
        c.close()

    # 6723c70#2: the item list cut at its page limit is INCOMPLETE, never RESTART
    for limit, want, exit_ in ((1, "INCOMPLETE RESTART", 1), (2, "RESTART", 0)):
        c = Case({7: {}, 8: {}})
        try:
            st = c.fake.load()
            st["list_page"] = 1
            c.fake.save(st)
            with c.inproc() as hw:
                saved = hw.SHOW_PAGES_MAX
                hw.SHOW_PAGES_MAX = limit
                try:
                    code, out = in_main(hw, ["restart", "--bot", BOT_NAME])
                finally:
                    hw.SHOW_PAGES_MAX = saved
            check(f"restart: two one-item pages under a {limit}-page limit -> {want}, exit {exit_}",
                  code == exit_ and out.startswith(want + " ")
                  and ("ITEM LIST: stopped at 1 pages" in out) == (limit == 1), out)
        finally:
            c.close()

    # The sweep: a marker link that misses its event in all three reads is a failed read
    c = armed_case()
    try:
        c.fake.fault(["bot", "item", "show"], "hide-link", hide="head-wait/item-7/W1", times=3)
        with c.inproc() as hw:
            item, why = hw.read_item(7)
        check("read: a marker link without its event in 3 reads -> no item, a reason",
              item is None and "without its linked event in 3 reads" in (why or ""), str(why))
        c.fake.fault(["bot", "item", "show"], "hide-link", hide="head-wait/item-7/W1", times=3)
        slept = []
        with c.inproc() as hw:
            saved = hw.pause
            hw.pause = slept.append
            try:
                code, out = in_main(hw, ["check", "--item", "7", "--wait", "W1"])
            finally:
                hw.pause = saved
        check("read: that failed read can pass, so check tries again after 15 s and reads OPEN",
              code == 0 and out.startswith("OPEN item 7 W1: record") and slept == [15], out)
    finally:
        c.close()


def test_review_round2() -> None:
    """MergeWren round 2 on PR 130: an unclear Waiting write whose read-back fails leaves the wake
    armed (ARM UNCLEAR) and closes nothing; the wake's own run handles the wait either way."""
    for label, mode, status in (("landed", "after-error", "waiting"),
                                ("did not land", "error", "in_progress")):
        c = Case({7: {}})
        try:
            c.fake.fault(["bot", "item", "set"], mode, code="items_unavailable")
            # shows: the arm's first read, step 4's fresh read, then the read-back, which fails
            c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", skip=2)
            code, out, _ = c.arm(7, 1)
            st = c.fake.load()
            wake = list(st["automations"])[0]
            texts = [e["data"]["text"] for e in c.fake.comments(7)]
            armed = [t for t in texts if t.startswith("Armed, item 7 W1:")]
            check(f"arm unclear ({label}): ARM UNCLEAR, exit 1, an Arm unclear line naming the "
                  "wake, the wake left enabled, no claim, no UNARMED line, no automations edit",
                  code == 1 and out.startswith("ARM UNCLEAR item 7 W1") and f"wake {wake}" in out
                  and [t for t in texts if t.startswith(
                      f"Arm unclear, item 7 W1: Waiting write unclear and read-back failed; wake "
                      f"{wake} left armed.")]
                  and st["automations"][wake]["enabled"] is True
                  and "head-wait/item-7/W1-closed" not in c.fake.refs(7)
                  and not [t for t in texts if t.startswith("UNARMED")]
                  and not calls(c.fake.log(), "automations", "edit")
                  and st["items"]["7"]["status"] == status
                  and bool(armed) == (status == "waiting"), out)
            code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
            check(f"arm unclear ({label}): the wake's check reads the wait OPEN with its record "
                  "and that wake", code == 0 and out.startswith("OPEN item 7 W1: record")
                  and f"wake {wake} at" in out, out)
            code, out, _ = c.run("rewake", "--item", "7", "--wait", "W1")
            code2, out2, _ = c.run("restart", "--bot", BOT_NAME)
            check(f"arm unclear ({label}): rewake reads that wake COVERED and restart doesn't "
                  "flag it", code == 0 and out.startswith("COVERED item 7 W1")
                  and "ITEM 7 W1: open, and its wake" not in out2, f"{out} | {out2}")
            code, out, _ = c.run(*c.close_wait(7, 1, "settled", "wake"))
            disp = [t for t in (e["data"]["text"] for e in c.fake.comments(7))
                    if t.startswith("Wake disposition, item 7 W1:")]
            check(f"arm unclear ({label}): the wake's close claims W1 and posts its disposition",
                  code == 0 and out.startswith("CLAIMED item 7 W1: settled") and len(disp) == 1
                  and "head-wait/item-7/W1-closed" in c.fake.refs(7), out)
        finally:
            c.close()
    c = Case({7: {}})
    try:  # not landed: a notice's settled close retires the Arm unclear wake; retire accepts it
        c.fake.fault(["bot", "item", "set"], "error", code="items_unavailable")
        c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", skip=2)
        c.arm(7, 1)
        wake = list(c.fake.load()["automations"])[0]
        code, out, _ = c.run(*c.close_wait(7, 1, "settled", "look"))
        check("arm unclear (did not land): a look's settled close retires the Arm unclear wake",
              code == 0 and out.startswith("CLAIMED item 7 W1: settled") and "RETIRED" in out
              and c.fake.load()["automations"][wake]["enabled"] is False, out)
        code, out, _ = c.run("retire", "--item", "7", "--wait", "W1", "--id", wake)
        check("arm unclear (did not land): retire takes the wake the Arm unclear line names",
              code == 0 and out.startswith("RETIRED item 7 W1"), out)
    finally:
        c.close()
    c = Case({7: {}})
    try:  # not landed: close-unarmed and reconcile --final unarmed leave it to its wake
        c.fake.fault(["bot", "item", "set"], "error", code="items_unavailable")
        c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", skip=2)
        c.arm(7, 1)
        n_log = len(c.fake.log())
        code, out, _ = c.run("close-unarmed", "--item", "7", "--wait", "W1", "--step", "manual")
        check("arm unclear (did not land): close-unarmed refuses it, nothing linked or posted",
              code == 3 and out.startswith("REFUSED item 7 W1: it has an Arm unclear line")
              and not calls(c.fake.log()[n_log:], "bot", "item", "link")
              and not calls(c.fake.log()[n_log:], "bot", "item", "comment"), out)
        c.run("claim", "--item", "7", "--wait", "W1")  # a winner that stopped
        code, out, _ = c.run("reconcile", "--item", "7", "--wait", "W1", "--text-file", c.write(
            7, 1, "final", "Evidence: e\nBlocker: none\nNext check: none\n"), "--final", "unarmed")
        check("arm unclear (did not land): reconcile --final unarmed refuses it",
              code == 3 and out.startswith("REFUSED item 7 W1: it has an Arm unclear line"), out)
    finally:
        c.close()
    c = Case({7: {"links": 47}, 8: {}})
    try:  # a carry whose arm ends ARM UNCLEAR still gets its Carried line: the new wait is live
        c.arm(7, 1)
        c.fake.fixture_link(7, "/tmp/late-1")
        c.fake.fixture_link(7, "/tmp/late-2")
        c.run(*c.close_wait(7, 1, "re-sent", body="Q.\n",
                            text="Evidence: e\nBlocker: b\nNext check: n\n"))
        c.fake.fault(["bot", "item", "set"], "error", code="items_unavailable")
        c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", skip=2, ref="8")
        code, out, _ = c.arm(8, 1, **{"carried-from": "7/W1"})
        carried = [e["data"]["text"] for e in c.fake.comments(7)
                   if e["data"]["text"].startswith("Carried, item 7 W1: to item 8 W1")]
        check("arm unclear: with --carried-from, the old item gets its Carried line",
              code == 1 and out.startswith("ARM UNCLEAR item 8 W1") and len(carried) == 1
              and "Carried line on item 7: e" in out, out)
    finally:
        c.close()
    c = Case({7: {}})
    try:
        c.fake.fault(["bot", "item", "set"], "error", code="items_unavailable")
        c.fake.fault(["bot", "item", "show"], "error", code="items_unavailable", skip=2)
        c.fake.fault(["bot", "item", "comment"], "error", code="items_unavailable",
                     text_prefix="Arm unclear")
        code, out, _ = c.arm(7, 1)
        check("arm unclear: an Arm unclear line that doesn't post is said in the first line, and "
              "nothing else is written", code == 1 and out.startswith("ARM UNCLEAR item 7 W1")
              and "the Arm unclear line did not post" in out.split("\n")[0]
              and "head-wait/item-7/W1-closed" not in c.fake.refs(7)
              and list(c.fake.load()["automations"].values())[0]["enabled"] is True, out)
    finally:
        c.close()


OTHER_S = "33333333-3333-4333-8333-333333333333"            # another Director's session
OTHER_ADDR = f"orca_session_id:{OTHER_S}"
PR_KEY = "villavicencio/skills-scratch#5@" + "a1" * 20      # a merge handoff's key
PR_KEY_NEW = "villavicencio/skills-scratch#5@" + "b2" * 20  # the same PR at a new reviewed head
HANDOFF = ("Merge handoff, VIL-1219: " + PR_KEY + ". Record: https://linear.app/x/issue/VIL-1219"
           "#comment-1. Merge it under dv:director-mode's \"Merge and clean up\".\n")
HELD = [{"code": "recipient_delivery_held", "recipient": OWNER_ADDR,
         "message": f"Queued behind an open prompt; {OWNER_ADDR} sees it after the prompt is "
                    "answered."}]


def set_pr(c: Case, key: str = PR_KEY, state: str = "OPEN", head: str | None = None) -> None:
    """What the fake gh's `pr view` reads for the key's PR: open at the key's commit unless told."""
    pr, sha = key.split("@")
    st = c.fake.load()
    st.setdefault("prs", {})[pr] = {"state": state, "headRefOid": head or sha}
    c.fake.save(st)


def handoff_case(n: int = 7, key: str = PR_KEY, **items) -> Case:
    """W1 armed on item n for a merge handoff: the owner is the record's Merger (the Director),
    the waiting session the record's Manager. The PR reads open at the key's commit."""
    c = Case({n: items})
    set_pr(c, key)
    code, out, _ = c.arm(n, 1, key=key, ticket="VIL-1219")
    assert out.startswith("ARMED"), out
    return c


def handoff_resent(c: Case, n: int, k: int) -> list:
    return c.close_wait(n, k, "re-sent", "wake",
                        "Evidence: no Merge handoff taken line from the Merger; the PR is open.\n"
                        "Blocker: no acknowledgement by the deadline\n"
                        "Next check: W2 15 minutes after the re-send\n", HANDOFF)


def disposition(c: Case, n: int, k: int) -> list:
    return [e["data"]["text"] for e in c.fake.comments(n)
            if e["data"]["text"].startswith(f"Wake disposition, item {n} W{k}")]


def test_merge_handoff() -> None:
    """VIL-1219: a merge handoff's wait (a PR key) recovers through the same Merger once and only
    while the PR is open at the reviewed head, holds for another Merger, arms a timed recheck
    with no Orca address, records a queued re-send as queued, and never merges."""
    # a missed acknowledgement: the wake re-sends the handoff once, to the Merger's address
    c = handoff_case()
    try:
        code, out, _ = c.run(*handoff_resent(c, 7, 1))
        msgs = c.fake.load()["messages"]
        check("merge handoff: a missed acknowledgement re-sends the handoff once, to the record's "
              "Merger, under its PR key", code == 0 and out.startswith("CLAIMED item 7 W1: re-sent")
              and len(msgs) == 1 and msgs[0]["to"] == OWNER_ADDR
              and msgs[0]["subject"] == "Re-sent by the Head: item 7 W1"
              and msgs[0]["body"].startswith(f"Re-sent by the Head: item 7 W1. Key: {PR_KEY}. "
                                             "Ticket: VIL-1219.")
              and HANDOFF in msgs[0]["body"], out)
        # recovery happens once: a later wait under the same PR key sends nothing
        code, out, _ = c.arm(7, 2, key=PR_KEY, ticket="VIL-1219")
        code2, out2, _ = c.run(*c.close_wait(7, 2, "re-sent", "wake",
                                             "Evidence: still no acknowledgement.\nBlocker: b\n"
                                             "Next check: W3\n", HANDOFF))
        disp = disposition(c, 7, 2)
        check("merge handoff: W2 under the same PR key, after W1's re-send with its receipt, is "
              "NOT SENT and recorded not settled (a merge handoff is re-sent once)",
              out.startswith("ARMED item 7 W2") and out2.startswith("NOT SENT item 7 W2")
              and len(c.fake.load()["messages"]) == 1 and disp
              and disp[0].startswith("Wake disposition, item 7 W2: not settled.")
              and "a merge handoff is re-sent once" in disp[0], out2)
        # the hold: W2 closes not settled when the Merger can't act, and W3 arms as the next check
        code3, out3, _ = c.arm(7, 3, key=PR_KEY, ticket="VIL-1219")
        code4, out4, _ = c.run(*c.close_wait(
            7, 3, "not-settled", "wake",
            "Evidence: W1's re-send was queued; no Merge handoff taken line.\n"
            "Blocker: the Merger can't act: its chat is behind an open prompt\n"
            "Next check: W4 in 60 minutes\n"))
        code5, out5, _ = c.arm(7, 4, key=PR_KEY, ticket="VIL-1219")
        check("merge handoff: a hold closes not settled with its blocker and arms the next "
              "bounded check, with no send", out3.startswith("ARMED item 7 W3")
              and out4.startswith("CLAIMED item 7 W3: not settled")
              and out5.startswith("ARMED item 7 W4")
              and len(c.fake.load()["messages"]) == 1, f"{out3} | {out4} | {out5}")
    finally:
        c.close()

    # a new reviewed head is a new key, and a question key keeps its old rule
    c = handoff_case()
    try:
        c.run(*handoff_resent(c, 7, 1))
        set_pr(c, PR_KEY_NEW)
        c.arm(7, 2, key=PR_KEY_NEW, ticket="VIL-1219")
        code, out, _ = c.run(*handoff_resent(c, 7, 2))
        check("merge handoff: a later record's key (a new reviewed head) can be re-sent once too",
              out.startswith("CLAIMED item 7 W2: re-sent") and len(c.fake.load()["messages"]) == 2,
              out)
    finally:
        c.close()

    # Q3 change 1: the same reviewed head with another Merger (a new Director after an
    # announcement) is held, never re-handed: no send to that session, with or without an
    # earlier re-send to the first Merger
    new_owner = {"owner": OTHER_ADDR, "owner-session": OTHER_S}
    for label, first in (("after the first Merger's re-send", "re-sent"),
                         ("with no re-send before it", "not-settled")):
        c = handoff_case()
        try:
            c.fake.save({**c.fake.load(), "sessions": {OWNER_S: True, WAIT_S: True,
                                                       OTHER_S: True}})
            if first == "re-sent":
                c.run(*handoff_resent(c, 7, 1))
            else:
                c.run(*c.close_wait(7, 1, "not-settled", "wake",
                                    "Evidence: no acknowledgement yet.\nBlocker: not yet\n"
                                    "Next check: W2\n"))
            sent_before = len(c.fake.load()["messages"])
            code, out, _ = c.arm(7, 2, key=PR_KEY, ticket="VIL-1219", **new_owner)
            code2, out2, _ = c.run(*handoff_resent(c, 7, 2))
            msgs = c.fake.load()["messages"]
            disp = disposition(c, 7, 2)
            check(f"merge handoff (Q3 change 1): another Merger at the same reviewed head, {label}, "
                  "is NOT SENT and recorded not settled (held, not re-handed)",
                  out.startswith("ARMED item 7 W2") and out2.startswith("NOT SENT item 7 W2")
                  and len(msgs) == sent_before and not any(m["to"] == OTHER_ADDR for m in msgs)
                  and disp and disp[0].startswith("Wake disposition, item 7 W2: not settled.")
                  and "names another Merger" in disp[0] and "held, not re-handed" in disp[0],
                  f"{out} | {out2}")
        finally:
            c.close()

    # Q3 change 2: the re-send goes only while the PR reads OPEN at the reviewed head; a changed
    # head (or a merged, closed or unreadable PR) reaches not settled with no send
    for label, pr in (("a changed head", {"head": "c3" * 20}),
                      ("merged at the reviewed head", {"state": "MERGED"}),
                      ("closed at the reviewed head", {"state": "CLOSED"}),
                      ("unreadable", None)):
        c = handoff_case()
        try:
            if pr is None:
                c.fake.save({**c.fake.load(), "gh_fail": True})
            else:
                set_pr(c, **pr)
            code, out, _ = c.run(*handoff_resent(c, 7, 1))
            disp = disposition(c, 7, 1)
            calls_gh = c.fake.gh_log()
            want = ("can't be read" if pr is None else "not OPEN at the reviewed head")
            check(f"merge handoff (Q3 change 2): the PR {label} stops the re-send; NOT SENT, not "
                  "settled, with the PR's state in the reason",
                  out.startswith("NOT SENT item 7 W1") and not c.fake.load()["messages"]
                  and disp and disp[0].startswith("Wake disposition, item 7 W1: not settled.")
                  and want in disp[0] and not any(l.startswith("Re-send, item 7 W1")
                                                  for l in (e["data"]["text"]
                                                            for e in c.fake.comments(7)))
                  and calls_gh == [["pr", "view", "5", "--repo=villavicencio/skills-scratch",
                                    "--json", "state,headRefOid"]], f"{out} | {calls_gh}")
        finally:
            c.close()

    # Q3 change 3: a Merger (or Manager) with no Orca address still arms a timed recheck under a
    # PR key; it never sends, and the next recheck arms after it
    for label, over in (("the Merger", {"owner": "none", "owner-session": "none"}),
                        ("the Manager", {"waiting-session": "none"})):
        c = Case({7: {}})
        try:
            set_pr(c)
            code, out, _ = c.arm(7, 1, key=PR_KEY, ticket="VIL-1219", **over)
            rec = [e["data"]["text"] for e in c.fake.comments(7)
                   if e["data"]["text"].startswith("Wait record, item 7 W1. ")]
            autos = list(c.fake.load()["automations"].values())
            code2, out2, _ = c.run("check", "--item", "7", "--wait", "W1")
            code3, out3, _ = c.run(*handoff_resent(c, 7, 1))
            disp = disposition(c, 7, 1)
            shows = [a for a in c.fake.log() if a[:2] == ["agent", "show"]]
            code4, out4, _ = c.arm(7, 2, key=PR_KEY, ticket="VIL-1219", **over)
            check(f"merge handoff (Q3 change 3): {label} with no Orca address arms a timed "
                  "recheck (a one-time wake), and its re-sent close is NOT SENT, not settled, "
                  "with no send and the next recheck armed",
                  out.startswith("ARMED item 7 W1") and len(rec) == 1
                  and ("Owner: none (session none)" in rec[0] if "owner" in over
                       else "Waiting work: session none." in rec[0])
                  and len(autos) == 1 and autos[0].get("once")
                  and out2.startswith("OPEN item 7 W1")
                  and out3.startswith("NOT SENT item 7 W1") and not c.fake.load()["messages"]
                  and disp and disp[0].startswith("Wake disposition, item 7 W1: not settled.")
                  and "no Orca address" in disp[0] and "timed recheck" in disp[0]
                  and not any("none" in a[2] for a in shows) and not c.fake.gh_log()
                  and out4.startswith("ARMED item 7 W2"),
                  f"{out} | {out2} | {out3} | {out4}")
        finally:
            c.close()
    # `none` is only for a PR key, and an owner none goes only with an owner session none
    for label, over in (("a question key", {"owner": "none", "owner-session": "none"}),
                        ("a question key's waiting session", {"waiting-session": "none"}),
                        ("--owner none with a real owner session",
                         {"owner": "none", "key": PR_KEY}),
                        ("--owner-session none with a real owner",
                         {"owner-session": "none", "key": PR_KEY})):
        c = Case({7: {}})
        try:
            code, out, _ = c.arm(7, 1, **over)
            check(f"merge handoff (Q3 change 3): none refused for {label}, before any Orca call",
                  code == 2 and out.startswith("REFUSED") and not c.fake.log(), out)
        finally:
            c.close()

    # Q3 round 2: under a PR key the re-send goes only to the Merger's recorded Orca session id.
    # An --owner that is another alias for that session (a ListAgents name, a `from` address, a
    # bare id) is refused at arm before any Orca call, and the whole flow sends nothing
    for label, alias in (("a ListAgents name", "skills-03"),
                         ("a `from` address", "uds:/tmp/claude-502/skills-03.sock"),
                         ("the bare session id", OWNER_S)):
        c = Case({7: {}})
        try:
            set_pr(c)
            code, out, _ = c.arm(7, 1, key=PR_KEY, ticket="VIL-1219", owner=alias,
                                 **{"owner-session": OWNER_S})
            armed_log = list(c.fake.log())
            if out.startswith("ARMED"):  # an older script arms it: its wake would then re-send
                c.run(*handoff_resent(c, 7, 1))
            sends = calls(c.fake.log(), "orchestration", "send")
            check(f"merge handoff (Q3 round 2): an --owner that is {label}, not "
                  "orca_session_id:<owner-session>, is REFUSED at arm before any Orca call, and "
                  "the flow makes zero orchestration sends",
                  code == 2 and out.startswith("REFUSED") and "orca_session_id:" in out
                  and not armed_log and not sends and not c.fake.load()["messages"],
                  f"{out} | sends {sends}")
        finally:
            c.close()
    # the same check at send time: a record already on the item whose owner address is an alias
    # (armed by an older script, or written by hand) is NOT SENT, not settled, with zero sends
    for label, alias in (("a ListAgents name", "skills-03"),
                         ("a `from` address", "uds:/tmp/claude-502/skills-03.sock"),
                         ("the bare session id", OWNER_S)):
        c = handoff_case()
        try:
            with c.fake.locked() as st:
                for e in st["events"]:
                    text = e["data"].get("text", "") if isinstance(e.get("data"), dict) else ""
                    if text.startswith("Wait record, item 7 W1. "):
                        e["data"]["text"] = text.replace(f"Owner: {OWNER_ADDR} (session",
                                                         f"Owner: {alias} (session", 1)
            rec = [e["data"]["text"] for e in c.fake.comments(7)
                   if e["data"]["text"].startswith("Wait record, item 7 W1. ")]
            code, out, _ = c.run(*handoff_resent(c, 7, 1))
            sends = calls(c.fake.log(), "orchestration", "send")
            disp = disposition(c, 7, 1)
            check(f"merge handoff (Q3 round 2): a PR-key record whose owner address is {label} "
                  "is NOT SENT and recorded not settled, with zero orchestration sends and no "
                  "Re-send line", len(rec) == 1 and f"Owner: {alias} (session {OWNER_S})" in rec[0]
                  and out.startswith("NOT SENT item 7 W1") and not sends
                  and not c.fake.load()["messages"]
                  and disp and disp[0].startswith("Wake disposition, item 7 W1: not settled.")
                  and f"is not orca_session_id:{OWNER_S}" in disp[0]
                  and not any(e["data"]["text"].startswith("Re-send, item 7 W1")
                              for e in c.fake.comments(7)), f"{out} | sends {sends}")
        finally:
            c.close()
    # a question key keeps its old rule: an alias owner still arms (questions route as before)
    c = Case({7: {}})
    try:
        code, out, _ = c.arm(7, 1, owner="skills-03")
        check("merge handoff (Q3 round 2): a question key's alias owner still arms (the exact-id "
              "rule is for a PR key only)", out.startswith("ARMED item 7 W1"), out)
    finally:
        c.close()

    # a queued re-send: Orca's held-delivery warning is recorded, and it is not an acknowledgement
    c = handoff_case()
    try:
        c.fake.save({**c.fake.load(), "send_warnings": HELD})
        code, out, _ = c.run(*handoff_resent(c, 7, 1))
        disp = disposition(c, 7, 1)
        check("merge handoff: a re-send Orca queued behind an open prompt records the "
              "recipient_delivery_held warning in the first line and the disposition",
              out.startswith("CLAIMED item 7 W1: re-sent") and "recipient_delivery_held" in out
              and disp and "recipient_delivery_held" in disp[0]
              and "Queued behind an open prompt" in disp[0], out)
        code, out, _ = c.run("check", "--item", "7", "--wait", "W1")
        check("merge handoff: after a queued re-send the wait is closed (its next check is a new "
              "wait, never the queued mail)", out.startswith("CLOSED item 7 W1: closing record"),
              out)
    finally:
        c.close()

    # the Merger's or the Manager's session not open: nothing sent, recorded not settled (held)
    for label, sessions in (("the Merger's session", {OWNER_S: False, WAIT_S: True}),
                            ("the Manager's session", {OWNER_S: True, WAIT_S: False})):
        c = handoff_case()
        try:
            c.fake.save({**c.fake.load(), "sessions": sessions})
            code, out, _ = c.run(*handoff_resent(c, 7, 1))
            disp = disposition(c, 7, 1)
            check(f"merge handoff: {label} not open stops the re-send; NOT SENT, not settled",
                  out.startswith("NOT SENT item 7 W1") and not c.fake.load()["messages"] and disp
                  and disp[0].startswith("Wake disposition, item 7 W1: not settled."), out)
        finally:
            c.close()

    # recovery once along a carry: a wait carried from a full item doesn't re-send the key again
    c = Case({7: {"links": 47}, 8: {}})
    try:
        set_pr(c)
        c.arm(7, 1, key=PR_KEY, ticket="VIL-1219")
        c.run(*handoff_resent(c, 7, 1))
        code, out, _ = c.arm(7, 2, key=PR_KEY, ticket="VIL-1219")
        code2, out2, _ = c.arm(8, 1, key=PR_KEY, ticket="VIL-1219", **{"carried-from": "7/W2"})
        code3, out3, _ = c.run(*handoff_resent(c, 8, 1))
        check("merge handoff: a wait carried from an item that already re-sent the key is NOT SENT",
              out.startswith("BLOCKED") and out2.startswith("ARMED item 8 W1")
              and out3.startswith("NOT SENT item 8 W1") and "item 7 W1" in out3
              and len(c.fake.load()["messages"]) == 1, f"{out} | {out2} | {out3}")
    finally:
        c.close()

    # two wakes for one wait overlap: one send in all
    c = handoff_case()
    try:
        flag = c.root / "go"
        c.fake.fault(["bot", "item", "link"], "pause", times=2,
                     ref="head-wait/item-7/W1-closed", flag=str(flag))
        args = handoff_resent(c, 7, 1)
        x, y = c.popen(*args), c.popen(*args)
        both = wait_for_waiters(flag, 2)
        flag.write_text("")
        outs = sorted(p.communicate(timeout=90)[0].split("\n")[0] for p in (x, y))
        check("merge handoff: two overlapping wakes give one CLAIMED, one NOT CLAIMED, one send",
              both and outs[0].startswith("CLAIMED") and outs[1].startswith("NOT CLAIMED")
              and len(c.fake.load()["messages"]) == 1, str(outs))
    finally:
        c.close()

    # nothing in the script merges or reads a merge gate (the gates are the Director's): its one
    # gh call is the read-only `pr view` before a merge handoff's re-send
    tree = ast.parse(SCRIPT.read_text())
    consts = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
              and isinstance(n.value, str)}
    gh_calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                and getattr(n.func, "id", None) == "run_gh"]
    gh_args = [[a.value if isinstance(a, ast.Constant) else None for a in n.args[0].elts]
               for n in gh_calls if n.args and isinstance(n.args[0], ast.List)]
    check("merge handoff: the script runs no merge, and gh only once, as a read-only `pr view "
          "--json state,headRefOid` (the merge and its gates are the Director's)",
          "merge" not in consts and HW.ORCA == "orca" and getattr(HW, "GH", None) == "gh"
          and len(gh_calls) == 1
          and gh_args == [["pr", "view", None, None, "--json", "state,headRefOid"]],
          str(gh_args))

    # the two skills name the handoff's lines the same way
    skills = REPO_ROOT / "plugins" / "dv" / "skills"
    director = (skills / "director-mode" / "SKILL.md").read_text()
    manager = (skills / "manager-mode" / "SKILL.md").read_text()
    lines = ("Merge handoff, VIL-N", "Merge handoff taken, VIL-N:", "Merge held, VIL-N. Key:",
             "Merge received", "Merged, VIL-N:", "Director address, VIL-N:", "Acknowledge by:",
             "merge_ready", "Merge handoff held, VIL-N:")
    missing = [f"{name}: {line}" for line in lines for name, text in
               (("director-mode", director), ("manager-mode", manager))
               if line not in text]
    check("merge handoff: both skills name the record, acknowledgement, report, receipt, "
          "address request and held line the same way", not missing, str(missing))
    # Q3 round 2: a merge handoff goes again only by the Merger's recorded Orca session id; the
    # fallback to a ListAgents name and `from` address for a record reading `unknown` is gone
    rule = "A record whose Merger reads `unknown` is never sent again"
    fallbacks = ("when it has the record's ListAgents name",
                 "answered from the `from` address you posted the record for",
                 "or a later one of the same session",
                 "goes again only to a Director with the record's ListAgents name")
    # the release-notes fragment is read while it exists; `prepare` deletes it into the release's
    # notes file (AGENTS.md, "Releases publish themselves"), after which only the skills are read
    fragment = REPO_ROOT / "docs" / "release-notes" / "unreleased" / "VIL-1219.md"
    notes = fragment.read_text() if fragment.is_file() else ""
    flat = {name: " ".join(text.split()) for name, text in  # a line wrap hides no phrase
            (("director-mode", director), ("manager-mode", manager), ("release notes", notes))}
    left = [f"{name}: {phrase}" for phrase in fallbacks for name, text in flat.items()
            if phrase in text]
    check("merge handoff (Q3 round 2): both skills say a record whose Merger reads unknown is "
          "never sent again, and no fallback to a ListAgents name or `from` address is left",
          rule in flat["director-mode"] and rule in flat["manager-mode"] and not left, str(left))
    repeat_sends_checks(flat)
    head_mail_check(flat, {"director-mode": director, "manager-mode": manager})
    gate2_inventory_check(director)


# Gate 2 of dv:director-mode's pre-merge recheck runs scripts/required_checks.py, which proves the
# repo's declared gates at the reviewed head and holds on any check requirement the base branch
# configures except the one kind it can prove (VIL-1546); it doesn't take its list from
# `gh pr checks --required`, which lists only checks already on the PR head (gh 2.102.0, pkg/cmd/pr/checks/checks.go). The script's behaviour is
# proved by test_required_checks.py. This is a text check over the prose that calls it, not a
# proof; it fails against the gate 2 text of 3cacae8 (from `--required`), of 468e5a6 (an inventory
# built by hand in the prose) and of the later rechecks embedded below.
GATE2_WANTS = (
    "scripts/required_checks.py\" --repo <owner/repo> --pr <N> --head <the reviewed head> "
    "--base <the verified base> --require validate --require dry-run --strict "
    ".github/workflows/release-notes-gate.yml=pr-check",
    "That is the skills repo's complete call",
    "Another repo passes one `--require <gate>` for each gate its `AGENTS.md` or `CLAUDE.md` "
    "declares",
    "`validate` and `dry-run` are its declared gates in its routine-release tests",
    "`--strict .github/workflows/release-notes-gate.yml=pr-check`",
    "Gate 2 covers only those declared gates",
    "evaluates a check the base branch configures only by matching it to one of them",
    "passes only when that complete read shows no check requirement, or only configured "
    "requirements of the one kind it can prove, each proven",
    # VIL-1546: the one provable kind, and the head-or-test-merge-commit answer for it
    "names exactly one declared gate of the call, is pinned to GitHub Actions (app id 15368; one "
    "from \"any source\" holds), and doesn't require the branch to be up to date",
    "proven when that gate passes as below and the PR's test merge commit has no check run or "
    "commit status at all",
    "GitHub's docs say the test merge commit when it has a status, the head otherwise",
    "A provable requirement whose gate is pending is `NOT YET`, and one whose gate failed is "
    "`FAIL`",
    "a mix of the provable kind and any of these",
    "holds the merge with exactly `configured requirements: verify by hand`, even with every "
    "declared gate green",
    "Looking by hand is a diagnostic only",
    "cleared by a later automated `PASS`", "never by a person's look",
    "which commit GitHub requires configured checks on (the head or its test merge commit)",
    "or a test merge commit that can't be read (unknown, or its results unreadable), holds with "
    "its own reason",
    "`release/1.0` is `release%2F1.0`", "`Branch not protected`, HTTP 404, reads as none",
    "never from the checks already reported on the PR",
    "the head's complete list of workflow runs (every page of "
    "`actions/runs?head_sha=<the head>`, read apart from the check runs)",
    "so a base changed at the same head holds",
    "a same-name result from another app never counts",
    "a manual `workflow_dispatch` run is not evidence",
    "only the newest run of each workflow file decides, newest by creation",
    "a rerun keeps its place and is judged on its current attempt",
    "That newest run is found in the run list, not from the check runs",
    "never a pass on an older run",
    "A job counts only as a job of the newest run's current attempt",
    "so an old green check never passes after the run's attempt 2 was queued (`NOT YET`) or "
    "failed (`FAIL`)",
    "a `--strict` job only as `success`, from that workflow file",
    "The `--strict` job must also come from the trusted `pull_request_target` run for this PR",
    "event exactly `pull_request_target`, its head the reviewed head",
    "naming this PR with the verified base",
    "- exit 0, `PASS`: the gate passes, when the line starts with `PASS` and names every gate you "
    "gave with `--require` or `--strict` as an entry of its list of green checks",
    "With no `--require` and no `--strict` there is nothing to prove",
    "- exit 3, `NOT YET`", "- exit 4, `FAIL`",
    "- exit 5, `HOLD`: `configured requirements: verify by hand` (any configured requirement but "
    "a proven one of the provable kind)",
    "The failed-gate rule below applies",
    "is held under the failed-gate rule below",
    "PR's head is not the reviewed one or its base not the verified one",
    "any other exit (a bad argument, a crash, an unusable python): also a hold",
    "`FAIL` beats `HOLD`, which beats `NOT YET`, which beats `PASS`",
    "`configured requirements: verify by hand` is a `HOLD`: it beats `NOT YET` and `PASS`, and a "
    "`FAIL` beats it",
    "Don't take the inventory from `gh pr checks --required`",
)
# the recheck's own text (before gate 1) and gate 1, and gate 5's fragment case
RECHECK_WANTS = (
    "The recheck carries two values, the reviewed head and the verified base",
    "`gh pr view <N> --repo <owner/repo> --json headRefOid,baseRefName` once more",
    "both must still be the reviewed head and the verified base",
    "On a mismatch, or a read that fails, merge nothing and rerun the gates from gate 1",
    "so a retarget before gate 1 isn't caught by this comparison",
    "--json state,isDraft,headRefOid,baseRefName", "its `baseRefName` is the verified base",
)
GATE5_WANTS = (
    "gate 2's `--strict .github/workflows/release-notes-gate.yml=pr-check` is this gate's proof",
    "must come from that workflow's trusted `pull_request_target` run for this PR, the reviewed "
    "head and the verified base",
    "conclude exactly `success`",
    "skipped, neutral, absent or only a same-name job of another workflow is gate 2's exit 5",
)
GATE2_EXAMPLE = re.compile(r"Example: the declared gates are `validate` and `pr-check`; the "
                           r"script finds `validate` green and no `pr-check` at the head\..*?"
                           r"it exits 5 and the gate holds\.")


def gate2_inventory_problems(director: str) -> list:
    """What gate 2 of the recheck lacks: the call to required_checks.py with the declared gates,
    what it reads and from which source, each exit code and what it means, the worked example
    (A present and green, B not registered, the gate holds), and `--required` only in the
    sentence that rules it out as the source."""
    a, b = director.find("  2. **CI:**"), director.find("  3. **MergeWren:**")
    if not 0 <= a < b:
        return ["gate 2 not found"]
    gate = " ".join(director[a:b].split())
    problems = [f"missing: {want}" for want in GATE2_WANTS if want not in gate]
    if not GATE2_EXAMPLE.search(gate):
        problems.append("missing: the worked example (one required check green, a second not "
                        "registered, the gate holds)")
    for sentence in re.split(r"(?<=[.!?])\s+", gate):
        if "--required" in sentence and "Don't take the inventory from" not in sentence:
            problems.append("`--required` named as a source: " + sentence[:160])
    start = director.find("- **The recheck before every merge,**")
    recheck = " ".join(director[start:a].split()) if 0 <= start < a else ""
    problems += [f"missing from the recheck's text: {want}" for want in RECHECK_WANTS
                 if want not in recheck + " " + gate]
    c, d = director.find("  5. **Release order,**"), director.find("  A gate that fails or can't be read")
    gate5 = " ".join(director[c:d].split()) if 0 <= c < d else ""
    problems += [f"missing from gate 5: {want}" for want in GATE5_WANTS if want not in gate5]
    if "green or skipped" in gate5:
        problems.append("gate 5 still takes a skipped `pr-check`: it must conclude exactly `success`")
    return problems


# gate 2 as 468e5a6 had it (an inventory built by hand in the prose: both API reads, the declared
# gates, the hold for an absent check), the exact text of
# `git show 468e5a6:plugins/dv/skills/director-mode/SKILL.md`, which CI's shallow checkout can't
# read; the check below must fail on it
GATE2_AT_468E5A6 = r"""  2. **CI:** `gh pr checks <N> --repo <owner/repo> --json name,bucket` lists the checks at the
     reviewed head. A `fail` or `cancel` anywhere in it fails the gate; a `pending` one means
     not yet: read it again later, and the PR stays yours. Every check in the required
     inventory must also be in that list, by name, as `pass` or `skipping` (the skip this gate
     accepts). Build the inventory yourself, not from that list, so that it holds a check that
     has not registered yet. It is the union of:
     - the base branch's own rules, read through the API with `<base>` the PR's base branch
       (`gh pr view <N> --repo <owner/repo> --json baseRefName`): the `contexts` and each
       `checks[].context` of
       `gh api repos/<owner/repo>/branches/<base>/protection/required_status_checks`, and the
       `parameters.required_status_checks[].context` of every `required_status_checks` rule in
       `gh api repos/<owner/repo>/rules/branches/<base>`. Each call must exit 0, except that a
       branch with no classic protection reads as none: HTTP 404 with the message `Branch not
       protected` (`gh api` exits non-zero and prints `gh: Branch not protected (HTTP 404)`), as
       it does on the skills repo's `main`. The rules call reads none as an empty list, `[]`,
       with exit 0. Any other error or unreadable result (another 404 message, a 403, a 5xx,
       output that is not the JSON above) means the inventory can't be established;
     - the gates the repo's `AGENTS.md` or `CLAUDE.md` declares (the skills repo's `validate`,
       `dry-run` and `pr-check`, in its routine-release tests), which count even when the API
       shows none.

     A check in the inventory that is absent from the list, or a list that can't be read, or
     an inventory that can't be established, holds the merge under the failed-gate rule below.
     Where both sources are empty, only the `fail` and `cancel` rule and the `pending` rule
     above apply; no checks reported at all is still a list that can't be read.

     Example: the rules or declared gates require `validate` and `pr-check`; the list shows
     `validate` as `pass` and no `pr-check`. Nothing failed, but `pr-check` is absent, so the
     gate holds.

     Don't take the inventory from `gh pr checks --required`: it filters only the checks already
     on the PR head, so it can't list one that hasn't registered, and its "no required checks
     reported" doesn't show the base branch has none. With `--json`, `gh pr checks` exits 0
     whenever it prints the list, even with a failed or pending check (without `--json` it
     exits 1 on a failure and 8 while one is pending), and exits 1 with no JSON when no checks
     are reported, so read the JSON, not the exit code. For a release PR, gates 2 and 3 apply
     alongside "Release dv"'s stricter requirements (below); a feature PR keeps gate 3's
     finding-disposition rules as they are.
  3. **MergeWren:**"""


# the whole recheck as 3045a7a had it (gate 2 without --base or --strict, gate 5 taking a skipped
# `pr-check`, no base carried to the merge), the exact text of
# `git show 3045a7a:plugins/dv/skills/director-mode/SKILL.md` from the recheck bullet to the
# failed-gate rule; the checks below must fail on it
RECHECK_AT_3045A7A = r"""- **The recheck before every merge,** a handed-over, re-sent or repaired PR alike: just before
  the merge command, read the PR's records again (the deciding record must still be yours, as
  above) and each gate fresh, and merge only when all five pass. The reviewed head is the
  deciding record's, or, with no record, the head the engineer handed back or MergeWren's verdict
  names. After a stale-PR repair you ran for a PR whose deciding record is yours (no live
  session), post a new record for the head the engineer handed back, once MergeWren passed it,
  as `dv:manager-mode`'s step 1 gives it, with yourself as Merger and `Manager: none, no live
  session`; at its new head it supersedes the old one. Where "Skills routine feature merges and dv
  reload" (above) applies, its verifier runs too, and these five gates are the "existing merge
  procedure" that bullet rechecks through.
  1. **Head:** `gh pr view <N> --repo <owner/repo> --json state,isDraft,headRefOid` shows `OPEN`,
     not a draft, with `headRefOid` exactly the reviewed head. A PR already `MERGED` at the
     reviewed head is not a failed gate: merge nothing, and send the merge report (below) only
     when no `Merge received` reply is under the record and you haven't sent one for that key.
  2. **CI:** run the read-only script
     `python3 -I "<this skill's directory>/scripts/required_checks.py" --repo <owner/repo> --pr <N> --head <the reviewed head> --require <gate> …`
     with one `--require` for each gate the repo's `AGENTS.md` or `CLAUDE.md` declares (the skills
     repo's `validate`, `dry-run` and `pr-check`, in its routine-release tests), which count even
     when the API shows no rule. It reads everything through `gh api`, never from the checks
     already reported on the PR: the PR's base branch and head (the head must be the reviewed
     one); the base branch's classic protection and every page of its rules (the base encoded as
     one path segment, so `release/1.0` is `release%2F1.0`), read as `Branch not protected`
     (HTTP 404) meaning none and any other error as a hold; and every page of the check runs and
     commit statuses at the reviewed head. Each required check must be there from the right
     source (a rule's app or integration id matches only a check run from that app; a declared
     gate must come from GitHub Actions) as `success` or skipped by its own condition (GitHub
     counts `neutral` too). No check at the head, required or not, may have failed, been
     cancelled, timed out or needed action. A same-name result from another app never counts.
     The first line of its stdout starts with the outcome and names the check or checks behind
     it, and its exit code (given `--repo`, `--pr` and `--head`; the script
     handles `gh api`'s own non-zero exit on an HTTP error, `gh: <message> (HTTP <code>)`) is:
     - exit 0, `PASS`: the gate passes, when the line starts with `PASS` and names every gate you
       gave with `--require` as an entry of its list of green checks (a gate it doesn't list
       was left out of the call: run it again).
     - exit 3, `NOT YET`: nothing failed, but a check is still pending. The PR stays yours, held
       as "When a handoff that is yours has to wait on you" (below) says; run the script again
       later.
     - exit 4, `FAIL`: a check at the head failed, was cancelled, timed out, needed action, went
       stale or didn't start, or a commit status is in error. The failed-gate rule below
       applies.
     - exit 5, `HOLD`: a required check is missing (one that has not registered yet included),
       is only from another app, or has an identity the script can't verify; or the inventory
       can't be established (a rules page, the protection answer, the check runs, the statuses
       or the PR unreadable; a result in a state the script doesn't know; no check result at all
       at the head; the PR's head is not the reviewed one). The merge is held under the
       failed-gate rule below. A check that has not registered yet is a hold too, an accepted
       cost: the PR is handed back, and the gate passes on a later run once it has registered.
     - any other exit (a bad argument, a crash, an unusable python): also a hold, never a pass.

     Example: the rules or declared gates require `validate` and `pr-check`; the script finds
     `validate` green and no `pr-check` at the head. Nothing failed, but `pr-check` is absent, so
     it exits 5 and the gate holds.

     Don't take the inventory from `gh pr checks --required`: it filters only the checks already
     on the PR head, so it can't list one that hasn't registered, and its "no required checks
     reported" doesn't show the base branch has none. For a release PR, gates 2 and 3 apply
     alongside "Release dv"'s stricter requirements (below); a feature PR keeps gate 3's
     finding-disposition rules as they are.
  3. **MergeWren:** `mergewren_review <N> <owner/repo>` exits 0 with a verdict for the reviewed
     head that "Merging on a MergeWren review" lets you merge on: `mergeable`, or one whose every
     finding is fixed or declined as that section and "Answer a worktree session's question"
     allow. Exit 2 (PENDING) while MergeWren has explicitly queued its review of the reviewed
     head is not yet, like a pending check: the PR stays yours, held as "When a handoff that is
     yours has to wait on you" (below) says, with its next check recorded. It is explicitly
     queued when MergeWren's latest comment on that head (the one `mergewren_review` reads: it
     starts `<!-- review-stack:head=<the reviewed head> ` and comes from David's account) has a
     first `MergeWren: ` line of the helper's own placeholder form, `MergeWren: no verdict —
     …; full confirmation of … queued`. Any other exit (no verdict yet with no such comment, a
     GitHub error, 3, 4 or 5) or verdict (`not mergeable`, `partial`, `failed`, findings still
     open) fails it.
  4. **Threads:** the global instructions' unresolved-threads query prints nothing.
  5. **Release order,** by how the repo releases:
     - In a repo whose PRs each raise the version: the version at the reviewed head is still
       free, above the default branch's version now and above the plugin's highest release (read
       from every page of `gh api --paginate repos/<owner>/<repo>/releases`, drafts included,
       not `gh release list`, which stops at a limit), and the PR has that version's release
       notes.
     - In a repo whose dv PRs carry a release-notes fragment (the skills repo, AGENTS.md,
       "Releases publish themselves"): a PR that changes `plugins/dv/` changes no version and
       carries its fragment (a change only to `tooling/`, `.github/` or `docs/` needs none).
       That is what the `pr-check` check (workflow `release-notes-gate`) verifies, and gate 2
       requires it as a declared gate, so it must be there, green or skipped, for gate 2 to
       exit 0, and one that is missing holds gate 2. A dv version changes only in a release PR,
       which this case doesn't cover: its own tests are under "Release dv", below.

  A gate that fails or can't be read"""


# the whole recheck as ad074ea had it (gate 2 matching configured requirements by app and
# integration id, newest suite per job name from the check runs, any eligible event for the strict
# job), the exact text of `git show ad074ea:plugins/dv/skills/director-mode/SKILL.md` from the
# recheck bullet to the failed-gate rule; the checks below must fail on it
RECHECK_AT_AD074EA = r"""- **The recheck before every merge,** a handed-over, re-sent or repaired PR alike: just before
  the merge command, read the PR's records again (the deciding record must still be yours, as
  above) and each gate fresh, and merge only when all five pass. The reviewed head is the
  deciding record's, or, with no record, the head the engineer handed back or MergeWren's verdict
  names. After a stale-PR repair you ran for a PR whose deciding record is yours (no live
  session), post a new record for the head the engineer handed back, once MergeWren passed it,
  as `dv:manager-mode`'s step 1 gives it, with yourself as Merger and `Manager: none, no live
  session`; at its new head it supersedes the old one. Where "Skills routine feature merges and dv
  reload" (above) applies, its verifier runs too, and these five gates are the "existing merge
  procedure" that bullet rechecks through. The recheck carries two values, the reviewed head
  and the verified base (gate 1 reads the base). Just before the merge command, read
  `gh pr view <N> --repo <owner/repo> --json headRefOid,baseRefName` once more: both must
  still be the reviewed head and the verified base. On a mismatch, or a read that fails, merge
  nothing and rerun the gates from gate 1. A head that moved fails gate 1, and a base that
  changed, even at the same head, is a failed gate too (the review was of the old base); a read
  that fails counts as a mismatch. The base is verified from gate 1 on: the handoff record names
  no base, so a retarget before gate 1 isn't caught by this comparison.
  1. **Head:** `gh pr view <N> --repo <owner/repo> --json state,isDraft,headRefOid,baseRefName`
     shows `OPEN`, not a draft, with `headRefOid` exactly the reviewed head; its `baseRefName`
     is the verified base, which you write down beside the reviewed head and carry through the
     recheck (gate 2's `--base`). A PR already `MERGED` at the
     reviewed head is not a failed gate: merge nothing, and send the merge report (below) only
     when no `Merge received` reply is under the record and you haven't sent one for that key.
  2. **CI:** run the read-only script
     `python3 -I "<this skill's directory>/scripts/required_checks.py" --repo <owner/repo> --pr <N> --head <the reviewed head> --base <the verified base> --require <gate> … --strict <workflow path>=<job> …`
     with one `--require` for each gate the repo's `AGENTS.md` or `CLAUDE.md` declares (the skills
     repo's `validate` and `dry-run`, in its routine-release tests), which count even when the
     API shows no rule. A gate that gate 5 needs to conclude exactly `success` from one workflow
     file goes in `--strict` instead of `--require`: in the skills repo,
     `--strict .github/workflows/release-notes-gate.yml=pr-check`, which is its declared
     `pr-check` gate (that workflow runs on every PR into `main`, so the call applies to each such
     PR, and a PR into another base has no such job and holds). It reads everything through
     `gh api`, never from the checks already reported on the PR: the PR's base branch and head (the head must be the reviewed one and the
     base the verified one, so a base changed at the same head holds); the base branch's classic
     protection and every page of its rules (the base encoded as one path segment, so
     `release/1.0` is `release%2F1.0`), read as `Branch not protected` (HTTP 404) meaning none
     and any other error as a hold; and every page of the check runs and commit statuses at the
     reviewed head, with, for each GitHub Actions check run, the workflow run behind it. Each
     required check must be there from the right source (a rule's app or integration id matches
     only a check run from that app; a declared gate must come from GitHub Actions) as `success`
     or skipped by its own condition (GitHub counts `neutral` too); a `--strict` job only as
     `success`, from that workflow file. An Actions check counts only as current, PR-eligible
     evidence: its workflow run's event must be one GitHub evaluates for a PR (`push`,
     `pull_request`, `pull_request_review`, `pull_request_target`, `deployment`,
     `deployment_status`; a manual `workflow_dispatch` run is not evidence), and only the newest
     check suite of a workflow decides (a newer run still pending is `NOT YET`, whatever an older
     one concluded, and a job missing from the newest suite is missing). No check at the head,
     required or not, may have failed, been cancelled, timed out or needed action. A same-name result from another app, or from another workflow
     for a `--strict` job, never counts. A rule with no readable type, or a required-workflows
     rule (`workflows`, which the script can't list), is a hold. The first line of its stdout
     starts with the outcome and names the check or checks behind it, and its exit code (given
     `--repo`, `--pr`, `--head` and `--base`; the script handles `gh api`'s own non-zero exit on
     an HTTP error, `gh: <message> (HTTP <code>)`) is:
     - exit 0, `PASS`: the gate passes, when the line starts with `PASS` and names every gate you
       gave with `--require` or `--strict` as an entry of its list of green checks (a `--strict`
       one as `<job> (strict)`; a gate it doesn't list was left out of the call: run it again).
       With no `--require` and no `--strict` it still passes on the API's inventory alone, as
       `0 required check(s)`, so give the repo's declared gates.
     - exit 3, `NOT YET`: nothing failed and nothing is missing, but a check, or a newer run of
       a required one, is still pending. The PR stays yours, held as "When a handoff that is
       yours has to wait on you" (below) says; run the script again later.
     - exit 4, `FAIL`: a check at the head failed, was cancelled, timed out, needed action, went
       stale or didn't start, or a commit status is in error. The failed-gate rule below
       applies.
     - exit 5, `HOLD`: a required check is missing (one that has not registered yet included),
       is only from another app, from workflow runs GitHub doesn't evaluate for a PR or, for a
       `--strict` job, from another workflow, concluded `skipped` or `neutral` where `success`
       is needed, or has an identity the script can't verify; or the inventory can't be
       established (a rules page, the protection answer, the check runs, a workflow run, the
       statuses or the PR unreadable; a rule without a readable type or an unsupported rule; a
       result in a state the script doesn't know; no check result at all at the head); or the
       PR's head is not the reviewed one or its base not the verified one. The merge is held
       under the failed-gate rule below. A check that has not registered yet is a hold too, an
       accepted cost: the PR is handed back, and the gate passes on a later run once it has
       registered.
     - any other exit (a bad argument, a crash, an unusable python): also a hold, never a pass.

     When several apply, `FAIL` beats `HOLD`, which beats `NOT YET`, which beats `PASS`, among
     what the script could read (an unreadable PR or check list, or a head or base other than
     the one given, holds before anything else is looked at).

     Example: the rules or declared gates require `validate` and `pr-check`; the script finds
     `validate` green and no `pr-check` at the head. Nothing failed, but `pr-check` is absent, so
     it exits 5 and the gate holds.

     Don't take the inventory from `gh pr checks --required`: it filters only the checks already
     on the PR head, so it can't list one that hasn't registered, and its "no required checks
     reported" doesn't show the base branch has none. For a release PR, gates 2 and 3 apply
     alongside "Release dv"'s stricter requirements (below); a feature PR keeps gate 3's
     finding-disposition rules as they are.
  3. **MergeWren:** `mergewren_review <N> <owner/repo>` exits 0 with a verdict for the reviewed
     head that "Merging on a MergeWren review" lets you merge on: `mergeable`, or one whose every
     finding is fixed or declined as that section and "Answer a worktree session's question"
     allow. Exit 2 (PENDING) while MergeWren has explicitly queued its review of the reviewed
     head is not yet, like a pending check: the PR stays yours, held as "When a handoff that is
     yours has to wait on you" (below) says, with its next check recorded. It is explicitly
     queued when MergeWren's latest comment on that head (the one `mergewren_review` reads: it
     starts `<!-- review-stack:head=<the reviewed head> ` and comes from David's account) has a
     first `MergeWren: ` line of the helper's own placeholder form, `MergeWren: no verdict —
     …; full confirmation of … queued`. Any other exit (no verdict yet with no such comment, a
     GitHub error, 3, 4 or 5) or verdict (`not mergeable`, `partial`, `failed`, findings still
     open) fails it.
  4. **Threads:** the global instructions' unresolved-threads query prints nothing.
  5. **Release order,** by how the repo releases:
     - In a repo whose PRs each raise the version: the version at the reviewed head is still
       free, above the default branch's version now and above the plugin's highest release (read
       from every page of `gh api --paginate repos/<owner>/<repo>/releases`, drafts included,
       not `gh release list`, which stops at a limit), and the PR has that version's release
       notes.
     - In a repo whose dv PRs carry a release-notes fragment (the skills repo, AGENTS.md,
       "Releases publish themselves"): a PR that changes `plugins/dv/` changes no version and
       carries its fragment (a change only to `tooling/`, `.github/` or `docs/` needs none).
       That is what the `pr-check` job of `.github/workflows/release-notes-gate.yml` (the
       `release-notes-gate` workflow) verifies, and gate 2's `--strict
       .github/workflows/release-notes-gate.yml=pr-check` is this gate's proof: that job, from
       that workflow, must be current and conclude exactly `success`. One that is skipped,
       neutral, absent or only a same-name job of another workflow is gate 2's exit 5, which
       holds this gate too. A dv version changes only in a release PR, which this case doesn't
       cover: its own tests are under "Release dv", below.

  A gate that fails or can't be read"""


# the whole recheck as 99e14a8 had it (every check run of the newest suite counted, no
# current-attempt proof), the exact text of `git show 99e14a8:plugins/dv/skills/director-mode/
# SKILL.md` from the recheck bullet to the failed-gate rule; the check below must fail on it
RECHECK_AT_99E14A8 = r"""- **The recheck before every merge,** a handed-over, re-sent or repaired PR alike: just before
  the merge command, read the PR's records again (the deciding record must still be yours, as
  above) and each gate fresh, and merge only when all five pass. The reviewed head is the
  deciding record's, or, with no record, the head the engineer handed back or MergeWren's verdict
  names. After a stale-PR repair you ran for a PR whose deciding record is yours (no live
  session), post a new record for the head the engineer handed back, once MergeWren passed it,
  as `dv:manager-mode`'s step 1 gives it, with yourself as Merger and `Manager: none, no live
  session`; at its new head it supersedes the old one. Where "Skills routine feature merges and dv
  reload" (above) applies, its verifier runs too, and these five gates are the "existing merge
  procedure" that bullet rechecks through. The recheck carries two values, the reviewed head
  and the verified base (gate 1 reads the base). Just before the merge command, read
  `gh pr view <N> --repo <owner/repo> --json headRefOid,baseRefName` once more: both must
  still be the reviewed head and the verified base. On a mismatch, or a read that fails, merge
  nothing and rerun the gates from gate 1. A head that moved fails gate 1, and a base that
  changed, even at the same head, is a failed gate too (the review was of the old base); a read
  that fails counts as a mismatch. The base is verified from gate 1 on: the handoff record names
  no base, so a retarget before gate 1 isn't caught by this comparison.
  1. **Head:** `gh pr view <N> --repo <owner/repo> --json state,isDraft,headRefOid,baseRefName`
     shows `OPEN`, not a draft, with `headRefOid` exactly the reviewed head; its `baseRefName`
     is the verified base, which you write down beside the reviewed head and carry through the
     recheck (gate 2's `--base`). A PR already `MERGED` at the
     reviewed head is not a failed gate: merge nothing, and send the merge report (below) only
     when no `Merge received` reply is under the record and you haven't sent one for that key.
  2. **CI:** run the read-only script
     `python3 -I "<this skill's directory>/scripts/required_checks.py" --repo <owner/repo> --pr <N> --head <the reviewed head> --base <the verified base> --require <gate> … --strict <workflow path>=<job> …`
     with one `--require` for each gate the repo's `AGENTS.md` or `CLAUDE.md` declares (the skills
     repo's `validate` and `dry-run`, in its routine-release tests). A gate that gate 5 needs to
     conclude exactly `success` from one workflow file goes in `--strict` instead of `--require`:
     in the skills repo, `--strict .github/workflows/release-notes-gate.yml=pr-check`, which is
     its declared `pr-check` gate (that workflow runs on every PR into `main`, so the call applies
     to each such PR, and a PR into another base has no such job and holds). Gate 2 covers only
     those declared gates. It does not evaluate any check the base branch configures: it reads
     the base branch's classic protection and every page of its rules (the base encoded as one
     path segment, so `release/1.0` is `release%2F1.0`; `Branch not protected`, HTTP 404, reads
     as none), and passes only when that complete read shows no check requirement. A required
     check or workflow that is configured (classic `contexts` or `checks`, a
     `required_status_checks`, `workflows`, `code_scanning`, `merge_queue` or
     `required_deployments` rule, a rule type it can't classify, or a protection answer it can't
     read as a shape it knows) holds the merge with exactly `configured requirements: verify by
     hand`, even with every declared gate green. Looking by hand is a diagnostic only: the hold
     is cleared by a later automated `PASS` once the configuration is gone or the script
     evaluates it, never by a person's look. That hold is also how gate 2 meets the question of
     which commit GitHub requires configured checks on (the head or its test merge commit): with
     a requirement configured it never passes, and with none there is nothing to evaluate. A
     protection answer other than that 404 that can't be read (a 403, another 404, a 5xx), or a
     rules page that can't be read, holds with its own reason. It reads everything through
     `gh api`, never from the checks already reported on the PR: the PR's base branch and head
     (the head must be the reviewed one and the base the verified one, so a base changed at the
     same head holds); the head's complete list of workflow runs (every page of
     `actions/runs?head_sha=<the head>`, read apart from the check runs); and every page of the
     check runs and commit statuses at the reviewed head. Each declared gate must be there from
     GitHub Actions (a same-name result from another app never counts) as `success` or skipped by
     its own condition (GitHub counts `neutral` too); a `--strict` job only as `success`, from
     that workflow file. A job counts only as current, PR-eligible evidence: its workflow run's
     event must be one GitHub evaluates for a PR (`push`, `pull_request`, `pull_request_review`,
     `pull_request_target`, `deployment`, `deployment_status`; a manual `workflow_dispatch` run is
     not evidence), and only the newest run of each workflow file decides, newest by creation
     (a rerun keeps its place and is judged on its current attempt). That newest run is found in
     the run list, not from the check runs: if it has no such job yet it is `NOT YET` while the
     run is incomplete and a hold once it finished without the job, never a pass on an older run.
     The `--strict` job must also come from the trusted `pull_request_target` run for this PR:
     event exactly `pull_request_target`, its head the reviewed head, and its pull requests
     naming this PR with the verified base; without that linkage it holds. No check at the head,
     required or not, may have failed, been cancelled, timed out or needed action. The first line
     of its stdout starts with the outcome and names the check or checks behind it, and its exit
     code (given `--repo`, `--pr`, `--head` and `--base`; the script handles `gh api`'s own
     non-zero exit on an HTTP error, `gh: <message> (HTTP <code>)`) is:
     - exit 0, `PASS`: the gate passes, when the line starts with `PASS` and names every gate you
       gave with `--require` or `--strict` as an entry of its list of green checks (a `--strict`
       one as `<job> (strict)`; a gate it doesn't list was left out of the call: run it again).
       With no `--require` and no `--strict` there is nothing to prove and it says
       `0 required check(s)`, so give the repo's declared gates.
     - exit 3, `NOT YET`: nothing failed and nothing is missing, but a check, or a newer run of
       a declared gate, is still pending. The PR stays yours, held as "When a handoff that is
       yours has to wait on you" (below) says; run the script again later.
     - exit 4, `FAIL`: a check at the head failed, was cancelled, timed out, needed action, went
       stale or didn't start, or a commit status is in error. The failed-gate rule below
       applies.
     - exit 5, `HOLD`: `configured requirements: verify by hand`; or a declared gate is missing
       (one that has not registered yet included), is only from another app, from workflow runs
       GitHub doesn't evaluate for a PR or, for a `--strict` job, from another workflow or
       without the trusted provenance, concluded `skipped` or `neutral` where `success` is
       needed, or has an identity the script can't verify; or the evidence can't be established
       (a rules page, the protection answer, the workflow runs, the check runs, the statuses or
       the PR unreadable; a result in a state the script doesn't know; no check result at all at
       the head); or the PR's head is not the reviewed one or its base not the verified one. The
       merge is held under the failed-gate rule below. A declared gate with no check run at all
       yet (not registered) is a hold too, an accepted cost: the PR is handed back, and the gate
       passes on a later run once it has registered; a gate whose job already appeared in an
       earlier run of its workflow at the head, but whose newest run has no such job yet, is
       `NOT YET` while that run is incomplete.
     - any other exit (a bad argument, a crash, an unusable python): also a hold, never a pass.

     When several apply, `FAIL` beats `HOLD`, which beats `NOT YET`, which beats `PASS`, among
     what the script could read (an unreadable PR or run list, or a head or base other than the
     one given, holds before anything else is looked at). `configured requirements: verify by
     hand` is a `HOLD`: it beats `NOT YET` and `PASS`, and a `FAIL` beats it.

     Example: the declared gates are `validate` and `pr-check`; the script finds `validate`
     green and no `pr-check` at the head. Nothing failed, but `pr-check` is absent, so it exits 5
     and the gate holds.

     Don't take the inventory from `gh pr checks --required`: it filters only the checks already
     on the PR head, so it can't list one that hasn't registered, and its "no required checks
     reported" doesn't show the base branch has none. For a release PR, gates 2 and 3 apply
     alongside "Release dv"'s stricter requirements (below); a feature PR keeps gate 3's
     finding-disposition rules as they are.
  3. **MergeWren:** `mergewren_review <N> <owner/repo>` exits 0 with a verdict for the reviewed
     head that "Merging on a MergeWren review" lets you merge on: `mergeable`, or one whose every
     finding is fixed or declined as that section and "Answer a worktree session's question"
     allow. Exit 2 (PENDING) while MergeWren has explicitly queued its review of the reviewed
     head is not yet, like a pending check: the PR stays yours, held as "When a handoff that is
     yours has to wait on you" (below) says, with its next check recorded. It is explicitly
     queued when MergeWren's latest comment on that head (the one `mergewren_review` reads: it
     starts `<!-- review-stack:head=<the reviewed head> ` and comes from David's account) has a
     first `MergeWren: ` line of the helper's own placeholder form, `MergeWren: no verdict —
     …; full confirmation of … queued`. Any other exit (no verdict yet with no such comment, a
     GitHub error, 3, 4 or 5) or verdict (`not mergeable`, `partial`, `failed`, findings still
     open) fails it.
  4. **Threads:** the global instructions' unresolved-threads query prints nothing.
  5. **Release order,** by how the repo releases:
     - In a repo whose PRs each raise the version: the version at the reviewed head is still
       free, above the default branch's version now and above the plugin's highest release (read
       from every page of `gh api --paginate repos/<owner>/<repo>/releases`, drafts included,
       not `gh release list`, which stops at a limit), and the PR has that version's release
       notes.
     - In a repo whose dv PRs carry a release-notes fragment (the skills repo, AGENTS.md,
       "Releases publish themselves"): a PR that changes `plugins/dv/` changes no version and
       carries its fragment (a change only to `tooling/`, `.github/` or `docs/` needs none).
       That is what the `pr-check` job of `.github/workflows/release-notes-gate.yml` (the
       `release-notes-gate` workflow) verifies, and gate 2's `--strict
       .github/workflows/release-notes-gate.yml=pr-check` is this gate's proof: that job, from
       that workflow, must be current and conclude exactly `success`, and must come from that
       workflow's trusted `pull_request_target` run for this PR, the reviewed head and the
       verified base. One that is skipped, neutral, absent or only a same-name job of another
       workflow is gate 2's exit 5, which holds this gate too (so does a run without that
       provenance). A dv version changes only in a release PR, which this case doesn't
       cover: its own tests are under "Release dv", below.

  A gate that fails or can't be read"""


def gate2_inventory_check(director: str) -> None:
    problems = gate2_inventory_problems(director)
    check("merge recheck: gate 2 runs required_checks.py with the declared gates, gives each exit "
          "code (0 pass, 3 not yet, 4 fail, 5 hold) its outcome under the failed-gate rule, and "
          "gives the worked example", not problems, "\n     ".join(problems))
    # the regression: gate 2 as 468e5a6 had it, which hand-built the inventory in prose, must
    # fail the same check
    stale = gate2_inventory_problems(GATE2_AT_468E5A6)
    check("merge recheck: the same check fails on gate 2 as 468e5a6 had it, an inventory built by "
          "hand in the prose", len(stale) >= 8, str(stale))
    # and on the text of 3cacae8 (gate 2 from `gh pr checks --required`)
    old = ("  2. **CI:** `gh pr checks <N> --repo <owner/repo> --json name,bucket` shows every "
           "check `pass` or\n     `skipping`, and every required check is in that list at the "
           "reviewed head as `pass` or\n     `skipping`. The required checks are those `gh pr "
           "checks <N> --repo <owner/repo> --required` lists.\n  3. **MergeWren:**")
    stale = gate2_inventory_problems(old)
    check("merge recheck: the same check fails on an abridged gate 2 that takes its inventory "
          "from `--required`, as 3cacae8's did", len(stale) >= 4, str(stale))
    # and on the recheck as 99e14a8 had it: no current-attempt proof for a rerun
    stale = gate2_inventory_problems(RECHECK_AT_99E14A8)
    check("merge recheck: the same check fails on the recheck as 99e14a8 had it (an old green check "
          "still passing after its run's attempt 2 was queued or failed)",
          any("current attempt" in x for x in stale) and len(stale) >= 2, str(stale))
    # VIL-1546: and on a gate 2 that holds on every configured requirement (99e14a8's text, as
    # b759239 still had it), with no provable kind and no head-or-test-merge-commit answer
    check("merge recheck: the same check fails on a gate 2 that holds on every configured "
          "requirement (no provable kind, no test merge commit check)",
          any("pinned to GitHub Actions" in x for x in stale)
          and any("test merge commit has no check run" in x for x in stale), str(stale))
    # and on the recheck as ad074ea had it: configured requirements evaluated by app id, no
    # "verify by hand" hold, no run inventory
    stale = gate2_inventory_problems(RECHECK_AT_AD074EA)
    check("merge recheck: the same check fails on the recheck as ad074ea had it (configured "
          "requirements matched by app id instead of held, no complete run inventory, no trusted "
          "provenance for the strict job)",
          any("verify by hand" in x for x in stale) and any("trusted" in x for x in stale)
          and len(stale) >= 10, str(stale))
    # and on the recheck as 3045a7a had it: no base carried, no strict check, gate 5 taking a
    # skipped `pr-check`
    stale = gate2_inventory_problems(RECHECK_AT_3045A7A)
    check("merge recheck: the same check fails on the recheck as 3045a7a had it (no verified base, "
          "no strict release-notes check, gate 5 accepting a skipped `pr-check`)",
          any("gate 5 still takes a skipped" in x for x in stale)
          and any("verified base" in x for x in stale) and len(stale) >= 10, str(stale))


# Q3 round 3: the Manager's repeat of a merge handoff (after a failed send, an announcement, a
# later verification, a re-hand after a hand-back) goes only by Orca mail to the record's Merger
# session ID. A SendMessage `from` address is a uds socket that can vanish after the check.
REPEAT_CMD = ('orca orchestration send --to "orca_session_id:<the record\'s Merger session ID>" '
              '--type merge_ready --subject "Merge handoff again, VIL-N: <the key>" '
              '--body-file "<a file outside the repo>" --json')
REPEAT_RULE = ("Never make a repeat send by SendMessage, to a `from` address or uds socket, or "
               "to a ListAgents name")
REPEAT_WORD = re.compile(r"\b(again|repeat|re-?hand|re-?sen[dt]|retr(?:y|ied|ies)|once more)",
                         re.IGNORECASE)
NEGATION = re.compile(r"\b(never|nothing|no)\b", re.IGNORECASE)
NON_DURABLE = re.compile(r"SendMessage|FROM_ADDR|\bfrom[- ]address|\buds\b|ListAgents (name|lists)")
NEVER_SCOPE = re.compile(r"\bnever\b[^;:.]*?(?=;|:|\.|\bbut\b|$)", re.IGNORECASE)
SECTION = ("**The merge handoff.**", "## Questions go to the Director first")


def prose_sentences(flat: str) -> list:
    """`flat` (whitespace already collapsed) as sentences, each backtick span replaced by a token:
    ORCA_SESSION_ADDR for one naming `orca_session_id:`, FROM_ADDR for `from`, CODE otherwise,
    so a period inside a quoted line splits nothing."""
    def token(m: re.Match) -> str:
        body = m.group(1)
        if "orca_session_id:" in body:
            return "ORCA_SESSION_ADDR"
        return "FROM_ADDR" if body == "from" else "CODE"
    prose = re.sub(r"`([^`]*)`", token, flat)
    return re.split(r"(?<=[.!?])\s+(?=[-A-Z*(\"0-9])", prose)


def repeat_send_problems(flat: str) -> list:
    """A sentence sends a merge handoff again when it has a repeat word that no never, nothing
    or no governs (one of the three words before it) and it names a handoff or sits in the
    "The merge handoff" section. Each such sentence must name the repeat send or
    `orca_session_id:`, and may name SendMessage, a `from` address, a uds socket or a ListAgents
    name only inside a never's scope (up to the next ; : . or but) or right after a never, no or
    not (one of the three words before it)."""
    a, b = flat.index(SECTION[0]), flat.index(SECTION[1])
    section = set(prose_sentences(flat[a:b]))
    problems = []
    for s in prose_sentences(flat):
        if "handoff" not in s and s not in section:
            continue
        live = [m for m in REPEAT_WORD.finditer(s)
                if not NEGATION.search(" ".join(s[:m.start()].split()[-3:]))]
        if not live:
            continue  # "never sent again", "no repeat send": a rule, not a send
        if "ORCA_SESSION_ADDR" not in s and "repeat send" not in s:
            problems.append("no orca_session_id: or repeat send: " + s[:220])
        scopes = [m.span() for m in NEVER_SCOPE.finditer(s)]
        loose = [m.group(0) for m in NON_DURABLE.finditer(s)
                 if not any(x <= m.start() < y for x, y in scopes)
                 and not re.search(r"(?i)\b(never|no|not)\b", " ".join(s[:m.start()].split()[-3:]))]
        if loose:
            problems.append(f"a non-durable address ({', '.join(loose)}): " + s[:220])
    return problems


def repeat_sends_checks(flat: dict) -> None:
    manager, director = flat["manager-mode"], flat["director-mode"]
    problems = repeat_send_problems(manager)
    check("merge handoff (Q3 round 3): every dv:manager-mode sentence that sends a merge handoff "
          "again names the repeat send or orca_session_id:, never SendMessage, a `from` address, "
          "a uds socket or a ListAgents name", not problems, "\n     ".join(problems))
    check("merge handoff (Q3 round 3): dv:manager-mode step 4 gives the repeat send as Orca mail "
          "to orca_session_id:<the record's Merger>, --type merge_ready, --body-file, and rules "
          "out SendMessage, `from` addresses, uds sockets and ListAgents names for it",
          REPEAT_CMD in manager and REPEAT_RULE in manager
          and "is never retried, and nothing else is tried in its place" in manager,
          "command or rule missing")
    subject = re.search(r'--subject "([^"<]*)', REPEAT_CMD).group(1)
    wants = ("`merge_ready`", f"`{subject}<the key>`", "orca orchestration check --json",
             "orca orchestration reply --id <its message id>", "its repeat send, which goes only to "
             "your `orca_session_id:` address")
    missing = [w for w in wants if w not in director]
    check("merge handoff (Q3 round 3): dv:director-mode takes the Manager's repeat send (Orca "
          "mail, the same type and subject) as a handoff, reads it with orca orchestration check "
          "and acknowledges it with orca orchestration reply", not missing, str(missing))
    gone = ("and sent, as step 2 is, to the `from` address",
            'its handoff line again ("The merge handoff", step 2',
            "the Manager's handoff line after that is its re-hand")
    left = [f"{name}: {g}" for g in gone for name, text in flat.items() if g in text]
    check("merge handoff (Q3 round 3): no re-send to the verified Director's `from` address is "
          "left in either skill", not left, str(left))


# VIL-1555: a Manager's copy of a merge handoff record goes to the Head's bot as a new chat, and
# Orca refuses `--chat new` to a bot unless the type is `handoff` or `question`
# (`invalid_argument`). The `merge_ready` send was refused on hal on 2026-12-09, in VIL-1546's
# merge handoff, as that ticket's record comment reads, per the Manager; the same message for a
# send with no `--type` was seen 2026-11-30 (dotfiles docs/reference/orca-bots.md, "--chat new
# needs --type and a bot target"). A refused mail leaves no independent wake on the record's
# deadline, so step 3 sends it as `handoff`, whose body names the one thing the Head takes over
# and leaves the merge with the record's Merger. The repeat send to the Merger keeps `merge_ready`
# (REPEAT_CMD above).
HEAD_MAIL_CMD = ('orca orchestration send --to "<his bot: address>" --chat new --type handoff '
                 '--subject "VIL-N merge handoff: <owner/repo>#<N>" '
                 '--body-file "<a file outside the repo>" --json')
# the sentence leads the body, ahead of the record and the step 2 line, which is an imperative to
# the Director ("Merge it ... and reply with one line")
HEAD_MAIL_BODY = ("the body first `The handoff line below is the Merger's, not yours. You take over "
                  "one thing: arming the deadline watch under the record's key. The record's "
                  "Merger keeps the merge, and you have no merge authority.`, then the record, "
                  "its link, the handoff line of step 2 and `No reply needed.`")
FENCED = re.compile(r"```.*?```", re.DOTALL)
SEND_FLAGS = ("--to", "--chat", "--type")
UNREAD = re.compile(r"\$[A-Za-z_{(]")  # a variable or command the test cannot expand
BOUNDARY_CHARS = ";&|()\n"  # shell control operators and the newline that ends a command


def command_tokens(unit: str) -> list:
    """`unit` as a list of commands, each a list of words: shlex in POSIX mode splits the words
    (quotes, escapes), and a run of `;`, `&`, `|`, `(`, `)` or a newline outside quotes ends a
    command. A backslash immediately followed by a newline is removed first, as POSIX does; a
    backslash followed by anything else (blanks, a carriage return) is an escape, not a
    continuation. Raises ValueError for a quote that never closes."""
    lex = shlex.shlex(unit.replace("\\\n", ""), posix=True, punctuation_chars=BOUNDARY_CHARS)
    lex.whitespace = " \t\r"  # a newline is a boundary, not blank space
    lex.whitespace_split = True
    commands: list = [[]]
    for tok in lex:
        if set(tok) <= set(BOUNDARY_CHARS):
            commands.append([])
        else:
            commands[-1].append(tok)
    return commands


def send_flag_values(words: list) -> dict:
    """`--to`, `--chat` and `--type` -> every value the words give them, in either form (`--to
    value` or `--to=value`); a flag with no value after it (the command ends, or another flag
    follows) gets ''."""
    values: dict = {flag: [] for flag in SEND_FLAGS}
    for i, tok in enumerate(words):
        flag, eq, value = tok.partition("=")
        if flag in SEND_FLAGS and eq:
            values[flag].append(value)
        elif tok in SEND_FLAGS:
            nxt = words[i + 1] if i + 1 < len(words) else ""
            values[tok].append("" if nxt.startswith("--") else nxt)
    return values


def orchestration_sends(text: str) -> list:
    """Every `orchestration send` command in `text` (a skill's raw text) as a dict of its `--to`,
    `--chat` and `--type` values, each a list; a command whose words shlex can't split is
    `{"unparsed": unit}`. It reads inline code spans (a newline inside one is Markdown's line
    wrap, a blank) and fenced blocks (a newline ends a command), takes the flags only from the
    send's own command (up to its first newline or `;`, `&&`, `||`, `|` outside quotes, so a
    later command's flags are not the send's), and finds the send by the two words
    `orchestration send`, after any prefix such as `"${ORCA_CLI_COMMAND:-orca}"`."""
    units = [m.group(0)[3:-3] for m in FENCED.finditer(text)]
    units += [" ".join(s.split("\n")) for s in re.findall(r"`([^`]*)`", FENCED.sub(" ", text))]
    sends = []
    for unit in units:
        if "orchestration" not in unit or "send" not in unit:
            continue
        try:
            commands = command_tokens(unit)
        except ValueError:
            sends.append({"unparsed": unit})
            continue
        for words in commands:
            for i in range(len(words) - 1):
                if words[i] == "orchestration" and words[i + 1] == "send":
                    sends.append(send_flag_values(words[i + 2:]))
                    break
    return sends


def bot_send_problems(name: str, text: str) -> list:
    """Sends in `text` that Orca refuses or that mail the Head the wrong type: a send to a bot
    address (a `--to` value with `bot:`) of type `merge_ready`, and a send to a bot with
    `--chat new` of any type but `handoff` or `question` (none included). It fails closed: a
    send it can't split, a flag value it can't read (empty, blank, a lone backslash, an
    unexpanded `$VAR`, or none because the command ended), and a flag given twice with different
    values are problems, so an ambiguous send never passes."""
    problems = []
    for flags in orchestration_sends(text):
        if "unparsed" in flags:
            problems.append(f"{name}: a send shlex can't split (unreadable): {flags['unparsed'][:80]!r}")
            continue
        unread = [f"{flag} {v!r}" for flag in SEND_FLAGS for v in flags[flag]
                  if not v.strip() or v.strip() == "\\" or UNREAD.search(v)]
        if unread:
            problems.append(f"{name}: a send with an unreadable flag value ({', '.join(unread)})")
            continue
        twice = [flag for flag in SEND_FLAGS if len(set(flags[flag])) > 1]
        if twice:
            problems.append(f"{name}: a send gives {', '.join(twice)} two different values")
            continue
        for to in flags["--to"]:
            if "bot:" not in to:
                continue
            if "merge_ready" in flags["--type"]:
                problems.append(f"{name}: a send of type merge_ready to {to!r}")
            elif "new" in flags["--chat"] and not (
                    flags["--type"] and set(flags["--type"]) <= {"handoff", "question"}):
                problems.append(f"{name}: a --chat new send to {to!r} of type "
                                f"{flags['--type'] or None!r}, which Orca refuses")
    return problems


def bullet_between(text: str, start: str, end: str) -> str:
    return text[text.index(start):text.index(end, text.index(start) + len(start))]


def head_mail_problems(flat: dict, raw: dict) -> list:
    """What is wrong with the Head's copy of a merge handoff record in the two skills' text
    (`flat`: each skill's text with whitespace collapsed; `raw`: as read, which the send parser
    needs for its backslash-newline continuations). A forbidden form is found whatever its
    flag order or Markdown form; the required form is pinned exactly (HEAD_MAIL_CMD, HEAD_MAIL_BODY)."""
    manager, director = flat["manager-mode"], flat["director-mode"]
    problems = []
    a, b = manager.index("3. **With a Head,**"), manager.index("4. **The acknowledgement**")
    step3 = manager[a:b]
    if HEAD_MAIL_CMD not in step3:
        problems.append("manager-mode step 3 lacks the command: " + HEAD_MAIL_CMD)
    if HEAD_MAIL_BODY not in step3:
        problems.append("manager-mode step 3's body lacks its order (takeover sentence first, then "
                        "the record, its link, the step 2 line, No reply needed.): " + HEAD_MAIL_BODY)
    for name in ("director-mode", "manager-mode"):
        problems += bot_send_problems(name, raw[name])
    if REPEAT_CMD not in manager:
        problems.append("manager-mode step 4 lost the repeat send's `merge_ready` command")
    bullet = bullet_between(director, "- **A merge handoff.**", "- **A notice**")
    if "as type `handoff` (`dv:manager-mode`" not in bullet or "merge_ready" in bullet:
        problems.append("director-mode's \"A merge handoff\" does not name the Head's copy as "
                        "type `handoff`, or still names `merge_ready`")
    # the two other places that name the Head's copy: they say `handoff` (required, exact) and
    # their whole bullet has no `merge_ready` (forbidden, in any wording)
    for name, phrase, start, end in (
            ("manager-mode", "the merge handoff's `handoff` mail to him (step 3)",
             "- **The preamble's limits are Orca's defaults", "## Reporting to me"),
            ("director-mode", "the merge handoff's `handoff` mail always uses `--chat new`",
             "- **Reuse a settled chat,**", "\n- **")):
        text = flat[name]
        if phrase not in text:
            problems.append(f"{name} lacks: {phrase}")
        elif "merge_ready" in bullet_between(text, start, end.lstrip("\n")):
            problems.append(f"{name}: the bullet with `{phrase}` still names merge_ready")
    return problems


# Mutants: skill text appended to dv:manager-mode that the guard must catch, or, where `expect` is
# None, must let pass. `expect` is a piece of the problem the new check reports. `old` is "regex"
# when fdadd2c's inline-span regex (OLD_MERGE_READY_TO_BOT) missed the mutant.
OLD_MERGE_READY_TO_BOT = re.compile(r"`[^`]*\bbot:[^`]*\bmerge_ready\b[^`]*`")  # fdadd2c's check
STEP3 = HEAD_MAIL_CMD.replace("orca orchestration", "orchestration")
MUTANTS = (
    ("a bot merge_ready send with --type before --to in an inline span",
     '`orca orchestration send --type merge_ready --chat new --to "bot:<the Head>" '
     '--subject "x" --body-file "<f>" --json`', "regex", "merge_ready"),
    ("the same send in a fenced bash block, flags reversed",
     '```bash\norca orchestration send --subject "x" --type merge_ready \\\n'
     '  --to "bot:<the Head>" --chat new --body-file "<f>" --json\n```', "regex", "merge_ready"),
    ("a --chat new send to a bot of type status",
     '`orca orchestration send --to "bot:<the Head>" --chat new --type status --subject "x"`',
     "", "refuses"),
    ("a fenced merge_ready send with --to, a backslash-newline and the bot address",
     '```bash\norca orchestration send --type merge_ready --to \\\n  "bot:<the Head>" '
     '--subject "x" --json\n```', "", "merge_ready"),
    ("a backslash-newline between --type and merge_ready",
     '```bash\norca orchestration send --to "bot:<the Head>" --type \\\n  merge_ready --json\n```',
     "", "merge_ready"),
    ("a backslash and a blank before the newline is not a continuation: --type has no value",
     '```bash\norca orchestration send --to "bot:<the Head>" --type \\ \n  merge_ready --json\n```',
     "", "unreadable"),
    ("the same with a carriage return before the newline",
     '```bash\r\norca orchestration send --to "bot:<the Head>" --type \\\r\n  merge_ready '
     '--json\r\n```', "", "unreadable"),
    ("a bot send whose --type is a bare $TYPE",
     '`orca orchestration send --to "bot:<the Head>" --type "$TYPE" --subject "x"`',
     "", "unreadable"),
    ("a merge_ready send whose --to is a bare $HEAD (so no bot: to read)",
     '`orca orchestration send --to $HEAD --chat new --type merge_ready --json`',
     "", "unreadable"),
    ("the --flag=value form to a bot",
     '`orca orchestration send --to="bot:<the Head>" --chat=new --type=status`', "", "refuses"),
    ("a bare newline between --to and its value ends the command, so --to has no value",
     '```bash\norca orchestration send --to\n  "bot:<the Head>" --type merge_ready\n```',
     "", "unreadable"),
    ("the ORCA_CLI_COMMAND prefix before a bot merge_ready send",
     '`"${ORCA_CLI_COMMAND:-orca}" orchestration send --to "bot:<the Head>" --type merge_ready`',
     "", "merge_ready"),
    ("a --chat new bot send with no --type, then `echo --type handoff` on the next line",
     '```bash\norca orchestration send --to "bot:<the Head>" --chat new --subject "x"\n'
     'echo --type handoff\n```', "", "refuses"),
    ("a valid step 3 handoff, then `echo --type merge_ready` on the next line",
     '```bash\n' + STEP3 + '\necho --type merge_ready\n```', "", None),
    ("a --chat new bot send with no --type, then `; echo --type handoff` on one line",
     '`orca orchestration send --to "bot:<the Head>" --chat new ; echo --type handoff`',
     "", "refuses"),
    ("a valid step 3 handoff, then `; echo --type merge_ready` on one line",
     '`' + STEP3 + ' ; echo --type merge_ready`', "", None),
    ("a valid step 3 handoff, then `&& echo --type merge_ready` and a pipe",
     '`' + STEP3 + ' && echo --type merge_ready | cat`', "", None),
    ("a send whose --type is given twice, merge_ready and handoff",
     '`orca orchestration send --to "bot:<the Head>" --type handoff --type merge_ready`',
     "", "two different values"),
)
LEGIT_SENDS = ('`orca orchestration send --to "bot:<name>" --chat new --type question --subject "x"` '
               '`orca orchestration send --to "bot:<the Head>" --type status --subject "x"` '
               '`orca orchestration send --to "orca_session_id:<id>" --type merge_ready --json` '
               f'`{HEAD_MAIL_CMD}`')


def head_mail_check(flat: dict, raw: dict) -> None:
    problems = head_mail_problems(flat, raw)
    check("merge handoff (VIL-1555): the Head's copy of the record goes as `--chat new --type "
          "handoff` (Orca refuses `merge_ready` on a new chat to a bot), its body names the one "
          "thing he takes over and that the record's Merger keeps the merge, and every place "
          "that names the type says `handoff` while the repeat send keeps `merge_ready`",
          not problems, "\n     ".join(problems))
    # the guard is not vacuous: each mutant is appended to dv:manager-mode's text; one with an
    # `expect` must add a problem that says so, one with none must add nothing
    for label, mutant, old, expect in MUTANTS:
        mutated_raw = dict(raw, **{"manager-mode": raw["manager-mode"] + "\n" + mutant})
        mutated_flat = dict(flat, **{"manager-mode": " ".join(mutated_raw["manager-mode"].split())})
        found = bot_send_problems("x", mutant)
        added = len(head_mail_problems(mutated_flat, mutated_raw)) - len(problems)
        if expect is None:
            ok = not found and added == 0
        else:
            ok = any(expect in f for f in found) and added > 0
        if old == "regex":
            ok = ok and not OLD_MERGE_READY_TO_BOT.search(" ".join(mutant.split()))
        check(f"merge handoff (VIL-1555) mutant: {label} is "
              + ("let pass" if expect is None else "caught")
              + (", and the old inline-span regex missed it" if old else ""),
              ok, f"{found} (added {added})")
    check("merge handoff (VIL-1555) mutant control: a question or status to a bot, the repeat send "
          "to an orca_session_id: address with merge_ready, and step 3's own handoff all pass",
          not bot_send_problems("x", LEGIT_SENDS) and len(orchestration_sends(LEGIT_SENDS)) == 4,
          str(bot_send_problems("x", LEGIT_SENDS)))


def main() -> int:
    global SCRIPT, HW
    if len(sys.argv) > 1:
        SCRIPT = Path(sys.argv[1]).resolve()
    HW = load_module()
    for test in (test_static, test_outcomes, test_arm, test_close, test_successor_gate,
                 test_retire, test_full, test_restart, test_text_and_values, test_more,
                 test_recheck, test_fix_round1, test_review_round1, test_review_round2,
                 test_merge_handoff):
        test()
    print()
    if failures:
        print(f"{len(failures)} failure(s):")
        for f in failures:
            print(" - " + f)
        return 1
    print("all head_wait checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
