#!/usr/bin/env python3
"""dv:director-mode, "Open a worktree on request", "A request from the Head": checks that an
`open worktree VIL-N` request mailed to this Director came from this repository's registered
Head, and claims its request id once.

    python3 -I head_request_check.py --message <msg id> [--check-only]
    python3 -I head_request_check.py --version

Run it in the Director's own Orca session (ORCA_AGENT_SESSION_ID set), from the main checkout.
It sends nothing and changes nothing in Orca. It reads, in this order, and stops at the first
check that fails:

  1. head    this repository's `Head:` line (AGENTS.md and CLAUDE.md at the top level; a line
             that starts `Head:` after any list marker) and the `bot:<name>` address it names.
     repo    this repository's GitHub owner/name, from `origin` (a git command that fails here
             is `UNREADABLE repo`).
  2. mail    the message with this id among the newest 500 in this session's own mailbox (`orca
             orchestration inbox --terminal orca_session_id:<own id> --limit 500 --json`),
             addressed to this session and from an `orca_session_id:<chat id>`. Only the id is taken from the Director: the sender,
             subject and body come from Orca's record, never from the text shown in the chat.
  3. form    the subject is exactly the request line, and the body is that line alone:
             `open worktree VIL-N for <owner>/<name>, request VIL-N/<chat id>/R<k>`, naming this
             repository and, in the request id, the chat the message came from.
  4. chat    `orca bot chats --bot "<name>" --all --json` lists that chat as one of the Head's.
             The sender field a send carries is set by the caller, so it only names the chat to
             check; another department's Head's chat is not listed and fails here.
  5. record  `orca search` locates that chat's transcript (a locator only: it reads user and
             assistant turns). In the transcript, exactly one tool call the chat's own agent made
             runs `orchestration send` to this session's address with the request line, and that
             call's one output shows `"ok": true` and exactly one message id, this one. Orca
             issues the id, so only the send that made this message has it in its own output.
             No message record counts: inbound mail, a quote in a reply, a quoted command or a
             caller-set sender field proves nothing. A Head whose chats don't run on Codex has no
             record this script reads, so its requests fail here.
  6. claim   a new file `<git-common-dir>/head-requests/<VIL-N>--<chat id>--R<k>.json`, created
             only if it is absent, so a request id is claimed at most once on this repository's
             host. `--check-only` stops before this step and writes nothing.

The first line starts with the outcome:
  VERIFIED <VIL-N> <request id>    checks 1 to 5 passed and this run claimed the request id;
                                   the next lines name the evidence and the claim file
  CHECK ONLY <VIL-N> <request id>  checks 1 to 5 passed; nothing claimed (never a start)
  REPLAYED <request id>            the request id was claimed before: start nothing
  NOT VERIFIED <check>: <why>      a check failed: start nothing
  UNREADABLE <check>: <why>        a read failed: start nothing
  After NOT VERIFIED, UNREADABLE or REPLAYED, a `request: <VIL-N> <request id>` line once the
  form was read, and a `sender chat: <chat id>` line once the mail was read, give a refusal
  what to name; the sender chat is only what the message's sender field claims.
  REFUSED <why>                    a bad or unknown argument, or no Orca session: nothing
                                   was read
Exit codes: 0 VERIFIED or CHECK ONLY, 1 NOT VERIFIED or UNREADABLE, 2 REFUSED, 3 REPLAYED.

Every orca and git call starts only while its 60 s fit in the run's 540 s, so a run ends with
its first line inside a 10-minute tool timeout; a call that doesn't fit is `UNREADABLE`.

Limits: the transcript is a file in the same account as other sessions, so a process that
writes into the Head's own transcript could forge a record; this check stops a forged sender
field or a quoted request, not that. Search indexes a chat only through its user and assistant
turns, so the Head names the request id in his own reply text in that chat; a chat the search
can't find fails closed. The Head's bot, its chats and their transcripts are read on this host
only, so a Head on another host is refused too. The claim is a file on this host: a Director on
another host doesn't see it, but its mailbox is its own, so a request reaches only the Director
it was sent to.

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

VERSION = "0.55.0"
ORCA = "orca"
CALL_TIMEOUT_S = 60
RUN_BUDGET_S = 540        # every call starts and ends inside this, so 10 minutes covers a run
LOCATE_TRIES = 3          # search can lag the Head's reply text by a few seconds
LOCATE_PAUSE_S = 30
TRANSCRIPT_MAX_BYTES = 512 * 1024 * 1024
SUPPORTED_AGENTS = ("codex",)

EXIT_OK, EXIT_NO, EXIT_USAGE, EXIT_REPLAYED = 0, 1, 2, 3

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
RE_UUID = re.compile(UUID)
RE_MSG = re.compile(r"msg_[0-9a-f]{12}")
RE_MSG_ANY = re.compile(r"msg_[0-9a-f]+")
RE_SENDER = re.compile(r"orca_session_id:(" + UUID + r")")
RE_SLUG = r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}"
RE_REQUEST = re.compile(
    r"open worktree (?P<ticket>[A-Z][A-Z0-9]{0,9}-[1-9][0-9]{0,6})"
    r" for (?P<repo>" + RE_SLUG + r"/" + RE_SLUG + r")"
    r", request (?P<rid>(?P=ticket)/(?P<chat>" + UUID + r")/R(?P<k>[1-9][0-9]{0,3}))")
RE_HEAD_LINE = re.compile(r"^\s*(?:[-*+]\s+|[0-9]{1,3}[.)]\s+)?Head:(?P<rest>.*)$")
RE_BOT_ADDRESS = re.compile(r"`bot:([A-Za-z0-9](?:[A-Za-z0-9 ._-]{0,62}[A-Za-z0-9._-])?)`")
RE_OK_TRUE = re.compile(r'"ok"\s*:\s*true')
RE_OK_FALSE = re.compile(r'"ok"\s*:\s*false')

CALL_TYPES = ("custom_tool_call", "function_call", "local_shell_call")
OUTPUT_TYPES = ("custom_tool_call_output", "function_call_output")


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


# ------------------------------------------------------------------------------ commands


def run(argv: list, cwd: str | None = None) -> tuple:
    """Run a command from an argument list, never a shell: (exit code, stdout text)."""
    p = subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=CALL_TIMEOUT_S, check=False)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def orca(check: str, args: list) -> dict:
    """One orca call with --json; its `result`, or Stop(UNREADABLE)."""
    name = "orca " + " ".join(args[:2])
    fits(check, name, CALL_TIMEOUT_S)
    try:
        code, out = run([ORCA] + list(args) + ["--json"])
    except FileNotFoundError:
        raise Stop("UNREADABLE", f"{check}: orca is not on PATH")
    except subprocess.TimeoutExpired:
        raise Stop("UNREADABLE", f"{check}: {name} gave no answer in {CALL_TIMEOUT_S} s")
    except OSError as e:
        raise Stop("UNREADABLE", f"{check}: {name} could not start: {e}")
    try:
        env = json.loads(out)
    except ValueError:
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


# ------------------------------------------------------------------------------ 1. head


def canonical_repo(url: str) -> str | None:
    """owner/name for a GitHub remote URL, or None."""
    u = url.strip()
    m = re.fullmatch(r"(?:https://|ssh://git@|git@)github\.com[:/](" + RE_SLUG + r")/("
                     + RE_SLUG + r")", re.sub(r"\.git$", "", u.rstrip("/")))
    return f"{m.group(1)}/{m.group(2)}" if m else None


def read_head(top: str) -> str:
    """The registered Head's bot name, from the Head: lines of AGENTS.md and CLAUDE.md."""
    names, lines = set(), 0
    for fname in ("AGENTS.md", "CLAUDE.md"):
        path = os.path.join(top, fname)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as e:
            raise Stop("UNREADABLE", f"head: {fname} can't be read: {e}")
        for line in text.splitlines():
            m = RE_HEAD_LINE.match(line)
            if not m:
                continue
            lines += 1
            names.update(RE_BOT_ADDRESS.findall(m.group("rest")))
    if not names:
        why = "no Head: line names a `bot:` address" if lines else "no Head: line"
        raise Stop("NOT VERIFIED", f"head: this repository has no Head ({why} in AGENTS.md or "
                   "CLAUDE.md)")
    if len(names) > 1:
        raise Stop("NOT VERIFIED", "head: the Head: lines name more than one bot: "
                   + ", ".join(sorted(names)))
    return names.pop()


