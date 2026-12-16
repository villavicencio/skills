#!/usr/bin/env python3
"""dv:director-mode, "Open a worktree on request", step 2b's plain-setup start: creates a ticket's
worktree with Orca's setup skipped, runs the worktree's own setup script (`scripts.setup` in its
`orca.yaml`) as a plain process, with no terminal and no model, saves the result, and starts the
Manager chat only once setup passed, so Orca leaves no Setup tab.

    python3 -I plain_setup.py gate --repo <main checkout>
    python3 -I plain_setup.py start --repo <main checkout> --name <short name> --ticket <VIL-N>
                                    --prompt-file <file> [--model <id> --effort <level>]
    python3 -I plain_setup.py resume --worktree <worktree> --ticket <VIL-N> --prompt-file <file>
                                     [--model <id> --effort <level>] [--retry-launch <operationId>]
    python3 -I plain_setup.py claimed-start --repo <authority checkout> --name <short name>
                  --ticket <VIL-N> --prompt-file <file> (--head-message <id> |
                  --owner-item <number> --owner-answer <event id>)
    python3 -I plain_setup.py run --worktree <worktree> [--timeout <seconds>]

Every orca call runs the Orca CLI the skill's commands run, `"${ORCA_CLI_COMMAND:-orca}"`: the one
executable ORCA_CLI_COMMAND names, or `orca` from PATH when it is unset or empty.

gate  reads the repository's AGENTS.md and CLAUDE.md (in the directory --repo names) for lines
      that start `Worktree setup:`, after any list marker (`-`, `*`, `+`, `1.` or `1)`). Its
      first line starts `PLAIN SETUP: on` only when there is at least one such line and every one
      says `plain process` right after the colon (then the end of the line, a space or one of
      `.,;:(`). Any other first line starts with `PLAIN SETUP: off` and says why: no such line,
      another value, or a file it couldn't read. Off means Orca's own setup, step 2b as
      written. Exit 0 for on, 1 for off.

start runs the whole start, in this order, and stops at the first step that fails:
      1. checks that change nothing, in this order: --name is lowercase letters, digits and
         hyphens; --ticket is one ticket id; --model and --effort come together, each one word;
         --timeout is 1 to 240; the prompt file holds a prompt (not empty, no NUL); the Orca CLI
         can be found; --repo is a main checkout; its gate is on; and `git worktree list
         --porcelain` there can be read (its first line `worktree <the main checkout>`), which
         records the worktrees before the create (`NOT STARTED snapshot: ...` when it can't).
      2. `orca worktree create --repo path:<repo> --name <name> --linear-issue <ticket>
         --setup skip --json`, with no agent. A failed create reports as left behind only the
         worktrees named <name> or <name>-<n> that are new since that list; with none and an
         error reply, `NOT STARTED create: ...`; with none and no reply it can read (none in
         time, no JSON, or a CLI that couldn't run), or a list after it that can't be read,
         `PARTLY STARTED unknown`. A create reply's path must be a folder that is
         new since that list, named <name> or <name>-<n>, and a checkout of this main checkout;
         otherwise the run touches nothing there and ends `PARTLY STARTED`. Right after it, the
         new worktree's lock (see `run`), held to the end, so steps 3 to 6 run with no other
         start, resume or run there between them; a lock it can't take is `PARTLY STARTED
         worktree <path>, no session`.
      3. the default shell's handle, recorded right after the create and before setup (Director
         decision Q4): `orca terminal list --worktree path:<path> --json` must be whole (the same
         test as `terminals()` in SKILL.md: every row has a handle, `truncated` false,
         `totalCount` the row count, `hostScope.omittedHostIds` []), and show exactly one
         terminal, whose worktreePath is the new worktree. A whole list that is still empty is
         read again, up to three reads 1 s apart. Otherwise no handle is recorded, and why.
      4. the setup, as `run` below, in the new worktree (--timeout, at most 240 s). A setup that
         did not pass prints the `resume` command that retries it, and starts no Manager.
      5. only on `SETUP: ok`: `orca agent launch --agent claude --worktree path:<path> --surface
         chat --prompt <the prompt file's text> [--model --effort] --json`, read at
         `result.outcome` (kind, sessionId) and `result.receipt.detail`.
      6. only after a `structured` launch with a session: the default shell. A whole list must
         show only the recorded handle, with the new worktree as its worktreePath; then
         `orca terminal close --terminal <handle> --json` (no --tab), whose reply must name that
         handle with `ptyKilled` true; then a whole re-list must show no terminal in the
         worktree. With no recorded handle, a list that shows another terminal or can't be
         read, or a recorded handle or listed tabId that is also an identifier this run
         created or received (the create's worktree id or instance id; the launch's session
         id, handle, tab or operation id), the shell is left open; after the close was sent, a
         reply or re-list that doesn't confirm it is reported as not confirmed. An unforeseen
         failure in that step is "left open" before the close was sent and "not confirmed"
         after.
      Every exit path prints exactly one `START:` line, as the last line, except a run that
      SIGTERM, SIGINT or SIGHUP ends outside the setup's span (from just before its runner is
      written until the signal handlers are put back right after the wait), or a SIGKILL at any
      time. Within that span those three are only noted: during the wait they stop the setup's
      group, and any of them fails the attempt, so the run ends as a setup that did not pass.
      Every `START:` line but
      `NOT STARTED` comes after exactly one `SHELL:` line:
        START: started worktree <path>, chat <session id>
        START: started worktree <path>, not a chat (<kind>): <detail>
        START: PARTLY STARTED worktree <path>, no session: <why>
        START: PARTLY STARTED worktree <path>, session unknown: <why>
        START: PARTLY STARTED unknown: <why>
        START: NOT STARTED <check>: <why>; nothing was created
      An argument error (--help included: start and resume have none) is `START: NOT STARTED
      arguments: ...`. Exit 0 started, 1 partly started or unforeseen, 2 not started. The
      `SHELL:` line says `closed <handle>: ...`, `left open: <why>` or `close not confirmed:
      <why>`; where no shell was recorded (a failed or unanswered create that left, or may have
      left, a worktree, or a failure before the launch) it is `left open`, since this run closed
      none.

resume is the retry in a worktree `start` made, after a setup that did not pass. Once it finds
      the worktree's top level it takes the worktree's lock (see `run`) and holds it to the end,
      so its checks, setup, launch and shell step run with no other start, resume or run there
      between them; a lock it can't take is `NOT STARTED lock: ...`. It checks, with
      no change: the inputs as `start` does; the worktree is a checkout's top level whose main
      checkout's gate is on; `orca worktree show` gives that path, this ticket as its Linear link
      and the main checkout's repoId; and `orca agent list --worktree path:<path> --json` lists no
      agent (a list whose every row names its session, as `agents()` in SKILL.md tests, that also
      says it is whole: `truncated` false and `hostScope.omittedHostIds` []; any other is "can't
      be read"). Then setup (`run`, --timeout at most 240 s), and only on `SETUP: ok` the launch
      as `start`'s step 5. It records no shell (it makes no create), so the default shell stays
      open. With --retry-launch <operationId> (after a lost launch reply) it skips the agent list
      and the setup, needs the worktree's saved result to be this worktree's passing schema-1
      result (`ok` true, `schema` 1, `worktree` this worktree), and passes --retry-launch to the
      launch. A lost launch reply prints its `relaunch after a lost reply:` command only for an
      operation id of one word (a letter or digit, then up to 63 letters, digits or ._:-). Same last lines and exit codes as `start`, ending
      `nothing was changed` where `start` ends `nothing was created`.

run   runs the setup the way Orca's own setup runner does (Orca 1.4.277): it takes
      `scripts.setup` from <worktree>/orca.yaml, writes it to a runner file after the two lines
      Orca puts first (`#!/usr/bin/env bash`, `set -e`), with any CRLF line ends made LF, and
      runs `bash <runner>` with the worktree as its directory and no input. The environment is
      this process's own, less every variable that names the calling session or terminal: every
      ORCA_ variable except the seven an Orca terminal also has with this host's values
      (KEPT_ORCA_ENV: ORCA_APP_VERSION, ORCA_VERSION, ORCA_CLI_BIN_DIR, ORCA_CLI_COMMAND,
      ORCA_USER_DATA, ORCA_USER_DATA_PATH, ORCA_CLAUDE_PROFILE_POINTER), so ORCA_AGENT_SESSION_*,
      ORCA_STRUCTURED_SESSION, ORCA_TERMINAL_HANDLE, ORCA_CHAT_SCRATCH_DIR, ORCA_PAIRING_CODE and
      the rest go, and the calling Claude Code session's own (CLAUDE_CODE_*, CLAUDECODE,
      CLAUDE_PID, CLAUDE_EFFORT, CLAUDE_AGENT_SDK_VERSION, AI_AGENT). Then it adds the seven
      Orca gives a setup script: ORCA_ROOT_PATH (the main checkout), ORCA_WORKTREE_PATH (the
      worktree), ORCA_WORKSPACE_NAME (the worktree folder's name), CONDUCTOR_ROOT_PATH,
      CONDUCTOR_WORKSPACE_PATH, CONDUCTOR_WORKSPACE_NAME (copies of those three) and
      GHOSTX_ROOT_PATH (the main checkout; Orca sets no other GHOSTX_ variable).
      It does not set ORCA_WORKSPACE_ID or ORCA_WORKTREE_ID, and it runs no script set in Orca's
      repo settings (only orca.yaml's).
      It reads orca.yaml against an allowlist, the one form a hand-written orca.yaml for setup
      uses, in this order: blank and comment lines; `scripts:` at column 0, once; blank and
      comment lines; one key under it, `setup: |` or `setup: |-`, indented with spaces; the
      script, its lines indented further than that key, with blank lines; then blank and comment
      lines to the end (a comment may follow each key, after a space). Indentation is spaces
      only. Every other file is NOT RUN: any other key at any level, `scripts` or `setup` in any
      other form or place (quoted, flow, indented, a plain, folded or `|+` scalar, an
      indentation indicator, no space before a comment or before `|`), a document marker, a
      byte-order mark, a script that starts with `#!`, a script line indented less than its
      first, or a nonblank line whose indentation holds a tab or other non-space whitespace: the script never guesses at
      what Orca would run. Nothing to run (`SETUP: ok`) has three forms only, each one Orca runs
      nothing from either: no orca.yaml in the worktree when its HEAD has none either (one in
      HEAD but missing from the worktree is NOT RUN); a file of blank and comment lines only; a
      `setup: |` block with no script line.
      Each run that gets past its checks is one attempt in `<git dir>/dv-setup/` (the worktree's
      own git directory, which git doesn't track and `git worktree remove` deletes):
      `attempt-<n>.log` (the script's output and errors together) and `result.json`, the latest
      attempt's result (schema 1: ok, exitCode, signal, timedOut, times, paths, the script's
      sha256, and a note naming a failure that came before the script ran or what stopped it),
      replaced whole once the attempt ended. A lock in that directory, taken without waiting,
      has one holder at a time: a `run` for its attempt, a `start` from just after its create to
      its end, or a `resume` from just after it finds the worktree to its end. The
      setup inherits the lock's file, so the lock is held while this script or any setup process
      still has it open: a background child that an exited setup left running, or a setup still
      running after a SIGKILL to this script, keeps it held.

The first line of `run` starts with the outcome:
  SETUP: ok                      the script exited 0, or there was nothing to run
  SETUP: FAILED <why>            an attempt failed: a nonzero exit, a kill by a signal, a
                                 timeout, a runner it couldn't write or start (its result and log
                                 name the cause), `interrupted by <SIGTERM, SIGINT or SIGHUP>`
                                 to this script (during the wait it stops the setup's group
                                 first; one noted after the setup ended says `after the setup
                                 ended`), an unforeseen failure while the setup ran (it stops
                                 the group first while its leader still runs), a result it
                                 couldn't save; or this script
                                 failed in a way it didn't foresee,
                                 perhaps before an attempt began (the next lines say which
                                 files exist)
  SETUP: NOT RUN <why>           nothing ran and no attempt was saved: not a worktree's top level,
                                 an orca.yaml it can't read, a run already in progress or a
                                 process an earlier setup left running (the lock is held), a bad
                                 argument
The next lines say which files exist: `result:` and `log:` when they were written, or that no
log or result was written. After a FAILED attempt come the log's last 20 lines and, as `rerun
setup only:`, the command that runs the same setup again in the same worktree (the Director's
retry is `resume`, not this line). Exit codes: 0 ok, 1 FAILED, 2 NOT RUN.

Each timeout bounds one step, not the whole command. A `run`'s default timeout, 540 s, bounds
setup only. Before setup a `run` makes up to four git calls (three to find the worktree's top
level, git dir and main checkout, and `git ls-tree` when orca.yaml is missing), each with its own
60 s timeout, and stopping a setup that timed out takes up to 13 s more (3 s of grace, then up to
10 s to reap its leader). So a `run` whose setup uses all 540 s fits a 10-minute tool timeout only
when its git calls and the rest of the run take under 47 s; with slow git calls it can outlast it.
`start` and `resume` give setup at most 240 s (--timeout, 1 to 240), each orca call 30 s and each
git call 60 s. A start makes at most eight orca calls (create, up to three terminal lists, launch,
list, close, re-list) and a resume four, so setup, its stop, the orca calls and the 1 s pauses
between the first terminal lists take under 9 minutes together. The git calls are outside that
bound: up to eleven in a start (three for the main checkout, the worktree list before the create,
three for the new worktree, and the setup's four) and seven in a resume (three for the worktree,
and the setup's four). An orca call with no reply in
time counts as failed: a create with no reply is `PARTLY STARTED unknown` when git shows no
new worktree for the name, since Orca may still make it. On timeout the script stops the
setup's whole process group (it starts the setup in a new session of its own): SIGTERM to the
group, 3 s of grace, then SIGKILL to the group whether or not its leader has exited (the leader is
reaped only after that, so the group's id can't be reused in between). A group with nothing left to
signal (ESRCH, or EPERM as macOS answers for one left with only the unreaped leader) is skipped.
It stops the group the same way when SIGTERM, SIGINT or SIGHUP comes to this script during the
wait, and when it fails unforeseen while waiting and the leader still runs (an exception that
isn't an Exception, such as SystemExit, is then raised on, with no SETUP line and no result
saved). From just before the runner write until the handlers are put back right after the wait,
those signals are only noted, and any of them fails the attempt. The setup
inherits the lock's file, so a later run or resume finds the lock held while any setup process
still has it open, after a SIGKILL to this script too.

Stdlib only, Python 3.9+.
"""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import runpy
import shlex
import shutil
import signal
import subprocess
import sys
import time

