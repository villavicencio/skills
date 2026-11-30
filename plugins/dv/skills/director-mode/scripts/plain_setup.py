#!/usr/bin/env python3
"""dv:director-mode, "Open a worktree on request", step 2b's plain-setup start: runs a new
worktree's own setup script (`scripts.setup` in its `orca.yaml`) as a plain process, with no
terminal and no model, and saves the result, so the Director starts the Manager chat only once
setup passed and Orca leaves no Setup tab.

    python3 -I plain_setup.py gate --repo <main checkout>
    python3 -I plain_setup.py run --worktree <worktree> [--timeout <seconds>]

gate  reads the repository's AGENTS.md and CLAUDE.md (in the directory --repo names) for lines
      that start `Worktree setup:`, after any list marker (`-`, `*`, `+`, `1.` or `1)`). Its
      first line is `PLAIN SETUP: on` only when there is at least one such line and every one
      says `plain process` right after the colon (then the end of the line, a space or one of
      `.,;:(`). Any other first line starts with `PLAIN SETUP: off` and says why: no such line,
      another value, or a file it couldn't read. Off means Orca's own setup, step 2b as
      written. Exit 0 for on, 1 for off.

run   runs the setup the way Orca's own setup runner does (Orca 1.4.277): it takes
      `scripts.setup` from <worktree>/orca.yaml, writes it to a runner file after the two lines
      Orca puts first (`#!/usr/bin/env bash`, `set -e`), with any CRLF line ends made LF, and
      runs `bash <runner>` with the worktree as its directory and no input. The environment is
      this process's own, less the calling session's Orca session identity (names that start
      ORCA_AGENT_SESSION or ORCA_STRUCTURED_SESSION), plus the variables Orca gives a setup
      script: ORCA_ROOT_PATH (the main checkout), ORCA_WORKTREE_PATH (the worktree),
      ORCA_WORKSPACE_NAME (the worktree folder's name) and their CONDUCTOR_ / GHOSTX_ copies.
      It does not set ORCA_WORKSPACE_ID or ORCA_WORKTREE_ID, and it runs no script set in
      Orca's repo settings (only orca.yaml's).
      The script reads only the form a hand-written orca.yaml uses for it: a top-level
      `scripts:` key, and under it `setup: |` or `setup: |-` followed by the script's lines,
      indented further. Any other form of `scripts` or `setup` (a plain or quoted scalar, `>`,
      a flow mapping, tabs in the indentation, a script that starts with `#!`) is NOT RUN: the
      script never guesses at what Orca would run. No orca.yaml, no `scripts.setup`, or an empty
      one means nothing to run, as for Orca.
      Each run is one attempt in `<git dir>/dv-setup/` (the worktree's own git directory, which
      git doesn't track and `git worktree remove` deletes): `attempt-<n>.log` (the script's
      output and errors together) and `result.json`, the latest attempt's result (schema 1:
      ok, exitCode, signal, timedOut, times, paths, the script's sha256), replaced whole only
      once the attempt ended. A lock in that directory lets one run at a time.

The first line of `run` starts with the outcome:
  SETUP: ok                      the script exited 0, or there was nothing to run
  SETUP: FAILED <why>            it exited nonzero, was killed or timed out, its result
                                 couldn't be saved, or this script failed unforeseen
  SETUP: NOT RUN <why>           nothing ran: not a worktree's top level, an orca.yaml it can't
                                 read, a run already in progress, a bad argument
The next lines name the result and the log, and after a failure the log's last 20 lines and,
as `rerun setup only:`, the command that runs the same setup again in the same worktree (the
Director's retry is its whole set-up-then-launch block, not this line).
Exit codes: 0 ok, 1 FAILED, 2 NOT RUN.

The default timeout, 540 s, keeps a run inside a 10-minute tool timeout. On timeout the script
stops the setup's whole process group (it starts the setup in a new session of its own), with
SIGTERM and then, after 10 s, SIGKILL.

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
import shlex
import signal
import subprocess
import sys
import time

DEFAULT_TIMEOUT = 540
KILL_GRACE = 10
TAIL_LINES = 20
RESULT_DIR = "dv-setup"
DROPPED_ENV_PREFIXES = ("ORCA_AGENT_SESSION", "ORCA_STRUCTURED_SESSION")

GATE_LINE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?Worktree setup:(.*)$")
GATE_ON = re.compile(r"^\s*plain process(?:$|[\s.,;:(])")


class NotRun(Exception):
    pass


# ---------------------------------------------------------------- gate

def gate(repo: str) -> int:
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
        print("PLAIN SETUP: off (%s)" % "; ".join(reasons))
        return 1
    if not values:
        print("PLAIN SETUP: off (no `Worktree setup:` line in AGENTS.md or CLAUDE.md)")
        return 1
    other = [(n, v.strip()) for n, v in values if not GATE_ON.match(v)]
    if other:
        print("PLAIN SETUP: off (a `Worktree setup:` line in %s says %r, not `plain process`)"
              % (other[0][0], other[0][1][:80]))
        return 1
    print("PLAIN SETUP: on (%s)" % ", ".join(sorted({n for n, _ in values})))
    return 0


# ---------------------------------------------------------------- orca.yaml

def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def is_blank_or_comment(line: str) -> bool:
    s = line.strip()
    return s == "" or s.startswith("#")


def read_setup_script(text: str):
    """The script orca.yaml's `scripts.setup` holds, None when it has none, or NotRun."""
    lines = text.replace("\r\n", "\n").split("\n")
    for i, line in enumerate(lines):
        if line.strip() and line.lstrip(" ").startswith("\t") and indent_of(line) == 0:
            raise NotRun("orca.yaml line %d is indented with a tab" % (i + 1))
    tops = [i for i, line in enumerate(lines)
            if line and not line[0].isspace() and not line.startswith("#")
            and re.match(r"^['\"]?scripts['\"]?\s*:", line)]
    if not tops:
        return None
    if len(tops) > 1:
        raise NotRun("orca.yaml has `scripts` twice")
    top = tops[0]
    if not re.fullmatch(r"scripts:\s*(#.*)?", lines[top]):
        raise NotRun("orca.yaml line %d: `scripts` is not a plain mapping key" % (top + 1))
    # The `scripts` block: the lines after it up to the next top-level line.
    end = len(lines)
    for j in range(top + 1, len(lines)):
        if lines[j] and not lines[j][0].isspace() and not lines[j].startswith("#"):
            end = j
            break
    block = list(range(top + 1, end))
    content = [j for j in block if not is_blank_or_comment(lines[j])]
    if not content:
        return None
    child = indent_of(lines[content[0]])
    keys = []
    for j in content:
        ind = indent_of(lines[j])
        if ind < child:
            raise NotRun("orca.yaml line %d is indented less than the keys under `scripts`" % (j + 1))
        if ind == child:
            keys.append(j)
    setup = [j for j in keys if re.match(r"^\s*['\"]?setup['\"]?\s*:", lines[j])]
    if not setup:
        return None
    if len(setup) > 1:
        raise NotRun("orca.yaml has `scripts.setup` twice")
    k = setup[0]
    m = re.fullmatch(r"\s*setup:\s*(\|-?)\s*(#.*)?", lines[k])
    if not m:
        raise NotRun("orca.yaml line %d: scripts.setup is not a `|` or `|-` block (this script "
                     "reads no other form)" % (k + 1))
    # The block scalar: the lines after the key that are blank or indented past the key.
    body = []
    for j in range(k + 1, end):
        line = lines[j]
        if line.strip() == "":
            body.append("")
            continue
        if indent_of(line) <= child:
            break
        body.append(line)
    nonblank = [line for line in body if line.strip()]
    if not nonblank:
        return None
    ind = indent_of(nonblank[0])
    out = []
    for line in body:
        if line.strip() == "":
            out.append("")
        elif indent_of(line) < ind:
            raise NotRun("orca.yaml: a line of scripts.setup is indented less than its first line")
        else:
            out.append(line[ind:])
    while out and out[-1] == "":
        out.pop()
    script = "\n".join(out) + "\n"
    if not script.strip():
        return None
    if script.lstrip().startswith("#!"):
        raise NotRun("scripts.setup starts with a `#!` line, which Orca's runner rewrites; this "
                     "script doesn't run that form")
    return script