# ------------------------------------------------------------------------------ 2. mail


def read_mail(own: str, msg: str) -> dict:
    res = orca("mail", ["orchestration", "inbox", "--terminal", f"orca_session_id:{own}",
                        "--limit", "500"])
    rows = res.get("messages")
    if not isinstance(rows, list):
        raise Stop("UNREADABLE", "mail: the inbox listed no messages field")
    found = [r for r in rows if isinstance(r, dict) and r.get("id") == msg]
    if len(found) != 1:
        raise Stop("NOT VERIFIED", f"mail: {msg} is not in this session's mailbox"
                   if not found else f"mail: {msg} is listed {len(found)} times")
    m = found[0]
    if m.get("to") != f"orca_session_id:{own}":
        raise Stop("NOT VERIFIED", f"mail: {msg} is addressed to {m.get('to')!r}, not this session")
    sender = RE_SENDER.fullmatch(str(m.get("from") or ""))
    if not sender:
        raise Stop("NOT VERIFIED", f"mail: {msg} is not from an Orca chat ({m.get('from')!r})")
    return {"chat": sender.group(1), "subject": m.get("subject"), "body": m.get("body")}


# ------------------------------------------------------------------------------ 3. form


def read_form(mail: dict, repo: str) -> dict:
    subject = mail["subject"] if isinstance(mail["subject"], str) else ""
    body = mail["body"] if isinstance(mail["body"], str) else ""
    m = RE_REQUEST.fullmatch(subject)
    if not m:
        raise Stop("NOT VERIFIED", "form: the subject is not `open worktree VIL-N for "
                   "<owner>/<name>, request VIL-N/<chat id>/R<k>`")
    if body.strip() != subject:
        raise Stop("NOT VERIFIED", "form: the body is not the request line alone")
    if m.group("repo").lower() != repo.lower():
        raise Stop("NOT VERIFIED", f"form: the request names {m.group('repo')}, not this "
                   f"repository ({repo})")
    if m.group("chat") != mail["chat"]:
        raise Stop("NOT VERIFIED", f"form: the request id names chat {m.group('chat')}, but the "
                   f"message is from chat {mail['chat']}")
    return {"line": subject, "ticket": m.group("ticket"), "rid": m.group("rid"),
            "k": m.group("k")}


