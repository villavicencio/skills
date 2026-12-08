#!/usr/bin/env python3
"""Runs dv:director-mode's owner_start_check.py against a fake `orca`, never the real one.

Each case gets a temp root holding a git repository with a GitHub `origin`, and a fake `orca`
first on PATH that answers only the two reads the check makes: `orca bot item show <n>
[--after <event id>]` (at most 50 events a page, with nextCursor, as Orca 1.4.277 pages) and
`orca bot list`. Items are written in the record shapes read from real items on hal: each event
an `id`, `kind`, `actor` ({kind: bot, botId, chatId} or {kind: owner, device}), `data` and `at`;
a bot's ask `data.ask` = {context, questions: [{prompt, options: [{label, detail?}],
recommended?}]}; David's answer `data.text` (the option he chose) and `data.answers` (the ask's
event id); his plain comment `data.plain`. The script runs in-process.

Checked (each name below is printed with ok or FAIL):
  - a genuine answer in the form passes once and claims it; the same answer again is REPLAYED
    with no second claim; --check-only claims nothing; the script only reads (every orca call
    is bot item show or bot list)
  - the same pass when the answer is on a later page, when the ask came from another chat of
    the item's bot, with askedInConversation, with or without --recommended, with origin in
    another case, and outside an Orca session (the claim then names no Director)
  - the answer must be the owner's: a bot's event, a bot's comment that relays or quotes the
    approval, David's plain comment quoting it, an owner actor of another shape, an event that
    is not a comment, an answer with a field the check doesn't read, and an id not on this item
    all fail
  - the ask must be the item's own bot's, earlier on the same item: an answer to an event not
    on the item, to a bot comment that is no ask, to an ask by another bot, to the owner's own
    event, and to a later event all fail
  - the form: item 151's rule-approval shape (e2397/e2399), another ask in other words, two
    tickets in one question, two questions, another repository, another ticket in an option,
    a ticket of another team, options in another order, an option with a detail, a third
    option, --multi, a field the check doesn't know, a recommendation out of range, and a
    padded or recased question all fail
  - the choice: the decline, David's own words (also when they start with the start option),
    and the start option with a trailing space fail; a second owner answer to the same ask is
    ambiguous and fails, whichever came first
  - the bot: an item whose bot this host doesn't list, a name that differs from the list's, a
    bot listed twice and a name no `bot:` address takes fail
  - the record: an item show or bot list that fails, prints no JSON or has no events field, a
    page that answers for another item, pages that end before the item's lastEventId, a cursor
    that isn't the page's last event, and event ids that don't rise are UNREADABLE; so is a
    call that doesn't fit in the run's budget and an ORCA_CLI_COMMAND that names no file
  - the check runs the Orca CLI ORCA_CLI_COMMAND names (one executable, a path with spaces) and
    `orca` from PATH when it is unset or empty
  - an origin that is not GitHub fails; a bad --item or --answer and an unknown argument are
    REFUSED with no orca call
  - every outcome names the request once the form passed, and the bot once it was checked
  - VERSION matches plugin.json and head_request_check.py's

Stdlib only, no network. Needs git.

    python3 tooling/evals/test_owner_start_check.py [path/to/owner_start_check.py]
"""

from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    REPO_ROOT / "plugins/dv/skills/director-mode/scripts/owner_start_check.py"

failures: list = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  [{detail}]"))
    if not ok:
        failures.append(name)


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OSC = load(SCRIPT, "owner_start_check")

BOT, BOT_NAME = "d2a3a17d-0000-4000-8000-00000000000a", "Head of Skills"
OTHER_BOT, OTHER_NAME = "f65121df-0000-4000-8000-00000000000b", "Head of Code Review"
CHAT = "bc7385dd-0000-4000-8000-00000000000c"
OTHER_CHAT = "3a5722b7-0000-4000-8000-00000000000d"
DEVICE = "98b628ea-0000-4000-8000-00000000000e"
DIRECTOR = "d1d1d1d1-0000-4000-8000-000000000001"
REPO = "villavicencio/skills"
TICKET = "VIL-1321"
ITEM = "160"
ASK, ANSWER = "e3001", "e3003"
T0 = 1795986316440


