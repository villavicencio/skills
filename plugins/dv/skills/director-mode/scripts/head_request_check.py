#!/usr/bin/env python3
"""dv:director-mode, "Open a worktree on request", "A request from the Head": checks that an
`open worktree VIL-N` request mailed to this Director came from this repository's registered
Head, and claims its request id once.

    python3 -I head_request_check.py --message <msg id> [--check-only]
    python3 -I head_request_check.py --version

Run it in the Director's own Orca session (ORCA_AGENT_SESSION_ID set), from the main checkout.
Every orca call runs the Orca CLI the skill's commands run, `"${ORCA_CLI_COMMAND:-orca}"`: the
one executable ORCA_CLI_COMMAND names, or `orca` from PATH when it is unset or empty.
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
  3. form    the subject is exactly the request line,
             `open worktree VIL-N for <owner>/<name>, request VIL-N/<chat id>/R<k>`, for one
             ticket of team VIL (no other team key), naming this repository and, in the request
             id, the chat the message came from. The body is that line alone, compared exactly:
             no space or blank line around it, and at most one trailing newline, the end of a
             one-line body file (Orca keeps a body file's text as it is).
  4. chat    `orca bot chats --bot "<name>" --all --json` lists that chat as one of the Head's.
             The sender field a send carries is set by the caller, so it only names the chat to
             check; another department's Head's chat is not listed and fails here.
  5. record  `orca search` locates that chat's transcript (a locator only: it reads user and
             assistant turns). Each try runs both searches, the request id's and the ticket's,
             and the transcripts that the hits of both (the first 100 of each) name for that
             chat must come to exactly one; once one is named, every hit for that chat must be
             a Codex one. A try whose hits name no transcript for it is retried, 3 tries in all.
             Every line of the transcript is parsed (a line that isn't a JSON object is skipped,
             and one too deep for the JSON parser is UNREADABLE), and its record of each
             command the chat's agent ran
             (Codex's `item_completed` event for a `CommandExecution`: the command line as run,
             its status, exit code and own output, whichever tool call ran it) must show exactly
             one command line that is the form's send and nothing else: the CLI as
             `${ORCA_CLI_COMMAND:-orca}` or `orca`, then `orchestration send` and each of --to,
             --from, --type, --subject, --body-file and --json once, in any order, with no other
             flag (--body included), command, separator, pipe, redirection, heredoc, comment,
             substitution or variable. --to is this session's address, --from the sending chat
             (`orca_session_id:<chat id>` or `orca_session_id:$ORCA_AGENT_SESSION_ID`), --type
             `handoff`, --subject the request line, and --body-file a plain path the shell
             doesn't expand: letters, digits, spaces and `._/+@%,:=-`, not starting with `-` or
             `=`. It completed with exit code 0, and its own output is exactly one Orca result,
             ok, whose messageId is this message's id, with no other message id; an output with
             a value deeper than level 8 (the output text is level 0), or JSON text too deep for
             the parser, fails. Orca issues
             the id, so only the send that made this message has it in its own
             output; the body is the one Orca recorded for that message (check 3). Message
             records are never read, so inbound mail, a quote in a reply or in the Head's own
             text proves nothing, and neither does a command that only prints or quotes a send,
             or a caller-set sender field. A Head whose chats don't run on Codex has no record
             this script reads, so its requests fail here.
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
import shlex
import subprocess
import sys
import time
import uuid

VERSION = "0.110.0"
ORCA = "orca"              # used when ORCA_CLI_COMMAND is unset or empty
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
    r"open worktree (?P<ticket>VIL-[1-9][0-9]{0,6})"
    r" for (?P<repo>" + RE_SLUG + r"/" + RE_SLUG + r")"
    r", request (?P<rid>(?P=ticket)/(?P<chat>" + UUID + r")/R(?P<k>[1-9][0-9]{0,3}))")
RE_HEAD_LINE = re.compile(r"^\s*(?:[-*+]\s+|[0-9]{1,3}[.)]\s+)?Head:(?P<rest>.*)$")
RE_BOT_ADDRESS = re.compile(r"`bot:([A-Za-z0-9](?:[A-Za-z0-9 ._-]{0,62}[A-Za-z0-9._-])?)`")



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


def orca_exe() -> str:
    """The Orca CLI the skill's commands run, `"${ORCA_CLI_COMMAND:-orca}"`: one executable."""
    return os.environ.get("ORCA_CLI_COMMAND") or ORCA


def orca(check: str, args: list) -> dict:
    """One orca call with --json; its `result`, or Stop(UNREADABLE)."""
    name = "orca " + " ".join(args[:2])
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
    if body not in (subject, subject + "\n"):
        raise Stop("NOT VERIFIED", "form: the body is not the request line alone (at most one "
                   "trailing newline)")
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
    """The chat's transcript path from orca search, which only locates it. Each try runs every
    query, and the transcripts their hits name for the chat, all queries together, must be
    exactly one, with every hit for the chat a supported agent's."""
    for attempt in range(LOCATE_TRIES):
        if attempt:
            fits("record", "another search", pause_s + CALL_TIMEOUT_S)
            time.sleep(pause_s)
        paths, agents = set(), set()
        for q in queries:  # all of them: a second transcript may be named by one query only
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


