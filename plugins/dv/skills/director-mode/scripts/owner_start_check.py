#!/usr/bin/env python3
"""dv:director-mode, "Open a worktree on request", "An owner-approved start": checks that one
answer on an Orca bot's item is David's own approval of one ticket's start in this repository,
and claims that answer once.

    python3 -I owner_start_check.py --item <item number> --answer <event id> [--check-only]
    python3 -I owner_start_check.py --version

Run it from the main checkout. Every orca call runs the Orca CLI the skill's commands run,
`"${ORCA_CLI_COMMAND:-orca}"`: the one executable ORCA_CLI_COMMAND names, or `orca` from PATH
when it is unset or empty. It sends nothing and changes nothing in Orca. Only the item number and
the event id come from the caller; everything else comes from Orca's own record, never from mail
text, a quote or a relayed claim. It reads, in this order, and stops at the first check that
fails:

  1. repo    this repository's GitHub owner/name, from `origin` (a git command that fails here
             is `UNREADABLE repo`).
  2. item    the item on this host, `orca bot item show <n> --json`, and its further pages of
             events (`--after <nextCursor>` until a page has no nextCursor; Orca gives at most
             50 events a page), up to 100 pages in all (5,000 events): an item with more is
             UNREADABLE. Each page read must name the same item, each nextCursor must
             be that page's last event, the event ids must rise with no repeat, and the last
             event must be the item's lastEventId; otherwise the record is UNREADABLE.
  3. bot     `orca bot list --json` lists the item's owner bot on this host, by its id, with the
             name the item gives it (letters, digits, spaces and `._-`, the form of a `bot:`
             address).
  4. answer  the event with this id is on the item: kind `commented`, its actor exactly
             {kind: owner, device: <id>} (Orca's record of an answer made in David's app; a
             bot's event, a quote in a bot's comment and David's plain comment all fail), and
             its data a `text` and the id of the event it `answers`, with no other field but
             requestId and askedInConversation.
  5. ask     the event it answers is on the same item, before it: kind `commented`, its actor
             exactly {kind: bot, botId: <the item's owner bot>, chatId: <id>}, and its data a
             `text` and an `ask` of `context` and `questions`, with no other field but
             askedInConversation.
  6. form    the ask has one question, and it is exactly
                 prompt   Owner-approved start: may the Director of <owner>/<name> open worktree VIL-N?
                 options  Open worktree VIL-N in <owner>/<name>
                          Do not start VIL-N
             in that order, with no detail on either option and no `multi`: one ticket of team
             VIL (no other team key), the same in all three, and <owner>/<name> this repository
             (compared ignoring case). Any other ask, however worded, authorizes no start.
  7. choice  the answer's text is the start option, exactly. The decline, the other option and
             David's own words, a reply that starts with the option included, all fail.
     answer  no other owner event on the item answers the same ask: two answers are ambiguous.
  8. claim   a new file `<git-common-dir>/owner-starts/item-<n>--<event id>.json`, created only if
             it is absent, so an answer is claimed at most once on this repository's host.
             `--check-only` stops before this step and writes nothing.

The first line starts with the outcome:
  VERIFIED <VIL-N> <n>/<event id>    checks 1 to 7 passed and this run claimed the answer; the
                                     next lines name the evidence and the claim file
  CHECK ONLY <VIL-N> <n>/<event id>  checks 1 to 7 passed; nothing claimed (never a start)
  REPLAYED <n>/<event id>            the answer was claimed before: start nothing
  NOT VERIFIED <check>: <why>        a check failed: start nothing
  UNREADABLE <check>: <why>          a read failed: start nothing
  After any outcome but REFUSED, a `request: <VIL-N> owner approval <n>/<event id>` line once the form
  passed, and a `bot: <name>` line once the bot check passed, give the receipt what to name.
  REFUSED <why>                      a bad or unknown argument: nothing was read
Exit codes: 0 VERIFIED or CHECK ONLY, 1 NOT VERIFIED or UNREADABLE, 2 REFUSED, 3 REPLAYED.

Every orca and git call starts only while its 60 s fit in the run's 540 s, so a run ends with
its first line inside a 10-minute tool timeout; a call that doesn't fit is `UNREADABLE`.

Limits: the check reads Orca's record, so it trusts Orca's `owner` actor to mean an answer made
in David's app; a process in the same account that writes Orca's own store could forge one, and
this check stops a forged or relayed claim, a quote and a bot's own words, not that. It doesn't
read the ask's context or any plain comment on the item: the context grants and limits nothing,
and a plain comment that takes an approval back is not seen (a second answer to the ask is). An
answer has no expiry until it is claimed. Item numbers are per computer, and the item, its bot
and the claim are read on this host only: an ask on another host's bot is not this item.

Stdlib only, Python 3.9+.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time

VERSION = "0.104.0"
ORCA = "orca"              # used when ORCA_CLI_COMMAND is unset or empty
CALL_TIMEOUT_S = 60
RUN_BUDGET_S = 540        # every call starts and ends inside this, so 10 minutes covers a run
MAX_PAGES = 100           # 50 events a page

EXIT_OK, EXIT_NO, EXIT_USAGE, EXIT_REPLAYED = 0, 1, 2, 3

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
RE_UUID = re.compile(UUID)
RE_ITEM = re.compile(r"[1-9][0-9]{0,8}")
RE_EVENT = re.compile(r"e[0-9]{1,12}")
RE_SLUG = r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}"
RE_TICKET = r"VIL-[1-9][0-9]{0,6}"
RE_PROMPT = re.compile(
    r"Owner-approved start: may the Director of (?P<repo>" + RE_SLUG + r"/" + RE_SLUG + r")"
    r" open worktree (?P<ticket>" + RE_TICKET + r")\?")
RE_BOT_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 ._-]{0,62}[A-Za-z0-9._-])?")

EVENT_KEYS = frozenset(("id", "kind", "actor", "data", "at"))
ANSWER_DATA_KEYS = frozenset(("text", "answers", "requestId", "askedInConversation"))
ASK_DATA_KEYS = frozenset(("text", "ask", "askedInConversation"))
QUESTION_KEYS = frozenset(("prompt", "options", "recommended", "multi"))


def start_option(ticket: str, repo: str) -> str:
    return f"Open worktree {ticket} in {repo}"


def decline_option(ticket: str) -> str:
    return f"Do not start {ticket}"


class Stop(Exception):
    """Ends the run with an outcome line: (word, detail)."""

    def __init__(self, word: str, detail: str) -> None:
        super().__init__(detail)
        self.word = word
        self.detail = detail


START = time.monotonic()


def fits(check: str, what: str, need_s: float) -> None:
    """Stop(UNREADABLE) unless `need_s` more seconds fit in the run's budget."""
    if time.monotonic() - START + need_s > RUN_BUDGET_S:
        raise Stop("UNREADABLE", f"{check}: {what} doesn't fit in the run's {RUN_BUDGET_S} s")


