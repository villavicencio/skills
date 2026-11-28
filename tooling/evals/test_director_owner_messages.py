#!/usr/bin/env python3
"""Runs dv:director-mode's own transcript test (check 3) on hand-written transcript fixtures.

Check 3 under "End a finished worktree session" ("Nothing changed since the note") keeps a
worktree when the session's transcript holds a message from David dated at or after the
closeout note. During VIL-1191's closeout a compaction summary (`isCompactSummary` true,
`turnOrigin` peer, no `origin`) counted as one. These checks run the fenced bash block the skill
ships under "The transcript test", never a copy, against transcripts written here under a
stand-in HOME:

  a. generated records alone pass (RESULT: pass, exit 0), each listed as GENERATED: compaction
     summaries (in a peer's turn, in an owner's turn, with no turnOrigin), a peer message, a
     queued peer message, a task notification and a queued one, an isMeta record, an isMeta
     record with turnOrigin system, and a queued command whose attachment is isMeta; tool
     results, assistant, system and other attachment records are not listed at all; owner
     messages dated before the note don't count
  b. the VIL-1191 shape end to end: after the note, the Director's reply, an auto compaction
     boundary and its summary with turnOrigin peer pass, the summary listed as GENERATED
  c. each owner record fails (RESULT: fail, exit 1) and is the one MINE line: a message typed in
     an Orca chat, one typed at a terminal, each queued while the session was busy, a slash
     command, an interrupt, an image with no text, and owner input inside a peer-started turn
     (queued in an Orca chat, and typed at a terminal as a later prompt of that turn)
  d. each record whose provenance is ambiguous fails: turnOrigin peer with no mark, marks that
     disagree (a compaction summary or an isMeta record that also has a `human`, unknown,
     kindless or null origin), a flag that is the string "true" (isCompactSummary, isMeta on
     the record or on its attachment, and isMeta beside a peer origin) or null beside a mark,
     malformed values holding text (a string isMeta, a list isCompactSummary, a string
     origin), a record with no readable time (none, not a string, no seconds, or an offset
     instead of Z, valid or not, after the note or before it), a record at the note's own
     second, empty content, and content that mixes a tool result with text
  e. the block can't run (RESULT: cannot run, exit 2): no transcript, a directory in its
     place, an empty transcript, a transcript with no record dated at or after the note
     (undated records after it included), a line that is not JSON or not an object, a blank or
     all-space line before the last, text that
     is not UTF-8, and inputs that are not a timestamp (an unpadded one included), a session id
     or an absolute path (placeholders left in included), each with the reason that names it
  f. the transcript is found where Claude Code keeps it: every character of the worktree path
     other than a letter or digit becomes `-`, a trailing slash ignored; a path with `$`,
     backticks, `$()`, quotes, a backslash, `;`, `*` and `!` reaches the test unchanged, and
     nothing in it runs

The block runs under bash, and under zsh when it is installed (Claude Code's Bash tool runs
zsh). Every fixture is hand-written: no real transcript text, ids or paths. No run prints
any fixture's text: the block lists records by line number, time, kind, marks and value types only.

Stdlib only, no network.

    python3 tooling/evals/test_director_owner_messages.py [path/to/SKILL.md]

Exits non-zero on any failure. The optional path lets you prove the test is load-bearing:
point it at another SKILL.md (the pre-change one has no such block) and it fails.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "SKILL.md"
ANCHOR = "**The transcript test.**"
PLACEHOLDERS = ("<worktree path>", "<session id>", "<note timestamp>")

W = "/work/space/skills/vil-0000-example"
SID = "00000000-0000-4000-8000-000000000001"
NOTE = "20261128T120000Z"
BEFORE = "2026-11-28T11:59:59.900Z"
AT_NOTE = "2026-11-28T12:00:00.000Z"
END_OF_NOTE_SECOND = "2026-11-28T12:00:00.999Z"

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        failures.append(name + (f"\n     {detail}" if detail else ""))


def transcript_block(md: str) -> str:
    """Return the first ```bash block after the line that starts the transcript test."""
    lines = md.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith(ANCHOR)), None)
    if start is None:
        raise SystemExit(f"FAILED: no paragraph starting {ANCHOR} in the SKILL.md")
    body: list[str] = []
    inside = False
    for line in lines[start + 1:]:
        if not inside and re.match(r"^#{1,4} ", line):
            break
        m = re.match(r"^```(\w*)\s*$", line)
        if not inside and m and m.group(1) == "bash":
            inside = True
            continue
        if inside and m and not m.group(1):
            return "\n".join(body) + "\n"
        if inside:
            body.append(line)
    raise SystemExit(f"FAILED: no closed ```bash block under {ANCHOR}")