# The deepest level walk reads, the output text being level 0. The deepest of 811 Orca send
# outputs in hal's Codex transcripts of 2026-11-20 to 11-28 reaches level 5.
WALK_DEPTH = 8


def walk(v, strs: list, objs: list, depth: int = 0) -> bool:
    """Every string and every object inside a JSON value; a string that is JSON is opened too.
    False when it holds a value deeper than level WALK_DEPTH, or JSON text the parser can't read
    for its depth; the walk doesn't read those. Lists, not generators, go to all(), so every
    value is walked."""
    if depth > WALK_DEPTH:
        return False
    if isinstance(v, str):
        strs.append(v)
        t = v.strip()
        if t[:1] in ("[", "{"):
            try:
                inner = json.loads(t)
            except ValueError:
                return True
            except RecursionError:
                return False
            return walk(inner, strs, objs, depth + 1)
    elif isinstance(v, dict):
        objs.append(v)
        return all([walk(x, strs, objs, depth + 1) for x in v.values()])
    elif isinstance(v, list):
        return all([walk(x, strs, objs, depth + 1) for x in v])
    return True


SHELLS = ("bash", "zsh", "sh")


def command_line(item: dict) -> str | None:
    """The command line a Codex CommandExecution item ran: `[<shell>, -lc|-c, <line>]` or a
    string. None for any other shape."""
    cmd = item.get("command")
    if isinstance(cmd, str):
        return cmd
    if isinstance(cmd, list) and len(cmd) == 3 and all(isinstance(x, str) for x in cmd) \
            and os.path.basename(cmd[0]) in SHELLS and cmd[1] in ("-lc", "-c"):
        return cmd[2]
    return None


VALUE_FLAGS = ("--to", "--from", "--type", "--subject", "--body-file")
SEND_FLAGS = frozenset(VALUE_FLAGS + ("--json",))  # the form's flags: each one, once
ORCA_EXES = ("orca", "${ORCA_CLI_COMMAND:-orca}")
FROM_ENV = "orca_session_id:$ORCA_AGENT_SESSION_ID"
# A --body-file path the shell takes as written: only these characters, so no glob, brace,
# tilde, quote or expansion character, and no `-` (stdin, or a flag) or `=` (zsh expands it)
# first.
RE_BODY_FILE = re.compile(r"(?![-=])[A-Za-z0-9 ._/+@%,:=-]+")


def send_flags(cmd: str) -> dict | None:
    """The flags of a command that is one `orca orchestration send` and nothing else: no other
    command, separator, pipe, redirection, heredoc, comment or substitution. None for anything
    else."""
    if "\n" in cmd or "\r" in cmd:
        return None
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    # shlex would drop a `#` and the rest of the line, even inside a word where the shell keeps
    # it and runs what follows; with no comment character a `#` stays in its token and fails.
    lex.commenters = ""
    try:
        tokens = list(lex)
    except ValueError:
        return None
    if len(tokens) < 4 or tokens[0] not in ORCA_EXES or tokens[1:3] != ["orchestration", "send"]:
        return None
    flags, i = {}, 3
    while i < len(tokens):
        t = tokens[i]
        if t == "--json":
            key, val, i = t, True, i + 1
        elif t in VALUE_FLAGS and i + 1 < len(tokens):
            key, val, i = t, tokens[i + 1], i + 2
        else:
            return None  # an unknown flag, or a separator, pipe or redirection token
        if key in flags:
            return None
        if isinstance(val, str) and ("$" in val or "`" in val) \
                and not (key == "--from" and val == FROM_ENV):
            return None
        flags[key] = val
    return flags


def is_request_send(flags: dict, own: str, chat: str, line: str) -> bool:
    """The send is the form's: every flag of it once and no other, each with the form's value."""
    return (set(flags) == SEND_FLAGS
            and flags["--to"] == f"orca_session_id:{own}"
            and flags["--from"] in (f"orca_session_id:{chat}", FROM_ENV)
            and flags["--type"] == "handoff"
            and flags["--subject"] == line
            and flags["--json"] is True
            and RE_BODY_FILE.fullmatch(flags["--body-file"]) is not None)


def send_result(item: dict, msg: str) -> str | None:
    """None when the command finished with exit code 0 and its own output is one Orca result,
    ok, whose messageId is this message's id, with no other message id; else why not."""
    if item.get("status") != "completed" or item.get("exit_code") != 0:
        return f"status {item.get('status')!r}, exit code {item.get('exit_code')!r}"
    out = item.get("aggregated_output")
    if not isinstance(out, str):
        return "no output"
    strs, objs = [], []
    if not walk(out, strs, objs):
        return f"an output nested deeper than level {WALK_DEPTH}, which this check doesn't read"
    if any(o.get("ok") is False for o in objs):
        return "an ok false result"
    results = [o for o in objs if o.get("ok") is True and isinstance(o.get("result"), dict)]
    ids = set(RE_MSG_ANY.findall(out))
    if len(results) != 1 or results[0]["result"].get("messageId") != msg or ids != {msg}:
        return f"{len(results)} Orca results, message ids {sorted(ids) or 'none'}"
    return None