class Parser(argparse.ArgumentParser):
    """argparse that ends a bad command line with a REFUSED first line, not a usage text."""

    def error(self, message: str):
        raise Stop("REFUSED", message)


def say(*lines: str) -> None:
    for line in lines:
        print(line)
    sys.stdout.flush()


def iso(ms) -> str:
    """An event's `at` (milliseconds) as UTC, or the number itself when it is out of range."""
    try:
        return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OverflowError, OSError, ValueError):
        return f"{ms} ms"


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


# ------------------------------------------------------------------------------ commands


def run(argv: list) -> tuple:
    """Run a command from an argument list, never a shell: (exit code, stdout text)."""
    p = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=CALL_TIMEOUT_S, check=False)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def orca_exe() -> str:
    """The Orca CLI the skill's commands run, `"${ORCA_CLI_COMMAND:-orca}"`: one executable."""
    return os.environ.get("ORCA_CLI_COMMAND") or ORCA


def orca(check: str, args: list) -> dict:
    """One orca call with --json; its `result`, or Stop(UNREADABLE)."""
    name = "orca " + " ".join(args[:3])
    fits(check, name, CALL_TIMEOUT_S)
    exe = orca_exe()
    try:
        code, out = run([exe] + list(args) + ["--json"])
    except FileNotFoundError:
        raise Stop("UNREADABLE", f"{check}: the Orca CLI {exe!r} was not found")
    except subprocess.TimeoutExpired:
        raise Stop("UNREADABLE", f"{check}: {name} gave no answer in {CALL_TIMEOUT_S} s")
    except OSError as e:
        raise Stop("UNREADABLE", f"{check}: {name} could not start: {e}")
    try:
        env = json.loads(out)
    except (ValueError, RecursionError):
        raise Stop("UNREADABLE", f"{check}: {name} exited {code} with no JSON")
    if code != 0 or not isinstance(env, dict) or env.get("ok") is not True \
            or not isinstance(env.get("result"), dict):
        err = env.get("error") if isinstance(env, dict) else None
        raise Stop("UNREADABLE", f"{check}: {name} failed (exit {code}): "
                   + json.dumps(err if err is not None else env)[:300])
    return env["result"]