DEFAULT_TIMEOUT = 540
STEP_SETUP_TIMEOUT = 240
ORCA_TIMEOUT = 30
FIRST_LIST_READS = 3
KILL_GRACE = 3
TAIL_LINES = 20
RESULT_DIR = "dv-setup"
AUTHORITY_FILE = "skills-start-authority.json"
SKILLS_ORIGINS = {
    "https://github.com/villavicencio/skills",
    "git@github.com:villavicencio/skills",
    "ssh://git@github.com/villavicencio/skills",
}
# Setup keeps only these of the caller's ORCA_* variables: an Orca terminal has them too (an `env`
# in a new Orca terminal on hal, Orca 1.4.277), and their values are this host's, not a session's.
# Every other ORCA_* variable names the calling session, chat, terminal, tab, pane, worktree or
# connection (ORCA_AGENT_SESSION_ID, ORCA_TERMINAL_HANDLE, ORCA_CHAT_SCRATCH_DIR, ORCA_PAIRING_CODE,
# ORCA_ENVIRONMENT, ORCA_WORKSPACE_ID, ...), so setup gets none of them.
KEPT_ORCA_ENV = ("ORCA_APP_VERSION", "ORCA_VERSION", "ORCA_CLI_BIN_DIR", "ORCA_CLI_COMMAND",
                 "ORCA_USER_DATA", "ORCA_USER_DATA_PATH", "ORCA_CLAUDE_PROFILE_POINTER")
# The calling Claude Code session's own variables, which no Orca terminal has.
DROPPED_ENV_PREFIXES = ("CLAUDE_CODE_",)
DROPPED_ENV_NAMES = ("CLAUDECODE", "CLAUDE_PID", "CLAUDE_EFFORT", "CLAUDE_AGENT_SDK_VERSION", "AI_AGENT")
# The signals that end this script while a setup runs: the setup's group is stopped first.
ENDING_SIGNALS = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)
POLL = 0.2
ORCA = "orca"

GATE_LINE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?Worktree setup:(.*)$")
GATE_ON = re.compile(r"^\s*plain process(?:$|[\s.,;:(])")
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
TICKET = re.compile(r"[A-Z][A-Z0-9]*-[0-9]+")
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}")

# Which attempt files exist, for the catch-all in main().
STATE = {"log": None, "result": None}
# How far a start or resume got, for the catch-all in main().
STAGE = {"stage": "checks", "path": None, "session": None}
# The first ending signal that came while a setup ran.
ENDING = {"sig": None}


class NotRun(Exception):
    pass


def out(*parts) -> None:
    print(*parts, flush=True)


# ---------------------------------------------------------------- gate

def gate_status(repo: str):
    """(on, line): line is the gate's first line."""
    values, reasons = [], []
    for name in ("AGENTS.md", "CLAUDE.md"):
        path = os.path.join(repo, name)
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except FileNotFoundError:
            continue
        except (OSError, UnicodeDecodeError) as e:
            reasons.append("%s can't be read: %s" % (name, e))
            continue
        for line in text.splitlines():
            m = GATE_LINE.match(line)
            if m:
                values.append((name, m.group(1)))
    if reasons:
        return False, "PLAIN SETUP: off (%s)" % "; ".join(reasons)
    if not values:
        return False, "PLAIN SETUP: off (no `Worktree setup:` line in AGENTS.md or CLAUDE.md)"
    other = [(n, v.strip()) for n, v in values if not GATE_ON.match(v)]
    if other:
        return False, ("PLAIN SETUP: off (a `Worktree setup:` line in %s says %r, not `plain process`)"
                       % (other[0][0], other[0][1][:80]))
    return True, "PLAIN SETUP: on (%s)" % ", ".join(sorted({n for n, _ in values}))


def gate(repo: str) -> int:
    on, line = gate_status(repo)
    out(line)
    return 0 if on else 1


# ---------------------------------------------------------------- orca.yaml

def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def is_blank_or_comment(line: str) -> bool:
    s = line.strip()
    return s == "" or s.startswith("#")


# A comment after a key needs a space before its `#`, as in YAML; `setup:` needs one before `|`.
SCRIPTS_KEY = re.compile(r"scripts:(?: +#.*| *)")
SETUP_KEY = re.compile(r"( +)setup: +(\|-?)(?: +#.*| *)")


