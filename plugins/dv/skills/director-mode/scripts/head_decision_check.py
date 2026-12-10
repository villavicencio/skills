#!/usr/bin/env python3
"""dv:director-mode, offline Head decision receipt: checks that an answer mailed to this session
came from this repository's registered Head, is the Head's answer to one exact question this
session asked, and accepts it once. Live authority is off: no skill calls this script, and
nothing in dv treats its outcome as settling a question; a Head's mailed answer stays advisory.

    python3 -I head_decision_check.py --question <VIL-N/<asker chat>/Qk> \\
        --question-file <the asker's record> --message <answer msg id> [--check-only]
    python3 -I head_decision_check.py --version

Run it in the asking session's own Orca session (ORCA_AGENT_SESSION_ID set, and equal to the
asker chat in --question), from a checkout of the repository. Every orca call runs the Orca CLI
the skill's commands run, `"${ORCA_CLI_COMMAND:-orca}"`: the one executable ORCA_CLI_COMMAND
names, or `orca` from PATH when it is unset or empty. It sends nothing and changes nothing in
Orca. It shares the head, mail, chat and record-locating checks with head_request_check.py (it
imports that script's functions from the same directory and doesn't change them), and stops at
the first check that fails.

The question record (--question-file) is the asker's own note of the question it sent, a JSON
object with exactly these keys:

    {"question": "VIL-N/<asker chat>/Qk",   same as --question
     "messageId": "msg_<12 hex>",           the id of the question message, as Orca issued it
     "sha256": "<64 lowercase hex>",        sha256 of the question body as Orca recorded it
     "options": [{"n": 1, "label": "...", "scope": "..."}, ...]}   numbered, labels unique

A label has no double quote or control character; an option number is an integer from 1 to 999,
labels and scopes are non-empty, there are 1 to 50 options and the file is at most 1 MiB, or the
run is REFUSED. The scope of a decision comes only from this record, never from the answer.

  1. head    this repository's `Head:` line (AGENTS.md and CLAUDE.md at the top level) and the
             `bot:<name>` address it names, as head_request_check.py reads it.
  2. mail    the answer message with the --message id among the newest 500 in this session's own
             mailbox, addressed to this session and from an `orca_session_id:<chat id>`. Only
             the id comes from the caller: the sender and body come from Orca's record.
  3. form    the body is exactly the answer line, compared exactly (at most one trailing
             newline, the end of a one-line body file):
                 Decision VIL-N/<asker chat>/Qk: option <n> "<label>"; question sha256 <hash>
             for the question in --question; the hash is the record's; option n is in the record
             with exactly that label. An edited label, an unknown option, a hash that isn't the
             record's, another question's key and anything added to the line fail here.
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
             and `--json` once each and `--from` (the Head's chat) at most once, with no other
             flag, command, separator, pipe, redirection, heredoc, comment, substitution or
             variable; --body-file a plain path the shell doesn't expand. It completed with exit
             code 0 and its own output is exactly one Orca result, ok, whose messageId is the
             answer's id, with no message id but that and the question's. The chat must hold
             exactly one completed reply to the question, whatever message id each one's output
             carries: two or more (the question answered more than once) fail, for each of their
             answers, and create no claim. A quoted answer, a send
             in place of a reply, a reply to another message, a reply from another chat and a
             caller-set sender field all lack this record and fail.
  6. claim   a new file `<git-common-dir>/head-decisions/<VIL-N>--<asker chat>--Qk.json`, created
             only if it is absent, so a question is accepted at most once on this repository's
             host. `--check-only` stops before this step and writes nothing.

The first line starts with the outcome:
  VERIFIED <key>: <option>   checks 1 to 5 passed and this run claimed the question; the next
                             lines name the evidence and the claim file
  CHECK ONLY <key>: <option> checks 1 to 5 passed; nothing claimed
  REPLAYED <key>             the question was accepted before: nothing is settled again
  NOT VERIFIED <check>: <why>  a check failed
  UNREADABLE <check>: <why>    a read failed
  After NOT VERIFIED, UNREADABLE or REPLAYED, a `question: <key>` line (once the question file
  was read) and, once the mail was read, a `sender chat: <chat id>` line (only what the message's sender field claims) are added.
  REFUSED <why>              a bad or unknown argument, a bad question file, or no Orca session:
                             nothing was read from Orca
Exit codes: 0 VERIFIED or CHECK ONLY, 1 NOT VERIFIED or UNREADABLE, 2 REFUSED, 3 REPLAYED.

Every orca and git call starts only while its 60 s fit in the run's 540 s (head_request_check.py's
budget), so a run ends with its first line inside a 10-minute tool timeout; a call that doesn't
fit is `UNREADABLE`.

Limits: the transcript is a file in the same account as other sessions, so a process that
writes into the Head's own transcript could forge a record; this check stops a forged sender
field or a quoted answer, not that. Search indexes a chat only through its user and assistant
turns, so the Head names the question's key in his own reply text in that chat; a chat the search
can't find fails closed. The Head's bot, its chats and their transcripts are read on this host
only, so a Head on another host is refused too. The claim is a file on this host: a session on
another host doesn't see it. A VERIFIED result is advisory here: nothing in dv acts on it.

Stdlib only, Python 3.9+.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import re
import shlex
import sys
import time

VERSION = "0.99.0"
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
RE_HASH = re.compile(r"[0-9a-f]{64}")
RE_DECISION = re.compile(
    r"Decision (?P<key>" + RE_KEY.pattern + r"): option (?P<n>[1-9][0-9]{0,2})"
    r' "(?P<label>[^"]*)"; question sha256 (?P<hash>[0-9a-f]{64})')
RE_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


# ------------------------------------------------------------------------------ the question


def read_question(path: str, key: str) -> dict:
    """The asker's record of the question, validated, or Stop(REFUSED)."""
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

    if not isinstance(data, dict) or set(data) != {"question", "messageId", "sha256", "options"}:
        raise bad("not an object with exactly question, messageId, sha256 and options")
    if data["question"] != key:
        raise bad(f"its question is {data['question']!r}, not {key}")
    if not isinstance(data["messageId"], str) or not HRC.RE_MSG.fullmatch(data["messageId"]):
        raise bad("messageId is not an Orca message id, msg_ and 12 hex digits")
    if not isinstance(data["sha256"], str) or not RE_HASH.fullmatch(data["sha256"]):
        raise bad("sha256 is not 64 lowercase hex digits")
    options, labels = data["options"], set()
    if not isinstance(options, list) or not 1 <= len(options) <= MAX_OPTIONS:
        raise bad(f"options is not a list of 1 to {MAX_OPTIONS} options")
    by_n = {}
    for o in options:
        if not isinstance(o, dict) or set(o) != {"n", "label", "scope"}:
            raise bad("an option is not an object with exactly n, label and scope")
        n, label, scope = o["n"], o["label"], o["scope"]
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 999 or n in by_n:
            raise bad(f"option number {n!r} is not a unique integer from 1 to 999")
        if not isinstance(label, str) or not label or '"' in label or RE_CONTROL.search(label):
            raise bad(f"option {n}'s label is empty or has a double quote or control character")
        if not isinstance(scope, str) or not scope or RE_CONTROL.search(scope):
            raise bad(f"option {n}'s scope is empty or has a control character")
        if label in labels:
            raise bad(f"two options share the label {label!r}")
        labels.add(label)
        by_n[n] = {"label": label, "scope": scope}
    return {"id": data["messageId"], "sha256": data["sha256"], "options": by_n}