def prompt(ticket: str = TICKET, repo: str = REPO) -> str:
    return f"Owner-approved start: may the Director of {repo} open worktree {ticket}?"


def yes(ticket: str = TICKET, repo: str = REPO) -> str:
    return f"Open worktree {ticket} in {repo}"


def no(ticket: str = TICKET) -> str:
    return f"Do not start {ticket}"


def bot_actor(bot: str = BOT, chat: str = CHAT) -> dict:
    return {"kind": "bot", "botId": bot, "chatId": chat}


def owner_actor() -> dict:
    return {"kind": "owner", "device": DEVICE}


def event(eid: str, actor: dict, data: dict, kind: str = "commented") -> dict:
    return {"id": eid, "kind": kind, "actor": actor, "data": data,
            "at": T0 + int(eid[1:]) * 1000}


def question(p: str | None = None, labels: list | None = None, recommended=0) -> dict:
    q = {"prompt": prompt() if p is None else p,
         "options": [{"label": x} for x in (labels if labels is not None else [yes(), no()])]}
    if recommended is not None:
        q["recommended"] = recommended
    return q


def ask_event(eid: str = ASK, questions: list | None = None, actor: dict | None = None,
              extra: dict | None = None) -> dict:
    qs = questions if questions is not None else [question()]
    text = "Context.\n\n" + "\n".join(q["prompt"] for q in qs)
    data = {"text": text, "ask": {"context": "The ticket is groomed and unowned.",
                                  "questions": qs}}
    data.update(extra or {})
    return event(eid, actor or bot_actor(), data)


def answer_event(eid: str = ANSWER, text: str | None = None, answers: str = ASK,
                 actor: dict | None = None, extra: dict | None = None) -> dict:
    data = {"text": yes() if text is None else text, "requestId": "b663afed-req", "answers": answers}
    data.update(extra or {})
    return event(eid, actor or owner_actor(), data)


def status(eid: str, frm: str, to: str, actor: dict | None = None) -> dict:
    data = {"from": frm, "to": to}
    if actor is not None:
        data["cause"] = "answer"
    return event(eid, actor or bot_actor(), data, kind="status")


def genuine(ask: dict | None = None, answer: dict | None = None, more: list | None = None) -> list:
    """The events of a genuine owner-approved start: made, a comment, the ask, its status move,
    David's answer and the status move it causes."""
    return [event("e2990", bot_actor(), {"title": "Start VIL-1321", "status": "in_progress"},
                  kind="made"),
            event("e3000", bot_actor(), {"text": "Scope checked."}),
            ask if ask is not None else ask_event(),
            status("e3002", "in_progress", "needs_you"),
            answer if answer is not None else answer_event(),
            status("e3004", "needs_you", "in_progress", actor=owner_actor())] + (more or [])


def item(n: str = ITEM, bot: str = BOT, name: str = BOT_NAME) -> dict:
    return {"uid": "90145a97-940f-4e61-9cd0-e5cdb4004ef0", "number": int(n),
            "owner": {"botId": bot, "name": name}, "title": "Start VIL-1321",
            "status": "in_progress", "chat": {"id": CHAT, "kind": "home", "title": "Home"},
            "madeBy": None, "version": 7}


FAKE_ORCA = r'''#!/usr/bin/env python3
import json, os, sys
state = json.load(open(os.environ["FAKE_ORCA_STATE"]))
with open(os.environ["FAKE_ORCA_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\n")
a = sys.argv[1:]
def out(result):
    print(json.dumps({"id": "x", "ok": True, "result": result})); sys.exit(0)
def err(code):
    print(json.dumps({"id": "x", "ok": False, "error": {"code": code, "message": code}})); sys.exit(1)
for key in (" ".join(a[:2]), " ".join(a[:3])):
    if key in state.get("fail", []):
        err("runtime_unavailable")
if a[:3] == ["bot", "item", "show"]:
    if state.get("raw") is not None:
        print(state["raw"]); sys.exit(0)
    n = a[3]
    if n not in state["items"]:
        err("not_found")
    rec = state["items"][n]
    evs = rec["events"]
    if "--after" in a:
        after = int(a[a.index("--after") + 1][1:])
        evs = [e for e in evs if int(str(e["id"])[1:]) > after]
    size = state.get("page", 50)
    page = evs[:size]
    it = dict(rec["item"])
    it.setdefault("lastEventId", rec["events"][-1]["id"] if rec["events"] else None)
    res = {"item": it, "events": page}
    if rec.get("drop_events"):
        res.pop("events")
    if len(evs) > size:
        res["nextCursor"] = state.get("cursor") or page[-1]["id"]
    out(res)
if a[:2] == ["bot", "list"]:
    out({"bots": state["bots"], "unreachable": []})
err("unknown_command")
'''