# ---------------------------------------------------------------- run

def git(args, cwd):
    p = subprocess.run(["git", "-C", cwd] + args, capture_output=True, text=True, timeout=60,
                       stdin=subprocess.DEVNULL)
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


def setup_env(root: str, worktree: str) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(DROPPED_ENV_PREFIXES)}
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
    for sig, wait in ((signal.SIGTERM, KILL_GRACE), (signal.SIGKILL, KILL_GRACE)):
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            return
        try:
            proc.wait(timeout=wait)
            return
        except subprocess.TimeoutExpired:
            continue


def run(worktree_arg: str, timeout: int, me: str) -> int:
    again = "python3 -I %s run --worktree %s" % (shlex.quote(me), shlex.quote(worktree_arg))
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
    root = os.path.dirname(common.rstrip("/"))

    yaml_path = os.path.join(worktree, "orca.yaml")
    try:
        with open(yaml_path, "rb") as fh:
            raw = fh.read()
    except FileNotFoundError:
        raw = None
    except OSError as e:
        raise NotRun("orca.yaml can't be read: %s" % e)
    if raw is None:
        script = None
    else:
        try:
            script = read_setup_script(raw.decode("utf-8"))
        except UnicodeDecodeError:
            raise NotRun("orca.yaml is not UTF-8")

    rdir = os.path.join(git_dir, RESULT_DIR)
    try:
        os.makedirs(rdir, exist_ok=True)
        lock = open(os.path.join(rdir, "lock"), "a")
    except OSError as e:
        raise NotRun("can't use %s: %s" % (rdir, e))
    try:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise NotRun("another setup run holds %s" % os.path.join(rdir, "lock"))

    n = 1 + sum(1 for f in os.listdir(rdir) if re.fullmatch(r"attempt-\d+\.log", f))
    log_path = os.path.join(rdir, "attempt-%d.log" % n)
    runner = os.path.join(rdir, "setup-runner.sh")
    result_path = os.path.join(rdir, "result.json")
    result = {"schema": 1, "worktree": worktree, "root": root, "attempt": n,
              "orcaYaml": yaml_path if raw is not None else None,
              "scriptSha256": hashlib.sha256(script.encode()).hexdigest() if script else None,
              "runner": None, "log": log_path, "startedAt": now(), "finishedAt": None,
              "seconds": None, "timeoutSeconds": timeout, "exitCode": None, "signal": None,
              "timedOut": False, "ok": False, "note": None}
    t0 = time.monotonic()
    try:
        with open(log_path, "xb") as log:
            if script is None:
                result.update(ok=True, exitCode=0,
                              note="nothing to run: no orca.yaml" if raw is None
                              else "nothing to run: orca.yaml has no scripts.setup")
                log.write(("%s\n" % result["note"]).encode())
            else:
                with open(runner, "w", encoding="utf-8") as fh:
                    fh.write("#!/usr/bin/env bash\nset -e\n" + script)
                os.chmod(runner, 0o755)
                result["runner"] = runner
                proc = subprocess.Popen(["bash", runner], cwd=worktree, env=setup_env(root, worktree),
                                        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                        start_new_session=True)
                try:
                    rc = proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    result["timedOut"] = True
                    stop_group(proc)
                    rc = proc.returncode
                if rc is not None and rc < 0:
                    result["signal"] = -rc
                else:
                    result["exitCode"] = rc
                result["ok"] = rc == 0 and not result["timedOut"]
    except FileExistsError:
        raise NotRun("%s already exists; another run made it" % log_path)
    result["finishedAt"] = now()
    result["seconds"] = round(time.monotonic() - t0, 1)
    try:
        write_json_atomic(result_path, result)
    except OSError as e:
        print("SETUP: FAILED the result can't be saved: %s" % e)
        print("log:", log_path)
        return 1
    if result["ok"]:
        print("SETUP: ok" + (" (%s)" % result["note"] if result["note"] else ""))
        print("result:", result_path)
        print("log:", log_path)
        return 0
    if result["timedOut"]:
        why = "timed out after %d s" % timeout
    elif result["signal"] is not None:
        why = "killed by signal %d" % result["signal"]
    else:
        why = "exit %s" % result["exitCode"]
    print("SETUP: FAILED %s" % why)
    print("result:", result_path)
    print("log:", log_path)
    print("last lines of the log:")
    for line in tail(log_path):
        print("  " + line)
    print("rerun setup only:", again)
    return 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="plain_setup.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    g = sub.add_parser("gate")
    g.add_argument("--repo", required=True)
    r = sub.add_parser("run")
    r.add_argument("--worktree", required=True)
    r.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        if e.code == 0:
            raise
        print("SETUP: NOT RUN bad arguments")
        return 2
    if a.cmd == "gate":
        return gate(a.repo)
    if a.cmd != "run":
        print("SETUP: NOT RUN no command: use gate or run")
        return 2
    if a.timeout < 1:
        print("SETUP: NOT RUN --timeout must be at least 1")
        return 2
    try:
        return run(a.worktree, a.timeout, os.path.abspath(__file__))
    except NotRun as e:
        print("SETUP: NOT RUN %s" % e)
        return 2
    except subprocess.TimeoutExpired as e:
        print("SETUP: NOT RUN a git call took too long: %s" % e)
        return 2
    except Exception as e:  # anything unforeseen still ends with a first line
        print("SETUP: FAILED the script failed: %r" % (e,))
        return 1


if __name__ == "__main__":
    sys.exit(main())