def at(seconds: int) -> str:
    """A time `seconds` after the note."""
    return f"2026-11-28T12:{seconds // 60:02d}:{seconds % 60:02d}.250Z"


_uuid = [0]


def rec(kind: str, ts: str | None, **fields) -> dict:
    _uuid[0] += 1
    r = {
        "parentUuid": None, "isSidechain": False, "type": kind,
        "uuid": f"00000000-0000-4000-8000-{_uuid[0]:012d}", "userType": "external",
        "entrypoint": "orca", "cwd": W, "sessionId": SID, "version": "2.1.332",
        "gitBranch": "fix/example",
    }
    if ts is not None:
        r["timestamp"] = ts
    r.update(fields)
    return r


def user(ts: str | None, content, **fields) -> dict:
    return rec("user", ts, message={"role": "user", "content": content}, **fields)


def queued(ts: str | None, prompt: str, **att) -> dict:
    a = {"type": "queued_command", "prompt": prompt, "source_uuid": "s-1", "delivery_id": "d-1",
         "commandMode": "prompt", "timestamp": ts}
    a.update(att)
    return rec("attachment", ts, attachment=a)


PEER = {"kind": "peer", "from": "uds:/tmp/example/100.sock", "name": "example-peer",
        "msg_id": "m-1", "body": "A message from another session."}
TASK = {"kind": "task-notification", "producer": "example", "runId": "r-1"}
SUMMARY = ("This session is being continued from a previous conversation that ran out of "
           "context. Summary: an example session.")
TASK_TEXT = "<task-notification><status>completed</status></task-notification>"


def summary(ts: str | None, turn_origin: str | None, **fields) -> dict:
    extra = {"turnOrigin": turn_origin} if turn_origin else {}
    return user(ts, SUMMARY, isCompactSummary=True, isVisibleInTranscriptOnly=True,
                **extra, **fields)


def typed_orca(ts: str | None) -> dict:
    return user(ts, "Example: please keep this worktree.", turnOrigin="sdk",
                promptSource="sdk", rowSource="local")


def peer_message(ts: str) -> dict:
    return user(ts, "A message from another session.", isMeta=True, origin=PEER,
                turnOrigin="peer", promptSource="system")


def noise(ts: str) -> list[dict]:
    """Records after the note that are never a message from anyone."""
    return [
        rec("assistant", ts, message={"role": "assistant", "content": [
            {"type": "tool_use", "id": "t-1", "name": "Bash", "input": {"command": "true"}}]}),
        user(ts, [{"type": "tool_result", "tool_use_id": "t-1", "content": "ok"}],
             toolUseResult={"stdout": "ok"}, sourceToolAssistantUUID="a-1"),
        rec("attachment", ts, attachment={"type": "hook_success", "hookName": "Example"}),
        rec("system", ts, subtype="stop_hook_summary", level="suggestion"),
        {"type": "last-prompt", "lastPrompt": "Example", "leafUuid": "l-1", "sessionId": SID},
    ]


def history() -> list[dict]:
    """Records before the note, owner messages among them: none of them count."""
    return [
        typed_orca("2026-11-28T11:00:00.000Z"),
        queued("2026-11-28T11:30:00.000Z", "Example queued earlier.", rowSource="local"),
        user(BEFORE, "Example typed at a terminal.", origin={"kind": "human"},
             turnOrigin="human", promptSource="typed", entrypoint="cli"),
        rec("assistant", BEFORE, message={"role": "assistant", "content": [
            {"type": "text", "text": "CLOSEOUT NOTE from fix/example ..."}]}),
    ]