def git(args: list) -> str:
    fits("repo", "git " + " ".join(args), CALL_TIMEOUT_S)
    try:
        code, out = run(["git"] + list(args))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Stop("UNREADABLE", f"repo: git {' '.join(args)} failed: {e}")
    if code != 0:
        raise Stop("UNREADABLE", f"repo: git {' '.join(args)} exited {code}")
    return out.strip()


# ------------------------------------------------------------------------------ 1. repo


def canonical_repo(url: str) -> str | None:
    """owner/name for a GitHub remote URL, or None."""
    u = url.strip()
    m = re.fullmatch(r"(?:https://|ssh://git@|git@)github\.com[:/](" + RE_SLUG + r")/("
                     + RE_SLUG + r")", re.sub(r"\.git$", "", u.rstrip("/")))
    return f"{m.group(1)}/{m.group(2)}" if m else None


# ------------------------------------------------------------------------------ 2. item


def event_number(eid) -> int | None:
    return int(eid[1:]) if isinstance(eid, str) and RE_EVENT.fullmatch(eid) else None


def read_item(n: str) -> tuple:
    """The item and its events, from up to MAX_PAGES (100) pages of `orca bot item show`
    (5,000 events), or Stop: an item with more pages is UNREADABLE."""
    item, events, after = None, [], None
    for _ in range(MAX_PAGES):
        res = orca("item", ["bot", "item", "show", n] + (["--after", after] if after else []))
        it, page = res.get("item"), res.get("events")
        if not isinstance(it, dict) or not isinstance(page, list):
            raise Stop("UNREADABLE", f"item: orca bot item show {n} gave no item or no events")
        if not is_int(it.get("number")) or str(it["number"]) != n:
            raise Stop("UNREADABLE", f"item: orca bot item show {n} answered for item "
                       f"{it.get('number')!r}")
        owner = it.get("owner")
        if not isinstance(owner, dict) or not isinstance(owner.get("botId"), str) \
                or not owner["botId"] or not isinstance(owner.get("name"), str):
            raise Stop("UNREADABLE", f"item: item {n} names no owner bot")
        if item is not None and (it.get("uid") != item.get("uid")
                                 or it.get("owner") != item.get("owner")):
            raise Stop("UNREADABLE", f"item: the pages of item {n} name different items")
        for e in page:
            num = event_number(e.get("id")) if isinstance(e, dict) else None
            if num is None:
                raise Stop("UNREADABLE", f"item: item {n} has an event with no event id")
            if events and num <= event_number(events[-1]["id"]):
                raise Stop("UNREADABLE", f"item: item {n}'s event ids don't rise "
                           f"({events[-1]['id']} then {e['id']})")
            events.append(e)
        item = it
        cursor = res.get("nextCursor")
        if cursor in (None, ""):
            break
        if not page or cursor != page[-1]["id"]:
            raise Stop("UNREADABLE", f"item: item {n}'s page ends at "
                       f"{page[-1]['id'] if page else 'no event'} but names {cursor!r} next")
        after = cursor
    else:
        raise Stop("UNREADABLE", f"item: item {n} has more than {MAX_PAGES} pages of events")
    last = events[-1]["id"] if events else None
    if last is None or item.get("lastEventId") != last:
        raise Stop("UNREADABLE", f"item: item {n}'s events end at {last!r}, not at its "
                   f"lastEventId {item.get('lastEventId')!r}")
    return item, events