# ------------------------------------------------------------------------------ 4. chat


def check_chat(head: str, chat: str) -> None:
    res = orca("chat", ["bot", "chats", "--bot", head, "--all"])
    if res.get("bot") != head:
        raise Stop("UNREADABLE", f"chat: orca bot chats answered for {res.get('bot')!r}, not "
                   f"{head!r}")
    chats = res.get("chats")
    if not isinstance(chats, list):
        raise Stop("UNREADABLE", "chat: orca bot chats listed no chats field")
    if not any(isinstance(c, dict) and c.get("id") == chat for c in chats):
        raise Stop("NOT VERIFIED", f"chat: {chat} is not one of {head}'s chats")


# ------------------------------------------------------------------------------ 5. record


def locate(chat: str, queries: list, pause_s: float) -> str:
    """The chat's transcript path from orca search, which only locates it."""
    for attempt in range(LOCATE_TRIES):
        if attempt:
            fits("record", "another search", pause_s + CALL_TIMEOUT_S)
            time.sleep(pause_s)
        paths, agents = set(), set()
        for q in queries:
            res = orca("record", ["search", q, "--scope", "conversation", "--fresh",
                                  "--sort", "newest", "--limit", "100"])
            for h in res.get("hits") or []:
                if not isinstance(h, dict):
                    continue
                ss = h.get("structuredSession")
                if not isinstance(ss, dict) or ss.get("sessionId") != chat:
                    continue
                src = h.get("source") if isinstance(h.get("source"), dict) else {}
                agents.add(str(h.get("agent")))
                if src.get("presence") == "present" and isinstance(src.get("filePath"), str):
                    paths.add(src["filePath"])
            if paths:
                break
        if paths:
            bad = agents - set(SUPPORTED_AGENTS)
            if bad:
                raise Stop("NOT VERIFIED", f"record: chat {chat} runs on {', '.join(sorted(bad))}"
                           ", whose transcript this check can't read")
            if len(paths) > 1:
                raise Stop("NOT VERIFIED", f"record: search names {len(paths)} transcripts for "
                           f"chat {chat}")
            return paths.pop()
    raise Stop("NOT VERIFIED", f"record: search found no transcript for chat {chat} after "
               f"{LOCATE_TRIES} tries")


