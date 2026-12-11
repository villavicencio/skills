#!/usr/bin/env python3
"""dv:director-mode, offline Head decision receipt: checks that an answer mailed to this session
came from this repository's registered Head, is the Head's answer to one exact question this
session asked, and accepts it once. A VERIFIED result, run by the session that asked, settles a
Head-only question as the Head's decision (dv:director-mode, "A verified Head receipt"); any other
answer of his is advice, and no result settles a choice reserved to David or a custody transfer.

    python3 -I plugins/dv/skills/director-mode/scripts/head_decision_check.py \\
        --question <VIL-N/<asker chat>/Qk> --question-file <the asker's record> \\
        --message <answer msg id> [--check-only]
    python3 -I plugins/dv/skills/director-mode/scripts/head_decision_check.py --version

Run it in the asking session's own Orca session (ORCA_AGENT_SESSION_ID set, and equal to the
asker chat in --question), from a worktree of the repository (the claim, step 6, lives in that
repository's git common directory, so run every check of one question from the same repository).
Every orca call runs the Orca CLI the skill's commands run, `"${ORCA_CLI_COMMAND:-orca}"`: the one
executable ORCA_CLI_COMMAND names, or `orca` from PATH when it is unset or empty. It sends
nothing and changes nothing in Orca. It shares the head, chat and record-locating checks with head_request_check.py (it
imports that script's functions from the same directory and doesn't change them; the mail check
is its own, as it reads whole bodies), and stops at the first check that fails.

The question record (--question-file) is the asker's own copy of the question it sent, a JSON
object with exactly these keys:

    {"question": "VIL-N/<asker chat>/Qk",   same as --question
     "messageId": "msg_<12 hex>",           the id of the question message, as Orca issued it
     "body": "<the question text>"}         the exact text sent, hashed as its UTF-8 bytes

The body is the only source of the question's options and scopes, in this one format, every line
ending with a newline (no blank line, no carriage return, no other line):

    Question, VIL-N, Qk
    Key: VIL-N/<asker chat>/Qk
    1. <label> | scope: <scope>
    2. <label> | scope: <scope>

The header and the key line name --question's key. Options are numbered 1, 2, 3 ... in order, 1 to
50 of them. A label is unique, has no double quote, `|` or control character, and neither starts
nor ends with a space; a scope has no control character and neither starts nor ends with a space.
A body that is not in this format, a record with another key or any other field, and a file over
1 MiB are REFUSED. The check computes sha256 of the body's UTF-8 bytes, with no normalization:
the answer must carry that hash, so a record whose body, a scope included, was edited after the
Head answered no longer matches the answer the Head's own record shows.

  1. head    this repository's `Head:` line (AGENTS.md and CLAUDE.md at the top level) and the
             `bot:<name>` address it names, as head_request_check.py reads it.
  2. mail    the answer message with the --message id among the newest 500 in this session's own
             mailbox, listed whole (`orca orchestration inbox --terminal orca_session_id:<own
             id> --limit 500 --full --json`, whose rows name the sender `from_handle` and the
             recipient `to_handle`: without --full the listing cuts each body to 200
             characters, and an answer line with a long label is longer), addressed to this
             session and from an `orca_session_id:<chat id>`. Only the id comes from the caller:
             the sender and body come from Orca's record.
  3. form    the body is exactly the answer line, compared exactly (at most one trailing
             newline, the end of a one-line body file):
                 Decision VIL-N/<asker chat>/Qk: option <n> "<label>"; question sha256 <hash>
             for the question in --question; the hash is the one computed from the record's
             body; option n is in that body with exactly that label. An edited label, an unknown
             option, a hash that isn't the body's, another question's key and anything added to
             the line fail here.
  4. chat    `orca bot chats --bot "<name>" --all --json` lists the sender chat as one of the
             Head's. The sender field only names the chat to check; another department's Head's
             chat, and a Head on another host (not listed here), fail here.
  5. record  `orca search` locates that chat's transcript (a locator only; the question's key
             and its ticket are searched, and they must name exactly one transcript for the
             chat, in up to 3 tries), which must be a Codex one, as head_request_check.py's
             record check requires. Every line of the
             transcript is parsed, and its record of each command the chat's agent ran (Codex's
             `item_completed` event for a `CommandExecution`) must show exactly one command that
             is the answer's reply and nothing else: the CLI as `${ORCA_CLI_COMMAND:-orca}` or
             `orca`, then `orchestration reply`, `--id` (the question's message id), `--body-file`
             and `--json` once each and `--from` (the Head's chat, or `$ORCA_AGENT_SESSION_ID`)
             at most once, with no other
             flag, command, separator, pipe, redirection, heredoc, comment, substitution or
             variable; --body-file a plain path the shell doesn't expand. It completed with exit
             code 0 and its own output is exactly one Orca result, ok, whose messageId is the
             answer's id, with no message id but that and the question's. The chat must hold
             exactly one completed reply of this form to the question, whatever message id each
             one's output carries: two or more (the question answered more than once) fail, for
             each of their answers, and create no claim. A reply of another form (an inline
             --body, an extra flag, a pipe) is not counted. A quoted answer, a send in place of a
             reply, a reply to another message, a reply from another chat and a caller-set
             sender field all lack this record and fail.
  6. claim   a new file `<git-common-dir>/head-decisions/<VIL-N>--<asker chat>--Qk.json`, written
             in full to a temp file and linked into place only if the claim is absent, so a
             question is accepted at most once per git common directory (one repository on this
             host: every worktree of it shares the claim, another clone has its own) and a claim
             file is never seen partly written. The temp file (a hidden `.tmp` file in the same
             folder) is removed on every path; a removal that fails is ignored, so it changes no outcome
             and can leave only that hidden file behind, never a claim.
             `--check-only` stops before this step and writes nothing.

The first line starts with the outcome:
  VERIFIED <key>: <option>   checks 1 to 5 passed and this run claimed the question; the next
                             lines name the evidence and the claim file
  CHECK ONLY <key>: <option> checks 1 to 5 passed; nothing claimed
  REPLAYED <key>             the question was accepted before: nothing is settled again
  NOT VERIFIED <check>: <why>  a check failed
  UNREADABLE <check>: <why>    a read failed (a transcript that is missing, can't be statted
                               or can't be read, a claim that can't be written, included)
  After NOT VERIFIED, UNREADABLE or REPLAYED, a `question: <key>` line (once the question file
  was read) and, once the mail was read, a `sender chat: <chat id>` line (only what the
  message's sender field claims) are added.
  REFUSED <why>              a bad or unknown argument, a bad question file, or no Orca session:
                             nothing was read from Orca
Exit codes: 0 VERIFIED or CHECK ONLY, 1 NOT VERIFIED or UNREADABLE, 2 REFUSED, 3 REPLAYED.

Every orca and git call starts only while its 60 s fit in the run's 540 s (head_request_check.py's
budget), so a run ends with its first line inside a 10-minute tool timeout; a call that doesn't
fit is `UNREADABLE`.

Limits: the transcript is a file in the same account as other sessions, so a process that
writes into the Head's own transcript could forge a record; this check stops a forged sender
field or a quoted answer, not that. Search indexes a chat only through its user and assistant
turns; the question Orca delivers into the Head's chat is a user turn there, and its Key line
names the question's key, so search finds that chat whatever the Head writes. A chat the search
can't find fails closed. The Head's bot, its chats and their transcripts are read on this host
only, so a Head on another host is refused too. The claim is a file in the git common directory of
the repository the check ran in, on this host: a session on another host, or in another clone of
the repository, doesn't see it. The question body is the asker's own copy: a process in the same
account could edit it, but an edit changes its hash, which then fails against the hash in the
Head's answer; the body is not compared with any record of what was sent. A VERIFIED result
settles no choice reserved to David and authorizes no transfer of merge custody.

Stdlib only, Python 3.9+.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
import shlex
import sys
import time
import uuid

VERSION = "0.101.0"
LOCATE_PAUSE_S = 30
QUESTION_FILE_MAX_BYTES = 1024 * 1024
MAX_OPTIONS = 50


def _load_shared():
    """head_request_check.py from this script's own directory (-I leaves it off sys.path)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "head_request_check.py")
    spec = importlib.util.spec_from_file_location("head_request_check", path)
    if spec is None or spec.loader is None or not os.path.isfile(path):
        print("REFUSED head_request_check.py is not next to this script")
        sys.exit(2)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