GENERATED = {
    "compaction summary in a peer's turn": summary(at(10), "peer"),
    "compaction summary in an owner's turn": summary(at(11), "sdk",
                                                     summarizedTurnPromptUuids=["p-1"]),
    "compaction summary with no turnOrigin": summary(at(12), None, entrypoint="cli"),
    "peer message": peer_message(at(13)),
    "queued peer message": queued(at(14), "A message from another session.", origin=PEER,
                                  isMeta=True, reminderId="r-2"),
    "task notification": user(at(15), TASK_TEXT, origin=TASK, turnOrigin="task_notification",
                              promptSource="system", rowSource="recorded"),
    "queued task notification": queued(at(16), TASK_TEXT, origin=TASK,
                                       commandMode="task-notification", rowSource="recorded"),
    "isMeta record": user(at(17), "Base directory for this skill: /example", isMeta=True),
    "isMeta system record": user(at(18), "An example system prompt.", isMeta=True,
                                 turnOrigin="system", promptSource="system"),
    "queued command marked isMeta on its attachment": queued(
        at(19), "Example harness prompt.", isMeta=True, rowSource="harness"),
}

OWNER = {
    "message typed in an Orca chat": [typed_orca(at(30))],
    "message typed at a terminal": [user(at(30), "Example typed.", origin={"kind": "human"},
                                         turnOrigin="human", promptSource="typed",
                                         entrypoint="cli")],
    "message queued in an Orca chat": [queued(at(30), "Example queued.", rowSource="local")],
    "message queued at a terminal": [queued(at(30), "Example queued.", origin={"kind": "human"},
                                            humanTurn=True)],
    "slash command": [user(at(30), "<command-name>/example</command-name>\n"
                                   "<command-message>example</command-message>\n"
                                   "<command-args></command-args>")],
    "interrupt": [user(at(30), [{"type": "text", "text": "[Request interrupted by user]"}],
                       rowSource="harness")],
    "image with no text": [user(at(30), [{"type": "image", "source": {
        "type": "base64", "media_type": "image/png", "data": "iVBORw0KGgo="}}],
        turnOrigin="sdk", promptSource="sdk")],
    "owner input queued inside a peer-started turn (Orca chat)": [
        peer_message(at(28)),
        rec("assistant", at(29), message={"role": "assistant", "content": [
            {"type": "text", "text": "Working on it."}]}),
        queued(at(30), "Example typed while the peer's turn ran.", rowSource="local"),
    ],
    "owner input inside a peer-started turn (terminal, later prompt)": [
        user(at(28), "A message from another session.", isMeta=True, origin=PEER,
             turnOrigin="peer", promptSource="system", entrypoint="cli",
             turnPosition={"promptIndex": 0, "turnIndex": 4}),
        user(at(30), "Example typed during the peer's turn.", origin={"kind": "human"},
             turnOrigin="human", promptSource="typed", entrypoint="cli",
             turnPosition={"promptIndex": 1, "turnIndex": 4}),
    ],
}

AMBIGUOUS = {
    "turnOrigin peer with no mark (the VIL-1191 shape without isCompactSummary)": [
        user(at(30), SUMMARY, turnOrigin="peer")],
    "compaction summary that also has origin human": [summary(at(30), "peer",
                                                              origin={"kind": "human"})],
    "isMeta record with an origin kind not named": [user(at(30), "Example.", isMeta=True,
                                                         origin={"kind": "Example automation"})],
    "malformed values holding text (none of it printed)": [
        user(at(30), "Example.", isMeta="Example secret text", origin=PEER),
        user(at(31), "Example.", isCompactSummary=["Example list"]),
        queued(at(32), "Example.", origin="Example origin text")],
    "isMeta record with an origin that has no kind": [user(at(30), "Example.", isMeta=True,
                                                           origin={"from": "example"})],
    "queued peer message whose record has origin human": [queued(
        at(30), "Example.", origin=PEER, isMeta=True) | {"origin": {"kind": "human"}}],
    "isCompactSummary given as the string true": [user(at(30), SUMMARY,
                                                       isCompactSummary="true")],
    "isMeta record whose origin is null": [user(at(30), "Example.", isMeta=True, origin=None)],
    "isMeta given as the string true beside a peer origin": [
        user(at(30), "Example.", isMeta="true", origin=PEER)],
    "isMeta null beside a peer origin, isCompactSummary null beside isMeta": [
        user(at(30), "Example.", isMeta=None, origin=PEER),
        user(at(31), "Example.", isMeta=True, isCompactSummary=None)],
    "user record with empty content": [user(at(30), [])],
    "isMeta given as the string true, on the record and on an attachment": [
        user(at(30), "Example.", isMeta="true"),
        queued(at(31), "Example.", isMeta="true")],
    "message with no readable time": [typed_orca(None), typed_orca("yesterday")],
    "message whose time has an offset instead of Z (one after the note, one before, one invalid)": [
        typed_orca("2026-11-28T05:00:30-07:00"), typed_orca("2026-11-28T12:59:59+01:00"),
        typed_orca("2026-11-28T12:00:30+99:99")],
    "message whose time is a number, or has no seconds": [typed_orca(1764331230),
                                                          typed_orca("2026-11-28T12:00Z")],
    "message at the note's own second": [typed_orca(AT_NOTE), typed_orca(END_OF_NOTE_SECOND)],
    "tool result mixed with text": [user(at(30), [
        {"type": "tool_result", "tool_use_id": "t-1", "content": "ok"},
        {"type": "text", "text": "Example typed with a tool result."}])],
}