def read_setup_script(text: str):
    """The script orca.yaml's `scripts.setup` holds, None when the file holds none, or NotRun.

    An allowlist. The only form it reads is, in this order: blank and comment lines; `scripts:`
    at column 0, once; blank and comment lines; one key under it, `setup: |` or `setup: |-`,
    indented with spaces; the script, every line of it indented further than that key, with
    blank lines; and blank and comment lines to the end of the file (a comment may follow each
    key, after a space). Its lines' indentation is spaces only, and no script line is indented
    less than its first. A file of blank and comment lines only holds no
    setup, and neither does a `setup: |` block with no script line: Orca runs nothing from
    either, so None. Every other file is NotRun, a file that has other keys, puts `scripts` or
    `setup` in any other form or place, or has anything else that isn't blank or a comment
    included: this script never guesses at what Orca would run."""
    lines = text.replace("\r\n", "\n").split("\n")
    for i, line in enumerate(lines):
        # Indentation is spaces only: a tab, or other whitespace, anywhere in a nonblank line's
        # leading whitespace is a form this script doesn't read (YAML allows a tab after a block
        # scalar's indentation, but reading that would be a guess).
        lead = line[:len(line) - len(line.lstrip())]
        if line.strip() and lead.strip(" "):
            raise NotRun("orca.yaml line %d is indented with %s, not spaces only" % (
                i + 1, "a tab" if "\t" in lead else "whitespace other than spaces"))
    n, i = len(lines), 0
    while i < n and is_blank_or_comment(lines[i]):
        i += 1
    if i == n:
        return None
    if not SCRIPTS_KEY.fullmatch(lines[i]):
        raise NotRun("orca.yaml line %d: this script reads only a file whose first line that isn't blank or "
                     "a comment is `scripts:` at column 0, and this line isn't" % (i + 1))
    i += 1
    while i < n and is_blank_or_comment(lines[i]):
        i += 1
    m = SETUP_KEY.fullmatch(lines[i]) if i < n else None
    if not m:
        raise NotRun("orca.yaml line %d: the one key this script reads under `scripts:` is `setup: |` or "
                     "`setup: |-`, indented with spaces, and this line isn't" % min(i + 1, n))
    key = len(m.group(1))
    i += 1
    # The block scalar: the lines after the key that are blank or indented past the key.
    body = []
    while i < n:
        line = lines[i]
        if line.strip() == "":
            body.append("")
        elif indent_of(line) <= key:
            break
        else:
            body.append(line)
        i += 1
    for j in range(i, n):
        if not is_blank_or_comment(lines[j]):
            raise NotRun("orca.yaml line %d: after scripts.setup's block this script reads only blank and "
                         "comment lines, and this line is neither" % (j + 1))
    nonblank = [line for line in body if line.strip()]
    if not nonblank:
        return None
    ind = indent_of(nonblank[0])
    lines_out = []
    for line in body:
        if line.strip() == "":
            lines_out.append("")
        elif indent_of(line) < ind:
            raise NotRun("orca.yaml: a line of scripts.setup is indented less than its first line")
        else:
            lines_out.append(line[ind:])
    while lines_out and lines_out[-1] == "":
        lines_out.pop()
    script = "\n".join(lines_out) + "\n"
    if script.lstrip().startswith("#!"):
        raise NotRun("scripts.setup starts with a `#!` line, which Orca's runner rewrites; this "
                     "script doesn't run that form")
    return script


# ---------------------------------------------------------------- run