HRC = _load_shared()
Stop = HRC.Stop

EXIT_OK, EXIT_NO, EXIT_USAGE, EXIT_REPLAYED = HRC.EXIT_OK, HRC.EXIT_NO, HRC.EXIT_USAGE, \
    HRC.EXIT_REPLAYED

RE_KEY = re.compile(r"(?P<ticket>VIL-[1-9][0-9]{0,6})/(?P<chat>" + HRC.UUID
                    + r")/Q(?P<k>[1-9][0-9]{0,3})")
RE_DECISION = re.compile(
    r"Decision (?P<key>" + RE_KEY.pattern + r"): option (?P<n>[1-9][0-9]{0,2})"
    r' "(?P<label>[^"]*)"; question sha256 (?P<hash>[0-9a-f]{64})')


# ------------------------------------------------------------------------------ the question


RE_OPTION = re.compile(
    r"(?P<n>[1-9][0-9]{0,2})\. (?P<label>[^\s\"|\x00-\x1f\x7f](?:[^\"|\x00-\x1f\x7f]*[^\s\"|"
    r"\x00-\x1f\x7f])?) \| scope: (?P<scope>[^\s\x00-\x1f\x7f](?:[^\x00-\x1f\x7f]*"
    r"[^\s\x00-\x1f\x7f])?)")