FIXTURE_TEXT = ("Example", "another session", "This session is being continued",
                "task-notification>", "Base directory", "Working on it", "Request interrupted",
                "command-name", "iVBORw0KGgo", "CLOSEOUT NOTE", "Sent the closeout note")


def lines_of(records: list) -> str:
    return "".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in records)


class Run:
    def __init__(self, p: subprocess.CompletedProcess) -> None:
        self.code = p.returncode
        self.out = p.stdout
        self.lines = p.stdout.splitlines()
        results = [l for l in self.lines if l.startswith("RESULT:")]
        self.result = results[0] if len(results) == 1 else f"{len(results)} RESULT lines"
        self.mine = {int(l.split()[1]) for l in self.lines if l.startswith("MINE ")}
        self.generated = {int(l.split()[1]) for l in self.lines if l.startswith("GENERATED ")}
        self.err = p.stderr


def run(shell: str, block: str, home: Path, records: list | bytes | None,
        worktree: str = W, sid: str = SID, note: str = NOTE,
        folder: str | None = None) -> Run:
    """Write `records` as the transcript in `folder` (default: the one for `worktree`), run it."""
    for d in (home / ".claude").glob("*"):
        shutil.rmtree(d)
    if records is not None:
        name = folder or re.sub(r"[^A-Za-z0-9]", "-", worktree.rstrip("/"))
        path = home / ".claude" / "projects" / name / f"{SID}.jsonl"
        path.parent.mkdir(parents=True)
        if records == b"DIRECTORY":
            path.mkdir()
        else:
            path.write_bytes(records if isinstance(records, bytes) else lines_of(records).encode())
    script = block
    for ph, value in zip(PLACEHOLDERS, (worktree, sid, note)):
        script = script.replace(ph, value)
    env = {"HOME": str(home), "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C"}
    p = subprocess.run([shell, "-c", script], capture_output=True, text=True, env=env,
                       timeout=60, cwd=str(home))
    return Run(p)


def expect(label: str, r: Run, result: str, code: int, mine: set[int] | None = None,
           generated: set[int] | None = None, reason: str | None = None) -> None:
    detail = f"exit {r.code}\n{r.out}{r.err}".rstrip()
    leaked = [t for t in FIXTURE_TEXT if t in r.out]
    check(f"{label}: prints no fixture text", not leaked, ", ".join(leaked))
    check(f"{label}: prints {result}", r.result.startswith(result), detail)
    check(f"{label}: exits {code}", r.code == code, detail)
    if reason is not None:
        check(f"{label}: the reason is {reason!r}", reason in r.result, detail)
    if mine is not None:
        check(f"{label}: MINE lines are {sorted(mine)}", r.mine == mine, detail)
    if generated is not None:
        check(f"{label}: GENERATED lines are {sorted(generated)}", r.generated == generated,
              detail)