# ------------------------------------------------------------------------------ 3. form


def answer_line(key: str, n: int, label: str, digest: str) -> str:
    return f'Decision {key}: option {n} "{label}"; question sha256 {digest}'


def read_answer(mail: dict, key: str, question: dict) -> dict:
    """The option the answer picks, from the question's own record, or Stop(NOT VERIFIED)."""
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
                   "question this session asked")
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
    if not os.path.isabs(path) or not os.path.isfile(path):
        raise Stop("UNREADABLE", f"record: {path} is not a file")
    if os.path.getsize(path) > HRC.TRANSCRIPT_MAX_BYTES:
        raise Stop("UNREADABLE", f"record: {path} is over {HRC.TRANSCRIPT_MAX_BYTES} bytes")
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
    if matches:
        raise Stop("NOT VERIFIED", f"record: {len(matches)} replies in the chat's transcript "
                   "returned this message id")
    raise Stop("NOT VERIFIED", "record: no reply in the chat's transcript answered the question "
               "with this message" + (" (" + "; ".join(near[:3]) + ")" if near else ""))


# ------------------------------------------------------------------------------ 6. claim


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
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, "x", encoding="utf-8") as fh:
            fh.write(json.dumps(record, indent=1) + "\n")
    except FileExistsError:
        before = ""
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
            before = f" by message {old.get('answerMessage')} at {old.get('claimedAt')}"
        except (OSError, ValueError, AttributeError):
            before = " (its claim file can't be read)"
        raise Stop("REPLAYED", f"{key}: accepted before{before}; claim file {path}")
    except OSError as e:
        raise Stop("UNREADABLE", f"claim: {path} can't be written: {e}")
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
        mail = HRC.read_mail(own, a.message)
        known.append(f"sender chat: {mail['chat']} (as the message's sender field names it)")
        pick = read_answer(mail, key, question)
        HRC.check_chat(head, mail["chat"])
        path = HRC.locate(mail["chat"], [key, k.group("ticket")], LOCATE_PAUSE_S)
        rec = read_reply_record(path, mail["chat"], question["id"], a.message)
        shown = f'option {pick["n"]} "{pick["label"]}"'
        evidence = [f"head: {head} (bot:{head})",
                    f"mail: {a.message} from orca_session_id:{mail['chat']}",
                    f"question: {question['id']}, sha256 {question['sha256']}",
                    f"scope: {pick['scope']} (from the question's own record)",
                    f"record: {path}, the reply at line {rec['line']} ({rec['at']}) answered "
                    f"{question['id']} with {a.message}",
                    "authority: off; this result settles nothing, and the Head's mailed answer "
                    "stays advisory"]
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
