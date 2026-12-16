#!/usr/bin/env python3
"""Runs dv:director-mode's plain_setup.py (2b's plain-setup start) against throwaway git
repositories, never a real Orca worktree.

Each run case gets a temp root holding a main checkout with one commit and a linked worktree
(`git worktree add`), with the orca.yaml the case needs written into the worktree. Each start and
resume case gets a main checkout that opts in (AGENTS.md) with orca.yaml committed, and a fake
`orca` (ORCA_CLI_COMMAND) that answers worktree create (making a real `git worktree add`), agent
launch, terminal list, terminal close, agent list and worktree show in the reply shapes Orca
1.4.277 gave on hal, and logs every call. The script runs as a subprocess, as the skill runs it
(`python3 -I plain_setup.py ...`), except the contract cases that need an exception or a short
orca timeout: those run its main() in this process with one function patched to raise, or with
ORCA_TIMEOUT set to 1 s.

Checked (each name below is printed with ok or FAIL):
  - gate: on for a `Worktree setup: plain process` line in AGENTS.md or CLAUDE.md, after any
    list marker, with trailing text; off with no line, another value, `plain processes`, a
    second line that disagrees (in either file), another case, and an AGENTS.md it can't read;
    this repository's own AGENTS.md reads on
  - the orca.yaml reader: this repository's orca.yaml gives its script, unindented, ending in
    one newline; `|-`; blank and comment lines inside the script kept; trailing blank lines
    dropped; comment lines before `scripts` and after the block; CRLF; a comment after `|`; an
    empty file, blank and comment lines only and an empty script are nothing to run; the
    allowlist's NOT RUN cases: another key at any level (before, after or under `scripts`), no
    `setup` under `scripts`, `scripts` with nothing under it, an indented root mapping, a root
    flow mapping, a quoted key, a document marker, a byte-order mark, `scripts` as a value,
    `setup` under another key, `|+`, text after the indicator, no space before a comment or
    before `|`; a
    plain, quoted or folded scalar, a flow mapping, a tab anywhere in a nonblank line's leading
    whitespace (first, after spaces or before them, on a key, script or comment line) and other
    non-space indentation, a script that starts
    with `#!`, `scripts` or `setup` twice and a less-indented script line are NOT RUN
  - run, success: first line `SETUP: ok`, exit 0, a runner Orca's way (`#!/usr/bin/env bash`,
    `set -e`, the script), the worktree as its directory, no input, the setup variables
    (ORCA_ROOT_PATH the main checkout, ORCA_WORKTREE_PATH, ORCA_WORKSPACE_NAME and the
    CONDUCTOR_/GHOSTX_ copies), the caller's other variables kept and its Orca session
    variables dropped; result.json (schema 1) and attempt-1.log in <git dir>/dv-setup/, and
    git status shows none of them
  - run, failure: a nonzero exit is `SETUP: FAILED exit <n>`, exit 1, with stdout and stderr in
    the log, its last lines and the `rerun setup only:` command printed, and result.json ok false; `set -e`
    stops the script at a failing command
  - retry: a second run in the same worktree is attempt 2, result.json moves to it, and
    attempt-1.log stays
  - timeout: `SETUP: FAILED timed out after <s> s`, exit 1, and the setup's whole process group
    stopped: a background child that ignores SIGTERM is killed after bash, the leader, has exited;
    children that die on SIGTERM end it the same way (the SIGKILL then finds only the leader)
  - failures after the log opens (a runner it can't write, bash that can't start) are
    `SETUP: FAILED <cause>` with result.json saved, its note naming the cause, and the log named
  - nothing to run (no orca.yaml and none in HEAD, or one of comments only) is `SETUP: ok`, with
    the reason; an orca.yaml with another key is NOT RUN, and so is one in HEAD but missing from
    the worktree
  - fail closed in start and resume: a failed create with a same-name worktree already there is
    NOT STARTED, not left behind; a worktree list that can't be read before the create sends no
    create (NOT STARTED snapshot); one that can't be read after a failed create is PARTLY
    STARTED unknown; a worktree list with no output or another first line can't be read; a
    create reply naming a worktree already there, a folder under another name, or another
    repository's checkout touches nothing in it; a lost launch reply whose operation id isn't
    one word prints no relaunch line; a create that fails with no JSON reply is PARTLY STARTED
    unknown; resume --retry-launch on a saved result with another
    schema or another worktree is NOT STARTED; an empty agent list that is truncated, has an
    omitted host or doesn't say it is whole can't be read
  - NOT RUN, exit 2, nothing run: an orca.yaml it can't read, a subdirectory, a directory that
    isn't a checkout, a path that doesn't exist, a held lock, a bad --timeout and bad arguments
  - env: setup gets no ORCA_ variable but the seven an Orca terminal has with the host's values
    (KEPT_ORCA_ENV) and the seven setup ones, none of the caller's session, chat, terminal, tab,
    pane, worktree or connection variables, and none of the Claude Code session's own; the
    caller's other variables are kept
  - interrupted: SIGTERM, SIGINT and SIGHUP to `run` while setup runs stop the setup's group
    (leader and child gone), the attempt is FAILED with the signal in its note, a second run
    meanwhile is NOT RUN (the lock is held while the group is stopped), and the lock is free
    afterwards; an exception while it waits stops the group and is FAILED with a saved result; a
    SystemExit stops the group, then is raised on (no SETUP line, no result saved); a signal noted
    after the setup ended still fails the attempt; SIGTERM, SIGINT and SIGHUP to `start` in setup
    are PARTLY STARTED, no session, with no launch; a resume while another setup runs in the
    worktree is NOT RUN with no second attempt and no launch
  - the lock stays with the setup's processes: a background child left running by a setup whose
    leader exited, and a setup still running after a SIGKILL to the script, keep it held (a run
    meanwhile is NOT RUN), and it is free once they end
  - the lock across start and resume: two resumes at once, exactly one sets up and launches and
    the other is NOT STARTED at the lock; a resume during another resume's launch stops at the
    lock; a run during a start's launch is NOT RUN; a resume and a resume --retry-launch with the
    lock held are NOT STARTED with no orca call; a start that can't take the new worktree's lock
    is PARTLY STARTED, no session, with no terminal list and no launch
  - every START: line but NOT STARTED comes after exactly one SHELL: line (none for NOT STARTED),
    checked in every start and resume case
  - start: create (--setup skip, the ticket link, no agent or model), the shell recorded from
    the first terminal list, setup, then a claude chat launch, in that order, with the prompt
    passed unchanged and --model/--effort on the launch only; after a structured launch the
    recorded shell is closed without --tab and confirmed (Director decision Q4)
  - the shell (Q4): left open when the first list shows two terminals, a terminal of another
    worktreePath, no terminal on all three reads, or can't be read (no hostScope, a hostScope that
    isn't an object, an omitted host, truncated, a totalCount that isn't the rows, a row with no
    handle: the `terminals()` test); closed when the shell shows on a later read; left open when
    the second list shows another terminal, the handle with another worktreePath, or can't be read,
    and for a launch that isn't a chat; not confirmed for ptyKilled false, a reply naming another
    handle, a re-list that still shows it, shows another terminal or can't be read
  - the shell (Q4), no close sent: left open when the recorded handle or the listed tabId is
    also the launch's session id, handle, tab or operation id, or the create's worktree id or
    instance id (each of the twelve pairs)
  - the START: contract, one true last line on every path: an ok launch reply with no outcome,
    an outcome with no kind, a structured one with no or an empty sessionId (PARTLY STARTED,
    session unknown); argument errors for start (no --ticket, an unknown option, --help, a
    --timeout that isn't a number, nothing after it) and resume (no --worktree, --help), and
    --timeout over 240; an exception in the checks (NOT STARTED, nothing created), in setup (no
    session), during the launch (session unknown), while the create is sent (unknown), in the
    shell step before the close (started, left open) and after it (started, not confirmed), in
    resume's checks (nothing changed); a create reply that names no worktree (unknown); a launch
    and a create with no reply in time and setup that times out; gate and run argument errors keep
    their own first lines
  - start, nothing created and no orca call: an empty prompt, a NUL in it, a bad name or ticket,
    --model without --effort, a model of two words, a linked worktree as --repo, an Orca CLI that
    can't be found, the gate off
  - start: a failed create is NOT STARTED, or PARTLY STARTED when it left a worktree; a setup
    that did not pass starts no launch and prints the resume command; a failed launch is PARTLY
    STARTED with the --retry-launch command
  - resume: reruns setup in the same worktree (attempt 2) and launches, recording no shell, no
    second worktree; the printed retry and relaunch use a replacement PF after the original prompt
    file is deleted; --retry-launch relaunches with no setup and no agent list; nothing changes
    for an agent listed there, an agent list that can't be read, another ticket's link, another
    repoId, --retry-launch on a setup that did not pass, and the gate off
  - the main checkout itself runs too, with ORCA_ROOT_PATH and ORCA_WORKTREE_PATH both it

Stdlib only, no network. Needs git and bash.

    python3 tooling/evals/test_plain_setup.py [path/to/plain_setup.py]
"""

from __future__ import annotations

import contextlib
import fcntl
import importlib.util
import io
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    REPO_ROOT / "plugins/dv/skills/director-mode/scripts/plain_setup.py"

failures: list = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  [{detail}]"))
    if not ok:
        failures.append(name)