def scenario(shell: str, block: str, home: Path) -> None:
    tag = f"[{Path(shell).name}]"
    hist = history()

    # a. generated records alone
    records = hist + noise(at(5)) + list(GENERATED.values()) + noise(at(20))
    first = len(hist) + len(noise(at(5))) + 1
    r = run(shell, block, home, records)
    expect(f"{tag} a. generated records alone", r, "RESULT: pass", 0, mine=set(),
           generated=set(range(first, first + len(GENERATED))))
    for i, name in enumerate(GENERATED, first):
        line = next((l for l in r.lines if l.startswith(f"GENERATED {i} ")), "")
        check(f"{tag} a. {name} is listed as GENERATED", bool(line), r.out)
    check(f"{tag} a. the summary in a peer's turn is left out for isCompactSummary",
          any(l.startswith(f"GENERATED {first} ") and "isCompactSummary" in l for l in r.lines),
          r.out)
    for name, rec_ in GENERATED.items():
        r = run(shell, block, home, hist + [rec_])
        expect(f"{tag} a. {name} alone", r, "RESULT: pass", 0, mine=set(),
               generated={len(hist) + 1})

    # b. the VIL-1191 shape end to end
    records = hist + [
        rec("assistant", at(1), message={"role": "assistant", "content": [
            {"type": "text", "text": "Sent the closeout note."}]}),
        peer_message(at(60)),
        rec("assistant", at(61), message={"role": "assistant", "content": [
            {"type": "text", "text": "Read the reply."}]}),
        rec("system", at(62), subtype="compact_boundary",
            compactMetadata={"trigger": "auto", "preTokens": 1000}),
        rec("attachment", at(62), attachment={"type": "instructions"}),
        rec("attachment", at(62), attachment={"type": "session_context"}),
        rec("attachment", at(62), attachment={"type": "date"}),
        summary(at(62), "peer", turnPosition={"promptIndex": 0, "turnIndex": 9},
                turnPromptId="p-9"),
    ]
    r = run(shell, block, home, records)
    expect(f"{tag} b. the VIL-1191 shape", r, "RESULT: pass", 0, mine=set(),
           generated={len(hist) + 2, len(records)})

    # c. owner records
    for name, extra in OWNER.items():
        records = hist + list(GENERATED.values()) + extra
        r = run(shell, block, home, records)
        expect(f"{tag} c. {name}", r, "RESULT: fail", 1, mine={len(records)})

    # d. ambiguous records
    for name, extra in AMBIGUOUS.items():
        records = hist + noise(at(5)) + extra
        start = len(hist) + len(noise(at(5))) + 1
        r = run(shell, block, home, records)
        expect(f"{tag} d. {name}", r, "RESULT: fail", 1,
               mine=set(range(start, start + len(extra))))

    # e. cases the block can't run
    expect(f"{tag} e. no transcript", run(shell, block, home, None), "RESULT: cannot run", 2)
    expect(f"{tag} e. a directory in the transcript's place",
           run(shell, block, home, b"DIRECTORY"), "RESULT: cannot run", 2)
    expect(f"{tag} e. no record dated at or after the note", run(shell, block, home, hist),
           "RESULT: cannot run", 2)
    expect(f"{tag} e. only undated records after the note",
           run(shell, block, home, hist + [typed_orca(None)]), "RESULT: cannot run", 2)
    expect(f"{tag} e. a line that is not JSON",
           run(shell, block, home, hist + [typed_orca(at(1))] + ['{"type": "user", "mess']),
           "RESULT: cannot run", 2)
    expect(f"{tag} e. a blank line before the last",
           run(shell, block, home, hist + [peer_message(at(1)), "", peer_message(at(2))]),
           "RESULT: cannot run", 2)
    expect(f"{tag} e. a line of spaces before the last",
           run(shell, block, home, hist + [peer_message(at(1)), "   ", peer_message(at(2))]),
           "RESULT: cannot run", 2)
    expect(f"{tag} e. an empty transcript", run(shell, block, home, b""), "RESULT: cannot run", 2)
    expect(f"{tag} e. a line that is not an object",
           run(shell, block, home, hist + [typed_orca(at(1)), "[1, 2]"]),
           "RESULT: cannot run", 2)
    expect(f"{tag} e. text that is not UTF-8",
           run(shell, block, home, lines_of(hist + [peer_message(at(1))]).encode() + b"\xff\n"),
           "RESULT: cannot run", 2)
    good = hist + [peer_message(at(1))]
    # A transcript with a record after each unpadded timestamp below is read as a real time
    # (12:34:05 on the 28th, 12:00:00 on the 2nd) unless the block checks the shape first.
    later = hist + [peer_message(at(2400))]
    NOTE_BAD = "the note timestamp is not YYYYMMDDTHHMMSSZ"
    SID_BAD = "the session id is not letters, digits and -"
    PATH_BAD = "the worktree path is not absolute"
    # Each case must say why it can't run: run() writes the transcript as {SID}.jsonl whatever
    # sid it is given, so without the reason a skipped check would still end as "cannot run"
    # (no such transcript).
    for label, records, kw, reason in [
        ("an ISO note timestamp", good, {"note": "2026-11-28T12:00:00Z"}, NOTE_BAD),
        ("a note timestamp that is no date", good, {"note": "20261340T120000Z"}, NOTE_BAD),
        ("a note timestamp with an unpadded minute (20261128T12345Z)", later,
         {"note": "20261128T12345Z"}, NOTE_BAD),
        ("a note timestamp with an unpadded day (2026112T120000Z)", later,
         {"note": "2026112T120000Z"}, NOTE_BAD),
        ("the note timestamp placeholder", good, {"note": "<note timestamp>"}, NOTE_BAD),
        ("a session id with a slash", good, {"sid": "../" + SID}, SID_BAD),
        ("the session id placeholder", good, {"sid": "<session id>"}, SID_BAD),
        ("a relative worktree path", good, {"worktree": W.lstrip("/")}, PATH_BAD),
        ("the worktree path placeholder", good, {"worktree": "<worktree path>"}, PATH_BAD),
    ]:
        expect(f"{tag} e. {label}", run(shell, block, home, records, **kw), "RESULT: cannot run",
               2, reason=reason)
    r = run(shell, block, home, later, note="20261128T120000Z")
    expect(f"{tag} e. the padded form of those timestamps still runs", r, "RESULT: pass", 0)

    # f. where the transcript lives
    odd = "/work/My Tree.d/vil-0001_x/"
    expect(f"{tag} f. a path with a space, a dot, _ and a trailing slash",
           run(shell, block, home, good, worktree=odd), "RESULT: pass", 0)
    expect(f"{tag} f. the same path without the trailing slash",
           run(shell, block, home, good, worktree=odd.rstrip("/")), "RESULT: pass", 0)
    expect(f"{tag} f. the folder is -work-My-Tree-d-vil-0001-x",
           run(shell, block, home, good, worktree=odd, folder="-work-My-Tree-d-vil-0001-x"),
           "RESULT: pass", 0)
    # A path with characters the shell would expand or run: passed through unchanged, nothing run.
    active = "/work/a $HOME `touch tick-1` $(touch tick-2) \"q\" 'r' \\t;*!/vil-0002"
    r = run(shell, block, home, good, worktree=active)  # found only if the path arrived unchanged
    expect(f"{tag} f. a path with $, backticks, $(), quotes, a backslash, ; * and !", r,
           "RESULT: pass", 0)
    ran = [m for m in ("tick-1", "tick-2") if (home / m).exists()]
    check(f"{tag} f. nothing in the path was run as a command", not ran, ", ".join(ran))
    for m in ran:
        (home / m).unlink()
    for wrong in ("-work-My Tree.d-vil-0001_x", "-work-My-Tree-d-vil-0001-x-",
                  "work-My-Tree-d-vil-0001-x"):
        expect(f"{tag} f. a transcript in folder {wrong!r} is not found",
               run(shell, block, home, good, worktree=odd, folder=wrong), "RESULT: cannot run", 2)


def main() -> int:
    skill_md = Path(sys.argv[1]) if len(sys.argv) > 1 else SKILL_MD
    block = transcript_block(skill_md.read_text())
    for ph in PLACEHOLDERS:
        n = block.count(ph)
        check(f"the block names {ph} once", n == 1, f"found {n}")
    check("the block has no $ followed by a digit", not re.search(r"\$[0-9]", block))
    shells = [s for s in (shutil.which("bash"), shutil.which("zsh")) if s]
    home = Path(tempfile.mkdtemp(prefix="owner-msgs-"))
    try:
        (home / ".claude").mkdir()
        for shell in shells:
            scenario(shell, block, home)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    if failures:
        print(f"FAILED: {len(failures)} check(s)")
        for f in failures:
            print("  -", f)
        return 1
    print(f"ok: transcript test checks passed under {', '.join(Path(s).name for s in shells)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