def git(args, cwd):
    try:
        p = subprocess.run(["git", "-C", cwd] + args, capture_output=True, text=True, timeout=60,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise NotRun("git %s failed: %s" % (" ".join(args), e))
    if p.returncode != 0:
        raise NotRun("git %s failed: %s" % (" ".join(args), (p.stderr or p.stdout).strip()[:200]))
    return p.stdout.strip()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def tail(path: str, n: int = TAIL_LINES):
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as e:
        return ["(the log can't be read: %s)" % e]
    lines = data.decode("utf-8", "replace").splitlines()
    return lines[-n:]


def kept_in_setup(name: str) -> bool:
    if name.startswith("ORCA_"):
        return name in KEPT_ORCA_ENV
    return not (name.startswith(DROPPED_ENV_PREFIXES) or name in DROPPED_ENV_NAMES)


def setup_env(root: str, worktree: str) -> dict:
    env = {k: v for k, v in os.environ.items() if kept_in_setup(k)}
    name = os.path.basename(worktree.rstrip("/"))
    env.update({
        "ORCA_ROOT_PATH": root,
        "ORCA_WORKTREE_PATH": worktree,
        "ORCA_WORKSPACE_NAME": name,
        "CONDUCTOR_ROOT_PATH": root,
        "CONDUCTOR_WORKSPACE_PATH": worktree,
        "CONDUCTOR_WORKSPACE_NAME": name,
        "GHOSTX_ROOT_PATH": root,
    })
    return env


def write_json_atomic(path: str, data: dict) -> None:
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def stop_group(proc) -> None:
    """SIGTERM to the group, a grace, then SIGKILL to the group even if the leader exited.

    The leader is not reaped before the SIGKILL (no wait or poll on it), so its pid, which is
    the group's id, can't be reused by another process in between. A signal the group can't take
    is skipped: ESRCH (no such group) or, on macOS, EPERM for a group left with only the unreaped
    leader after SIGTERM."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass
        if sig == signal.SIGTERM:
            time.sleep(KILL_GRACE)
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


def note_ending_signal(sig, frame) -> None:
    if ENDING["sig"] is None:
        ENDING["sig"] = sig


def wait_setup(proc, timeout: int):
    """(the leader's return code, timed out, the ending signal or None).

    On a timeout, or an ending signal to this script, it stops the setup's group (stop_group)
    before it returns, so the lock is still held while it does."""
    deadline = time.monotonic() + timeout
    while True:
        left = deadline - time.monotonic()
        if ENDING["sig"] is not None or left <= 0:
            timed_out = ENDING["sig"] is None
            stop_group(proc)
            return proc.returncode, timed_out, ENDING["sig"]
        try:
            return proc.wait(timeout=min(POLL, left)), False, ENDING["sig"]
        except subprocess.TimeoutExpired:
            pass


def worktree_paths(worktree_arg: str):
    """(worktree, git dir, main checkout) for a checkout's top level, or NotRun."""
    if not os.path.isdir(worktree_arg):
        raise NotRun("no such directory: %s" % worktree_arg)
    worktree = os.path.realpath(worktree_arg)
    top = os.path.realpath(git(["rev-parse", "--show-toplevel"], worktree))
    if top != worktree:
        raise NotRun("%s is not a checkout's top level (that is %s)" % (worktree, top))
    git_dir = git(["rev-parse", "--absolute-git-dir"], worktree)
    common = git(["rev-parse", "--path-format=absolute", "--git-common-dir"], worktree)
    if os.path.basename(common.rstrip("/")) != ".git":
        raise NotRun("can't tell the main checkout: the git common directory %s is not a .git "
                     "directory" % common)
    return worktree, git_dir, os.path.realpath(os.path.dirname(common.rstrip("/")))


def take_lock(git_dir: str):
    """The worktree's lock, `<git dir>/dv-setup/lock`, taken without waiting, or NotRun.

    It has one holder at a time: a `run` for its attempt, a `start` from just after its create to
    its end, or a `resume` from just after it finds the worktree to its end, so each start's or
    resume's checks, setup, launch and shell close run with no other start, resume or run in that
    worktree between them. The setup inherits it (pass_fds), so it stays held while any setup
    process still has it open."""
    rdir = os.path.join(git_dir, RESULT_DIR)
    try:
        os.makedirs(rdir, exist_ok=True)
        lock = open(os.path.join(rdir, "lock"), "a")
    except OSError as e:
        raise NotRun("can't use %s: %s" % (rdir, e))
    try:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        raise NotRun("another setup run holds %s (a run, a start or a resume in that worktree), or a "
                     "process an earlier setup started still has it open" % os.path.join(rdir, "lock"))
    return lock


def run(worktree_arg: str, timeout: int, me: str, held=None) -> int:
    """One setup attempt. Prints the SETUP lines; returns 0 ok, 1 FAILED, 2 NOT RUN.

    held is the worktree's lock when the caller (start or resume) already holds it; otherwise
    the run takes it for its attempt."""
    STATE["log"] = STATE["result"] = None
    try:
        worktree, git_dir, root = worktree_paths(worktree_arg)
        yaml_path = os.path.join(worktree, "orca.yaml")
        try:
            with open(yaml_path, "rb") as fh:
                raw = fh.read()
        except FileNotFoundError:
            raw = None
        except OSError as e:
            raise NotRun("orca.yaml can't be read: %s" % e)
        if raw is None and git(["ls-tree", "--name-only", "HEAD", "--", "orca.yaml"], worktree).strip():
            # Nothing to run only when the checkout's HEAD has no orca.yaml either.
            raise NotRun("orca.yaml is in the worktree's HEAD but missing from the worktree")
        script = None
        if raw is not None:
            try:
                script = read_setup_script(raw.decode("utf-8"))
            except UnicodeDecodeError:
                raise NotRun("orca.yaml is not UTF-8")
        rdir = os.path.join(git_dir, RESULT_DIR)
        lock = held if held is not None else take_lock(git_dir)
        n = 1 + sum(1 for f in os.listdir(rdir) if re.fullmatch(r"attempt-\d+\.log", f))
        log_path = os.path.join(rdir, "attempt-%d.log" % n)
        try:
            log = open(log_path, "xb")
        except OSError as e:
            raise NotRun("can't create %s: %s" % (log_path, e))
    except NotRun as e:
        out("SETUP: NOT RUN %s" % e)
        out("nothing ran; no log or result was written for this run")
        return 2
    STATE["log"] = log_path

    runner = os.path.join(rdir, "setup-runner.sh")
    result_path = os.path.join(rdir, "result.json")
    result = {"schema": 1, "worktree": worktree, "root": root, "attempt": n,
              "orcaYaml": yaml_path if raw is not None else None,
              "scriptSha256": hashlib.sha256(script.encode()).hexdigest() if script else None,
              "runner": None, "log": log_path, "startedAt": now(), "finishedAt": None,
              "seconds": None, "timeoutSeconds": timeout, "exitCode": None, "signal": None,
              "timedOut": False, "ok": False, "note": None}
    t0 = time.monotonic()
    with log:
        if script is None:
            result.update(ok=True, exitCode=0,
                          note="nothing to run: no orca.yaml" if raw is None
                          else "nothing to run: orca.yaml holds no setup script")
            log.write(("%s\n" % result["note"]).encode())
        else:
            # From here until the handlers are put back, SIGTERM, SIGINT and SIGHUP only note the
            # signal: during the wait, wait_setup then stops the setup's group while the lock is
            # held, and any such signal fails the attempt, so no Manager is launched after it. The
            # setup inherits the lock's file (pass_fds), so the lock stays held while any setup
            # process still has it open, after this script ends too.
            ENDING["sig"] = None
            before = {s: signal.signal(s, note_ending_signal) for s in ENDING_SIGNALS}
            try:
                stage = "writing the runner %s" % runner
                try:
                    with open(runner, "w", encoding="utf-8") as fh:
                        fh.write("#!/usr/bin/env bash\nset -e\n" + script)
                    os.chmod(runner, 0o755)
                    result["runner"] = runner
                    stage = "starting bash"
                    proc = subprocess.Popen(["bash", runner], cwd=worktree, env=setup_env(root, worktree),
                                            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                            start_new_session=True, pass_fds=(lock.fileno(),))
                except Exception as e:  # recorded below as this attempt's failure
                    result["note"] = "%s failed: %s" % (stage, e)
                    try:
                        log.write(("%s\n" % result["note"]).encode())
                    except OSError:
                        pass
                else:
                    try:
                        rc, result["timedOut"], stopped_by = wait_setup(proc, timeout)
                    except BaseException as e:
                        # Never leave the setup running once this script stops waiting for it. Its
                        # leader isn't reaped yet when returncode is None, so its group id is still its own.
                        if proc.returncode is None:
                            stop_group(proc)
                        if not isinstance(e, Exception):
                            raise
                        rc, stopped_by = proc.returncode, None
                        result["note"] = ("this script failed unforeseen while the setup ran: %r; it stopped "
                                          "the setup's process group" % (e,))
                    if stopped_by is not None:
                        result["note"] = ("interrupted by %s: this script stopped the setup's process group "
                                          "before it ended" % signal.Signals(stopped_by).name)
                    if rc is not None and rc < 0:
                        result["signal"] = -rc
                    else:
                        result["exitCode"] = rc
                    result["ok"] = rc == 0 and not result["timedOut"] and result["note"] is None
            finally:
                noted = ENDING["sig"]
                for s, handler in before.items():
                    signal.signal(s, handler)
            if noted is not None and result["note"] is None:
                # It came after the setup ended, before the handlers were put back.
                result["note"] = "interrupted by %s after the setup ended" % signal.Signals(noted).name
                result["ok"] = False
    result["finishedAt"] = now()
    result["seconds"] = round(time.monotonic() - t0, 1)
    try:
        write_json_atomic(result_path, result)
        STATE["result"] = result_path
    except OSError as e:
        out("SETUP: FAILED the result can't be saved: %s" % e)
        out("no result was written; log: %s" % log_path)
        return 1
    if result["ok"]:
        out("SETUP: ok" + (" (%s)" % result["note"] if result["note"] else ""))
        out("result:", result_path)
        out("log:", log_path)
        return 0
    if result["note"]:
        why = result["note"]
    elif result["timedOut"]:
        why = "timed out after %d s" % timeout
    elif result["signal"] is not None:
        why = "killed by signal %d" % result["signal"]
    else:
        why = "exit %s" % result["exitCode"]
    out("SETUP: FAILED %s" % why)
    out("result:", result_path)
    out("log:", log_path)
    out("last lines of the log:")
    for line in tail(log_path):
        out("  " + line)
    out("rerun setup only: python3 -I %s run --worktree %s" % (shlex.quote(me), shlex.quote(worktree)))
    return 1


# ---------------------------------------------------------------- start and resume

def orca_cli() -> str:
    return os.environ.get("ORCA_CLI_COMMAND") or ORCA


def orca_json(args, claim=None, phase=None):
    """(result, None, reply, False) on an ok reply; otherwise (None, why, reply or None, timed out)."""
    cmd = [orca_cli()] + args + ["--json"]
    name = "%s %s" % (orca_cli(), " ".join(args[:2]))
    try:
        if claim is None:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=ORCA_TIMEOUT,
                               stdin=subprocess.DEVNULL)
        else:
            p = claim.mutate(phase, cmd + ["--environment", "local"], ORCA_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, "%s got no reply within %d s" % (name, ORCA_TIMEOUT), None, True
    except Exception as e:
        return None, "%s: %s" % (name, e), None, False
    try:
        d = json.loads(p.stdout)
    except Exception:
        return None, "%s exited %d with no JSON: %s" % (
            name, p.returncode, (p.stderr or p.stdout).strip()[:300]), None, False
    if p.returncode != 0 or not isinstance(d, dict) or d.get("ok") is not True \
            or not isinstance(d.get("result"), dict):
        err = d.get("error", d) if isinstance(d, dict) else d
        return None, "%s failed (exit %d): %s" % (name, p.returncode, json.dumps(err)[:400]), d, False
    if claim is not None:
        saved = claim.receipt(phase)
        if saved is None:
            return None, "Orca mutation did not save an exact receipt for this runtime", d, False
        return saved, None, d, False
    return d["result"], None, d, False


def find_key(obj, key):
    """The first string value under `key` anywhere in obj, or None."""
    if isinstance(obj, dict):
        v = obj.get(key)
        if isinstance(v, str) and v:
            return v
        for x in obj.values():
            r = find_key(x, key)
            if r:
                return r
    elif isinstance(obj, list):
        for x in obj:
            r = find_key(x, key)
            if r:
                return r
    return None


def terminals(res):
    """The rows of a terminal list, or None unless the list says it is whole.

    The same test as `terminals()` in dv:director-mode's SKILL.md ("Release a supervised Manager
    chat"): every row a dict with a non-empty string handle, `truncated` false, `totalCount` the
    number of rows, and `hostScope` a dict whose `omittedHostIds` is []."""
    rows, hs = res.get("terminals"), res.get("hostScope")
    ok = (isinstance(rows, list)
          and all(isinstance(t, dict) and isinstance(t.get("handle"), str) and t["handle"] for t in rows)
          and res.get("truncated") is False and res.get("totalCount") == len(rows)
          and isinstance(hs, dict) and hs.get("omittedHostIds") == [])
    return rows if ok else None


def read_terminals(path, label=None):
    """(rows, None) for a whole list of the worktree's terminals, or (None, why it can't be read).

    With a label, prints the list as Orca gave it (handles, worktreePaths and the whole-list
    fields) on a line of its own, for the receipt."""
    res, err, _, _ = orca_json(["terminal", "list", "--worktree", "path:" + path])
    if label:
        out("%s: %s" % (label, err or json.dumps({
            "terminals": [{k: t.get(k) for k in ("handle", "worktreePath")} if isinstance(t, dict) else t
                          for t in (res.get("terminals") if isinstance(res.get("terminals"), list) else [])],
            "truncated": res.get("truncated"), "totalCount": res.get("totalCount"),
            "hostScope": res.get("hostScope")})))
    if err:
        return None, "the terminal list can't be read: %s" % err
    rows = terminals(res)
    if rows is None:
        return None, "the terminal list can't be read: it doesn't say it is whole (%s)" % json.dumps(
            {k: res.get(k) for k in ("truncated", "totalCount", "hostScope")})[:200]
    return rows, None


def same_path(value, path: str) -> bool:
    return isinstance(value, str) and bool(value) and \
        os.path.realpath(value.rstrip("/") or "/") == os.path.realpath(path)


def handles(rows):
    return [t["handle"] for t in rows]


def record_shell(path):
    """Right after the create, before setup: (the default shell's handle, None) or (None, why).

    A whole list must show exactly one terminal, whose worktreePath is the new worktree. A whole
    list that is still empty is read again, up to FIRST_LIST_READS reads 1 s apart, since Orca may
    not have listed the shell yet."""
    rows = []
    for i in range(FIRST_LIST_READS):
        rows, why = read_terminals(path, "terminal list right after the create")
        if rows is None:
            return None, "right after the create, " + why
        if rows or i + 1 == FIRST_LIST_READS:
            break
        time.sleep(1)
    if len(rows) != 1:
        return None, "right after the create, the terminal list shows %d terminals, not one: %s" % (
            len(rows), handles(rows))
    if not same_path(rows[0].get("worktreePath"), path):
        return None, "right after the create, the one terminal's worktreePath is %r, not %s" % (
            rows[0].get("worktreePath"), path)
    return rows[0]["handle"], None


def close_default_shell(path, handle, why_none, run_ids=None):
    """Director decision Q4. The SHELL line's text; never raises.

    run_ids names every identifier this run created or received (the create's worktree id and
    instance id; the launch's session id, handle, tab and operation id): if the recorded handle
    or the shell's listed tabId is any of them, the close could end what this run started, so the
    shell is left open."""
    sent = False
    try:
        if not handle:
            return "left open: " + why_none
        rows, why = read_terminals(path, "terminal list after the launch")
        if rows is None:
            return "left open: after the launch, " + why
        if handles(rows) != [handle]:
            return "left open: after the launch, the terminal list shows %s, not %s alone" % (handles(rows), handle)
        if not same_path(rows[0].get("worktreePath"), path):
            return "left open: after the launch, %s's worktreePath is %r, not %s" % (
                handle, rows[0].get("worktreePath"), path)
        tab = rows[0].get("tabId")
        targets = [("handle", handle)] + ([("tab", tab)] if isinstance(tab, str) and tab else [])
        for name, value in (run_ids or {}).items():
            for what, mine in targets:
                if isinstance(value, str) and value == mine:
                    return ("left open: the shell's %s %s is also the %s, so closing it could end what "
                            "this run started" % (what, mine, name))
        sent = True
        res, err, _, _ = orca_json(["terminal", "close", "--terminal", handle])
        out("close reply: %s" % (err or json.dumps(res)))
        if err:
            return "close not confirmed: the close of %s failed: %s; the shell may still be open" % (handle, err)
        close = res.get("close") if isinstance(res.get("close"), dict) else {}
        if close.get("handle") != handle or close.get("ptyKilled") is not True:
            return "close not confirmed: the close reply gives handle %r, ptyKilled %r, for %s" % (
                close.get("handle"), close.get("ptyKilled"), handle)
        rows, why = read_terminals(path, "re-list after the close")
        if rows is None:
            return "close not confirmed: ptyKilled true for %s, but after the close %s" % (handle, why)
        if handle in handles(rows):
            return "close not confirmed: ptyKilled true, but the re-list still shows %s" % handle
        if rows:
            return "close not confirmed: ptyKilled true for %s, but the re-list shows %s" % (handle, handles(rows))
        return ("closed %s: Orca opened it with the worktree and this run closed it (ptyKilled true; the "
                "re-list shows no terminal in the worktree)" % handle)
    except Exception as e:
        if not sent:
            return "left open: this script failed unforeseen in the shell step, before the close: %r" % (e,)
        return "close not confirmed: this script failed unforeseen in the shell step, after the close was sent: %r" % (e,)


def check_inputs(a, need_name: bool):
    """The prompt's text, or NotRun naming the check."""
    if need_name and not NAME.fullmatch(a.name or ""):
        raise NotRun("name: %r is not lowercase letters, digits and hyphens" % a.name)
    if not TICKET.fullmatch(a.ticket or ""):
        raise NotRun("ticket: %r is not one ticket id such as VIL-123" % a.ticket)
    if bool(a.model) != bool(a.effort):
        raise NotRun("model: --model and --effort go together")
    for flag, v in (("model", a.model), ("effort", a.effort)):
        if v and not WORD.fullmatch(v):
            raise NotRun("%s: %r is not one word of letters, digits and ._:-" % (flag, v))
    if not 1 <= a.timeout <= STEP_SETUP_TIMEOUT:
        raise NotRun("timeout: --timeout must be from 1 to %d" % STEP_SETUP_TIMEOUT)
    try:
        with open(a.prompt_file, "rb") as fh:
            raw = fh.read()
    except OSError as e:
        raise NotRun("prompt: the prompt file can't be read: %s" % e)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise NotRun("prompt: the prompt file is not UTF-8")
    if "\0" in text or not text.strip():
        raise NotRun("prompt: the prompt file is empty or holds a NUL")
    prompt = text.rstrip("\n")
    claim = getattr(a, "claim", None)
    if claim is not None and hashlib.sha256(prompt.encode()).hexdigest() != claim.record["promptSha256"]:
        raise NotRun("the prompt changed since this ticket was claimed")
    cli = orca_cli()
    if not (os.path.sep in cli and os.access(cli, os.X_OK)) and not shutil.which(cli):
        raise NotRun("orca: the Orca CLI %r can't be found" % cli)
    return prompt


def check_gate(main: str):
    on, line = gate_status(main)
    if not on:
        raise NotRun("gate: %s" % line)
    return line


def authority(main_path):
    if git(["remote", "get-url", "origin"], main_path).rstrip("/").removesuffix(".git") not in SKILLS_ORIGINS:
        raise NotRun("claimed starts are limited to villavicencio/skills")
    common = os.path.join(main_path, ".git")
    with open(os.path.join(common, AUTHORITY_FILE), encoding="utf-8") as stream:
        info = os.fstat(stream.fileno())
        config = json.load(stream)
    if info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise NotRun("the authority configuration needs to be owned by this user and writable only by its owner")
    if (not isinstance(config, dict) or type(config.get("schema")) is not int
            or config["schema"] != 1 or config.get("checkout") != main_path):
        raise NotRun("the authority configuration does not name this canonical checkout")
    os.environ.pop("ORCA_PAIRING_CODE", None)
    os.environ["ORCA_ENVIRONMENT"] = "local"
    _, err, reply, _ = orca_json(["status", "--environment", "local"])
    runtime = reply.get("_meta", {}).get("runtimeId") if not err else None
    res, err, _, _ = orca_json(["worktree", "show", "--worktree", "path:" + main_path])
    wt = (res or {}).get("worktree") or {}
    repo_id = wt.get("repoId") if not err and same_path(wt.get("path"), main_path) else None
    if not runtime or not repo_id or (runtime, repo_id) != (config.get("runtimeId"), config.get("repoId")):
        raise NotRun("the local Orca runtime and canonical project do not match the configured authority")
    return {"checkout": main_path, "runtimeId": runtime, "repoId": repo_id}


def former_source_unavailable(first, a, recorded):
    if a.head_message:
        chat = recorded["approval"].split("/")[1]
        if first == f"NOT VERIFIED mail: {a.head_message} is not in this session's mailbox":
            return True
        if re.fullmatch(rf"NOT VERIFIED record: search found no transcript for chat {chat} after [0-9]+ tries", first):
            return True
        source = r"(?:mail: orca orchestration inbox|record: orca search)"
    else:
        if re.fullmatch(rf"UNREADABLE item: item {a.owner_item} has more than [0-9]+ pages of events", first):
            return True
        source = r"item: orca bot item show"
    if re.fullmatch(rf"UNREADABLE {source} gave no answer in [0-9]+ s", first):
        return True
    failure = re.fullmatch(rf"UNREADABLE {source} failed \(exit [0-9]+\): (.+)", first)
    if failure:
        try:
            error = json.loads(failure[1])
        except ValueError:
            return False
        return isinstance(error, dict) and error.get("code") in ("runtime_unavailable", "not_found")
    return False


def verify_start_approval(a, me, main_path, *, recorded=None):
    if a.head_message and not (a.owner_item or a.owner_answer):
        helper = "head_request_check.py"
        flags = ["--message", a.head_message]
        key = r"(VIL-[0-9]+/[a-f0-9-]{36}/R[1-9][0-9]*)"
    elif a.owner_item and a.owner_answer and not a.head_message:
        helper = "owner_start_check.py"
        flags = ["--item", a.owner_item, "--answer", a.owner_answer]
        key = r"([0-9]+/e[0-9]+)"
    else:
        raise NotRun("supply one Head message or one owner item and answer")
    proc = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(me), helper),
                           *flags, "--check-only"], cwd=main_path, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=570)
    first = proc.stdout.splitlines()[0] if proc.stdout.splitlines() else ""
    if recorded is not None and proc.returncode == 1 and former_source_unavailable(first, a, recorded):
        return recorded, None
    verified = re.fullmatch(r"CHECK ONLY (VIL-[0-9]+) " + key +
                            r": verified, nothing claimed; start nothing on this line", first)
    if proc.returncode or not verified or verified[1] != a.ticket:
        raise NotRun("existing authority verifier did not verify this ticket")
    approval = verified[2]
    if a.head_message:
        _, chat, number = approval.split("/")
        legacy = os.path.join(main_path, ".git", "head-requests", f"{a.ticket}--{chat}--{number}.json")
        return {"kind": "head", "approval": approval, "message": a.head_message}, legacy
    item, answer = approval.split("/")
    legacy = os.path.join(main_path, ".git", "owner-starts", f"item-{item}--{answer}.json")
    return {"kind": "owner", "approval": approval}, legacy