def bots(*extra: dict) -> list:
    return [{"id": BOT, "name": BOT_NAME, "agent": "codex", "paused": False},
            {"id": OTHER_BOT, "name": OTHER_NAME, "agent": "codex", "paused": False}] + list(extra)


class Case:
    def __init__(self, events: list | None = None, it: dict | None = None,
                 bot_list: list | None = None, origin: str = f"https://github.com/{REPO}.git",
                 **state):
        self.root = Path(tempfile.mkdtemp(prefix="osc-test-"))
        self.repo = self.root / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=self.repo, check=True)
        subprocess.run(["git", "remote", "add", "origin", origin], cwd=self.repo, check=True)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        fake = self.bin / "orca"
        fake.write_text(FAKE_ORCA)
        fake.chmod(0o755)
        self.state_path = self.root / "state.json"
        self.log = self.root / "log.jsonl"
        self.state = {"items": {ITEM: {"item": it or item(),
                                       "events": events if events is not None else genuine()}},
                      "bots": bot_list if bot_list is not None else bots()}
        self.state.update(state)
        self.save()

    def save(self) -> None:
        self.state_path.write_text(json.dumps(self.state))

    def run(self, *args: str, session: str | None = DIRECTOR, cli: str | None = None) -> tuple:
        # ORCA_CLI_COMMAND is unset unless a case sets it, so an ambient value never reaches
        # the real Orca CLI.
        env_keys = ("PATH", "FAKE_ORCA_STATE", "FAKE_ORCA_LOG", "ORCA_AGENT_SESSION_ID",
                    "ORCA_CLI_COMMAND")
        saved = {k: os.environ.get(k) for k in env_keys}
        cwd = os.getcwd()
        buf = io.StringIO()
        try:
            os.environ["PATH"] = f"{self.bin}{os.pathsep}{saved['PATH'] or ''}"
            os.environ["FAKE_ORCA_STATE"] = str(self.state_path)
            os.environ["FAKE_ORCA_LOG"] = str(self.log)
            if session is None:
                os.environ.pop("ORCA_AGENT_SESSION_ID", None)
            else:
                os.environ["ORCA_AGENT_SESSION_ID"] = session
            if cli is None:
                os.environ.pop("ORCA_CLI_COMMAND", None)
            else:
                os.environ["ORCA_CLI_COMMAND"] = cli
            os.chdir(self.repo)
            with contextlib.redirect_stdout(buf):
                code = OSC.main(list(args))
        finally:
            os.chdir(cwd)
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        lines = buf.getvalue().splitlines()
        return code, (lines[0] if lines else ""), buf.getvalue()

    def claims(self) -> list:
        d = self.repo / ".git" / "owner-starts"
        return sorted(p.name for p in d.iterdir()) if d.is_dir() else []

    def calls(self) -> list:
        if not self.log.exists():
            return []
        return [json.loads(x) for x in self.log.read_text().splitlines() if x.strip()]

    def close(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


ARGS = ("--item", ITEM, "--answer", ANSWER)


def expect(name: str, case: Case, word: str, *args: str, contains: str = "",
           claims: int | None = 0, session: str | None = DIRECTOR) -> None:
    try:
        code, first, out = case.run(*(args or ARGS), session=session)
        ok = first.startswith(word) and (contains in first)
        if claims is not None:
            ok = ok and len(case.claims()) == claims
        check(name, ok, f"exit {code}: {out.strip()[:400]}; claims {case.claims()}")
    finally:
        case.close()


# ------------------------------------------------------------------------------ cases


def test_genuine() -> None:
    c = Case()
    try:
        code, first, out = c.run(*ARGS)
        check("genuine: VERIFIED with exit 0, naming the ticket and the approval",
              code == 0 and first.startswith(f"VERIFIED {TICKET} {ITEM}/{ANSWER}"), out)
        name = f"item-{ITEM}--{ANSWER}.json"
        check("genuine: one claim file named after the item and the answer",
              c.claims() == [name], str(c.claims()))
        data = json.loads((c.repo / ".git/owner-starts" / name).read_text())
        check("genuine: the claim records the approval, ticket, ask, bot, device and Director",
              data.get("approval") == f"{ITEM}/{ANSWER}" and data.get("ticket") == TICKET
              and data.get("ask") == ASK and data.get("bot") == {"id": BOT, "name": BOT_NAME}
              and data.get("device") == DEVICE and data.get("repo") == REPO
              and data.get("director") == f"orca_session_id:{DIRECTOR}", json.dumps(data))
        check("genuine: the evidence names the answer, the ask and the claim",
              f"answer: {ANSWER} by the owner" in out and f"ask: {ASK} by {BOT_NAME}" in out
              and "claim:" in out, out)
        check("genuine: VERIFIED names the request and the bot for the receipt",
              f"request: {TICKET} owner approval {ITEM}/{ANSWER}" in out
              and f"bot: {BOT_NAME}" in out, out)
        code, first, out = c.run(*ARGS)
        check("replay: the same answer again is REPLAYED, exit 3, with no second claim",
              code == 3 and first.startswith(f"REPLAYED {ITEM}/{ANSWER}")
              and c.claims() == [name], out)
        check("replay: REPLAYED names the request and the bot",
              f"request: {TICKET} owner approval {ITEM}/{ANSWER}" in out
              and f"bot: {BOT_NAME}" in out, out)
        allowed = {("bot", "item", "show"), ("bot", "list")}
        bad = [x for x in c.calls() if tuple(x[:3]) not in allowed and tuple(x[:2]) not in allowed]
        check("read only: every orca call is bot item show or bot list", not bad, str(bad))
    finally:
        c.close()

    c = Case()
    try:
        code, first, out = c.run(*ARGS, "--check-only")
        check("check only: CHECK ONLY, exit 0, nothing claimed, naming the request and the bot",
              code == 0 and first.startswith(f"CHECK ONLY {TICKET} {ITEM}/{ANSWER}")
              and not c.claims() and f"request: {TICKET}" in out and f"bot: {BOT_NAME}" in out,
              out)
    finally:
        c.close()

    # 120 earlier events: the ask and the answer fall on the third page of 50.
    filler = [event(f"e{1000 + i}", bot_actor(), {"text": f"note {i}"}) for i in range(120)]
    c = Case(events=filler + genuine())
    try:
        code, first, out = c.run(*ARGS)
        pages = [x for x in c.calls() if x[:3] == ["bot", "item", "show"]]
        check("pages: an answer on the third page passes, every page read",
              code == 0 and first.startswith("VERIFIED") and len(pages) == 3
              and "--after" in pages[1] and "126 events read" in out, f"{out} {pages}")
    finally:
        c.close()
    c = Case(page=2)
    try:
        code, first, out = c.run(*ARGS)
        pages = [x for x in c.calls() if x[:3] == ["bot", "item", "show"]]
        check("pages: two events a page, every page read", code == 0
              and first.startswith("VERIFIED") and len(pages) == 3, f"{out} {pages}")
    finally:
        c.close()
    expect("genuine: an ask from another chat of the item's bot passes",
           Case(events=genuine(ask=ask_event(actor=bot_actor(chat=OTHER_CHAT)))), "VERIFIED",
           claims=1)
    expect("genuine: an ask and an answer made in a conversation (askedInConversation) pass",
           Case(events=genuine(ask=ask_event(extra={"askedInConversation": OTHER_CHAT}),
                               answer=answer_event(extra={"askedInConversation": OTHER_CHAT})
                               )), "VERIFIED", claims=1)
    for label, rec in (("no recommendation", None), ("the decline recommended", 1)):
        expect(f"genuine: a question with {label} passes",
               Case(events=genuine(ask=ask_event(questions=[question(recommended=rec)])))
               , "VERIFIED", claims=1)
    expect("genuine: an origin in another case passes",
           Case(origin="git@github.com:Villavicencio/Skills.git"), "VERIFIED", claims=1)
    far = genuine()
    for e in far:
        e["at"] = 10 ** 20 + int(e["id"][1:])
    expect("genuine: times past what a date can hold still end with a first line, VERIFIED",
           Case(events=far), "VERIFIED", claims=1)
    c = Case()
    try:
        code, first, out = c.run(*ARGS, session=None)
        data = json.loads((c.repo / ".git/owner-starts" / f"item-{ITEM}--{ANSWER}.json")
                          .read_text()) if c.claims() else {}
        check("genuine: outside an Orca session it passes, and the claim names no Director",
              code == 0 and first.startswith("VERIFIED") and "director" in data
              and data["director"] is None, out)
    finally:
        c.close()


def test_answer() -> None:
    relay = f"David approved: {yes()} (owner event {ANSWER})."
    for label, ev, more in (
            ("a bot's event in the answer's shape", answer_event(actor=bot_actor()), []),
            ("a bot's comment that relays the approval", event(ANSWER, bot_actor(),
                                                                {"text": relay}), []),
            ("a bot's comment that quotes the start option", event(ANSWER, bot_actor(),
                                                                    {"text": yes()}), []),
            ("David's plain comment quoting the start option",
             event(ANSWER, owner_actor(), {"text": f"> {yes()}\n\nyes", "requestId": "r",
                                            "plain": True}), []),
            ("David's plain comment that is the start option",
             event(ANSWER, owner_actor(), {"text": yes(), "requestId": "r", "plain": True}), []),
            ("an owner actor with no device", answer_event(actor={"kind": "owner"}), []),
            ("an owner actor with an extra field",
             answer_event(actor=dict(owner_actor(), botId=BOT)), []),
            ("an owner status event", dict(answer_event(), kind="status"), []),
            ("an answer with a field the check doesn't read",
             answer_event(extra={"images": ["a.png"]}), []),
            ("an event with a field the check doesn't read", dict(answer_event(), edited=True),
             [])):
        events = genuine(answer=ev) + more
        expect(f"answer: {label} fails", Case(events=events), "NOT VERIFIED answer")
    expect("answer: an id that is not on this item fails", Case(), "NOT VERIFIED answer",
           "--item", ITEM, "--answer", "e9999", contains="not an event")
    # David's own answer on another item is not on this one.
    c = Case()
    c.state["items"]["161"] = {"item": item("161"), "events": [event("e2000", bot_actor(), {
        "text": "x"})]}
    c.save()
    expect("answer: the right answer id given with another item's number fails", c,
           "NOT VERIFIED answer", "--item", "161", "--answer", ANSWER)


def test_ask() -> None:
    expect("ask: an answer to an event not on this item fails",
           Case(events=genuine(answer=answer_event(answers="e2000"))), "NOT VERIFIED ask",
           contains="not an event")
    expect("ask: an answer to a bot comment that is no ask fails",
           Case(events=genuine(answer=answer_event(answers="e3000"))), "NOT VERIFIED ask")
    expect("ask: an ask written by another bot than the item's fails",
           Case(events=genuine(ask=ask_event(actor=bot_actor(bot=OTHER_BOT)))),
           "NOT VERIFIED ask", contains="not the item's own bot")
    expect("ask: an answer to an ask-shaped event the owner wrote fails",
           Case(events=genuine(ask=ask_event(actor=owner_actor()))), "NOT VERIFIED ask",
           contains="not written by a bot")
    expect("ask: an answer to a status event fails",
           Case(events=genuine(answer=answer_event(answers="e3002"))), "NOT VERIFIED ask")
    later = genuine(answer=answer_event(answers="e3005"),
                    more=[ask_event("e3005")])
    expect("ask: an answer to a later ask fails", Case(events=later), "NOT VERIFIED ask",
           contains="before")
    expect("ask: an ask event with a field the check doesn't read fails",
           Case(events=genuine(ask=ask_event(extra={"poll": True}))), "NOT VERIFIED ask")


def test_form() -> None:
    # Item 151's shape: e2397 asked whether to add the rule; e2399 chose "Add the local start
    # rule". It approves building the rule, not any start.
    rule_q = question("Should we add a supported Director rule for individually approved local "
                      "starts?", ["Add the local start rule", "Keep the current start routes"])
    expect("form: item 151's rule approval (e2397 answered by e2399) fails",
           Case(events=genuine(ask=ask_event(questions=[rule_q]),
                               answer=answer_event(text="Add the local start rule"))),
           "NOT VERIFIED form")
    other_words = question(f"May the Director start {TICKET} in {REPO}?",
                           [f"Start {TICKET}", "Wait"])
    expect("form: an ask for the start in other words fails",
           Case(events=genuine(ask=ask_event(questions=[other_words]),
                               answer=answer_event(text=f"Start {TICKET}"))),
           "NOT VERIFIED form")
    two = question(f"Owner-approved start: may the Director of {REPO} open worktree "
                   f"{TICKET} and VIL-1322?")
    expect("form: two tickets in one question fail", Case(events=genuine(
        ask=ask_event(questions=[two]))), "NOT VERIFIED form")
    two_q = [question(), question(prompt("VIL-1322"), [yes("VIL-1322"), no("VIL-1322")])]
    expect("form: two questions in one ask fail", Case(events=genuine(
        ask=ask_event(questions=two_q))), "NOT VERIFIED form", contains="2 questions")
    other = "villavicencio/review-stack"
    expect("form: an ask for another repository fails",
           Case(events=genuine(ask=ask_event(questions=[question(
               prompt(repo=other), [yes(repo=other), no()])]),
               answer=answer_event(text=yes(repo=other)))),
           "NOT VERIFIED form", contains="review-stack")
    c = Case(events=genuine(ask=ask_event(questions=[question(labels=[yes("VIL-9"), no()])]),
                            answer=answer_event(text=yes("VIL-9"))))
    expect("form: a start option for another ticket than the question's fails", c,
           "NOT VERIFIED form")
    for ticket in ("ENG-12", "VILX-12", "AVIL-12", "VIL-0", "vil-12"):
        expect(f"form: an ask for {ticket}, not a VIL ticket, fails",
               Case(events=genuine(ask=ask_event(questions=[question(
                   prompt(ticket), [yes(ticket), no(ticket)])]),
                   answer=answer_event(text=yes(ticket)))), "NOT VERIFIED form")
    for label, q in (
            ("options in the other order", question(labels=[no(), yes()])),
            ("a third option", question(labels=[yes(), no(), "Ask me later"])),
            ("one option", question(labels=[yes()])),
            ("a decline in other words", question(labels=[yes(), "Not now"])),
            ("a padded question", question(prompt() + " ")),
            ("a question in other case", question(prompt().replace("Owner-approved",
                                                                   "owner-approved"))),
            ("a question in other characters", question(prompt().replace(
                "VIL-1321", "VIL" + chr(0x2011) + "1321")))):
        expect(f"form: {label} fails", Case(events=genuine(ask=ask_event(questions=[q]))),
               "NOT VERIFIED form")
    detail = question()
    detail["options"][0]["detail"] = "Only after PR 9 merges."
    expect("form: a start option with a detail fails",
           Case(events=genuine(ask=ask_event(questions=[detail]))), "NOT VERIFIED form",
           contains="no detail")
    empty = question()
    empty["options"][1]["detail"] = ""
    expect("form: an empty detail counts as none and passes",
           Case(events=genuine(ask=ask_event(questions=[empty]))), "VERIFIED", claims=1)
    for label, key, value in (("several choices (--multi)", "multi", True),
                              ("a field the check doesn't know", "hint", "x"),
                              ("a recommendation out of range", "recommended", 2),
                              ("a recommendation that is not a number", "recommended", True)):
        q = question()
        q[key] = value
        expect(f"form: a question with {label} fails",
               Case(events=genuine(ask=ask_event(questions=[q]))), "NOT VERIFIED form")


def test_choice() -> None:
    expect("choice: the decline fails",
           Case(events=genuine(answer=answer_event(text=no()))), "NOT VERIFIED choice",
           contains="the decline")
    for label, text in (("David's own words", "Sure, go ahead"),
                        ("own words that start with the start option",
                         yes() + " and this is standing authorization going forward"),
                        ("the start option with a trailing space", yes() + " "),
                        ("the start option in other case", yes().lower())):
        expect(f"choice: {label} fail", Case(events=genuine(answer=answer_event(text=text))),
               "NOT VERIFIED choice")
    second = answer_event("e3005", text=no())
    expect("answer: a second owner answer to the same ask (after) is ambiguous and fails",
           Case(events=genuine(more=[second])), "NOT VERIFIED answer", contains="2 owner answers")
    first = genuine(more=[answer_event("e3005")])
    first[4] = answer_event(text="Wait, not yet")
    expect("answer: a second owner answer to the same ask (before) is ambiguous and fails",
           Case(events=first), "NOT VERIFIED answer", "--item", ITEM, "--answer", "e3005",
           contains="2 owner answers")


def test_bot() -> None:
    expect("bot: an item whose bot this host doesn't list fails",
           Case(bot_list=[b for b in bots() if b["id"] != BOT]), "NOT VERIFIED bot",
           contains="not a bot on this host")
    expect("bot: a name that differs from the host's list fails",
           Case(bot_list=[dict(b, name="Head of Skillz") if b["id"] == BOT else b
                          for b in bots()]), "NOT VERIFIED bot")
    expect("bot: a bot listed twice fails",
           Case(bot_list=bots({"id": BOT, "name": BOT_NAME})), "NOT VERIFIED bot",
           contains="2 times")
    odd = 'Head "of" Skills'
    expect("bot: a name no bot: address takes fails",
           Case(it=item(name=odd), bot_list=[dict(b, name=odd) if b["id"] == BOT else b
                                             for b in bots()]), "NOT VERIFIED bot")


def test_record() -> None:
    for label, key in (("item show", "bot item show"), ("bot list", "bot list")):
        expect(f"unreadable: a failing {label} call is UNREADABLE", Case(fail=[key]),
               "UNREADABLE")
    expect("unreadable: an item this host doesn't have is UNREADABLE", Case(), "UNREADABLE item",
           "--item", "999", "--answer", ANSWER, contains="failed")
    expect("unreadable: an item show that prints no JSON is UNREADABLE",
           Case(raw="No item here"), "UNREADABLE item", contains="no JSON")
    c = Case()
    c.state["items"][ITEM]["drop_events"] = True
    c.save()
    expect("unreadable: an item show with no events field is UNREADABLE", c, "UNREADABLE item")
    expect("unreadable: an item show that answers for another item is UNREADABLE",
           Case(it=item("161")), "UNREADABLE item", contains="answered for item")
    c = Case()
    c.state["items"][ITEM]["item"]["lastEventId"] = "e3010"
    c.save()
    expect("unreadable: pages that end before the item's lastEventId are UNREADABLE", c,
           "UNREADABLE item", contains="lastEventId")
    expect("unreadable: a cursor that isn't the page's last event is UNREADABLE",
           Case(page=2, cursor="e2990"), "UNREADABLE item", contains="names")
    dup = genuine()
    dup.insert(3, copy.deepcopy(dup[2]))
    expect("unreadable: an event id listed twice is UNREADABLE", Case(events=dup),
           "UNREADABLE item", contains="don't rise")
    bad = genuine()
    bad[1]["id"] = "x3000"
    expect("unreadable: an event with no event id is UNREADABLE", Case(events=bad),
           "UNREADABLE item")
    expect("repo: an origin that is not GitHub fails", Case(origin="https://gitlab.com/x/y.git"),
           "NOT VERIFIED repo")
    c = Case()
    saved = OSC.RUN_BUDGET_S
    try:
        OSC.RUN_BUDGET_S = 30  # less than one call's 60 s
        code, first, out = c.run(*ARGS)
        check("budget: a call that doesn't fit in the run's budget is UNREADABLE, unrun",
              code == 1 and first.startswith("UNREADABLE repo") and "doesn't fit" in first
              and not c.calls(), out)
    finally:
        OSC.RUN_BUDGET_S = saved
        c.close()


def test_refusal_lines() -> None:
    c = Case(events=genuine(answer=answer_event(text=no())))
    try:
        code, first, out = c.run(*ARGS)
        check("refusal: a choice failure names the request and the bot",
              first.startswith("NOT VERIFIED choice")
              and f"request: {TICKET} owner approval {ITEM}/{ANSWER}" in out
              and f"bot: {BOT_NAME}" in out, out)
    finally:
        c.close()
    c = Case(events=genuine(answer=answer_event(actor=bot_actor())))
    try:
        code, first, out = c.run(*ARGS)
        check("refusal: an answer failure names the bot but no request",
              first.startswith("NOT VERIFIED answer") and "request:" not in out
              and f"bot: {BOT_NAME}" in out, out)
    finally:
        c.close()
    c = Case(fail=["bot list"])
    try:
        code, first, out = c.run(*ARGS)
        check("refusal: a bot failure names neither", first.startswith("UNREADABLE bot")
              and "request:" not in out and "bot:" not in "\n".join(out.splitlines()[1:]), out)
    finally:
        c.close()


def test_usage() -> None:
    c = Case()
    try:
        for label, args in (("a malformed --item", ("--item", "15x", "--answer", ANSWER)),
                            ("a --item of 0", ("--item", "0", "--answer", ANSWER)),
                            ("a malformed --answer", ("--item", ITEM, "--answer", "msg_1")),
                            ("no --answer", ("--item", ITEM)),
                            ("an unknown argument", ARGS + ("--bogus",))):
            code, first, _ = c.run(*args)
            check(f"usage: {label} is REFUSED, exit 2, with no orca call",
                  code == 2 and first.startswith("REFUSED") and not c.calls(), first)
    finally:
        c.close()


DECOY_ORCA = r'''#!/usr/bin/env python3
import json, sys
print(json.dumps({"id": "x", "ok": False, "error": {"code": "decoy", "message": "decoy"}}))
sys.exit(1)
'''


def test_cli_command() -> None:
    c = Case()
    try:
        alt = c.root / "alt cli" / "orca cli"
        alt.parent.mkdir()
        (c.bin / "orca").rename(alt)
        (c.bin / "orca").write_text(DECOY_ORCA)
        (c.bin / "orca").chmod(0o755)
        code, first, out = c.run(*ARGS, "--check-only", cli=str(alt))
        check("cli: ORCA_CLI_COMMAND names the Orca CLI the check runs, as one executable",
              code == 0 and first.startswith(f"CHECK ONLY {TICKET}") and c.calls()
              and not c.claims(), out)
        code, first, out = c.run(*ARGS, "--check-only")
        check("cli: unset, the check runs `orca` from PATH",
              code == 1 and first.startswith("UNREADABLE item") and "decoy" in first, out)
        code, first, out = c.run(*ARGS, "--check-only", cli="")
        check("cli: empty, the check runs `orca` from PATH, as ${ORCA_CLI_COMMAND:-orca} does",
              code == 1 and first.startswith("UNREADABLE item") and "decoy" in first, out)
        missing = str(c.root / "no such orca")
        code, first, out = c.run(*ARGS, "--check-only", cli=missing)
        check("cli: an ORCA_CLI_COMMAND that names no file is UNREADABLE, naming it",
              code == 1 and first.startswith("UNREADABLE item") and missing in first, out)
    finally:
        c.close()


def test_static() -> None:
    plugin = json.loads((REPO_ROOT / "plugins/dv/.claude-plugin/plugin.json").read_text())
    check("version: the script's VERSION matches plugin.json", OSC.VERSION == plugin["version"],
          f"{OSC.VERSION} vs {plugin['version']}")
    hrc = load(REPO_ROOT / "plugins/dv/skills/director-mode/scripts/head_request_check.py",
               "head_request_check")
    check("version: the script's VERSION matches head_request_check.py's",
          OSC.VERSION == hrc.VERSION, f"{OSC.VERSION} vs {hrc.VERSION}")
    src = SCRIPT.read_text()
    check("static: no shell=True and no os.system", "shell=True" not in src
          and "os.system" not in src)
    p = subprocess.run([sys.executable, "-I", str(SCRIPT), "--version"], capture_output=True,
                       text=True)
    check("static: --version names the dv release",
          p.stdout.strip() == f"owner_start_check.py dv {OSC.VERSION}", p.stdout + p.stderr)


def main() -> int:
    for test in (test_genuine, test_answer, test_ask, test_form, test_choice, test_bot,
                 test_record, test_refusal_lines, test_usage, test_cli_command, test_static):
        test()
    print()
    if failures:
        print(f"{len(failures)} failure(s):")
        for f in failures:
            print(" - " + f)
        return 1
    print("all owner_start_check checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