def parse_body(body: str, key: str) -> dict:
    """The options of a question body in the one format above: {n: {label, scope}}. ValueError
    names what is wrong."""
    k = RE_KEY.fullmatch(key)
    if not body.endswith("\n"):
        raise ValueError("the body doesn't end with a newline")
    lines = body[:-1].split("\n")
    if lines[0] != f"Question, {k.group('ticket')}, Q{k.group('k')}":
        raise ValueError("the first line is not `Question, VIL-N, Qk` for this question")
    if len(lines) < 3 or lines[1] != f"Key: {key}":
        raise ValueError("the second line is not `Key: <this question's key>`")
    options = lines[2:]
    if len(options) > MAX_OPTIONS:
        raise ValueError(f"more than {MAX_OPTIONS} options")
    by_n, labels = {}, set()
    for want, line in enumerate(options, 1):
        m = RE_OPTION.fullmatch(line)
        if not m:
            raise ValueError(f"line {want + 2} is not `{want}. <label> | scope: <scope>`")
        if int(m.group("n")) != want:
            raise ValueError(f"line {want + 2} is numbered {m.group('n')}, not {want}")
        if m.group("label") in labels:
            raise ValueError(f"two options share the label {m.group('label')!r}")
        labels.add(m.group("label"))
        by_n[want] = {"label": m.group("label"), "scope": m.group("scope")}
    return by_n


def read_question(path: str, key: str) -> dict:
    """The asker's record of the question, validated, or Stop(REFUSED). The options come from
    the body only, and the hash is computed from it."""
    try:
        if os.path.getsize(path) > QUESTION_FILE_MAX_BYTES:
            raise Stop("REFUSED", f"--question-file {path} is over {QUESTION_FILE_MAX_BYTES} bytes")
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except Stop:
        raise
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as e:
        raise Stop("REFUSED", f"--question-file {path} can't be read as JSON: {e}")

    def bad(why: str):
        return Stop("REFUSED", f"--question-file {path}: {why}")

    if not isinstance(data, dict) or set(data) != {"question", "messageId", "body"}:
        raise bad("not an object with exactly question, messageId and body")
    if data["question"] != key:
        raise bad(f"its question is {data['question']!r}, not {key}")
    if not isinstance(data["messageId"], str) or not HRC.RE_MSG.fullmatch(data["messageId"]):
        raise bad("messageId is not an Orca message id, msg_ and 12 hex digits")
    if not isinstance(data["body"], str):
        raise bad("body is not text")
    try:
        raw = data["body"].encode("utf-8")
    except UnicodeEncodeError:
        raise bad("body is not valid UTF-8 text")
    try:
        options = parse_body(data["body"], key)
    except ValueError as e:
        raise bad(f"body: {e}")
    return {"id": data["messageId"], "sha256": hashlib.sha256(raw).hexdigest(),
            "options": options}


# ------------------------------------------------------------------------------ 2. mail


def read_mail(own: str, msg: str) -> dict:
    """The answer's sender chat and whole body from this session's own mailbox, or Stop.
    head_request_check.read_mail lists without --full, which cuts each body to 200 characters;
    an answer line with a long label is longer, so this reads the whole rows, whose sender and
    recipient fields are `from_handle` and `to_handle`."""
    res = HRC.orca("mail", ["orchestration", "inbox", "--terminal", f"orca_session_id:{own}",
                            "--limit", "500", "--full"])
    rows = res.get("messages")
    if not isinstance(rows, list):
        raise Stop("UNREADABLE", "mail: the inbox listed no messages field")
    found = [r for r in rows if isinstance(r, dict) and r.get("id") == msg]
    if len(found) != 1:
        raise Stop("NOT VERIFIED", f"mail: {msg} is not in this session's mailbox"
                   if not found else f"mail: {msg} is listed {len(found)} times")
    m = found[0]
    if m.get("to_handle") != f"orca_session_id:{own}":
        raise Stop("NOT VERIFIED", f"mail: {msg} is addressed to {m.get('to_handle')!r}, not this "
                   "session")
    sender = HRC.RE_SENDER.fullmatch(str(m.get("from_handle") or ""))
    if not sender:
        raise Stop("NOT VERIFIED", f"mail: {msg} is not from an Orca chat "
                   f"({m.get('from_handle')!r})")
    return {"chat": sender.group(1), "body": m.get("body")}