# ------------------------------------------------------------------------------ 3. bot


def check_bot(item: dict) -> str:
    owner = item["owner"]
    res = orca("bot", ["bot", "list"])
    bots = res.get("bots")
    if not isinstance(bots, list):
        raise Stop("UNREADABLE", "bot: orca bot list listed no bots field")
    found = [b for b in bots if isinstance(b, dict) and b.get("id") == owner["botId"]]
    if len(found) != 1:
        raise Stop("NOT VERIFIED", f"bot: the item's bot {owner['botId']} is "
                   + ("not a bot on this host" if not found else f"listed {len(found)} times"))
    if found[0].get("name") != owner["name"]:
        raise Stop("NOT VERIFIED", f"bot: the item names its bot {owner['name']!r}, but this "
                   f"host lists {found[0].get('name')!r}")
    if not RE_BOT_NAME.fullmatch(owner["name"]):
        raise Stop("NOT VERIFIED", f"bot: the bot's name {owner['name']!r} is not one a `bot:` "
                   "address takes")
    return owner["name"]


# ------------------------------------------------------------------------------ 4.-7.


def find(events: list, eid: str) -> tuple:
    """(index, event) for the one event with this id, or (None, None)."""
    for i, e in enumerate(events):
        if e.get("id") == eid:
            return i, e
    return None, None


def check_answer(events: list, answer: str) -> tuple:
    i, e = find(events, answer)
    if e is None:
        raise Stop("NOT VERIFIED", f"answer: {answer} is not an event on this item")
    if set(e) != EVENT_KEYS or e.get("kind") != "commented" or not is_int(e.get("at")):
        raise Stop("NOT VERIFIED", f"answer: {answer} is not a comment event "
                   f"(kind {e.get('kind')!r})")
    a = e.get("actor")
    if not isinstance(a, dict) or a.get("kind") != "owner":
        raise Stop("NOT VERIFIED", f"answer: {answer} was written by "
                   f"{a.get('kind') if isinstance(a, dict) else a!r}, not the owner")
    if set(a) != {"kind", "device"} or not isinstance(a.get("device"), str) or not a["device"]:
        raise Stop("NOT VERIFIED", f"answer: {answer}'s owner actor is not "
                   "{kind: owner, device: <id>}")
    d = e.get("data")
    if not isinstance(d, dict) or not isinstance(d.get("text"), str):
        raise Stop("NOT VERIFIED", f"answer: {answer} has no text")
    if event_number(d.get("answers")) is None:
        raise Stop("NOT VERIFIED", f"answer: {answer} answers no ask"
                   + (" (a plain comment)" if d.get("plain") else ""))
    extra = sorted(set(d) - ANSWER_DATA_KEYS)
    if extra:
        raise Stop("NOT VERIFIED", f"answer: {answer} has fields this check doesn't read: "
                   + ", ".join(extra))
    return i, e