def strings(v) -> list:
    """Every string inside a JSON value, depth first; a string that is JSON is opened too."""
    out = []
    if isinstance(v, str):
        out.append(v)
        s = v.strip()
        if s[:1] in "[{":
            try:
                out.extend(strings(json.loads(s)))
            except ValueError:
                pass
    elif isinstance(v, dict):
        for x in v.values():
            out.extend(strings(x))
    elif isinstance(v, list):
        for x in v:
            out.extend(strings(x))
    return out


def read_record(path: str, own: str, line: str, msg: str) -> dict:
    """The one send in the transcript that made this message, or Stop(NOT VERIFIED)."""
    if not os.path.isabs(path) or not os.path.isfile(path):
        raise Stop("UNREADABLE", f"record: {path} is not a file")
    if os.path.getsize(path) > TRANSCRIPT_MAX_BYTES:
        raise Stop("UNREADABLE", f"record: {path} is over {TRANSCRIPT_MAX_BYTES} bytes")
    calls, outputs = {}, {}
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for n, raw in enumerate(fh, 1):
                try:
                    rec = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(rec, dict) or rec.get("type") != "response_item":
                    continue
                p = rec.get("payload")
                if not isinstance(p, dict) or not isinstance(p.get("call_id"), str):
                    continue
                kind = p.get("type")
                if kind in CALL_TYPES:
                    text = "\n".join(strings([p.get("input"), p.get("arguments"),
                                              p.get("action")]))
                    calls.setdefault(p["call_id"], []).append((n, rec.get("timestamp"), text))
                elif kind in OUTPUT_TYPES:
                    outputs.setdefault(p["call_id"], []).append(
                        (n, "\n".join(strings(p.get("output")))))
    except OSError as e:
        raise Stop("UNREADABLE", f"record: {path} can't be read: {e}")
    address = f"orca_session_id:{own}"
    matches, near = [], []
    for call_id, found in calls.items():
        n, stamp, text = found[0]
        flat = " ".join(text.split())
        if not ("orchestration send" in flat and address in flat.lower() and line in text):
            continue
        outs = outputs.get(call_id, [])
        if len(found) != 1 or len(outs) != 1:
            near.append(f"call at line {n}: {len(found)} call and {len(outs)} output records")
            continue
        on, out = outs[0]
        norm = re.sub(r'\\+"', '"', out)
        ids = set(RE_MSG_ANY.findall(out))
        ok = bool(RE_OK_TRUE.search(norm)) and not RE_OK_FALSE.search(norm)
        if ok and ids == {msg}:
            matches.append({"call_line": n, "output_line": on, "at": stamp})
        else:
            near.append(f"call at line {n}: ok {ok}, message ids {sorted(ids) or 'none'}")
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise Stop("NOT VERIFIED", f"record: {len(matches)} sends in the chat's transcript "
                   "returned this message id")
    raise Stop("NOT VERIFIED", "record: no tool call in the chat's transcript sent this message"
               + (" (" + "; ".join(near[:3]) + ")" if near else ""))