# ------------------------------------------------------------------------------ 3. form


def answer_line(key: str, n: int, label: str, digest: str) -> str:
    return f'Decision {key}: option {n} "{label}"; question sha256 {digest}'


def read_answer(mail: dict, key: str, question: dict) -> dict:
    """The option the answer picks, from the question body's own options, or Stop(NOT
    VERIFIED)."""
    body = mail["body"] if isinstance(mail["body"], str) else ""
    text = body[:-1] if body.endswith("\n") else body
    m = RE_DECISION.fullmatch(text)
    if not m:
        raise Stop("NOT VERIFIED", 'form: the body is not `Decision VIL-N/<asker chat>/Qk: option '
                   '<n> "<label>"; question sha256 <hash>` alone (at most one trailing newline)')
    if m.group("key") != key:
        raise Stop("NOT VERIFIED", f"form: the answer is for {m.group('key')}, not {key}")
    if m.group("hash") != question["sha256"]:
        raise Stop("NOT VERIFIED", "form: the question hash in the answer is not the hash of the "
                   "question body in this session's record")
    n = int(m.group("n"))
    option = question["options"].get(n)
    if option is None:
        raise Stop("NOT VERIFIED", f"form: the question has no option {n}")
    if m.group("label") != option["label"]:
        raise Stop("NOT VERIFIED", f"form: option {n} of the question is not labelled "
                   f"{m.group('label')!r}")
    if text != answer_line(key, n, option["label"], question["sha256"]):
        raise Stop("NOT VERIFIED", "form: the body is not the answer line")
    return {"n": n, "label": option["label"], "scope": option["scope"], "line": text}


# ------------------------------------------------------------------------------ 5. record


REPLY_VALUE_FLAGS = ("--id", "--from", "--body-file")
REPLY_REQUIRED = frozenset(("--id", "--body-file", "--json"))
REPLY_FLAGS = REPLY_REQUIRED | {"--from"}


def reply_flags(cmd: str) -> dict | None:
    """The flags of a command that is one `orca orchestration reply` and nothing else: no other
    command, separator, pipe, redirection, heredoc, comment or substitution. None for anything
    else. The tokenising is head_request_check.send_flags's, for a reply."""
    if "\n" in cmd or "\r" in cmd:
        return None
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""  # as send_flags: a `#` stays in its token and fails
    try:
        tokens = list(lex)
    except ValueError:
        return None
    if len(tokens) < 4 or tokens[0] not in HRC.ORCA_EXES \
            or tokens[1:3] != ["orchestration", "reply"]:
        return None
    flags, i = {}, 3
    while i < len(tokens):
        t = tokens[i]
        if t == "--json":
            key, val, i = t, True, i + 1
        elif t in REPLY_VALUE_FLAGS and i + 1 < len(tokens):
            key, val, i = t, tokens[i + 1], i + 2
        else:
            return None
        if key in flags:
            return None
        if isinstance(val, str) and ("$" in val or "`" in val) \
                and not (key == "--from" and val == HRC.FROM_ENV):
            return None
        flags[key] = val
    return flags


def is_answer_reply(flags: dict, head_chat: str) -> bool:
    """The reply has the form's flags: each required one once, --from at most once, no other."""
    return (REPLY_REQUIRED <= set(flags) <= REPLY_FLAGS
            and flags["--json"] is True
            and flags.get("--from", f"orca_session_id:{head_chat}")
            in (f"orca_session_id:{head_chat}", HRC.FROM_ENV)
            and HRC.RE_BODY_FILE.fullmatch(flags["--body-file"]) is not None)