def worktree_identity(wt):
    return {key: wt.get(key) for key in ("id", "path", "instanceId", "repoId")}


def reconcile_create(claim, receipt, main_path):
    wt = (receipt or {}).get("worktree") or {}
    ident = worktree_identity(wt)
    path = ident["path"]
    rec = claim.record
    if (not all(isinstance(v, str) and v for v in ident.values())
            or ident["repoId"] != rec["destination"]["repoId"]
            or os.path.realpath(path) in rec["before"] or not named(path, rec["name"])):
        raise NotRun("no exact new worktree in the original create receipt")
    if worktree_paths(path)[2] != main_path:
        raise NotRun("the created worktree is outside the authority checkout")
    res, err, reply, _ = orca_json(["worktree", "show", "--worktree", "path:" + path])
    current = (res or {}).get("worktree") or {}
    if (err or not isinstance(current, dict) or worktree_identity(current) != ident
            or reply.get("_meta", {}).get("runtimeId") != rec["destination"]["runtimeId"]
            or current.get("linkedLinearIssue") != rec["ticket"]):
        raise NotRun("the original worktree identity and ticket could not be reconciled")
    claim.save(phase="created", worktree=ident)


def worktree_agents(path, runtime=None):
    res3, err, reply, _ = orca_json(["agent", "list", "--worktree", "path:" + path])
    if err:
        raise NotRun("agents: %s" % err)
    if runtime is not None and reply.get("_meta", {}).get("runtimeId") != runtime:
        raise NotRun("the agent list came from a different runtime")
    # `agents()` in SKILL.md (every row names its session), and the list says it is whole:
    # `truncated` false and no omitted host, so an empty list means no agent there.
    agents, hs = res3.get("agents"), res3.get("hostScope")
    if not (isinstance(agents, list) and all(
            isinstance(x, dict) and isinstance(x.get("orcaSessionId"), str) and x["orcaSessionId"]
            for x in agents) and res3.get("truncated") is False
            and isinstance(hs, dict) and hs.get("omittedHostIds") == []):
        raise NotRun("agents: the agent list can't be read: %s" % json.dumps(
            {k: res3.get(k) for k in ("agents", "truncated", "hostScope")})[:200])
    return agents