def read_record(path: str, own: str, chat: str, line: str, msg: str) -> dict:
    """The one command the chat ran that sent this message, or Stop(NOT VERIFIED).

    The record read is Codex's own entry for each command its agent ran (an `item_completed`
    event whose item is a `CommandExecution`): the command line as run, its exit code and its
    own output, whatever tool call ran it. Message records are never read."""
    if not os.path.isabs(path) or not os.path.isfile(path):
        raise Stop("UNREADABLE", f"record: {path} is not a file")
    runs = {}
    try:
        if os.path.getsize(path) > TRANSCRIPT_MAX_BYTES:
            raise Stop("UNREADABLE", f"record: {path} is over {TRANSCRIPT_MAX_BYTES} bytes")
        with open(path, encoding="utf-8", errors="replace") as fh:
            for n, raw in enumerate(fh, 1):
                # Every line is parsed: a raw-text filter would miss a record whose JSON spells
                # its type with an escape, and with it a second send or record of one command.
                try:
                    rec = json.loads(raw)
                except ValueError:
                    continue
                except RecursionError:
                    raise Stop("UNREADABLE", f"record: line {n} of {path} nests deeper than "
                               "the JSON parser reads")
                if not isinstance(rec, dict):
                    continue
                p = rec.get("payload")
                if rec.get("type") != "event_msg" or not isinstance(p, dict) \
                        or p.get("type") != "item_completed":
                    continue
                item = p.get("item")
                if not isinstance(item, dict) or item.get("type") != "CommandExecution" \
                        or not isinstance(item.get("id"), str):
                    continue
                runs.setdefault(item["id"], []).append((n, rec.get("timestamp"), item))
    except OSError as e:
        raise Stop("UNREADABLE", f"record: {path} can't be read: {e}")
    matches, near = [], []
    for run_id, found in runs.items():
        n, stamp, item = found[0]
        cmd = command_line(item)
        flags = send_flags(cmd) if cmd is not None else None
        if flags is None or not is_request_send(flags, own, chat, line):
            continue
        if any(f[2] != item for f in found[1:]):
            near.append(f"send at line {n}: {len(found)} differing records of one command")
            continue
        why = send_result(item, msg)
        if why is None:
            matches.append({"line": n, "at": stamp})
        else:
            near.append(f"send at line {n}: {why}")
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise Stop("NOT VERIFIED", f"record: {len(matches)} sends in the chat's transcript "
                   "returned this message id")
    raise Stop("NOT VERIFIED", "record: no send in the chat's transcript made this message"
               + (" (" + "; ".join(near[:3]) + ")" if near else ""))


# ------------------------------------------------------------------------------ 6. claim


def write_new(fd: int, text: str) -> None:
    """Write and sync the newly created file, taking ownership of its descriptor."""
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())


def claim(common: str, form: dict, chat: str, msg: str, head: str, own: str) -> str:
    folder = os.path.join(common, "head-requests")
    name = f"{form['ticket']}--{chat}--R{form['k']}.json"
    path = os.path.join(folder, name)
    record = {"schema": 1, "request": form["rid"], "ticket": form["ticket"], "message": msg,
              "chat": chat, "head": head, "director": f"orca_session_id:{own}",
              "claimedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    # Write a temp file in full, then link it into place: the link fails if the claim exists, so
    # a claim is never seen empty or partly written. Only the creator may clean up the temp file.
    tmp = os.path.join(folder, f".{os.path.basename(path)}.{uuid.uuid4().hex}.tmp")
    exists = False
    created = False
    try:
        os.makedirs(folder, exist_ok=True)
        text = json.dumps(record, indent=1) + "\n"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        created = True
        write_new(fd, text)
        try:
            os.link(tmp, path)
        except FileExistsError:
            exists = True
    except OSError as e:
        raise Stop("UNREADABLE", f"claim: {path} can't be written: {e}")
    finally:
        if created:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass
            except OSError as error:
                # Neither cleanup nor a broken diagnostic stream may change the claim result.
                try:
                    if sys.stderr is not None:
                        sys.stderr.write(f"warning: cannot remove claim temp file "
                                         f"{tmp!a}: {error!a}\n")
                except (OSError, ValueError):
                    pass
    if exists:
        before = ""
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
            before = f" by message {old.get('message')} at {old.get('claimedAt')}"
        except (OSError, ValueError, AttributeError):
            before = " (its claim file can't be read)"
        raise Stop("REPLAYED", f"{form['rid']}: claimed before{before}; claim file {path}")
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
        rec = read_record(path, own, mail["chat"], form["line"], a.message)
        evidence = [f"head: {head} (bot:{head}); repository {repo}",
                    f"mail: {a.message} from orca_session_id:{mail['chat']}",
                    f"record: {path}, the send at line {rec['line']} ({rec['at']}) returned "
                    f"{a.message}"]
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