def reply_result(item: dict, qid: str, msg: str) -> str | None:
    """None when the command finished with exit code 0 and its own output is one Orca result,
    ok, whose messageId is the answer's id, with no message id but the answer's and the
    question's; else why not."""
    if item.get("status") != "completed" or item.get("exit_code") != 0:
        return f"status {item.get('status')!r}, exit code {item.get('exit_code')!r}"
    out = item.get("aggregated_output")
    if not isinstance(out, str):
        return "no output"
    strs, objs = [], []
    if not HRC.walk(out, strs, objs):
        return f"an output nested deeper than level {HRC.WALK_DEPTH}, which this check doesn't read"
    if any(o.get("ok") is False for o in objs):
        return "an ok false result"
    results = [o for o in objs if o.get("ok") is True and isinstance(o.get("result"), dict)]
    ids = set(HRC.RE_MSG_ANY.findall(out))
    if len(results) != 1 or results[0]["result"].get("messageId") != msg \
            or not ids <= {msg, qid}:
        return f"{len(results)} Orca results, message ids {sorted(ids) or 'none'}"
    return None


def read_reply_record(path: str, head_chat: str, qid: str, msg: str) -> dict:
    """The one command the Head's chat ran that replied to the question with this answer, or
    Stop(NOT VERIFIED). Reads what head_request_check.read_record reads: Codex's own entry for
    each command its agent ran (an `item_completed` event whose item is a `CommandExecution`).
    Message records are never read."""
    try:
        if not os.path.isabs(path) or not os.path.isfile(path):
            raise Stop("UNREADABLE", f"record: {path} is not a file")
        if os.path.getsize(path) > HRC.TRANSCRIPT_MAX_BYTES:
            raise Stop("UNREADABLE", f"record: {path} is over {HRC.TRANSCRIPT_MAX_BYTES} bytes")
    except OSError as e:  # a transcript that vanishes or can't be statted between the checks
        raise Stop("UNREADABLE", f"record: {path} can't be read: {e}")
    runs = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for n, raw in enumerate(fh, 1):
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
    matches, near, answered = [], [], 0
    for found in runs.values():
        n, stamp, item = found[0]
        cmd = HRC.command_line(item)
        flags = reply_flags(cmd) if cmd is not None else None
        if flags is None or not is_answer_reply(flags, head_chat):
            continue
        if flags["--id"] != qid:
            near.append(f"reply at line {n}: answers another message")
            continue
        # One command logged more than once is one reply; whatever its output carries, a
        # completed reply to this question counts toward "answered more than once".
        if any(f[2].get("status") == "completed" and f[2].get("exit_code") == 0 for f in found):
            answered += 1
        if any(f[2] != item for f in found[1:]):
            near.append(f"reply at line {n}: {len(found)} differing records of one command")
            continue
        why = reply_result(item, qid, msg)
        if why is None:
            matches.append({"line": n, "at": stamp})
        else:
            near.append(f"reply at line {n}: {why}")
    if answered > 1:
        raise Stop("NOT VERIFIED", f"record: the question was answered more than once ({answered} "
                   "completed replies to it in the chat's transcript)")
    if len(matches) == 1:
        return matches[0]
    raise Stop("NOT VERIFIED", "record: no reply in the chat's transcript answered the question "
               "with this message" + (" (" + "; ".join(near[:3]) + ")" if near else ""))


# ------------------------------------------------------------------------------ 6. claim


def write_new(path: str, text: str) -> None:
    """Create `path` (it must not exist), write `text` and flush it to disk."""
    with open(path, "x", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())