def reconcile_launch(claim, receipt):
    receipt = receipt or {}
    outcome = receipt.get("outcome") or {}
    if not isinstance(outcome, dict):
        raise NotRun("no exact structured launch in the original Orca receipt")
    sid = outcome.get("sessionId")
    wt = claim.record["worktree"]
    runtime = claim.record["destination"]["runtimeId"]
    operation = receipt.get("operationId")
    if (not isinstance(sid, str) or not sid or outcome.get("kind") != "structured"
            or ("worktreeId" in receipt and receipt["worktreeId"] != wt["id"])):
        raise NotRun("no exact structured launch in the original Orca receipt")
    if not isinstance(operation, str) or not WORD.fullmatch(operation):
        raise NotRun("the original receipt has no exact operation ID")
    record = claim.record
    if record["phase"] == "started":
        if record.get("session") != sid or record.get("operationId") != operation:
            raise NotRun("the original receipt disagrees with the recorded launch")
    elif "session" in record or "operationId" in record:
        raise NotRun("the unresolved record already names an ambiguous launch")
    ids = (sid, "orca_session_id:" + sid)
    current, err, reply, _ = orca_json(["worktree", "show", "--worktree", "path:" + wt["path"]])
    row = (current or {}).get("worktree") or {}
    if err or not isinstance(row, dict) or worktree_identity(row) != wt:
        raise NotRun("the claimed worktree identity could not be read back")
    if (reply.get("_meta", {}).get("runtimeId") != runtime
            or row.get("linkedLinearIssue") != claim.record["ticket"]):
        raise NotRun("the claimed worktree no longer matches its runtime and ticket")
    if "worktreeId" not in receipt:
        matches = sum(agent["orcaSessionId"] in ids for agent in worktree_agents(wt["path"], runtime))
        if not matches:
            raise NotRun("the original Orca chat was not found in the claimed worktree")
        if matches != 1:
            raise NotRun("the original Orca chat is ambiguous in the claimed worktree")
    res, err, reply, _ = orca_json(["agent", "show", "orca_session_id:" + sid])
    if (err or (res or {}).get("orcaSessionId") not in ids
            or res.get("kind") != "chat" or reply.get("_meta", {}).get("runtimeId") != runtime):
        raise NotRun("the original Orca chat could not be reconciled")
    if claim.record["phase"] != "started":
        claim.save(phase="started", session=sid, operationId=operation,
                   shellStatus="close not confirmed; check the default shell")