def check_ask(events: list, item: dict, ai: int, ans: dict) -> tuple:
    target = ans["data"]["answers"]
    i, e = find(events, target)
    if e is None:
        raise Stop("NOT VERIFIED", f"ask: {ans['id']} answers {target}, which is not an event "
                   "on this item")
    if i >= ai or not is_int(e.get("at")) or e["at"] > ans["at"]:
        raise Stop("NOT VERIFIED", f"ask: {target} does not come before {ans['id']}")
    if set(e) != EVENT_KEYS or e.get("kind") != "commented":
        raise Stop("NOT VERIFIED", f"ask: {target} is not a comment event")
    a = e.get("actor")
    if not isinstance(a, dict) or a.get("kind") != "bot" or set(a) != {"kind", "botId", "chatId"} \
            or not isinstance(a.get("chatId"), str) or not a["chatId"]:
        raise Stop("NOT VERIFIED", f"ask: {target} was not written by a bot")
    if a.get("botId") != item["owner"]["botId"]:
        raise Stop("NOT VERIFIED", f"ask: {target} was written by bot {a.get('botId')}, not the "
                   f"item's own bot {item['owner']['botId']}")
    d = e.get("data")
    ask = d.get("ask") if isinstance(d, dict) else None
    if not isinstance(ask, dict) or not isinstance(d.get("text"), str) \
            or not set(d) <= ASK_DATA_KEYS:
        raise Stop("NOT VERIFIED", f"ask: {target} is not an ask (no ask field, or fields this "
                   "check doesn't read)")
    if not set(ask) <= {"context", "questions"} or not isinstance(ask.get("questions"), list):
        raise Stop("NOT VERIFIED", f"ask: {target}'s ask has no questions field, or fields this "
                   "check doesn't read")
    return i, e


def check_form(ask_event: dict, repo: str) -> dict:
    qs = ask_event["data"]["ask"]["questions"]
    if len(qs) != 1 or not isinstance(qs[0], dict):
        raise Stop("NOT VERIFIED", f"form: the ask has {len(qs)} questions, not one")
    q = qs[0]
    if not set(q) <= QUESTION_KEYS or q.get("multi") not in (None, False):
        raise Stop("NOT VERIFIED", "form: the question takes several options, or has fields "
                   "this check doesn't read")
    prompt = q.get("prompt") if isinstance(q.get("prompt"), str) else ""
    m = RE_PROMPT.fullmatch(prompt)
    if not m:
        raise Stop("NOT VERIFIED", "form: the question is not `Owner-approved start: may the "
                   "Director of <owner>/<name> open worktree VIL-N?`")
    ticket, named = m.group("ticket"), m.group("repo")
    yes, no = start_option(ticket, named), decline_option(ticket)
    opts = q.get("options")
    if not isinstance(opts, list) or len(opts) != 2 \
            or not all(isinstance(o, dict) and set(o) <= {"label", "detail"}
                       and o.get("detail") in (None, "") for o in opts) \
            or [o.get("label") for o in opts] != [yes, no]:
        raise Stop("NOT VERIFIED", f"form: the options are not `{yes}` and `{no}`, in that "
                   "order, with no detail")
    rec = q.get("recommended")
    if rec is not None and not (is_int(rec) and 0 <= rec < 2):
        raise Stop("NOT VERIFIED", f"form: the question recommends option {rec!r}")
    if named.lower() != repo.lower():
        raise Stop("NOT VERIFIED", f"form: the ask names {named}, not this repository ({repo})")
    return {"ticket": ticket, "yes": yes, "no": no}


def check_choice(ans: dict, form: dict) -> None:
    text = ans["data"]["text"]
    if text != form["yes"]:
        what = f"the decline, `{form['no']}`" if text == form["no"] else \
            "other words than the start option"
        raise Stop("NOT VERIFIED", f"choice: the answer is {what}, not exactly `{form['yes']}`")


def check_only_answer(events: list, ans: dict) -> None:
    target = ans["data"]["answers"]
    others = [e["id"] for e in events if e is not ans
              and isinstance(e.get("actor"), dict) and e["actor"].get("kind") == "owner"
              and isinstance(e.get("data"), dict) and e["data"].get("answers") == target]
    if others:
        raise Stop("NOT VERIFIED", f"answer: {target} has {len(others) + 1} owner answers "
                   f"({', '.join([ans['id']] + others)}), so which one stands is ambiguous")