def claim(common: str, key: str, m: "re.Match", question: dict, pick: dict, msg: str,
          head: str, head_chat: str, own: str) -> str:
    folder = os.path.join(common, "head-decisions")
    path = os.path.join(folder, f"{m.group('ticket')}--{m.group('chat')}--Q{m.group('k')}.json")
    record = {"schema": 1, "question": key, "ticket": m.group("ticket"),
              "questionMessage": question["id"], "questionSha256": question["sha256"],
              "option": pick["n"], "label": pick["label"], "scope": pick["scope"],
              "answerMessage": msg, "head": head, "chat": head_chat,
              "asker": f"orca_session_id:{own}",
              "claimedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    # The record is written in full to a temp file of its own, then linked into place: the link
    # fails if the claim exists, so a claim file is never seen empty or partly written, and the
    # temp file is removed on every path.
    tmp = os.path.join(folder, f".{os.path.basename(path)}.{uuid.uuid4().hex}.tmp")
    exists = False
    try:
        os.makedirs(folder, exist_ok=True)
        write_new(tmp, json.dumps(record, indent=1) + "\n")
        try:
            os.link(tmp, path)
        except FileExistsError:
            exists = True
    except OSError as e:
        raise Stop("UNREADABLE", f"claim: {path} can't be written: {e}")
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass  # best effort: no outcome depends on it, and the claim is already in place or not
    if exists:
        before = ""
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
            before = f" by message {old.get('answerMessage')} at {old.get('claimedAt')}"
        except (OSError, ValueError, AttributeError):
            before = " (its claim file can't be read)"
        raise Stop("REPLAYED", f"{key}: accepted before{before}; claim file {path}")
    return path


# ------------------------------------------------------------------------------ main


def main(argv: list) -> int:
    HRC.START = time.monotonic()  # head_request_check's own budget clock, shared by every call
    ap = HRC.Parser(prog="head_decision_check.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--question", help="VIL-N/<asker chat>/Qk, the question being answered")
    ap.add_argument("--question-file", help="the asker's own record of the question (JSON)")
    ap.add_argument("--message", help="the id of the answer in this session's mailbox")
    ap.add_argument("--check-only", action="store_true", help="verify only; claim nothing")
    ap.add_argument("--version", action="version", version=f"head_decision_check.py dv {VERSION}")
    own = os.environ.get("ORCA_AGENT_SESSION_ID", "").strip().lower()
    known: list = []  # what a refusal can name: the question and the sender chat, once read
    try:
        a = ap.parse_args(argv)
        k = RE_KEY.fullmatch(a.question or "")
        if not k:
            raise Stop("REFUSED", "--question takes VIL-N/<asker chat>/Qk, a ticket of team VIL "
                       "and the asking chat's id")
        if not a.question_file:
            raise Stop("REFUSED", "--question-file takes the asker's record of the question")
        if not a.message or not HRC.RE_MSG.fullmatch(a.message):
            raise Stop("REFUSED", "--message takes an Orca message id, msg_ and 12 hex digits")
        if not HRC.RE_UUID.fullmatch(own):
            raise Stop("REFUSED", "ORCA_AGENT_SESSION_ID is not set to an Orca session id; run "
                       "this in the asking session's own Orca session")
        if k.group("chat") != own:
            raise Stop("REFUSED", f"--question names asker chat {k.group('chat')}, not this "
                       "session")
        key = a.question
        question = read_question(a.question_file, key)
        if a.message == question["id"]:
            raise Stop("REFUSED", "--message is the question's own id, not an answer")
        known.append(f"question: {key}")
        top = HRC.git(["rev-parse", "--show-toplevel"])
        common = HRC.git(["rev-parse", "--path-format=absolute", "--git-common-dir"])
        head = HRC.read_head(top)
        mail = read_mail(own, a.message)
        known.append(f"sender chat: {mail['chat']} (as the message's sender field names it)")
        pick = read_answer(mail, key, question)
        HRC.check_chat(head, mail["chat"])
        path = HRC.locate(mail["chat"], [key, k.group("ticket")], LOCATE_PAUSE_S)
        rec = read_reply_record(path, mail["chat"], question["id"], a.message)
        shown = f'option {pick["n"]} "{pick["label"]}"'
        authority = ("authority: none; nothing was claimed, so this result settles nothing"
                     if a.check_only else
                     "authority: this claim settles a Head-only question as the Head's decision "
                     "for the session that ran the check (dv:director-mode, \"A verified Head "
                     "receipt\"); it settles no choice reserved to David and authorizes no "
                     "transfer of merge custody")
        evidence = [f"head: {head} (bot:{head})",
                    f"mail: {a.message} from orca_session_id:{mail['chat']}",
                    f"question: {question['id']}, sha256 {question['sha256']}",
                    f"scope: {pick['scope']} (from the question's own record)",
                    f"record: {path}, the reply at line {rec['line']} ({rec['at']}) answered "
                    f"{question['id']} with {a.message}",
                    authority]
        if a.check_only:
            HRC.say(f"CHECK ONLY {key}: {shown}; verified, nothing claimed", *evidence)
            return EXIT_OK
        where = claim(common, key, k, question, pick, a.message, head, mail["chat"], own)
        HRC.say(f"VERIFIED {key}: {shown}; from {head}'s own chat record; claimed", *evidence,
                f"claim: {where}")
        return EXIT_OK
    except Stop as s:
        HRC.say(f"{s.word} {s.detail}", *([] if s.word == "REFUSED" else known))
        if s.word == "REFUSED":
            return EXIT_USAGE
        return EXIT_REPLAYED if s.word == "REPLAYED" else EXIT_NO


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