def check_claimed_start_mode():
    # Apply the skill's 2a capability probe before any new ordinary creation or launch.
    try:
        probe = subprocess.run([orca_cli(), "orchestration", "worker-start", "--help"],
                               capture_output=True, text=True, timeout=ORCA_TIMEOUT,
                               stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return  # The skill's existing capability probe falls back to ordinary 2b.
    help_text = probe.stdout + probe.stderr
    if (probe.returncode == 0 and os.environ.get("ORCA_AGENT_SESSION_ID")
            and "--keep-open" in help_text and "--surface chat|terminal" in help_text):
        raise NotRun("supervised step 2a is outside the ordinary claimed start route")


def require_binding(record, binding):
    if record is not None and (not isinstance(record, dict)
                               or any(k not in record or record[k] != v for k, v in binding.items())):
        raise NotRun("this ticket already has a claim with a different binding or unreadable record")


def reconcile_existing_start(a, me, main_path, claim, binding):
    rec = claim.record
    if not isinstance(rec, dict):
        raise NotRun("the original claim is unreadable")
    recorded = rec.get("authority")
    if a.head_message and not (a.owner_item or a.owner_answer):
        matches = (isinstance(recorded, dict) and set(recorded) == {"kind", "approval", "message"}
                   and recorded["kind"] == "head" and recorded["message"] == a.head_message
                   and re.fullmatch(r"msg_[0-9a-f]{12}", a.head_message)
                   and isinstance(recorded["approval"], str)
                   and re.fullmatch(re.escape(a.ticket) +
                                    r"/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}/R[1-9][0-9]*",
                                    recorded["approval"]))
    else:
        matches = (not a.head_message and a.owner_item and a.owner_answer
                   and re.fullmatch(r"[1-9][0-9]{0,8}", a.owner_item)
                   and re.fullmatch(r"e[0-9]{1,12}", a.owner_answer)
                   and recorded == {"kind": "owner", "approval": f"{a.owner_item}/{a.owner_answer}"})
    if not matches:
        raise NotRun("this ticket already has a claim with a different binding or malformed approval")
    require_binding(rec, {**binding, "authority": recorded})
    if type(rec["schema"]) is not int or not isinstance(rec.get("claimedAt"), str):
        raise NotRun("the claim has no recorded approval time or valid schema")
    if dt.datetime.fromisoformat(rec["claimedAt"]).tzinfo is None:
        raise NotRun("the claim has no recorded approval time")
    if rec.get("phase") == "reserved":
        raise NotRun("the reservation has no launch attempt to reconcile")
    if rec.get("phase") == "created":
        raise NotRun("the claimed checkout has no launch attempt to reconcile")
    if rec.get("phase") not in ("launching", "started"):
        raise NotRun("the original launch phase is unresolved")
    wt = rec.get("worktree")
    if (not isinstance(wt, dict) or set(wt) != {"id", "path", "instanceId", "repoId"}
            or not all(isinstance(v, str) and v for v in wt.values())
            or wt["repoId"] != binding["destination"]["repoId"]
            or wt["path"] == main_path or not named(wt["path"], a.name)
            or worktree_paths(wt["path"])[2] != main_path):
        raise NotRun("the recorded worktree does not match the authority checkout")
    creation = (claim.receipt("creating") or {}).get("worktree")
    if not isinstance(creation, dict) or worktree_identity(creation) != wt:
        raise NotRun("the original create receipt does not match the claimed worktree")
    receipt = claim.receipt("launching")
    if receipt is None:
        raise NotRun("the original launch receipt is missing, unreadable or rejected")
    checked, _ = verify_start_approval(a, me, main_path, recorded=recorded)
    if checked != recorded:
        raise NotRun("the live approval differs from the recorded approval")
    reconcile_launch(claim, receipt)
    return report_started_claim(claim.record)


def report_started_claim(rec):
    out(f"CLAIM: original Orca launch {rec['operationId']}, chat {rec['session']}; nothing dispatched")
    out("SHELL: " + rec.get("shellStatus", "close not confirmed; check the default shell"))
    out(f"START: started worktree {rec['worktree']['path']}, chat {rec['session']}")
    return 0


def claimed_start(a, me):
    try:
        prompt = check_inputs(a, need_name=True)
        main_path, _, root = worktree_paths(a.repo)
        if main_path != root:
            raise NotRun("the authority destination must be its main checkout")
        check_gate(main_path)
        destination = authority(main_path)
        binding = {"schema": 1, "ticket": a.ticket, "destination": destination,
                   "name": a.name, "model": a.model, "effort": a.effort, "timeout": a.timeout,
                   "promptSha256": hashlib.sha256(prompt.encode()).hexdigest()}
        if not a.reconcile_only:
            approval, legacy = verify_start_approval(a, me, main_path)
            binding["authority"] = approval
        StartClaim = runpy.run_path(os.path.join(os.path.dirname(me), "start_claim.py"))["StartClaim"]
        try:
            claim = StartClaim(os.path.join(main_path, ".git", "skills-start-claims"), a.ticket,
                               existing_only=a.reconcile_only)
        except BlockingIOError:
            out("START: HELD ticket claim is busy; nothing dispatched by this call")
            return 2
        with claim:
            if a.reconcile_only:
                return reconcile_existing_start(a, me, main_path, claim, binding)
            rec = claim.record
            require_binding(rec, binding)
            phase = rec.get("phase") if rec else "reserved"
            if phase == "reserved":
                check_claimed_start_mode()
                if os.path.lexists(legacy):
                    raise NotRun("this authority was already consumed by a legacy start")
                res, err, _, _ = orca_json(["worktree", "list", "--repo", "id:" + destination["repoId"]])
                res = res or {}
                rows = res.get("worktrees")
                if (err or not isinstance(rows, list) or res.get("truncated") is not False
                        or res.get("totalCount") != len(rows)
                        or (res.get("hostScope") or {}).get("omittedHostIds") != []
                        or any(not isinstance(row, dict) or row.get("repoId") != destination["repoId"]
                               for row in rows)):
                    raise NotRun("the authority's worktree list is incomplete")
                if any(str(row.get("linkedLinearIssue") or "").upper() == a.ticket for row in rows):
                    raise NotRun("the ticket already has an Orca worktree")
                if rec is None:
                    claim.save(**binding, phase="reserved", claimedAt=dt.datetime.now(dt.timezone.utc).isoformat())
            a.claim = claim
            a.retry_launch = None
            if phase == "reserved":
                return start(a, me)
            if phase == "creating":
                reconcile_create(claim, claim.receipt("creating"), main_path)
                phase = "created"
            if phase == "created":
                # This journal has no launch attempt. Existing resume checks the exact worktree,
                # locks setup and requires an empty complete agent list before launching.
                check_claimed_start_mode()
                a.worktree = claim.record["worktree"]["path"]
                return resume(a, me)
            if phase in ("launching", "started"):
                reconcile_launch(claim, claim.receipt("launching"))
                return report_started_claim(claim.record)
            raise NotRun("the claim has an unknown phase")
    except (NotRun, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        out(f"START: HELD {exc}; no fresh dispatch authorized by this result")
        return 2


def resume_command(a, me, path, retry_launch=None):
    if getattr(a, "claim", None) is not None:
        cmd = ["python3", "-I", me, "claimed-start", "--repo", a.repo, "--name", a.name,
               "--ticket", a.ticket, "--prompt-file", a.prompt_file, "--timeout", str(a.timeout)]
        if a.head_message:
            cmd += ["--head-message", a.head_message]
        else:
            cmd += ["--owner-item", a.owner_item, "--owner-answer", a.owner_answer]
        if a.model:
            cmd += ["--model", a.model, "--effort", a.effort]
        return shlex.join(cmd)
    # The skill rebuilds PF with the prompt in the shell call that runs this retry.
    cmd = ["python3", "-I", me, "resume", "--worktree", path, "--ticket", a.ticket,
           "--prompt-file", "$PF"]
    if a.model:
        cmd += ["--model", a.model, "--effort", a.effort]
    if retry_launch:
        cmd += ["--retry-launch", retry_launch]
    return " ".join('"$PF"' if x == "$PF" else shlex.quote(x) for x in cmd)


def launch_and_shell(a, path, prompt, me, shell_handle, shell_why, created=None):
    args = ["agent", "launch", "--agent", "claude", "--worktree", "path:" + path,
            "--surface", "chat", "--prompt", prompt]
    if a.model:
        args += ["--model", a.model, "--effort", a.effort]
    if getattr(a, "retry_launch", None):
        args += ["--retry-launch", a.retry_launch]
    STAGE["stage"] = "launch"
    claim = getattr(a, "claim", None)
    res, err, reply, _ = orca_json(args, claim, "launching") if claim else orca_json(args)
    if claim is not None:
        if err is None:
            try:
                reconcile_launch(claim, res)
            except NotRun as exc:
                err = str(exc)
        if err:
            out("CLAIM: launch unresolved; reconcile using " + resume_command(a, me, path) + " --reconcile-only")
            out("LAUNCH: unresolved: " + err)
            out("SHELL: left open: close not attempted")
            out("START: PARTLY STARTED worktree %s, session unknown: the launch is unresolved" % path)
            return 1
    if err:
        out("LAUNCH: FAILED %s" % err)
        op = find_key(reply, "operationId")
        if claim is None and op and WORD.fullmatch(op):
            out("relaunch after a lost reply: " + resume_command(a, me, path, op))
        out("SHELL: left open: no launch")
        out("START: PARTLY STARTED worktree %s, session unknown: the launch failed" % path)
        return 1
    outcome = res.get("outcome")
    if not isinstance(outcome, dict) or not isinstance(outcome.get("kind"), str) or not outcome.get("kind"):
        out("LAUNCH: the reply names no outcome kind: %s" % json.dumps(res)[:300])
        out("SHELL: left open: no structured launch")
        out("START: PARTLY STARTED worktree %s, session unknown: the launch reply has no outcome" % path)
        return 1
    kind, sid = outcome["kind"], outcome.get("sessionId")
    receipt = res.get("receipt") if isinstance(res.get("receipt"), dict) else {}
    out("LAUNCH: kind %s, session %s, handle %s, tab %s" % (kind, sid, outcome.get("handle"), outcome.get("tabId")))
    out("receipt: %s" % receipt.get("detail"))
    if kind != "structured":
        out("SHELL: left open: the launch is %r, not a structured chat" % kind)
        out("START: started worktree %s, not a chat (%s): %s" % (path, kind, receipt.get("detail")))
        return 0
    if not isinstance(sid, str) or not sid:
        out("SHELL: left open: the structured launch names no session")
        out("START: PARTLY STARTED worktree %s, session unknown: the structured launch reply names no session" % path)
        return 1
    STAGE.update(stage="launched", session=sid)
    run_ids = dict(created or {})
    run_ids.update({"launch's session id": sid, "launch's handle": outcome.get("handle"),
                    "launch's tab": outcome.get("tabId"), "launch's operation id": find_key(res, "operationId")})
    shell_status = close_default_shell(path, shell_handle, shell_why, run_ids)
    if claim is not None:
        claim.save(shellStatus=shell_status)
    out("SHELL: " + shell_status)
    out("START: started worktree %s, chat %s" % (path, sid))
    return 0


def setup_step(a, path, me, lock):
    """Runs setup under the lock the caller holds; on a failure prints the recovery and the last
    line and returns 1, else None."""
    code = run(path, a.timeout, me, lock)
    if code == 0:
        return None
    out("retry once the cause is fixed: " + resume_command(a, me, path))
    out("SHELL: left open: setup did not pass")
    out("START: PARTLY STARTED worktree %s, no session: setup did not pass" % path)
    return 1


def worktree_snapshot(main_path: str) -> set:
    """The real paths `git worktree list --porcelain` gives for the main checkout, or NotRun
    unless its output is the expected form: its first line `worktree <the main checkout>`."""
    text = git(["worktree", "list", "--porcelain"], main_path)
    lines = text.splitlines()
    if not lines or lines[0] != "worktree " + main_path:
        raise NotRun("git worktree list --porcelain doesn't start with `worktree %s`" % main_path)
    return {os.path.realpath(line[9:]) for line in lines if line.startswith("worktree ")}


def named(path: str, name: str) -> bool:
    base = os.path.basename(path.rstrip("/"))
    return base == name or bool(re.fullmatch(re.escape(name) + r"-[0-9]+", base))


def start(a, me) -> int:
    try:
        prompt = check_inputs(a, need_name=True)
        if not os.path.isdir(a.repo):
            raise NotRun("repo: no such directory: %s" % a.repo)
        try:
            main_path, _, root = worktree_paths(a.repo)
        except NotRun as e:
            raise NotRun("repo: %s" % e)
        if main_path != root:
            raise NotRun("repo: %s is a linked worktree, not the main checkout %s" % (main_path, root))
        if getattr(a, "claim", None) is None and os.path.lexists(os.path.join(main_path, ".git", AUTHORITY_FILE)):
            raise NotRun("this checkout requires claimed-start")
        out(check_gate(main_path))
        # The worktrees there before the create, so a failed create reports only what it left.
        try:
            before = worktree_snapshot(main_path)
        except NotRun as e:
            raise NotRun("snapshot: the worktree list before the create can't be read: %s" % e)
    except NotRun as e:
        out("START: NOT STARTED %s; nothing was created" % e)
        return 2
    STAGE["stage"] = "create"
    claim = getattr(a, "claim", None)
    if claim is not None:
        claim.save(before=sorted(before))
    args = ["worktree", "create", "--repo", "path:" + main_path, "--name", a.name,
            "--linear-issue", a.ticket, "--setup", "skip"]
    res, err, reply, timed_out = orca_json(args, claim, "creating") if claim else orca_json(args)
    if err:
        out("CREATE: FAILED %s" % err)
        if claim is not None:
            out("SHELL: left open: " + NO_SHELL_CLOSED)
            out("START: PARTLY STARTED unknown: the durable ticket claim is held for reconciliation")
            return 1
        try:
            left = sorted(p for p in worktree_snapshot(main_path) - before if named(p, a.name))
        except NotRun as e:
            out("SHELL: left open: %s" % NO_SHELL_CLOSED)
            out("START: PARTLY STARTED unknown: the create failed and the worktree list after it can't be "
                "read (%s)" % e)
            return 1
        if left:
            out("SHELL: left open: %s" % NO_SHELL_CLOSED)
            out("START: PARTLY STARTED worktree %s, session unknown: the create failed" % ", ".join(left))
            return 1
        if timed_out or reply is None:
            # No reply it can read (none in time, no JSON, or a CLI that couldn't run): Orca may
            # still be making the worktree, so this is not "nothing was created".
            out("SHELL: left open: %s" % NO_SHELL_CLOSED)
            out("START: PARTLY STARTED unknown: the create got no reply it can read, and git worktree list "
                "shows no new worktree named %s yet; Orca may still make it, so check it again before "
                "starting anything" % a.name)
            return 1
        out("START: NOT STARTED create: the create failed and git worktree list shows no new worktree named %s "
            "since the list before it; nothing was created" % a.name)
        return 2
    wt = res.get("worktree") if isinstance(res.get("worktree"), dict) else {}
    path = wt.get("path")
    if not isinstance(path, str) or not os.path.isdir(path):
        out("CREATE: the reply names no worktree path that exists: %r" % path)
        out("SHELL: left open: %s" % NO_SHELL_CLOSED)
        out("START: PARTLY STARTED unknown: check git worktree list for %s" % a.name)
        return 1
    # The path must be a new worktree, under the name asked for: never one that was there before.
    if os.path.realpath(path) in before or not named(path, a.name):
        why = ("was already a worktree before the create" if os.path.realpath(path) in before
               else "is not a worktree named %s" % a.name)
        out("CREATE: the reply names %s, which %s; this run touches nothing there" % (path, why))
        out("SHELL: left open: %s" % NO_SHELL_CLOSED)
        out("START: PARTLY STARTED unknown: the create reply names %s, which %s; check git worktree list "
            "for %s" % (path, why, a.name))
        return 1
    if claim is not None:
        try:
            reconcile_create(claim, res, main_path)
        except NotRun as exc:
            out("SHELL: left open: " + NO_SHELL_CLOSED)
            out(f"START: PARTLY STARTED unknown: {exc}; the durable ticket claim is held")
            return 1
    STAGE.update(stage="created", path=path)
    out("CREATE: ok, worktree %s" % path)
    # The worktree's lock, from here to the end: the shell's lists and its close, the setup and
    # the launch run with no resume or run in this worktree between them.
    try:
        _, new_git_dir, new_main = worktree_paths(path)
        if new_main != main_path:
            raise NotRun("the new worktree's main checkout is %s, not %s" % (new_main, main_path))
        lock = take_lock(new_git_dir)
    except NotRun as e:
        out("SHELL: left open: %s" % NO_SHELL_CLOSED)
        out("START: PARTLY STARTED worktree %s, no session: %s" % (path, e))
        return 1
    try:
        shell_handle, shell_why = record_shell(path)
        out("shell recorded right after the create: %s" % (shell_handle or "none (%s)" % shell_why))
        code = setup_step(a, path, me, lock)
        if code is not None:
            return code
        return launch_and_shell(a, path, prompt, me, shell_handle, shell_why,
                                {"create's worktree id": wt.get("id"), "create's instance id": wt.get("instanceId")})
    finally:
        lock.close()


def resume(a, me) -> int:
    try:
        prompt = check_inputs(a, need_name=False)
        try:
            path, git_dir, main_path = worktree_paths(a.worktree)
        except NotRun as e:
            raise NotRun("worktree: %s" % e)
        if getattr(a, "claim", None) is None and os.path.lexists(os.path.join(main_path, ".git", AUTHORITY_FILE)):
            raise NotRun("this checkout requires claimed-start")
        # The worktree's lock, from here to the end: every check below and the setup, launch and
        # shell step after them run with no other start, resume or run in this worktree between.
        try:
            lock = take_lock(git_dir)
        except NotRun as e:
            raise NotRun("lock: %s" % e)
        out(check_gate(main_path))
        res, err, _, _ = orca_json(["worktree", "show", "--worktree", "path:" + path])
        if err:
            raise NotRun("worktree: %s" % err)
        wt = res.get("worktree") if isinstance(res.get("worktree"), dict) else {}
        if not same_path(wt.get("path"), path):
            raise NotRun("worktree: Orca gives the path %r, not %s" % (wt.get("path"), path))
        if str(wt.get("linkedLinearIssue") or "").upper() != a.ticket.upper():
            raise NotRun("worktree: its Linear link is %r, not %s" % (wt.get("linkedLinearIssue"), a.ticket))
        res2, err, _, _ = orca_json(["worktree", "show", "--worktree", "path:" + main_path])
        if err:
            raise NotRun("worktree: %s" % err)
        repo_id = (res2.get("worktree") or {}).get("repoId") if isinstance(res2.get("worktree"), dict) else None
        if not repo_id or wt.get("repoId") != repo_id:
            raise NotRun("worktree: its repoId %r is not the main checkout's %r" % (wt.get("repoId"), repo_id))
        claim = getattr(a, "claim", None)
        if claim is not None and worktree_identity(wt) != claim.record.get("worktree"):
            raise NotRun("worktree: its identity changed since the claimed create")
        if a.retry_launch:
            if not WORD.fullmatch(a.retry_launch):
                raise NotRun("retry-launch: %r is not one operation id" % a.retry_launch)
            try:
                with open(os.path.join(git_dir, RESULT_DIR, "result.json"), encoding="utf-8") as fh:
                    saved = json.load(fh)
            except (OSError, ValueError) as e:
                raise NotRun("setup: no saved setup result to relaunch on: %s" % e)
            if not isinstance(saved, dict) or saved.get("ok") is not True:
                raise NotRun("setup: the saved setup result did not pass")
            if saved.get("schema") != 1 or not same_path(saved.get("worktree"), path):
                raise NotRun("setup: the saved setup result is not this worktree's schema-1 result (schema %r, "
                             "worktree %r)" % (saved.get("schema"), saved.get("worktree")))
        else:
            agents = worktree_agents(path)
            if agents:
                raise NotRun("agents: Orca lists %d agent(s) in the worktree: %s" % (
                    len(agents), ", ".join(x["orcaSessionId"] for x in agents)))
    except NotRun as e:
        out("START: NOT STARTED %s; nothing was changed" % e)
        return 2
    STAGE.update(stage="created", path=path)
    try:
        if not a.retry_launch:
            code = setup_step(a, path, me, lock)
            if code is not None:
                return code
        return launch_and_shell(a, path, prompt, me, None,
                                "no shell was recorded right after a worktree create in this run")
    finally:
        lock.close()


NO_SHELL_CLOSED = ("no shell was recorded, so this run closed none; Orca's default shell may be open in any "
                   "worktree the create made")


def unforeseen(cmd: str, e: Exception) -> None:
    """The last line for an exception `start` or `resume` didn't foresee, true to how far it got."""
    out("this script failed unforeseen: %r" % (e,))
    if STATE["log"]:
        out("log: %s" % STATE["log"])
    if STATE["result"]:
        out("result: %s" % STATE["result"])
    stage, path = STAGE["stage"], STAGE["path"]
    if stage == "checks":
        out("START: NOT STARTED unforeseen: %r; nothing was %s" % (e, "created" if cmd == "start" else "changed"))
    elif stage == "create":
        out("SHELL: left open: %s" % NO_SHELL_CLOSED)
        out("START: PARTLY STARTED unknown: this script failed after the create was sent; check git worktree "
            "list and orca agent list for the ticket")
    elif stage == "created":
        out("SHELL: left open: this script failed before the launch, so it closed no shell")
        out("START: PARTLY STARTED worktree %s, no session: this script failed before the launch" % path)
    elif stage == "launch":
        out("SHELL: left open: this script failed during the launch, so it closed no shell")
        out("START: PARTLY STARTED worktree %s, session unknown: this script failed during the launch" % path)
    else:
        out("SHELL: close not confirmed: this script failed after the launch; the shell may still be open")
        out("START: started worktree %s, chat %s" % (path, STAGE["session"]))


# ---------------------------------------------------------------- main

class ArgError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ArgError(message)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    cmd = argv[0] if argv else None
    STATE.update(log=None, result=None)
    STAGE.update(stage="checks", path=None, session=None)
    ap = Parser(prog="plain_setup.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    g = sub.add_parser("gate")
    g.add_argument("--repo", required=True)
    r = sub.add_parser("run")
    r.add_argument("--worktree", required=True)
    r.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    # No --help on start and resume, so every argument error, --help included, ends with START:.
    for command in ("start", "claimed-start"):
        s = sub.add_parser(command, add_help=False)
        s.add_argument("--repo", required=True)
        s.add_argument("--name", required=True)
        s.add_argument("--ticket", required=True)
        s.add_argument("--prompt-file", required=True)
        s.add_argument("--model")
        s.add_argument("--effort")
        s.add_argument("--timeout", type=int, default=STEP_SETUP_TIMEOUT)
    s.add_argument("--head-message")
    s.add_argument("--owner-item")
    s.add_argument("--owner-answer")
    s.add_argument("--reconcile-only", action="store_true")
    u = sub.add_parser("resume", add_help=False)
    u.add_argument("--worktree", required=True)
    u.add_argument("--ticket", required=True)
    u.add_argument("--prompt-file", required=True)
    u.add_argument("--model")
    u.add_argument("--effort")
    u.add_argument("--retry-launch")
    u.add_argument("--timeout", type=int, default=STEP_SETUP_TIMEOUT)
    try:
        a = ap.parse_args(argv)
    except ArgError as e:
        if cmd in ("start", "resume", "claimed-start"):
            out("START: NOT STARTED arguments: %s; nothing was %s" % (e, "created" if cmd == "start" else "changed"))
            return 2
        if cmd == "gate":
            out("PLAIN SETUP: off (bad arguments: %s)" % e)
            return 1
        out("SETUP: NOT RUN bad arguments: %s" % e)
        out("nothing ran; no log or result was written for this run")
        return 2
    if a.cmd == "gate":
        return gate(a.repo)
    if a.cmd not in ("run", "start", "resume", "claimed-start"):
        out("SETUP: NOT RUN no command: use gate, start, resume or run")
        return 2
    if a.cmd == "run" and a.timeout < 1:
        out("SETUP: NOT RUN --timeout must be at least 1")
        out("nothing ran; no log or result was written for this run")
        return 2
    me = os.path.abspath(__file__)
    try:
        if a.cmd == "run":
            return run(a.worktree, a.timeout, me)
        if a.cmd == "claimed-start":
            return claimed_start(a, me)
        return start(a, me) if a.cmd == "start" else resume(a, me)
    except Exception as e:  # anything unforeseen still ends with a true outcome line
        if a.cmd != "run":
            unforeseen(a.cmd, e)
            return 1
        out("SETUP: FAILED this script failed unforeseen: %r" % (e,))
        if STATE["log"]:
            out("log: %s" % STATE["log"])
        if STATE["result"]:
            out("result: %s" % STATE["result"])
        if not STATE["log"] and not STATE["result"]:
            out("no log or result was written for this run")
        return 1


if __name__ == "__main__":
    sys.exit(main())