# ------------------------------------------------------------------------------ 6. claim


def claim(common: str, form: dict, chat: str, msg: str, head: str, own: str) -> str:
    folder = os.path.join(common, "head-requests")
    name = f"{form['ticket']}--{chat}--R{form['k']}.json"
    path = os.path.join(folder, name)
    record = {"schema": 1, "request": form["rid"], "ticket": form["ticket"], "message": msg,
              "chat": chat, "head": head, "director": f"orca_session_id:{own}",
              "claimedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, "x", encoding="utf-8") as fh:
            fh.write(json.dumps(record, indent=1) + "\n")
    except FileExistsError:
        before = ""
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
            before = f" by message {old.get('message')} at {old.get('claimedAt')}"
        except (OSError, ValueError, AttributeError):
            before = " (its claim file can't be read)"
        raise Stop("REPLAYED", f"{form['rid']}: claimed before{before}; claim file {path}")
    except OSError as e:
        raise Stop("UNREADABLE", f"claim: {path} can't be written: {e}")
    return path


# ------------------------------------------------------------------------------ main


def main(argv: list) -> int:
    global START
    START = time.monotonic()
    ap = Parser(prog="head_request_check.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--message", help="the id of the message in this session's mailbox")
    ap.add_argument("--check-only", action="store_true", help="verify only; claim nothing")
    ap.add_argument("--version", action="version", version=f"head_request_check.py dv {VERSION}")
    own = os.environ.get("ORCA_AGENT_SESSION_ID", "").strip().lower()
    known: list = []  # what a refusal can name: the request and the sender chat, once read
    try:
        a = ap.parse_args(argv)
        if not a.message or not RE_MSG.fullmatch(a.message):
            raise Stop("REFUSED", "--message takes an Orca message id, msg_ and 12 hex digits")
        if not RE_UUID.fullmatch(own):
            raise Stop("REFUSED", "ORCA_AGENT_SESSION_ID is not set to an Orca session id; run "
                       "this in the Director's own Orca session")
        top = git(["rev-parse", "--show-toplevel"])
        common = git(["rev-parse", "--path-format=absolute", "--git-common-dir"])
        head = read_head(top)
        repo = canonical_repo(git(["remote", "get-url", "origin"]))
        if not repo:
            raise Stop("NOT VERIFIED", "repo: origin is not a GitHub repository")
        mail = read_mail(own, a.message)
        known.append(f"sender chat: {mail['chat']} (as the message's sender field names it)")
        form = read_form(mail, repo)
        known.insert(0, f"request: {form['ticket']} {form['rid']}")
        check_chat(head, mail["chat"])
        path = locate(mail["chat"], [form["rid"], form["ticket"]], LOCATE_PAUSE_S)
        rec = read_record(path, own, form["line"], a.message)
        evidence = [f"head: {head} (bot:{head}); repository {repo}",
                    f"mail: {a.message} from orca_session_id:{mail['chat']}",
                    f"record: {path}, send at line {rec['call_line']} ({rec['at']}), its output "
                    f"at line {rec['output_line']} returned {a.message}"]
        if a.check_only:
            say(f"CHECK ONLY {form['ticket']} {form['rid']}: verified, nothing claimed; "
                "start nothing on this line", *evidence)
            return EXIT_OK
        where = claim(common, form, mail["chat"], a.message, head, own)
        say(f"VERIFIED {form['ticket']} {form['rid']}: from {head}'s own chat record; claimed",
            *evidence, f"claim: {where}")
        return EXIT_OK
    except Stop as s:
        say(f"{s.word} {s.detail}", *([] if s.word == "REFUSED" else known))
        if s.word == "REFUSED":
            return EXIT_USAGE
        return EXIT_REPLAYED if s.word == "REPLAYED" else EXIT_NO


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