# ------------------------------------------------------------------------------ 8. claim


def claim(common: str, rec: dict) -> str:
    folder = os.path.join(common, "owner-starts")
    path = os.path.join(folder, f"item-{rec['item']}--{rec['answer']}.json")
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, "x", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, indent=1) + "\n")
    except FileExistsError:
        before = ""
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
            before = f" for {old.get('ticket')} at {old.get('claimedAt')}"
        except (OSError, ValueError, AttributeError):
            before = " (its claim file can't be read)"
        raise Stop("REPLAYED", f"{rec['approval']}: claimed before{before}; claim file {path}")
    except OSError as e:
        raise Stop("UNREADABLE", f"claim: {path} can't be written: {e}")
    return path


# ------------------------------------------------------------------------------ main


def main(argv: list) -> int:
    global START
    START = time.monotonic()
    ap = Parser(prog="owner_start_check.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--item", help="the number of the Orca bot item")
    ap.add_argument("--answer", help="the id of David's answer event on that item")
    ap.add_argument("--check-only", action="store_true", help="verify only; claim nothing")
    ap.add_argument("--version", action="version", version=f"owner_start_check.py dv {VERSION}")
    known: list = []  # what the receipt can name, once checked
    try:
        a = ap.parse_args(argv)
        if not a.item or not RE_ITEM.fullmatch(a.item):
            raise Stop("REFUSED", "--item takes an Orca item number, such as 151")
        if not a.answer or not RE_EVENT.fullmatch(a.answer):
            raise Stop("REFUSED", "--answer takes an Orca event id, such as e2399")
        approval = f"{a.item}/{a.answer}"
        own = os.environ.get("ORCA_AGENT_SESSION_ID", "").strip().lower()
        git(["rev-parse", "--show-toplevel"])
        common = git(["rev-parse", "--path-format=absolute", "--git-common-dir"])
        repo = canonical_repo(git(["remote", "get-url", "origin"]))
        if not repo:
            raise Stop("NOT VERIFIED", "repo: origin is not a GitHub repository")
        item, events = read_item(a.item)
        bot = check_bot(item)
        known.append(f"bot: {bot}")
        ai, ans = check_answer(events, a.answer)
        _, ask = check_ask(events, item, ai, ans)
        form = check_form(ask, repo)
        known.insert(0, f"request: {form['ticket']} owner approval {approval}")
        check_choice(ans, form)
        check_only_answer(events, ans)
        evidence = [
            f"repo: {repo}",
            f"item: {a.item} ({item.get('uid')}), {bot}'s, {len(events)} events read",
            f"answer: {a.answer} by the owner (device {ans['actor']['device']}) at "
            f"{iso(ans['at'])}: {json.dumps(form['yes'])}",
            f"ask: {ask['id']} by {bot} (chat {ask['actor']['chatId']}) at {iso(ask['at'])}"]
        if a.check_only:
            say(f"CHECK ONLY {form['ticket']} {approval}: verified, nothing claimed; start "
                "nothing on this line", *evidence, *known)
            return EXIT_OK
        rec = {"schema": 1, "approval": approval, "ticket": form["ticket"], "repo": repo,
               "item": int(a.item), "itemUid": item.get("uid"), "answer": a.answer,
               "ask": ask["id"], "bot": {"id": item["owner"]["botId"], "name": bot},
               "device": ans["actor"]["device"], "answeredAt": iso(ans["at"]),
               "director": f"orca_session_id:{own}" if RE_UUID.fullmatch(own) else None,
               "claimedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        where = claim(common, rec)
        say(f"VERIFIED {form['ticket']} {approval}: David's own answer on {bot}'s item; claimed",
            *evidence, f"claim: {where}", *known)
        return EXIT_OK
    except Stop as s:
        say(f"{s.word} {s.detail}", *([] if s.word == "REFUSED" else known))
        if s.word == "REFUSED":
            return EXIT_USAGE
        return EXIT_REPLAYED if s.word == "REPLAYED" else EXIT_NO


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