def load():
    spec = importlib.util.spec_from_file_location("plain_setup", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PS = load()


def run_script(*args, env=None, timeout=120):
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run([sys.executable, "-I", str(SCRIPT)] + list(args), capture_output=True,
                       text=True, env=e, timeout=timeout, stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout, p.stderr


def run_printed(command, case, prompt_file):
    """Run a printed retry as the skill does, with PF built in this shell call."""
    e = dict(os.environ)
    e.update(case.env())
    e["PF"] = str(prompt_file)
    p = subprocess.run(command, shell=True, capture_output=True, text=True, env=e, timeout=120,
                       stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout, p.stderr


def git(*args, cwd):
    subprocess.run(["git"] + list(args), cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
                        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})


class Repo:
    """A main checkout with one commit and a linked worktree, in a temp root."""

    def __init__(self):
        self.root = Path(os.path.realpath(tempfile.mkdtemp(prefix="plain-setup-")))
        self.main = self.root / "main"
        self.main.mkdir()
        git("init", "-q", "-b", "main", cwd=self.main)
        (self.main / "README").write_text("x\n")
        git("add", "README", cwd=self.main)
        git("commit", "-q", "-m", "init", cwd=self.main)
        self.wt = self.root / "wt-one"
        git("worktree", "add", "-q", "-b", "wt-one", str(self.wt), cwd=self.main)
        self.gitdir = Path(subprocess.check_output(
            ["git", "-C", str(self.wt), "rev-parse", "--absolute-git-dir"], text=True).strip())
        self.rdir = self.gitdir / "dv-setup"

    def yaml(self, script: str, where=None):
        body = "".join("    " + line + "\n" if line else "\n" for line in script.split("\n"))
        (where or self.wt).joinpath("orca.yaml").write_text("scripts:\n  setup: |\n" + body)

    def result(self):
        return json.loads((self.rdir / "result.json").read_text())

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def first(out: str) -> str:
    return out.split("\n", 1)[0]


# ---------------------------------------------------------------- gate

def test_gate():
    cases = [
        ("on, AGENTS.md list line", {"AGENTS.md": "# x\n- Worktree setup: plain process. Why.\n"}, 0),
        ("on, bare line", {"AGENTS.md": "Worktree setup: plain process\n"}, 0),
        ("on, star marker and parenthesis", {"AGENTS.md": "* Worktree setup: plain process (VIL-1325)\n"}, 0),
        ("on, numbered marker", {"AGENTS.md": "1. Worktree setup: plain process\n"}, 0),
        ("on, CLAUDE.md only", {"CLAUDE.md": "- Worktree setup: plain process\n"}, 0),
        ("on, both files agree", {"AGENTS.md": "Worktree setup: plain process\n",
                                  "CLAUDE.md": "- Worktree setup: plain process.\n"}, 0),
        ("off, no files", {}, 1),
        ("off, no line", {"AGENTS.md": "Head: someone\n"}, 1),
        ("off, another value", {"AGENTS.md": "- Worktree setup: orca\n"}, 1),
        ("off, plain processes", {"AGENTS.md": "Worktree setup: plain processes\n"}, 1),
        ("off, two lines disagree", {"AGENTS.md": "Worktree setup: plain process\nWorktree setup: orca\n"}, 1),
        ("off, the other file disagrees", {"AGENTS.md": "Worktree setup: plain process\n",
                                           "CLAUDE.md": "Worktree setup: off\n"}, 1),
        ("off, another case", {"AGENTS.md": "Worktree Setup: plain process\n"}, 1),
        ("off, empty value", {"AGENTS.md": "Worktree setup:\n"}, 1),
    ]
    for name, files, want in cases:
        d = Path(tempfile.mkdtemp(prefix="plain-gate-"))
        try:
            for f, text in files.items():
                (d / f).write_text(text)
            rc, out, _ = run_script("gate", "--repo", str(d))
            word = "PLAIN SETUP: on" if want == 0 else "PLAIN SETUP: off"
            check("gate " + name, rc == want and first(out).startswith(word), out.strip())
        finally:
            shutil.rmtree(d, ignore_errors=True)
    d = Path(tempfile.mkdtemp(prefix="plain-gate-"))
    try:
        (d / "AGENTS.md").mkdir()
        rc, out, _ = run_script("gate", "--repo", str(d))
        check("gate off, an AGENTS.md it can't read", rc == 1 and "can't be read" in first(out), out.strip())
    finally:
        shutil.rmtree(d, ignore_errors=True)
    rc, out, _ = run_script("gate", "--repo", str(REPO_ROOT))
    check("gate on for this repository's AGENTS.md", rc == 0 and first(out).startswith("PLAIN SETUP: on"), out.strip())


# ---------------------------------------------------------------- orca.yaml reader

def reads(text):
    try:
        return "ok", PS.read_setup_script(text)
    except PS.NotRun as e:
        return "notrun", str(e)


def test_reader():
    kind, s = reads((REPO_ROOT / "orca.yaml").read_text())
    check("reader: this repository's orca.yaml",
          kind == "ok" and s.startswith("# Runs in each new Orca worktree")
          and "\n    " not in s and "uv venv --quiet --allow-existing --python 3.12 .venv\n" in s
          and s.endswith('echo "ready: .venv/bin/agentskills validate plugins/dv/skills/<name>"\n'),
          repr(s)[:300])
    ok_cases = [
        ("|- form", "scripts:\n  setup: |-\n    echo a\n", "echo a\n"),
        ("blank and comment lines kept", "scripts:\n  setup: |\n    # c\n    a\n\n    b\n", "# c\na\n\nb\n"),
        ("trailing blank lines dropped", "scripts:\n  setup: |\n    a\n\n\n", "a\n"),
        ("deeper lines kept as indented", "scripts:\n  setup: |\n    if x; then\n      y\n    fi\n", "if x; then\n  y\nfi\n"),
        ("comment lines after the block", "scripts:\n  setup: |\n    a\n# after\n  # after too\n\n", "a\n"),
        ("CRLF", "scripts:\r\n  setup: |\r\n    a\r\n    b\r\n", "a\nb\n"),
        ("a comment after |", "scripts:\n  setup: |  # why\n    a\n", "a\n"),
        ("comment lines before scripts", "# top\n\n# more\nscripts:\n  setup: |\n    a\n", "a\n"),
        ("a comment line under scripts", "scripts:\n  # note\n  setup: |\n    a\n", "a\n"),
        ("a tab after a command, not in its indentation", "scripts:\n  setup: |\n    echo a\tb\n", "echo a\tb\n"),
        ("a blank line of spaces and a tab", "scripts:\n  setup: |\n    a\n  \t \n    b\n", "a\n\nb\n"),
    ]
    for name, text, want in ok_cases:
        kind, s = reads(text)
        check("reader: " + name, kind == "ok" and s == want, "%s %r" % (kind, s))
    none_cases = [
        ("an empty file", ""),
        ("blank and comment lines only", "# just a note\n\n  # another\n"),
        ("an empty script", "scripts:\n  setup: |\n\n"),
    ]
    for name, text in none_cases:
        kind, s = reads(text)
        check("reader: nothing to run, " + name, kind == "ok" and s is None, "%s %r" % (kind, s))
    bad_cases = [
        ("a plain scalar", "scripts:\n  setup: echo hi\n"),
        ("a quoted scalar", 'scripts:\n  setup: "echo hi"\n'),
        ("a folded scalar", "scripts:\n  setup: >\n    echo hi\n"),
        ("an indentation indicator", "scripts:\n  setup: |2\n    echo hi\n"),
        ("a flow mapping", "scripts: {setup: echo hi}\n"),
        ("a tab-indented line", "scripts:\n\tsetup: |\n\t\techo hi\n"),
        ("a key indented with spaces, then a tab", "scripts:\n  \tsetup: |\n    echo hi\n"),
        ("a key indented with a tab, then spaces", "scripts:\n\t  setup: |\n    echo hi\n"),
        ("a script line indented with spaces, then a tab", "scripts:\n  setup: |\n    echo a\n    \techo b\n"),
        ("a script line indented with a tab, then spaces", "scripts:\n  setup: |\n    echo a\n\t    echo b\n"),
        ("a comment line indented with spaces, then a tab", "scripts:\n  \t# c\n  setup: |\n    echo a\n"),
        ("a comment line indented with a tab", "scripts:\n\t# c\n  setup: |\n    echo a\n"),
        ("a comment line indented with a tab, then spaces", "scripts:\n\t  # c\n  setup: |\n    echo a\n"),
        ("a tab-indented line outside scripts", "other:\n\tx: 1\nscripts:\n  setup: |\n    echo a\n"),
        ("a line indented with a form feed", "scripts:\n  setup: |\n    echo a\n  \f  echo b\n"),
        ("a #! script", "scripts:\n  setup: |\n    #!/bin/sh\n    echo hi\n"),
        ("scripts twice", "scripts:\n  setup: |\n    a\nscripts:\n  setup: |\n    b\n"),
        ("setup twice", "scripts:\n  setup: |\n    a\n  setup: |\n    b\n"),
        ("a less-indented script line", "scripts:\n  setup: |\n      a\n     b\n"),
        ("keys indented unevenly", "scripts:\n    archive: |\n      b\n  setup: |\n    a\n"),
        ("no scripts, another key", "foo: 1\n"),
        ("scripts with no setup under it", "scripts:\n  archive: |\n    b\n"),
        ("scripts with nothing under it", "scripts:\nfoo: 1\n"),
        ("scripts at the end of the file", "scripts:\n"),
        ("another key under scripts after setup", "scripts:\n  setup: |\n    a\n  archive: |\n    b\n"),
        ("another top-level key after scripts", "scripts:\n  setup: |\n    a\nother: 1\n"),
        ("another key under scripts before setup", "scripts:\n  archive: |\n    b\n  setup: |\n    a\n"),
        ("another top-level key before scripts", "# top\nfoo: 1\nscripts:\n  setup: |\n    a\n"),
        ("an indented root mapping", "  scripts:\n    setup: |\n      a\n"),
        ("a root flow mapping", "{scripts: {setup: \"echo hi\"}}\n"),
        ("a quoted scripts key", "\"scripts\":\n  setup: |\n    a\n"),
        ("a quoted setup key", "scripts:\n  'setup': |\n    a\n"),
        ("a document start marker", "---\nscripts:\n  setup: |\n    a\n"),
        ("a byte-order mark", "\ufeffscripts:\n  setup: |\n    a\n"),
        ("scripts as a value", "x: scripts\n"),
        ("setup under another top-level key", "tasks:\n  setup: |\n    a\n"),
        ("a keep-chomping block", "scripts:\n  setup: |+\n    a\n"),
        ("text after the block indicator", "scripts:\n  setup: | x\n    a\n"),
        ("a comment right after scripts: with no space", "scripts:#x\n  setup: |\n    a\n"),
        ("a comment right after | with no space", "scripts:\n  setup: |#x\n    a\n"),
        ("no space between setup: and |", "scripts:\n  setup:|\n    a\n"),
    ]
    for name, text in bad_cases:
        kind, s = reads(text)
        check("reader: NOT RUN, " + name, kind == "notrun", "%s %r" % (kind, s))


# ---------------------------------------------------------------- run

def test_success():
    r = Repo()
    try:
        r.yaml('printf \'%s\\n\' "$ORCA_ROOT_PATH" "$ORCA_WORKTREE_PATH" "$ORCA_WORKSPACE_NAME" '
               '"$PWD" "${ORCA_AGENT_SESSION_ID-unset}" "${ORCA_STRUCTURED_SESSION-unset}" '
               '"${KEEP_ME-unset}" "$CONDUCTOR_ROOT_PATH" "$CONDUCTOR_WORKSPACE_PATH" '
               '"$CONDUCTOR_WORKSPACE_NAME" "$GHOSTX_ROOT_PATH" > "$ORCA_WORKTREE_PATH/env.out"\n'
               'if read -r x; then echo "stdin had input"; else echo "stdin empty"; fi\n'
               'echo done')
        rc, out, _ = run_script("run", "--worktree", str(r.wt),
                                env={"ORCA_AGENT_SESSION_ID": "director", "ORCA_AGENT_SESSION_SPAWN_TOKEN": "tok",
                                     "ORCA_STRUCTURED_SESSION": "1", "KEEP_ME": "kept"})
        check("run ok: first line and exit 0", rc == 0 and first(out) == "SETUP: ok", out)
        env = (r.wt / "env.out").read_text().split("\n")
        want = [str(r.main), str(r.wt), "wt-one", str(r.wt), "unset", "unset", "kept",
                str(r.main), str(r.wt), "wt-one", str(r.main)]
        check("run ok: directory and setup variables, session variables dropped", env[:11] == want,
              repr(env))
        res = r.result()
        check("run ok: result.json", res.get("schema") == 1 and res.get("ok") is True and res.get("exitCode") == 0
              and res.get("attempt") == 1 and res.get("timedOut") is False and res.get("root") == str(r.main)
              and res.get("worktree") == str(r.wt) and res.get("log") == str(r.rdir / "attempt-1.log"), repr(res))
        log = (r.rdir / "attempt-1.log").read_text()
        check("run ok: no input, output logged", "stdin empty" in log and "done" in log, log)
        runner = (r.rdir / "setup-runner.sh").read_text()
        check("run ok: the runner Orca's way", runner.startswith("#!/usr/bin/env bash\nset -e\nprintf "), runner[:80])
        st = subprocess.check_output(["git", "-C", str(r.wt), "status", "--porcelain", "--ignored",
                                      "--untracked-files=all"], text=True)
        check("run ok: git status shows none of the saved files",
              sorted(st.strip().split("\n")) == ["?? env.out", "?? orca.yaml"], st)
        check("run ok: result and log paths printed", ("result: %s" % (r.rdir / "result.json")) in out
              and ("log: %s" % (r.rdir / "attempt-1.log")) in out, out)
    finally:
        r.close()


def test_failure_and_retry():
    r = Repo()
    try:
        r.yaml("echo out-line\necho err-line >&2\nexit 7")
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("run fail: first line and exit 1", rc == 1 and first(out) == "SETUP: FAILED exit 7", out)
        log = (r.rdir / "attempt-1.log").read_text()
        check("run fail: stdout and stderr in the log", "out-line" in log and "err-line" in log, log)
        again = "rerun setup only: python3 -I %s run --worktree %s" % (shlex.quote(os.path.abspath(str(SCRIPT))),
                                                             shlex.quote(str(r.wt)))
        check("run fail: last lines and the rerun command printed", "  err-line" in out and again in out, out)
        res = r.result()
        check("run fail: result.json", res.get("ok") is False and res.get("exitCode") == 7 and res.get("attempt") == 1,
              repr(res))
        r.yaml("echo fixed")
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        res = r.result()
        check("retry: attempt 2 passes in the same worktree", rc == 0 and first(out) == "SETUP: ok"
              and res.get("attempt") == 2 and res.get("ok") is True
              and res.get("log") == str(r.rdir / "attempt-2.log"), out + repr(res))
        check("retry: attempt-1.log stays", (r.rdir / "attempt-1.log").exists())
        wts = subprocess.check_output(["git", "-C", str(r.main), "worktree", "list"], text=True).strip().split("\n")
        check("retry: no second worktree", len(wts) == 2, repr(wts))
        r.yaml("false\necho after")
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        log = (r.rdir / "attempt-3.log").read_text()
        check("run fail: set -e stops the script", rc == 1 and first(out) == "SETUP: FAILED exit 1"
              and "after" not in log, out + log)
    finally:
        r.close()


def child_gone(pid: int) -> bool:
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    return False


def test_timeout():
    r = Repo()
    try:
        # The child ignores SIGTERM (an ignored signal stays ignored across exec), so only the
        # SIGKILL to the group stops it, after bash, the group's leader, has already exited.
        r.yaml('( trap "" TERM; exec sleep 60 ) &\necho $! > "$ORCA_WORKTREE_PATH/child.pid"\nsleep 60')
        t0 = time.monotonic()
        rc, out, _ = run_script("run", "--worktree", str(r.wt), "--timeout", "2")
        took = time.monotonic() - t0
        check("timeout: first line and exit 1", rc == 1 and first(out) == "SETUP: FAILED timed out after 2 s"
              and took < 30, "%s (%.1f s)" % (out, took))
        res = r.result()
        check("timeout: result.json", res.get("timedOut") is True and res.get("ok") is False, repr(res))
        pid = int((r.wt / "child.pid").read_text().strip())
        check("timeout: a child that ignores SIGTERM is killed with the group", child_gone(pid), "pid %d" % pid)
    finally:
        r.close()
    r = Repo()
    try:
        # Children that die on SIGTERM: the SIGKILL then finds only the unreaped leader.
        r.yaml('sleep 60 &\necho $! > "$ORCA_WORKTREE_PATH/child.pid"\nsleep 60')
        rc, out, _ = run_script("run", "--worktree", str(r.wt), "--timeout", "2")
        pid = int((r.wt / "child.pid").read_text().strip())
        check("timeout: children that die on SIGTERM end it the same way", rc == 1
              and first(out) == "SETUP: FAILED timed out after 2 s" and r.result().get("timedOut") is True
              and child_gone(pid), out)
    finally:
        r.close()


def test_failures_after_the_log_opens():
    r = Repo()
    try:
        r.yaml("echo hi")
        r.rdir.mkdir(parents=True)
        (r.rdir / "setup-runner.sh").mkdir()
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        res = r.result() if (r.rdir / "result.json").exists() else {}
        check("after the log opens: a runner it can't write is FAILED with a saved result",
              rc == 1 and first(out).startswith("SETUP: FAILED writing the runner")
              and res.get("ok") is False and "writing the runner" in str(res.get("note"))
              and ("log: %s" % (r.rdir / "attempt-1.log")) in out
              and "writing the runner" in (r.rdir / "attempt-1.log").read_text(), out + repr(res))
    finally:
        r.close()
    r = Repo()
    try:
        r.yaml("echo hi")
        bindir = r.root / "bin-git-only"
        bindir.mkdir()
        (bindir / "git").symlink_to(shutil.which("git"))
        rc, out, _ = run_script("run", "--worktree", str(r.wt), env={"PATH": str(bindir)})
        res = r.result() if (r.rdir / "result.json").exists() else {}
        check("after the log opens: bash that can't start is FAILED with a saved result",
              rc == 1 and first(out).startswith("SETUP: FAILED starting bash failed")
              and res.get("ok") is False and "starting bash failed" in str(res.get("note"))
              and ("result: %s" % (r.rdir / "result.json")) in out, out + repr(res))
    finally:
        r.close()


def test_setup_env():
    """Setup gets no variable that names the calling session or terminal."""
    dropped = ["ORCA_AGENT_SESSION_ID", "ORCA_AGENT_SESSION_SPAWN_TOKEN", "ORCA_STRUCTURED_SESSION",
               "ORCA_TERMINAL_HANDLE", "ORCA_TAB_ID", "ORCA_PANE_KEY", "ORCA_AGENT_PANE", "ORCA_WORKSPACE_ID",
               "ORCA_WORKTREE_ID", "ORCA_CHAT_SCRATCH_DIR", "ORCA_PAIRING_CODE", "ORCA_REMOTE_PAIRING",
               "ORCA_ENVIRONMENT", "ORCA_ORCAD_MANAGED_ACTIVATION_ROOT", "ORCA_AGENT_HOOK_TOKEN",
               "ORCA_SOME_LATER_ID", "CLAUDECODE", "CLAUDE_PID", "CLAUDE_EFFORT", "CLAUDE_AGENT_SDK_VERSION",
               "AI_AGENT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_MESSAGING_TOKEN"]
    kept = ["ORCA_APP_VERSION", "ORCA_VERSION", "ORCA_CLI_BIN_DIR", "ORCA_CLI_COMMAND", "ORCA_USER_DATA",
            "ORCA_USER_DATA_PATH", "ORCA_CLAUDE_PROFILE_POINTER", "KEEP_ME", "ATUIN_SESSION", "SSH_CONNECTION"]
    setup = ["ORCA_ROOT_PATH", "ORCA_WORKTREE_PATH", "ORCA_WORKSPACE_NAME", "CONDUCTOR_ROOT_PATH",
             "CONDUCTOR_WORKSPACE_PATH", "CONDUCTOR_WORKSPACE_NAME", "GHOSTX_ROOT_PATH"]
    r = Repo()
    try:
        r.yaml('env | cut -d= -f1 | LC_ALL=C sort > "$ORCA_WORKTREE_PATH/env.names"')
        rc, out, _ = run_script("run", "--worktree", str(r.wt), env={k: "x" for k in dropped + kept})
        got = set((r.wt / "env.names").read_text().split())
        check("env: the caller's session, chat, terminal and connection variables are dropped",
              rc == 0 and not got & set(dropped), repr(sorted(got & set(dropped))))
        check("env: the host's Orca variables and the caller's others are kept", set(kept) <= got,
              repr(sorted(set(kept) - got)))
        check("env: the seven setup variables are set", set(setup) <= got, repr(sorted(set(setup) - got)))
        check("env: no ORCA_ variable but the kept and the setup ones",
              {k for k in got if k.startswith("ORCA_")} <= set(PS.KEPT_ORCA_ENV) | set(setup),
              repr(sorted(k for k in got if k.startswith("ORCA_"))))
    finally:
        r.close()


HOLD = ('echo $$ > "$ORCA_WORKTREE_PATH/leader.pid"\n'
        'sleep 60 &\n'
        'echo $! > "$ORCA_WORKTREE_PATH/child.pid"\n'
        'wait')


def background(*args, env=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.Popen([sys.executable, "-I", str(SCRIPT)] + list(args), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, env=e, stdin=subprocess.DEVNULL)


def pid_in(path: Path, secs: float = 20):
    for _ in range(int(secs * 10)):
        try:
            text = path.read_text().strip()
        except OSError:
            text = ""
        if text:
            return int(text)
        time.sleep(0.1)
    return None


def test_interrupted():
    """SIGTERM, SIGINT and SIGHUP to the script, or an exception, while setup runs: the setup's
    group is stopped while the lock is still held, and the attempt is saved as FAILED."""
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        name = signal.Signals(sig).name
        r = Repo()
        p = None
        try:
            r.yaml(HOLD)
            p = background("run", "--worktree", str(r.wt))
            child = pid_in(r.wt / "child.pid")
            leader = pid_in(r.wt / "leader.pid")
            if sig == signal.SIGTERM:
                rc, out, _ = run_script("run", "--worktree", str(r.wt))
                check("lock: a second run while setup runs is NOT RUN", rc == 2
                      and first(out).startswith("SETUP: NOT RUN another setup run holds"), out)
            os.kill(p.pid, sig)
            time.sleep(0.5)
            rc, during, _ = run_script("run", "--worktree", str(r.wt))
            out, _ = p.communicate(timeout=30)
            res = r.result()
            check("%s: the lock is held while the setup's group is stopped" % name, rc == 2
                  and first(during).startswith("SETUP: NOT RUN another setup run holds"), during)
            check("%s: the setup's group is stopped and the attempt is FAILED" % name, p.returncode == 1
                  and first(out) == "SETUP: FAILED interrupted by %s: this script stopped the setup's process "
                  "group before it ended" % name and res.get("ok") is False and name in str(res.get("note"))
                  and child is not None and leader is not None and child_gone(child) and child_gone(leader),
                  out + repr(res))
            r.yaml("echo after")
            rc, out, _ = run_script("run", "--worktree", str(r.wt))
            check("%s: once it ended, the lock is free for the next run" % name, rc == 0
                  and first(out) == "SETUP: ok" and r.result().get("attempt") == 2, out)
        finally:
            if p is not None and p.poll() is None:
                p.kill()
                p.wait()
            r.close()
    for name, exc in (("an exception", RuntimeError("boom")), ("a SystemExit", SystemExit(3))):
        r = Repo()
        try:
            r.yaml(HOLD)
            seen = {}

            def failing_wait(proc, timeout, r=r, seen=seen, exc=exc):
                seen["child"] = pid_in(r.wt / "child.pid")
                seen["leader"] = pid_in(r.wt / "leader.pid")
                raise exc

            saved, PS.wait_setup = PS.wait_setup, failing_wait
            buf = io.StringIO()
            raised = None
            try:
                with contextlib.redirect_stdout(buf):
                    rc = PS.main(["run", "--worktree", str(r.wt)])
            except BaseException as e:
                raised, rc = e, None
            finally:
                PS.wait_setup = saved
            out = buf.getvalue()
            gone = seen.get("child") and seen.get("leader") and child_gone(seen["child"]) and child_gone(seen["leader"])
            if isinstance(exc, SystemExit):
                check("interrupted: a SystemExit while setup runs stops its group, then is raised on",
                      isinstance(raised, SystemExit) and gone and "SETUP:" not in out
                      and not (r.rdir / "result.json").exists(), repr(raised) + out)
            else:
                res = r.result()
                check("interrupted: an exception while setup runs stops its group and is FAILED, saved",
                      raised is None and rc == 1 and first(out).startswith(
                          "SETUP: FAILED this script failed unforeseen while the setup ran: RuntimeError('boom')")
                      and res.get("ok") is False and "unforeseen" in str(res.get("note")) and gone, out + repr(res))
        finally:
            r.close()


def test_lock_stays_with_the_setup():
    """The setup inherits the lock's file, so the lock is held while any setup process runs."""
    r = Repo()
    child = None
    try:
        r.yaml('sleep 60 &\necho $! > "$ORCA_WORKTREE_PATH/child.pid"\nexit 1')
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        child = pid_in(r.wt / "child.pid")
        check("lock: a setup whose leader exited with a child still running is FAILED as usual",
              rc == 1 and first(out) == "SETUP: FAILED exit 1", out)
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("lock: that child keeps the lock, so a second run is NOT RUN", rc == 2
              and first(out).startswith("SETUP: NOT RUN another setup run holds"), out)
        os.kill(child, signal.SIGKILL)
        gone = child_gone(child)
        r.yaml("echo after")
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("lock: once that child ended, the next run runs", gone and rc == 0 and first(out) == "SETUP: ok"
              and r.result().get("attempt") == 2, out)
    finally:
        if child is not None and not child_gone(child):
            os.kill(child, signal.SIGKILL)
        r.close()
    r = Repo()
    p = None
    pids = []
    try:
        r.yaml(HOLD)
        p = background("run", "--worktree", str(r.wt))
        pids = [pid_in(r.wt / "child.pid"), pid_in(r.wt / "leader.pid")]
        p.kill()
        p.wait()
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("lock: after a SIGKILL to the script, the setup still running keeps the lock", rc == 2
              and first(out).startswith("SETUP: NOT RUN another setup run holds") and None not in pids, out)
    finally:
        if p is not None and p.poll() is None:
            p.kill()
            p.wait()
        for pid in pids:
            if pid is not None and not child_gone(pid):
                os.kill(pid, signal.SIGKILL)
        r.close()


def test_late_signal():
    """A signal noted after the setup ended, before the handlers are put back, still fails it."""
    r = Repo()
    try:
        r.yaml("echo hi")

        def late_wait(proc, timeout):
            rc = proc.wait()
            PS.ENDING["sig"] = signal.SIGTERM
            return rc, False, None

        saved, PS.wait_setup = PS.wait_setup, late_wait
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = PS.main(["run", "--worktree", str(r.wt)])
        finally:
            PS.wait_setup = saved
        out = buf.getvalue()
        res = r.result()
        check("interrupted: a signal noted after the setup ended still fails the attempt", rc == 1
              and first(out) == "SETUP: FAILED interrupted by SIGTERM after the setup ended"
              and res.get("ok") is False and res.get("exitCode") == 0, out + repr(res))
    finally:
        r.close()


# ---------------------------------------------------------------- start and resume (fake orca)

FAKE_ORCA = r'''#!%s
import json, os, subprocess, sys, time
args = sys.argv[1:]
sc = json.load(open(os.environ["FAKE_ORCA_SCENARIO"]))
log = os.environ["FAKE_ORCA_LOG"]
with open(log, "a") as fh:
    fh.write(json.dumps(args) + "\n")
def opt(name):
    return args[args.index(name) + 1] if name in args else None
def reply(obj, code=0):
    print(json.dumps(obj))
    sys.exit(code)
def calls(name):
    return sum(1 for line in open(log) if json.loads(line)[:2] == name.split())
def fill(x, w):
    if isinstance(x, str):
        return w if x == "$W" else x
    if isinstance(x, list):
        return [fill(y, w) for y in x]
    if isinstance(x, dict):
        return {k: fill(v, w) for k, v in x.items()}
    return x
cmd = " ".join(args[:2])
if cmd == "worktree create":
    time.sleep(sc.get("sleep_create", 0))
    repo, name = opt("--repo")[5:], opt("--name")
    path = os.path.join(sc["ws"], name)
    if sc.get("create_reply_path"):
        reply({"ok": True, "result": {"worktree": {"path": sc["create_reply_path"],
               "linkedLinearIssue": opt("--linear-issue")}}})
    if sc.get("create") == "garbage":
        print("orca: crashed before replying")
        sys.exit(1)
    if sc.get("create") != "fail" or sc.get("create_leaves"):
        subprocess.run(["git", "-C", repo, "worktree", "add", "-q", "-b", name, path], check=True,
                       capture_output=True)
    if sc.get("create") == "fail":
        reply({"ok": False, "error": {"code": "boom", "message": "create failed"}}, 1)
    if sc.get("create_no_path"):
        reply({"ok": True, "result": {"worktree": {"linkedLinearIssue": opt("--linear-issue")}}})
    wt = {"id": "repo-1::" + path, "instanceId": "inst-1", "path": path, "linkedLinearIssue": opt("--linear-issue")}
    wt.update(sc.get("create_ids", {}))
    reply({"ok": True, "result": {"worktree": wt}})
if cmd == "agent launch":
    time.sleep(sc.get("sleep_launch", 0))
    with open(log + ".prompt", "w") as fh:
        fh.write(opt("--prompt"))
    if sc.get("launch") == "fail":
        reply({"ok": False, "error": {"code": "launch_reply_lost", "message": "lost",
                                      "data": {"operationId": sc.get("op_id", "op-9")}}}, 1)
    if "launch_result" in sc:
        reply({"ok": True, "result": sc["launch_result"]})
    reply({"ok": True, "result": {"outcome": {"kind": sc.get("kind", "structured"), "sessionId": "sess-1",
           "handle": "structured-agent-session-sess-1", "tabId": "structured-agent-session-sess-1"},
           "receipt": {"detail": "Started a structured chat session, as requested."}, "operationId": "op-1"}})
if cmd == "terminal list":
    w = opt("--worktree")[5:]
    lists = sc.get("lists", [["shell"], ["shell"], []])
    item = lists[min(calls("terminal list") - 1, len(lists) - 1)]
    if isinstance(item, dict):
        reply({"ok": True, "result": fill(item, w)})
    rows = [{"handle": "term_shell", "tabId": "tab_shell", "worktreePath": w} if x == "shell" else fill(x, w)
            for x in item]
    reply({"ok": True, "result": {"terminals": rows, "truncated": False, "totalCount": len(rows),
           "hostScope": {"hostIds": ["local"], "omittedHostIds": []}}})
if cmd == "terminal close":
    reply({"ok": True, "result": {"close": {"handle": sc.get("close_handle", opt("--terminal")),
           "tabId": "tab_shell", "ptyKilled": sc.get("pty_killed", True)}}})
if cmd == "agent list":
    if "agents_result" in sc:
        reply({"ok": True, "result": sc["agents_result"]})
    reply({"ok": True, "result": {"agents": sc.get("agents", []), "truncated": False,
           "hostScope": {"hostIds": ["local"], "omittedHostIds": []}}})
if cmd == "worktree show":
    p = opt("--worktree")[5:]
    if p == sc["main"]:
        reply({"ok": True, "result": {"worktree": {"path": p, "repoId": sc.get("main_repo_id", "repo-1")}}})
    reply({"ok": True, "result": {"worktree": {"path": p, "repoId": "repo-1",
           "linkedLinearIssue": sc.get("link", "VIL-7")}}})
reply({"ok": False, "error": {"code": "unknown_command", "message": cmd}}, 2)
'''

PROMPT = "Scratch prompt with 'quotes', \"doubles\", $HOME, `ticks` and\na second line\n"
WHOLE = {"truncated": False, "hostScope": {"hostIds": ["local"], "omittedHostIds": []}}
SHELL_ROW = {"handle": "term_shell", "tabId": "tab_shell", "worktreePath": "$W"}


def listing(rows, **over):
    d = dict(WHOLE, terminals=rows, totalCount=len(rows))
    d.update(over)
    return d


class StartCase:
    """A main checkout that opts in, with orca.yaml committed, and a fake orca."""

    def __init__(self, setup="echo set-up", agents_md="- Worktree setup: plain process.\n", **scenario):
        self.root = Path(os.path.realpath(tempfile.mkdtemp(prefix="plain-start-")))
        self.main = self.root / "main"
        self.main.mkdir()
        git("init", "-q", "-b", "main", cwd=self.main)
        body = "".join("    " + line + "\n" for line in setup.split("\n"))
        (self.main / "orca.yaml").write_text("scripts:\n  setup: |\n" + body)
        (self.main / "AGENTS.md").write_text(agents_md)
        git("add", "orca.yaml", "AGENTS.md", cwd=self.main)
        git("commit", "-q", "-m", "init", cwd=self.main)
        self.ws = self.root / "ws"
        self.ws.mkdir()
        self.fake = self.root / "fake-orca"
        self.fake.write_text(FAKE_ORCA % sys.executable)
        self.fake.chmod(0o755)
        self.log = self.root / "calls.jsonl"
        self.scen = self.root / "scenario.json"
        self.prompt = self.root / "prompt.txt"
        self.prompt.write_text(PROMPT)
        self.scenario = dict(scenario, ws=str(self.ws), main=str(self.main))
        self.scen.write_text(json.dumps(self.scenario))
        self.wt = self.ws / "vil-7-test"

    def set(self, **kw):
        self.scenario.update(kw)
        self.scen.write_text(json.dumps(self.scenario))

    def env(self, **extra):
        e = {"ORCA_CLI_COMMAND": str(self.fake), "FAKE_ORCA_SCENARIO": str(self.scen),
             "FAKE_ORCA_LOG": str(self.log)}
        e.update(extra)
        return e

    def start_args(self, *extra, name="vil-7-test", ticket="VIL-7"):
        return ["start", "--repo", str(self.main), "--name", name, "--ticket", ticket,
                "--prompt-file", str(self.prompt)] + list(extra)

    def resume_args(self, *extra, ticket="VIL-7"):
        return ["resume", "--worktree", str(self.wt), "--ticket", ticket, "--prompt-file", str(self.prompt)] + list(extra)

    def start(self, *extra, env=None, **kw):
        return run_script(*self.start_args(*extra, **kw), env=env or self.env())

    def resume(self, *extra, **kw):
        return run_script(*self.resume_args(*extra, **kw), env=self.env())

    def inproc(self, args, patches=None, attrs=None):
        """main() in this process with PS attributes patched; (exit code, output)."""
        saved_env = {k: os.environ.get(k) for k in self.env()}
        os.environ.update(self.env())
        saved = {}
        for k, v in dict(patches or {}, **(attrs or {})).items():
            saved[k] = getattr(PS, k)
            setattr(PS, k, v)
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = PS.main(args)
        finally:
            for k, v in saved.items():
                setattr(PS, k, v)
            for k, v in saved_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        return rc, buf.getvalue()

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def names(self):
        return [" ".join(c[:2]) for c in self.calls()]

    def clear(self):
        if self.log.exists():
            self.log.unlink()

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def last(out: str) -> str:
    lines = [line for line in out.strip().split("\n") if line]
    return lines[-1] if lines else ""


def one_start(out: str, want: str) -> bool:
    """Exactly one START: line, it is the last line, and it starts with want. Before it, exactly
    one SHELL: line, except after NOT STARTED, which created nothing and prints none."""
    lines = out.split("\n")
    starts = [i for i, line in enumerate(lines) if line.startswith("START:")]
    shells = [i for i, line in enumerate(lines) if line.startswith("SHELL:")]
    if len(starts) != 1 or last(out) != lines[starts[0]] or not lines[starts[0]].startswith(want):
        return False
    if lines[starts[0]].startswith("START: NOT STARTED"):
        return not shells
    return len(shells) == 1 and shells[0] < starts[0]


CLOSED = ["worktree create", "terminal list", "agent launch", "terminal list", "terminal close", "terminal list"]


def test_start():
    c = StartCase()
    try:
        rc, out, _ = c.start()
        create = c.calls()[0] if c.calls() else []
        closes = [x for x in c.calls() if x[:2] == ["terminal", "close"]]
        check("start: records the shell, sets up, launches, closes the shell under Q4's guards",
              rc == 0 and one_start(out, "START: started worktree %s, chat sess-1" % c.wt)
              and "shell recorded right after the create: term_shell" in out
              and "SHELL: closed term_shell" in out and c.names() == CLOSED, out + repr(c.names()))
        check("start: it prints the lists and the close reply for the receipt",
              "terminal list right after the create: {\"terminals\": [{\"handle\": \"term_shell\"" in out
              and "terminal list after the launch: " in out and "close reply: {\"close\": {\"handle\": \"term_shell\"" in out
              and "\"ptyKilled\": true" in out and "re-list after the close: {\"terminals\": []" in out, out)
        check("start: the close names the recorded handle, without --tab",
              len(closes) == 1 and closes[0][closes[0].index("--terminal") + 1] == "term_shell"
              and "--tab" not in closes[0], repr(closes))
        check("start: create is --setup skip with the ticket link and no agent or model",
              "--setup" in create and create[create.index("--setup") + 1] == "skip"
              and create[create.index("--linear-issue") + 1] == "VIL-7"
              and "--agent" not in create and "--model" not in create, repr(create))
        launch = [x for x in c.calls() if x[:2] == ["agent", "launch"]]
        launch = launch[0] if launch else []
        check("start: launch is a claude chat in the new worktree",
              launch[:2] == ["agent", "launch"] and "path:%s" % c.wt in launch
              and launch[launch.index("--surface") + 1] == "chat"
              and launch[launch.index("--agent") + 1] == "claude", repr(launch))
        sent = Path(str(c.log) + ".prompt").read_text() if Path(str(c.log) + ".prompt").exists() else None
        check("start: the prompt reaches the launch unchanged (quotes, $, backticks, lines)",
              sent == PROMPT.rstrip("\n"), repr(sent))
        check("start: the shell is recorded before setup, and setup runs before the launch",
              out.index("shell recorded") < out.index("SETUP: ok") < out.index("LAUNCH:"), out)
    finally:
        c.close()
    left = "SHELL: left open: "
    nc = "SHELL: close not confirmed: "
    two = [SHELL_ROW, {"handle": "term_other", "tabId": "t2", "worktreePath": "$W"}]
    cases = [
        ("first list: two terminals", dict(lists=[listing(two)]), left + "right after the create, the terminal list shows 2",
         ["worktree create", "terminal list", "agent launch"]),
        ("first list: the terminal's worktreePath is another", dict(lists=[listing([dict(SHELL_ROW, worktreePath="/elsewhere")])]),
         left + "right after the create, the one terminal's worktreePath", ["worktree create", "terminal list", "agent launch"]),
        ("first list: no hostScope", dict(lists=[{"terminals": [SHELL_ROW], "truncated": False, "totalCount": 1}]),
         left + "right after the create, the terminal list can't be read", ["worktree create", "terminal list", "agent launch"]),
        ("first list: a hostScope that is not an object", dict(lists=[listing([SHELL_ROW], hostScope=["local"])]),
         left + "right after the create, the terminal list can't be read", ["worktree create", "terminal list", "agent launch"]),
        ("first list: an omitted host", dict(lists=[listing([SHELL_ROW], hostScope={"hostIds": ["local"], "omittedHostIds": ["h2"]})]),
         left + "right after the create, the terminal list can't be read", ["worktree create", "terminal list", "agent launch"]),
        ("first list: truncated", dict(lists=[listing([SHELL_ROW], truncated=True)]),
         left + "right after the create, the terminal list can't be read", ["worktree create", "terminal list", "agent launch"]),
        ("first list: a totalCount that isn't the rows", dict(lists=[listing([SHELL_ROW], totalCount=2)]),
         left + "right after the create, the terminal list can't be read", ["worktree create", "terminal list", "agent launch"]),
        ("first list: a row with no handle", dict(lists=[listing([{"tabId": "t", "worktreePath": "$W"}])]),
         left + "right after the create, the terminal list can't be read", ["worktree create", "terminal list", "agent launch"]),
        ("first list: empty on all three reads", dict(lists=[[]]),
         left + "right after the create, the terminal list shows 0 terminals",
         ["worktree create", "terminal list", "terminal list", "terminal list", "agent launch"]),
        ("first list: empty, then the shell on the second read", dict(lists=[[], ["shell"], ["shell"], []]),
         "SHELL: closed term_shell", ["worktree create", "terminal list"] + CLOSED[1:]),
        ("second list: another terminal beside it", dict(lists=[["shell"], listing(two)]),
         left + "after the launch, the terminal list shows", ["worktree create", "terminal list", "agent launch", "terminal list"]),
        ("second list: the handle with another worktreePath", dict(lists=[["shell"], listing([dict(SHELL_ROW, worktreePath="/elsewhere")])]),
         left + "after the launch, term_shell's worktreePath is '/elsewhere'", ["worktree create", "terminal list", "agent launch", "terminal list"]),
        ("second list: can't be read", dict(lists=[["shell"], listing([SHELL_ROW], truncated=True)]),
         left + "after the launch, the terminal list can't be read", ["worktree create", "terminal list", "agent launch", "terminal list"]),
        ("close: ptyKilled false", dict(pty_killed=False), nc + "the close reply gives handle 'term_shell', ptyKilled False", CLOSED[:5]),
        ("close: the reply names another handle", dict(close_handle="term_other"), nc + "the close reply gives handle 'term_other'", CLOSED[:5]),
        ("re-list: still shows the handle", dict(lists=[["shell"], ["shell"], ["shell"]]), nc + "ptyKilled true, but the re-list still shows term_shell", CLOSED),
        ("re-list: shows another terminal", dict(lists=[["shell"], ["shell"], [{"handle": "term_other", "tabId": "t2", "worktreePath": "$W"}]]),
         nc + "ptyKilled true for term_shell, but the re-list shows", CLOSED),
        ("re-list: can't be read", dict(lists=[["shell"], ["shell"], {"terminals": [], "totalCount": 0}]),
         nc + "ptyKilled true for term_shell, but after the close the terminal list can't be read", CLOSED),
        ("a launch that is not a chat", dict(kind="terminal"), left + "the launch is 'terminal'", ["worktree create", "terminal list", "agent launch"]),
    ]
    for name, scen, want, calls in cases:
        c = StartCase(**scen)
        try:
            rc, out, _ = c.start()
            end = "START: started worktree %s, %s" % (c.wt, "not a chat (terminal)" if scen.get("kind") else "chat sess-1")
            check("start, shell: " + name, rc == 0 and want in out and one_start(out, end) and c.names() == calls,
                  out + repr(c.names()))
        finally:
            c.close()
    c = StartCase()
    try:
        rc, out, _ = c.start("--model", "m-1", "--effort", "high")
        create = c.calls()[0]
        launch = [x for x in c.calls() if x[:2] == ["agent", "launch"]][0]
        check("start: --model and --effort go to the launch, not the create",
              rc == 0 and launch[launch.index("--model") + 1] == "m-1"
              and launch[launch.index("--effort") + 1] == "high" and "--model" not in create, repr(c.calls()))
    finally:
        c.close()


def test_start_close_ids():
    """Q4: no close when the shell's handle or listed tab is any identifier this run created or received."""
    base = {"kind": "structured", "sessionId": "sess-1", "handle": "structured-agent-session-sess-1",
            "tabId": "structured-agent-session-sess-1"}
    for what, target in (("handle", "term_shell"), ("tab", "tab_shell")):
        for name, scen in [
            ("launch's session id", dict(launch_result={"outcome": dict(base, sessionId=target), "operationId": "op-1"})),
            ("launch's handle", dict(launch_result={"outcome": dict(base, handle=target), "operationId": "op-1"})),
            ("launch's tab", dict(launch_result={"outcome": dict(base, tabId=target), "operationId": "op-1"})),
            ("launch's operation id", dict(launch_result={"outcome": base, "operationId": target})),
            ("create's worktree id", dict(create_ids={"id": target})),
            ("create's instance id", dict(create_ids={"instanceId": target})),
        ]:
            c = StartCase(**scen)
            try:
                rc, out, _ = c.start()
                sid = target if name == "launch's session id" else "sess-1"
                want = "SHELL: left open: the shell's %s %s is also the %s, so closing it could end" % (what, target, name)
                check("start, shell: its %s is the %s, no close" % (what, name), rc == 0 and want in out
                      and one_start(out, "START: started worktree %s, chat %s" % (c.wt, sid))
                      and c.names() == ["worktree create", "terminal list", "agent launch", "terminal list"],
                      out + repr(c.names()))
            finally:
                c.close()


def test_start_contract():
    """Every exit path of start and resume ends with exactly one true START: line."""
    partly_unknown = "START: PARTLY STARTED worktree %s, session unknown: "
    for name, scen, want in [
        ("an ok launch reply with no outcome", dict(launch_result={"receipt": {"detail": "x"}}), "the launch reply has no outcome"),
        ("an outcome with no kind", dict(launch_result={"outcome": {"sessionId": "s"}}), "the launch reply has no outcome"),
        ("a structured outcome with no sessionId", dict(launch_result={"outcome": {"kind": "structured"}}),
         "the structured launch reply names no session"),
        ("a structured outcome with an empty sessionId", dict(launch_result={"outcome": {"kind": "structured", "sessionId": ""}}),
         "the structured launch reply names no session"),
    ]:
        c = StartCase(**scen)
        try:
            rc, out, _ = c.start()
            check("contract: %s is PARTLY STARTED, session unknown, shell left open" % name, rc == 1
                  and one_start(out, partly_unknown % c.wt + want) and "SHELL: left open" in out
                  and "terminal close" not in c.names(), out + repr(c.names()))
        finally:
            c.close()
    c = StartCase()
    try:
        for name, args in [("start with no --ticket", ["start", "--repo", str(c.main), "--name", "x", "--prompt-file", "p"]),
                           ("start with an unknown option", c.start_args("--bogus")),
                           ("start --help", c.start_args("--help")),
                           ("start --timeout that isn't a number", c.start_args("--timeout", "abc")),
                           ("start with nothing after it", ["start"])]:
            c.clear()
            rc, out, _ = run_script(*args, env=c.env())
            check("contract: %s is NOT STARTED arguments" % name, rc == 2
                  and one_start(out, "START: NOT STARTED arguments:") and out.rstrip().endswith("nothing was created")
                  and c.calls() == [], out)
        rc, out, _ = c.start("--timeout", "241")
        check("contract: start --timeout over 240 is NOT STARTED timeout", rc == 2
              and one_start(out, "START: NOT STARTED timeout:") and c.calls() == [], out)
        for name, args in [("resume with no --worktree", ["resume", "--ticket", "VIL-7", "--prompt-file", "p"]),
                           ("resume --help", c.resume_args("--help"))]:
            rc, out, _ = run_script(*args, env=c.env())
            check("contract: %s is NOT STARTED arguments, nothing changed" % name, rc == 2
                  and one_start(out, "START: NOT STARTED arguments:") and out.rstrip().endswith("nothing was changed"), out)
        rc, out, _ = run_script("gate", env=c.env())
        check("contract: gate with no --repo is off", rc == 1 and first(out).startswith("PLAIN SETUP: off (bad arguments"), out)
        rc, out, _ = run_script("run", "--timeout", "x", env=c.env())
        check("contract: run with bad arguments is NOT RUN", rc == 2 and first(out).startswith("SETUP: NOT RUN bad arguments"), out)
        # Exceptions, by how far the start got.
        boom = RuntimeError("boom")

        def raiser(*a, **k):
            raise boom
        rc, out = c.inproc(c.start_args(), patches={"check_gate": raiser})
        check("contract: an exception in the checks is NOT STARTED unforeseen, nothing created", rc == 1
              and one_start(out, "START: NOT STARTED unforeseen:") and "nothing was created" in last(out)
              and list(c.ws.iterdir()) == [], out)
    finally:
        c.close()
    c = StartCase()
    try:
        rc, out = c.inproc(c.start_args(), patches={"run": lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))})
        check("contract: an exception in setup is PARTLY STARTED, no session", rc == 1
              and one_start(out, "START: PARTLY STARTED worktree %s, no session:" % c.wt)
              and "agent launch" not in c.names(), out + repr(c.names()))
    finally:
        c.close()
    c = StartCase()
    try:
        real = PS.orca_json

        def launch_raises(args):
            if args[:2] == ["agent", "launch"]:
                raise RuntimeError("boom")
            return real(args)
        rc, out = c.inproc(c.start_args(), patches={"orca_json": launch_raises})
        check("contract: an exception during the launch is PARTLY STARTED, session unknown", rc == 1
              and one_start(out, "START: PARTLY STARTED worktree %s, session unknown:" % c.wt), out)
    finally:
        c.close()
    c = StartCase()
    try:
        real = PS.read_terminals
        seen = []

        def second_raises(path, label=None):
            seen.append(path)
            if len(seen) > 1:
                raise RuntimeError("boom")
            return real(path, label)
        rc, out = c.inproc(c.start_args(), patches={"read_terminals": second_raises})
        check("contract: an exception in the shell step before the close: started, shell left open", rc == 0
              and "SHELL: left open: this script failed unforeseen in the shell step, before the close" in out
              and "terminal close" not in c.names()
              and one_start(out, "START: started worktree %s, chat sess-1" % c.wt), out)
    finally:
        c.close()
    c = StartCase()
    try:
        real = PS.read_terminals
        seen = []

        def third_raises(path, label=None):
            seen.append(path)
            if len(seen) > 2:
                raise RuntimeError("boom")
            return real(path, label)
        rc, out = c.inproc(c.start_args(), patches={"read_terminals": third_raises})
        check("contract: an exception in the shell step after the close: started, close not confirmed", rc == 0
              and "SHELL: close not confirmed: this script failed unforeseen in the shell step, after the close was sent" in out
              and "terminal close" in c.names()
              and one_start(out, "START: started worktree %s, chat sess-1" % c.wt), out)
    finally:
        c.close()
    c = StartCase()
    try:
        real = PS.orca_json

        def create_raises(args):
            if args[:2] == ["worktree", "create"]:
                raise RuntimeError("boom")
            return real(args)
        rc, out = c.inproc(c.start_args(), patches={"orca_json": create_raises})
        check("contract: an exception while the create is sent is PARTLY STARTED unknown", rc == 1
              and one_start(out, "START: PARTLY STARTED unknown: this script failed after the create was sent"), out)
    finally:
        c.close()
    c = StartCase(create_no_path=True)
    try:
        rc, out, _ = c.start()
        check("contract: a create reply that names no worktree is PARTLY STARTED unknown", rc == 1
              and one_start(out, "START: PARTLY STARTED unknown: check git worktree list for vil-7-test")
              and c.names() == ["worktree create"], out)
    finally:
        c.close()
    # Timeouts: an orca call with no reply in time, and setup that runs too long.
    c = StartCase(sleep_launch=3)
    try:
        rc, out = c.inproc(c.start_args(), attrs={"ORCA_TIMEOUT": 1})
        check("contract: a launch with no reply in time is PARTLY STARTED, session unknown", rc == 1
              and "got no reply within 1 s" in out
              and one_start(out, "START: PARTLY STARTED worktree %s, session unknown: the launch failed" % c.wt), out)
    finally:
        c.close()
    c = StartCase(sleep_create=3, create="fail")
    try:
        rc, out = c.inproc(c.start_args(), attrs={"ORCA_TIMEOUT": 1})
        check("contract: a create with no reply in time and no worktree yet is PARTLY STARTED unknown", rc == 1
              and one_start(out, "START: PARTLY STARTED unknown: the create got no reply"), out)
    finally:
        c.close()
    c = StartCase(setup="sleep 30")
    try:
        rc, out, _ = c.start("--timeout", "1")
        check("contract: setup that times out is PARTLY STARTED, no session", rc == 1
              and "SETUP: FAILED timed out after 1 s" in out
              and one_start(out, "START: PARTLY STARTED worktree %s, no session: setup did not pass" % c.wt)
              and "agent launch" not in c.names(), out)
    finally:
        c.close()
    c = StartCase(setup="exit 3")
    try:
        c.start()
        rc, out = c.inproc(c.resume_args(), patches={"check_gate": lambda m: (_ for _ in ()).throw(RuntimeError("boom"))})
        check("contract: an exception in resume's checks is NOT STARTED unforeseen, nothing changed", rc == 1
              and one_start(out, "START: NOT STARTED unforeseen:") and "nothing was changed" in last(out), out)
    finally:
        c.close()


def test_start_not_started():
    c = StartCase()
    try:
        linked = c.root / "linked"
        git("worktree", "add", "-q", "-b", "linked", str(linked), cwd=c.main)
        cases = [
            ("an empty prompt file", lambda: c.prompt.write_text("  \n\n"), (), "prompt", {}),
            ("a prompt with a NUL", lambda: c.prompt.write_text("a\0b"), (), "prompt", {}),
            ("a bad name", None, (), "name", {"name": "Bad_Name"}),
            ("a bad ticket", None, (), "ticket", {"ticket": "vil-7"}),
            ("--model without --effort", None, ("--model", "m-1"), "model", {}),
            ("a model of two words", None, ("--model", "m 1", "--effort", "high"), "model", {}),
        ]
        for name, prep, extra, word, kw in cases:
            c.prompt.write_text(PROMPT)
            if prep:
                prep()
            c.clear()
            rc, out, _ = c.start(*extra, **kw)
            check("start, nothing created: " + name, rc == 2 and one_start(out, "START: NOT STARTED " + word)
                  and c.calls() == [] and list(c.ws.iterdir()) == [], out + repr(c.names()))
        c.prompt.write_text(PROMPT)
        c.clear()
        rc, out, _ = run_script("start", "--repo", str(linked), "--name", "vil-7-test", "--ticket", "VIL-7",
                                "--prompt-file", str(c.prompt), env=c.env())
        check("start, nothing created: a linked worktree as --repo", rc == 2
              and one_start(out, "START: NOT STARTED repo:") and c.calls() == [], out)
        rc, out, _ = c.start(env=c.env(ORCA_CLI_COMMAND=str(c.root / "no-such-orca")))
        check("start, nothing created: an Orca CLI that can't be found", rc == 2
              and one_start(out, "START: NOT STARTED orca:") and c.calls() == [], out)
        (c.main / "AGENTS.md").write_text("- Worktree setup: orca\n")
        rc, out, _ = c.start()
        check("start, nothing created: the gate off", rc == 2
              and one_start(out, "START: NOT STARTED gate: PLAIN SETUP: off") and c.calls() == []
              and list(c.ws.iterdir()) == [], out)
    finally:
        c.close()


def test_start_failures():
    c = StartCase(create="fail")
    try:
        rc, out, _ = c.start()
        check("start: a failed create that left nothing is NOT STARTED", rc == 2
              and one_start(out, "START: NOT STARTED create:") and last(out).endswith("nothing was created")
              and c.names() == ["worktree create"], out)
    finally:
        c.close()
    c = StartCase(create="fail", create_leaves=True)
    try:
        rc, out, _ = c.start()
        check("start: a failed create that left a worktree is PARTLY STARTED", rc == 1
              and one_start(out, "START: PARTLY STARTED worktree %s, session unknown: the create failed" % c.wt), out)
    finally:
        c.close()
    c = StartCase(setup="echo broke >&2\nexit 4")
    try:
        rc, out, _ = c.start()
        check("start: a setup that did not pass starts no Manager", rc == 1
              and "SETUP: FAILED exit 4" in out and "  broke" in out
              and one_start(out, "START: PARTLY STARTED worktree %s, no session: setup did not pass" % c.wt)
              and c.names() == ["worktree create", "terminal list"], out + repr(c.names()))
        retry = next(line.split(": ", 1)[1] for line in out.splitlines()
                     if line.startswith("retry once the cause is fixed: "))
        check("start: the printed resume command takes this call's PF",
              '--prompt-file "$PF"' in retry and str(c.prompt) not in retry, out)
        (c.wt / "orca.yaml").write_text("scripts:\n  setup: |\n    echo fixed\n")
        replacement = c.root / "replacement prompt.txt"
        c.prompt.rename(replacement)
        c.clear()
        rc, out, _ = run_printed(retry, c, replacement)
        res = json.loads((Path(subprocess.check_output(["git", "-C", str(c.wt), "rev-parse", "--absolute-git-dir"],
                                                       text=True).strip()) / "dv-setup" / "result.json").read_text())
        check("resume: a new PF succeeds after the original prompt file is deleted", rc == 0
              and not c.prompt.exists() and replacement.exists()
              and one_start(out, "START: started worktree %s, chat sess-1" % c.wt) and res.get("attempt") == 2
              and res.get("ok") is True
              and c.names() == ["worktree show", "worktree show", "agent list", "agent launch"], out + repr(c.names()))
        launched_prompt = Path(str(c.log) + ".prompt").read_text()
        check("resume: the launch reads the replacement prompt", launched_prompt == PROMPT.rstrip("\n"),
              repr(launched_prompt))
        check("resume: records no shell, so it leaves it open",
              "SHELL: left open: no shell was recorded right after a worktree create in this run" in out, out)
        wts = subprocess.check_output(["git", "-C", str(c.main), "worktree", "list"], text=True).strip().split("\n")
        check("resume: no second worktree", len(wts) == 2, repr(wts))
    finally:
        c.close()
    c = StartCase(launch="fail")
    try:
        rc, out, _ = c.start()
        check("start: a failed launch is PARTLY STARTED with the relaunch command", rc == 1
              and "LAUNCH: FAILED" in out and "--retry-launch op-9" in out
              and one_start(out, "START: PARTLY STARTED worktree %s, session unknown: the launch failed" % c.wt), out)
        relaunch = next(line.split(": ", 1)[1] for line in out.splitlines()
                        if line.startswith("relaunch after a lost reply: "))
        check("start: the printed relaunch command takes this call's PF",
              '--prompt-file "$PF"' in relaunch and str(c.prompt) not in relaunch, out)
        rpath = Path(subprocess.check_output(["git", "-C", str(c.wt), "rev-parse", "--absolute-git-dir"],
                                             text=True).strip()) / "dv-setup" / "result.json"
        good = rpath.read_text()
        for name, change in (("a schema that isn't 1", {"schema": 2}), ("another worktree's", {"worktree": "/elsewhere"})):
            saved = json.loads(good)
            saved.update(change)
            rpath.write_text(json.dumps(saved))
            c.clear()
            rc, out, _ = c.resume("--retry-launch", "op-9")
            check("fail closed: resume --retry-launch on a saved result with %s is NOT STARTED" % name, rc == 2
                  and one_start(out, "START: NOT STARTED setup: the saved setup result is not this worktree's")
                  and "agent launch" not in c.names(), out + repr(c.names()))
        rpath.write_text(good)
        c.set(launch="ok")
        replacement = c.root / "relaunch prompt.txt"
        c.prompt.rename(replacement)
        c.clear()
        rc, out, _ = run_printed(relaunch, c, replacement)
        launch = [x for x in c.calls() if x[:2] == ["agent", "launch"]]
        check("resume --retry-launch: a new PF relaunches after the original is deleted", rc == 0
              and not c.prompt.exists() and replacement.exists()
              and c.names() == ["worktree show", "worktree show", "agent launch"]
              and launch and launch[0][launch[0].index("--retry-launch") + 1] == "op-9"
              and not any(x.startswith("SETUP:") for x in out.splitlines())
              and one_start(out, "START: started"), out + repr(c.names()))
        launched_prompt = Path(str(c.log) + ".prompt").read_text()
        check("resume --retry-launch: the launch reads the replacement prompt", launched_prompt == PROMPT.rstrip("\n"),
              repr(launched_prompt))
    finally:
        c.close()


def test_fail_closed_start():
    """Each start path that concludes `nothing was created`, `left behind` or `created` checks its input's form."""
    # A failed create when a worktree of that name was already there: this attempt made nothing.
    c = StartCase(create="fail")
    try:
        git("worktree", "add", "-q", "-b", "pre", str(c.wt), cwd=c.main)
        rc, out, _ = c.start()
        check("fail closed: a failed create with a same-name worktree already there is NOT STARTED, not left behind",
              rc == 2 and one_start(out, "START: NOT STARTED create:") and last(out).endswith("nothing was created")
              and str(c.wt) not in last(out), out)
    finally:
        c.close()
    # A create that fails with no reply it can read (no JSON): Orca may still be making it.
    c = StartCase(create="garbage")
    try:
        rc, out, _ = c.start()
        check("fail closed: a create that fails with no JSON reply is PARTLY STARTED unknown, not nothing created",
              rc == 1 and one_start(out, "START: PARTLY STARTED unknown: the create got no reply it can read"), out)
    finally:
        c.close()
    # The worktree list before the create can't be read: no create is sent.
    c = StartCase()
    try:
        def unreadable(main_path):
            raise PS.NotRun("git worktree list --porcelain doesn't start with `worktree %s`" % main_path)

        rc, out = c.inproc(c.start_args(), patches={"worktree_snapshot": unreadable})
        check("fail closed: a worktree list that can't be read before the create is NOT STARTED, no create",
              rc == 2 and one_start(out, "START: NOT STARTED snapshot:") and c.calls() == [], out + repr(c.names()))
    finally:
        c.close()
    # The worktree list after a failed create can't be read: PARTLY STARTED unknown, not "nothing".
    c = StartCase(create="fail")
    try:
        real = PS.worktree_snapshot
        calls = []

        def second_fails(main_path):
            calls.append(main_path)
            if len(calls) > 1:
                raise PS.NotRun("git worktree list failed (test)")
            return real(main_path)

        rc, out = c.inproc(c.start_args(), patches={"worktree_snapshot": second_fails})
        check("fail closed: a worktree list that can't be read after a failed create is PARTLY STARTED unknown",
              rc == 1 and one_start(out, "START: PARTLY STARTED unknown: the create failed and the worktree list after it")
              and len(calls) == 2, out)
    finally:
        c.close()
    # The snapshot's own form: its first line must be `worktree <the main checkout>`.
    c = StartCase()
    try:
        for name, text in (("no output", ""), ("another first line", "worktree /elsewhere\nHEAD 0\n")):
            saved, PS.git = PS.git, (lambda args, cwd, text=text: text)
            try:
                PS.worktree_snapshot(str(c.main))
                ok = False
            except PS.NotRun:
                ok = True
            finally:
                PS.git = saved
            check("fail closed: a worktree list with %s can't be read" % name, ok)
    finally:
        c.close()
    # A create reply that names a worktree already there before the create.
    c = StartCase()
    try:
        git("worktree", "add", "-q", "-b", "pre", str(c.wt), cwd=c.main)
        c.set(create_reply_path=str(c.wt))
        rc, out, _ = c.start()
        check("fail closed: a create reply naming a worktree already there touches nothing in it", rc == 1
              and one_start(out, "START: PARTLY STARTED unknown: the create reply names %s, which was already a worktree"
                            % c.wt) and c.names() == ["worktree create"], out + repr(c.names()))
    finally:
        c.close()
    # A create reply that names a new folder under another name.
    c = StartCase()
    try:
        other = c.ws / "something-else"
        other.mkdir()
        c.set(create_reply_path=str(other))
        rc, out, _ = c.start()
        check("fail closed: a create reply naming a folder under another name touches nothing in it", rc == 1
              and one_start(out, "START: PARTLY STARTED unknown: the create reply names %s, which is not a worktree named"
                            % other) and c.names() == ["worktree create"], out + repr(c.names()))
    finally:
        c.close()
    # A create reply that names a checkout of another repository under the right name.
    c = StartCase()
    try:
        stranger = c.ws / "vil-7-test"
        stranger.mkdir()
        git("init", "-q", "-b", "main", cwd=stranger)
        c.set(create_reply_path=str(stranger))
        rc, out, _ = c.start()
        check("fail closed: a create reply naming another repository's checkout is PARTLY STARTED, no session",
              rc == 1 and one_start(out, "START: PARTLY STARTED worktree %s, no session: the new worktree's main checkout is"
                                    % stranger) and c.names() == ["worktree create"], out + repr(c.names()))
    finally:
        c.close()
    # A lost launch reply whose operation id isn't one word: no relaunch line.
    c = StartCase(launch="fail", op_id="op 9; rm")
    try:
        rc, out, _ = c.start()
        check("fail closed: a lost launch reply with an operation id that isn't one word prints no relaunch line",
              rc == 1 and "relaunch after a lost reply" not in out
              and one_start(out, "START: PARTLY STARTED worktree %s, session unknown: the launch failed" % c.wt), out)
    finally:
        c.close()


def test_resume_refusals():
    c = StartCase(setup="exit 5")
    try:
        c.start()
        gd = Path(subprocess.check_output(["git", "-C", str(c.wt), "rev-parse", "--absolute-git-dir"], text=True).strip())
        attempts = lambda: len(list((gd / "dv-setup").glob("attempt-*.log")))
        before = attempts()
        cases = [
            ("an agent listed in the worktree", dict(agents=[{"orcaSessionId": "s-9"}]), (), "agents: Orca lists 1"),
            ("an agent list that can't be read", dict(agents=[{"kind": "chat"}]), (), "agents: the agent list can't be read"),
            ("an empty agent list that is truncated", dict(agents_result={"agents": [], "truncated": True,
             "hostScope": {"hostIds": ["local"], "omittedHostIds": []}}), (), "agents: the agent list can't be read"),
            ("an empty agent list with an omitted host", dict(agents_result={"agents": [], "truncated": False,
             "hostScope": {"hostIds": ["local"], "omittedHostIds": ["h2"]}}), (), "agents: the agent list can't be read"),
            ("an empty agent list that doesn't say it is whole", dict(agents_result={"agents": []}), (),
             "agents: the agent list can't be read"),
            ("another ticket's link", dict(link="VIL-8"), (), "worktree"),
            ("another repoId", dict(main_repo_id="repo-2"), (), "worktree"),
            ("--retry-launch on a setup that did not pass", {}, ("--retry-launch", "op-9"), "setup"),
        ]
        for name, scen, extra, word in cases:
            c.scenario.pop("agents_result", None)
            c.set(agents=[], link="VIL-7", main_repo_id="repo-1")
            c.set(**scen)
            c.clear()
            rc, out, _ = c.resume(*extra)
            check("resume, nothing changed: " + name, rc == 2
                  and one_start(out, "START: NOT STARTED " + word) and "nothing was changed" in last(out)
                  and attempts() == before and "agent launch" not in c.names(), out + repr(c.names()))
        (c.main / "AGENTS.md").write_text("no line\n")
        c.set(agents=[], link="VIL-7", main_repo_id="repo-1")
        c.clear()
        rc, out, _ = c.resume()
        check("resume, nothing changed: the gate off", rc == 2 and one_start(out, "START: NOT STARTED gate:")
              and c.calls() == [], out)
    finally:
        c.close()


def test_start_interrupted():
    """SIGTERM, SIGINT and SIGHUP to start while setup runs, and a resume while another setup runs there."""
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        name = signal.Signals(sig).name
        c = StartCase(setup=HOLD)
        p = None
        try:
            p = background(*c.start_args(), env=c.env())
            child = pid_in(c.wt / "child.pid")
            os.kill(p.pid, sig)
            out, _ = p.communicate(timeout=30)
            check("start, %s in setup: no Manager, PARTLY STARTED, its group stopped" % name, p.returncode == 1
                  and "SETUP: FAILED interrupted by %s" % name in out and "SHELL: left open: setup did not pass" in out
                  and one_start(out, "START: PARTLY STARTED worktree %s, no session: setup did not pass" % c.wt)
                  and "agent launch" not in c.names() and child is not None and child_gone(child),
                  out + repr(c.names()))
        finally:
            if p is not None and p.poll() is None:
                p.kill()
                p.wait()
            c.close()
    hold = 'if [ -e "$ORCA_ROOT_PATH/../hold" ]; then\n' + "\n".join("  " + x for x in HOLD.split("\n")) + "\nelse\n  exit 1\nfi"
    c = StartCase(setup=hold)
    p = None
    try:
        rc, out, _ = c.start()
        (c.root / "hold").write_text("x")
        p = background("run", "--worktree", str(c.wt), env=c.env())
        child = pid_in(c.wt / "child.pid")
        c.clear()
        rc, out, _ = c.resume()
        rdir = Path(subprocess.check_output(["git", "-C", str(c.wt), "rev-parse", "--absolute-git-dir"],
                                            text=True).strip()) / "dv-setup"
        logs = sorted(x.name for x in rdir.glob("attempt-*.log"))
        check("resume while another setup runs there: NOT STARTED at the lock, no orca call, no second setup",
              rc == 2 and one_start(out, "START: NOT STARTED lock: another setup run holds")
              and out.rstrip().endswith("nothing was changed") and c.names() == []
              and logs == ["attempt-1.log", "attempt-2.log"] and child is not None and p.poll() is None,
              out + repr(logs) + repr(c.names()))
        os.kill(p.pid, signal.SIGTERM)
        p.communicate(timeout=30)
        check("resume while another setup runs there: that setup is then stopped by its own SIGTERM",
              child is not None and child_gone(child))
    finally:
        if p is not None and p.poll() is None:
            p.kill()
            p.wait()
        c.close()


def launches(c):
    return sum(1 for x in c.calls() if x[:2] == ["agent", "launch"])


def wait_for_call(c, name, secs=20):
    for _ in range(int(secs * 10)):
        if name in c.names():
            return True
        time.sleep(0.1)
    return False


def test_lock_across_start_and_resume():
    """A resume holds the worktree's lock from just after it finds the worktree's top level, and a
    start from just after its create, each to its end."""
    gated = 'if [ -e "$ORCA_ROOT_PATH/../ok" ]; then echo set-up; else exit 1; fi'
    # Two resumes at once, after a setup that did not pass: exactly one launches.
    c = StartCase(setup=gated)
    ps = []
    try:
        rc, out, _ = c.start()
        (c.root / "ok").write_text("x")
        c.set(sleep_launch=2)
        c.clear()
        ps = [background(*c.resume_args(), env=c.env()) for _ in range(2)]
        outs = [p.communicate(timeout=60)[0] for p in ps]
        started = [o for o in outs if one_start(o, "START: started worktree %s" % c.wt)]
        refused = [o for o in outs if one_start(o, "START: NOT STARTED lock: another setup run holds")]
        check("lock: two resumes at once, exactly one sets up and launches, the other stops at the lock",
              len(started) == 1 and len(refused) == 1 and launches(c) == 1
              and refused[0].rstrip().endswith("nothing was changed"), "\n---\n".join(outs) + repr(c.names()))
    finally:
        for p in ps:
            if p.poll() is None:
                p.kill()
                p.wait()
        c.close()
    # A resume while another resume's launch is still waiting for its reply: the lock is still held.
    c = StartCase(setup=gated)
    p = None
    try:
        c.start()
        (c.root / "ok").write_text("x")
        c.set(sleep_launch=3)
        c.clear()
        p = background(*c.resume_args(), env=c.env())
        seen = wait_for_call(c, "agent launch")
        rc, out, _ = c.resume()
        first_out = p.communicate(timeout=60)[0]
        check("lock: a resume during another resume's launch stops at the lock, and only one launches",
              seen and rc == 2 and one_start(out, "START: NOT STARTED lock: another setup run holds")
              and one_start(first_out, "START: started worktree %s" % c.wt) and launches(c) == 1,
              out + "\n---\n" + first_out + repr(c.names()))
    finally:
        if p is not None and p.poll() is None:
            p.kill()
            p.wait()
        c.close()
    # A run while a start's launch is still waiting for its reply: the start holds the lock.
    c = StartCase(sleep_launch=3)
    p = None
    try:
        p = background(*c.start_args(), env=c.env())
        seen = wait_for_call(c, "agent launch")
        rc, out, _ = run_script("run", "--worktree", str(c.wt), env=c.env())
        start_out = p.communicate(timeout=60)[0]
        check("lock: a run during a start's launch is NOT RUN, and the start goes on to started",
              seen and rc == 2 and first(out).startswith("SETUP: NOT RUN another setup run holds")
              and one_start(start_out, "START: started worktree %s, chat sess-1" % c.wt), out + "\n---\n" + start_out)
    finally:
        if p is not None and p.poll() is None:
            p.kill()
            p.wait()
        c.close()
    # A held lock stops a resume, the --retry-launch one included, before any orca call.
    c = StartCase(setup=gated)
    try:
        c.start()
        rdir = Path(subprocess.check_output(["git", "-C", str(c.wt), "rev-parse", "--absolute-git-dir"],
                                            text=True).strip()) / "dv-setup"
        with open(rdir / "lock", "a") as lk:
            fcntl.flock(lk.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            for name, extra in (("resume", ()), ("resume --retry-launch", ("--retry-launch", "op-9"))):
                c.clear()
                rc, out, _ = c.resume(*extra)
                check("lock: %s with the lock held is NOT STARTED, no orca call" % name, rc == 2
                      and one_start(out, "START: NOT STARTED lock: another setup run holds")
                      and out.rstrip().endswith("nothing was changed") and c.names() == [], out + repr(c.names()))
    finally:
        c.close()
    # A start that can't take the new worktree's lock: PARTLY STARTED, no session, no launch.
    c = StartCase()
    try:
        def busy(git_dir):
            raise PS.NotRun("another setup run holds %s/dv-setup/lock (test)" % git_dir)

        rc, out = c.inproc(c.start_args(), patches={"take_lock": busy})
        check("lock: a start that can't take the new worktree's lock is PARTLY STARTED, no session",
              rc == 1 and one_start(out, "START: PARTLY STARTED worktree %s, no session: another setup run holds" % c.wt)
              and "agent launch" not in c.names() and "terminal list" not in c.names(), out + repr(c.names()))
    finally:
        c.close()


def test_nothing_to_run():
    r = Repo()
    try:
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("nothing to run: no orca.yaml", rc == 0 and first(out) == "SETUP: ok (nothing to run: no orca.yaml)", out)
        (r.wt / "orca.yaml").write_text("# setup comes later\n")
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("nothing to run: an orca.yaml of comments only", rc == 0 and first(out) ==
              "SETUP: ok (nothing to run: orca.yaml holds no setup script)" and r.result().get("attempt") == 2, out)
        (r.wt / "orca.yaml").write_text("foo: 1\n")
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("fail closed: an orca.yaml with another key and no scripts is NOT RUN", rc == 2
              and first(out).startswith("SETUP: NOT RUN orca.yaml line 1:"), out)
    finally:
        r.close()
    r = Repo()
    try:
        r.yaml("echo hi")
        git("add", "orca.yaml", cwd=r.wt)
        git("commit", "-q", "-m", "orca.yaml", cwd=r.wt)
        (r.wt / "orca.yaml").unlink()
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("fail closed: an orca.yaml in HEAD but missing from the worktree is NOT RUN", rc == 2
              and first(out) == "SETUP: NOT RUN orca.yaml is in the worktree's HEAD but missing from the worktree", out)
    finally:
        r.close()


def test_not_run():
    r = Repo()
    try:
        (r.wt / "orca.yaml").write_text("scripts:\n  setup: echo hi\n")
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("NOT RUN: an orca.yaml it can't read", rc == 2 and first(out).startswith("SETUP: NOT RUN orca.yaml line 2")
              and not r.rdir.exists(), out)
        r.yaml("echo hi")
        sub = r.wt / "sub"
        sub.mkdir()
        rc, out, _ = run_script("run", "--worktree", str(sub))
        check("NOT RUN: a subdirectory", rc == 2 and "is not a checkout's top level" in first(out), out)
        plain = r.root / "plain"
        plain.mkdir()
        rc, out, _ = run_script("run", "--worktree", str(plain))
        check("NOT RUN: not a checkout", rc == 2 and first(out).startswith("SETUP: NOT RUN git rev-parse"), out)
        rc, out, _ = run_script("run", "--worktree", str(r.root / "missing"))
        check("NOT RUN: no such directory", rc == 2 and first(out).startswith("SETUP: NOT RUN no such directory"), out)
        r.rdir.mkdir(parents=True, exist_ok=True)
        with open(r.rdir / "lock", "a") as lk:
            fcntl.flock(lk.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("NOT RUN: a held lock", rc == 2 and "another setup run holds" in first(out)
              and not (r.rdir / "attempt-1.log").exists(), out)
        rc, out, _ = run_script("run", "--worktree", str(r.wt), "--timeout", "0")
        check("NOT RUN: a bad --timeout", rc == 2 and first(out).startswith("SETUP: NOT RUN --timeout"), out)
        rc, out, _ = run_script("run")
        check("NOT RUN: bad arguments", rc == 2 and first(out).startswith("SETUP: NOT RUN bad arguments:"), out)
        rc, out, _ = run_script()
        check("NOT RUN: no command", rc == 2 and first(out).startswith("SETUP: NOT RUN no command"), out)
    finally:
        r.close()


def test_main_checkout():
    r = Repo()
    try:
        r.yaml('printf \'%s\\n\' "$ORCA_ROOT_PATH" "$ORCA_WORKTREE_PATH" > "$ORCA_WORKTREE_PATH/env.out"',
               where=r.main)
        rc, out, _ = run_script("run", "--worktree", str(r.main))
        env = (r.main / "env.out").read_text().split("\n")
        check("main checkout: runs, root and worktree are both it", rc == 0 and first(out) == "SETUP: ok"
              and env[:2] == [str(r.main), str(r.main)], out + repr(env))
    finally:
        r.close()


def main() -> int:
    test_gate()
    test_reader()
    test_success()
    test_failure_and_retry()
    test_timeout()
    test_failures_after_the_log_opens()
    test_setup_env()
    test_interrupted()
    test_lock_stays_with_the_setup()
    test_late_signal()
    test_nothing_to_run()
    test_not_run()
    test_main_checkout()
    test_start()
    test_start_close_ids()
    test_start_contract()
    test_start_not_started()
    test_start_failures()
    test_resume_refusals()
    test_fail_closed_start()
    test_start_interrupted()
    test_lock_across_start_and_resume()
    print()
    if failures:
        print("%d FAILED: %s" % (len(failures), ", ".join(failures)))
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
