#!/usr/bin/env python3
"""Runs dv:director-mode's plain_setup.py (2b's plain-setup start) against throwaway git
repositories, never a real Orca worktree.

Each run case gets a temp root holding a main checkout with one commit and a linked worktree
(`git worktree add`), with the orca.yaml the case needs written into the worktree. Each start and
resume case gets a main checkout that opts in (AGENTS.md) with orca.yaml committed, and a fake
`orca` (ORCA_CLI_COMMAND) that answers worktree create (making a real `git worktree add`), agent
launch, terminal list, terminal close, agent list and worktree show in the reply shapes Orca
1.4.277 gave on hal, and logs every call. The script runs as a subprocess, as the skill runs it
(`python3 -I plain_setup.py ...`).

Checked (each name below is printed with ok or FAIL):
  - gate: on for a `Worktree setup: plain process` line in AGENTS.md or CLAUDE.md, after any
    list marker, with trailing text; off with no line, another value, `plain processes`, a
    second line that disagrees (in either file), another case, and an AGENTS.md it can't read;
    this repository's own AGENTS.md reads on
  - the orca.yaml reader: this repository's orca.yaml gives its script, unindented, ending in
    one newline; `|-`; blank and comment lines inside the script kept; trailing blank lines
    dropped; the script ends at the next key under `scripts` or the next top-level key; CRLF;
    a comment after `|`; no `scripts`, no `setup` and an empty script are nothing to run; a
    plain, quoted or folded scalar, a flow mapping, a tab-indented line, a script that starts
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
    stopped: a background child that ignores SIGTERM is killed after bash, the leader, has exited
  - failures after the log opens (a runner it can't write, bash that can't start) are
    `SETUP: FAILED <cause>` with result.json saved, its note naming the cause, and the log named
  - nothing to run (no orca.yaml, or none under scripts) is `SETUP: ok`, with the reason
  - NOT RUN, exit 2, nothing run: an orca.yaml it can't read, a subdirectory, a directory that
    isn't a checkout, a path that doesn't exist, a held lock, a bad --timeout and bad arguments
  - start: create (--setup skip, the ticket link, no agent or model), setup, then a claude chat
    launch, in that order, with the prompt passed unchanged and --model/--effort on the launch
    only; with Orca 1.4.277's create reply (no terminal named) the default shell is left open,
    guard (b); with a reply that names it, the shell is closed only when guards (a)-(c) hold, and
    left open or reported unconfirmed for a launch that is not a chat, a create terminal that is
    the chat's, a terminal list with the chat, two terminals, another terminal, a list that isn't
    whole, and a close reply with ptyKilled false
  - start, nothing created and no orca call: an empty prompt, a NUL in it, a bad name or ticket,
    --model without --effort, a model of two words, --timeout over 300, a linked worktree as
    --repo, an Orca CLI that can't be found, the gate off
  - start: a failed create is NOT STARTED, or PARTLY STARTED when it left a worktree; a setup
    that did not pass starts no launch and prints the resume command; a failed launch is PARTLY
    STARTED with the --retry-launch command
  - resume: reruns setup in the same worktree (attempt 2) and launches, guard (b) never holding,
    no second worktree; --retry-launch relaunches with no setup and no agent list; nothing changes
    for an agent listed there, another ticket's link, another repoId, --retry-launch on a setup
    that did not pass, and the gate off
  - the main checkout itself runs too, with ORCA_ROOT_PATH and ORCA_WORKTREE_PATH both it

Stdlib only, no network. Needs git and bash.

    python3 tooling/evals/test_plain_setup.py [path/to/plain_setup.py]
"""

from __future__ import annotations

import fcntl
import importlib.util
import json
import os
import shlex
import shutil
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
        ("ends at the next key under scripts", "scripts:\n  setup: |\n    a\n  archive: |\n    b\n", "a\n"),
        ("ends at the next top-level key", "scripts:\n  setup: |\n    a\nother: 1\n", "a\n"),
        ("archive first, then setup", "scripts:\n  archive: |\n    b\n  setup: |\n    a\n", "a\n"),
        ("CRLF", "scripts:\r\n  setup: |\r\n    a\r\n    b\r\n", "a\nb\n"),
        ("a comment after |", "scripts:\n  setup: |  # why\n    a\n", "a\n"),
        ("other top-level keys first", "# top\nfoo: 1\nscripts:\n  setup: |\n    a\n", "a\n"),
        ("a comment line under scripts", "scripts:\n  # note\n  setup: |\n    a\n", "a\n"),
    ]
    for name, text, want in ok_cases:
        kind, s = reads(text)
        check("reader: " + name, kind == "ok" and s == want, "%s %r" % (kind, s))
    none_cases = [
        ("no scripts", "foo: 1\n"),
        ("no setup under scripts", "scripts:\n  archive: |\n    b\n"),
        ("an empty script", "scripts:\n  setup: |\n\n"),
        ("an empty scripts", "scripts:\nfoo: 1\n"),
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
        ("a #! script", "scripts:\n  setup: |\n    #!/bin/sh\n    echo hi\n"),
        ("scripts twice", "scripts:\n  setup: |\n    a\nscripts:\n  setup: |\n    b\n"),
        ("setup twice", "scripts:\n  setup: |\n    a\n  setup: |\n    b\n"),
        ("a less-indented script line", "scripts:\n  setup: |\n      a\n     b\n"),
        ("keys indented unevenly", "scripts:\n    archive: |\n      b\n  setup: |\n    a\n"),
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


# ---------------------------------------------------------------- start and resume (fake orca)

FAKE_ORCA = r'''#!%s
import json, os, subprocess, sys
args = sys.argv[1:]
sc = json.load(open(os.environ["FAKE_ORCA_SCENARIO"]))
with open(os.environ["FAKE_ORCA_LOG"], "a") as fh:
    fh.write(json.dumps(args) + "\n")
def opt(name):
    return args[args.index(name) + 1] if name in args else None
def reply(obj, code=0):
    print(json.dumps(obj))
    sys.exit(code)
cmd = " ".join(args[:2])
if cmd == "worktree create":
    repo, name = opt("--repo")[5:], opt("--name")
    path = os.path.join(sc["ws"], name)
    if sc.get("create") != "fail" or sc.get("create_leaves"):
        subprocess.run(["git", "-C", repo, "worktree", "add", "-q", "-b", name, path], check=True,
                       capture_output=True)
    if sc.get("create") == "fail":
        reply({"ok": False, "error": {"code": "boom", "message": "create failed"}}, 1)
    res = {"worktree": {"path": path, "linkedLinearIssue": opt("--linear-issue")}}
    if sc.get("create_terminal"):
        res["terminal"] = {"handle": sc["create_terminal"]}
    reply({"ok": True, "result": res})
if cmd == "agent launch":
    with open(os.environ["FAKE_ORCA_LOG"] + ".prompt", "w") as fh:
        fh.write(opt("--prompt"))
    if sc.get("launch") == "fail":
        reply({"ok": False, "error": {"code": "launch_reply_lost", "message": "lost",
                                      "data": {"operationId": "op-9"}}}, 1)
    reply({"ok": True, "result": {"outcome": {"kind": sc.get("kind", "structured"), "sessionId": "sess-1",
           "handle": "structured-agent-session-sess-1", "tabId": "structured-agent-session-sess-1"},
           "receipt": {"detail": "Started a structured chat session, as requested."}, "operationId": "op-1"}})
if cmd == "terminal list":
    terms = sc.get("terminals", [{"handle": "term_shell", "tabId": "tab_shell"}])
    reply({"ok": True, "result": {"terminals": terms, "truncated": sc.get("truncated", False),
           "totalCount": len(terms), "hostScope": {"hostIds": ["local"], "omittedHostIds": []}}})
if cmd == "terminal close":
    reply({"ok": True, "result": {"close": {"handle": opt("--terminal"), "tabId": "tab_shell",
           "closeMode": "tab", "ptyKilled": sc.get("pty_killed", True)}}})
if cmd == "agent list":
    reply({"ok": True, "result": {"agents": sc.get("agents", [])}})
if cmd == "worktree show":
    p = opt("--worktree")[5:]
    if p == sc["main"]:
        reply({"ok": True, "result": {"worktree": {"path": p, "repoId": sc.get("main_repo_id", "repo-1")}}})
    reply({"ok": True, "result": {"worktree": {"path": p, "repoId": "repo-1",
           "linkedLinearIssue": sc.get("link", "VIL-7")}}})
reply({"ok": False, "error": {"code": "unknown_command", "message": cmd}}, 2)
'''

PROMPT = "Scratch prompt with 'quotes', \"doubles\", $HOME, `ticks` and\na second line\n"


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

    def start(self, *extra, name="vil-7-test", ticket="VIL-7", env=None):
        return run_script("start", "--repo", str(self.main), "--name", name, "--ticket", ticket,
                          "--prompt-file", str(self.prompt), *extra, env=env or self.env())

    def resume(self, *extra, ticket="VIL-7"):
        return run_script("resume", "--worktree", str(self.wt), "--ticket", ticket,
                          "--prompt-file", str(self.prompt), *extra, env=self.env())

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


def test_start():
    c = StartCase()
    try:
        rc, out, _ = c.start()
        create = c.calls()[0] if c.calls() else []
        check("start: Orca 1.4.277's reply (no terminal named) starts the chat and leaves the shell",
              rc == 0 and last(out) == "START: started worktree %s, chat sess-1" % c.wt
              and "SHELL: left open: guard (b): worktree create's reply named no terminal handle" in out
              and c.names() == ["worktree create", "agent launch"], out + repr(c.names()))
        check("start: create is --setup skip with the ticket link and no agent or model",
              "--setup" in create and create[create.index("--setup") + 1] == "skip"
              and create[create.index("--linear-issue") + 1] == "VIL-7"
              and "--agent" not in create and "--model" not in create, repr(create))
        launch = c.calls()[1] if len(c.calls()) > 1 else []
        check("start: launch is a claude chat in the new worktree",
              launch[:2] == ["agent", "launch"] and "path:%s" % c.wt in launch
              and launch[launch.index("--surface") + 1] == "chat"
              and launch[launch.index("--agent") + 1] == "claude", repr(launch))
        sent = Path(str(c.log) + ".prompt").read_text() if Path(str(c.log) + ".prompt").exists() else None
        check("start: the prompt reaches the launch unchanged (quotes, $, backticks, lines)",
              sent == PROMPT.rstrip("\n"), repr(sent))
        check("start: setup ran before the launch", "SETUP: ok" in out
              and out.index("SETUP: ok") < out.index("LAUNCH:") and c.wt.joinpath(".git").exists(), out)
    finally:
        c.close()
    cases = [
        ("closes the create reply's own shell when (a)-(c) hold", dict(create_terminal="term_shell"),
         "SHELL: closed term_shell", ["worktree create", "agent launch", "terminal list", "terminal close"]),
        ("(c) ptyKilled false: the close is not confirmed", dict(create_terminal="term_shell", pty_killed=False),
         "SHELL: close not confirmed: guard (c)", ["worktree create", "agent launch", "terminal list", "terminal close"]),
        ("(b) the chat in the terminal list: never holds",
         dict(create_terminal="term_shell", terminals=[{"handle": "term_shell", "tabId": "tab_shell"},
              {"handle": "structured-agent-session-sess-1", "tabId": "structured-agent-session-sess-1"}]),
         "SHELL: left open: guard (b) can never hold: the Manager chat shows in the terminal list",
         ["worktree create", "agent launch", "terminal list"]),
        ("(b) two terminals", dict(create_terminal="term_shell",
         terminals=[{"handle": "term_shell", "tabId": "t1"}, {"handle": "term_other", "tabId": "t2"}]),
         "SHELL: left open: guard (b): the terminal list shows", ["worktree create", "agent launch", "terminal list"]),
        ("(b) another terminal than the create reply's", dict(create_terminal="term_shell",
         terminals=[{"handle": "term_other", "tabId": "t2"}]),
         "SHELL: left open: guard (b): the terminal list shows", ["worktree create", "agent launch", "terminal list"]),
        ("(b) a list that isn't whole", dict(create_terminal="term_shell", truncated=True),
         "SHELL: left open: guard (b): the terminal list is not whole", ["worktree create", "agent launch", "terminal list"]),
        ("(b) the create terminal is the chat's handle", dict(create_terminal="structured-agent-session-sess-1"),
         "SHELL: left open: guard (b): the create reply's terminal", ["worktree create", "agent launch"]),
        ("(a) a launch that is not a chat", dict(create_terminal="term_shell", kind="terminal"),
         "SHELL: left open: guard (a)", ["worktree create", "agent launch"]),
    ]
    for name, scen, want, calls in cases:
        c = StartCase(**scen)
        try:
            rc, out, _ = c.start()
            closes = [x for x in c.calls() if x[:2] == ["terminal", "close"]]
            ok = rc == 0 and want in out and c.names() == calls
            if closes:
                ok = ok and closes[0][closes[0].index("--terminal") + 1] == "term_shell" and "--tab" in closes[0]
            if scen.get("kind") == "terminal":
                ok = ok and last(out).startswith("START: started worktree %s, not a chat (terminal)" % c.wt)
            check("start, shell: " + name, ok, out + repr(c.names()))
        finally:
            c.close()
    c = StartCase()
    try:
        rc, out, _ = c.start("--model", "m-1", "--effort", "high")
        create, launch = (c.calls() + [[], []])[:2]
        check("start: --model and --effort go to the launch, not the create",
              rc == 0 and launch[launch.index("--model") + 1] == "m-1"
              and launch[launch.index("--effort") + 1] == "high" and "--model" not in create, repr(c.calls()))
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
            ("a --timeout over 300", None, ("--timeout", "301"), "timeout", {}),
        ]
        for name, prep, extra, word, kw in cases:
            c.prompt.write_text(PROMPT)
            if prep:
                prep()
            c.clear()
            rc, out, _ = c.start(*extra, **kw)
            check("start, nothing created: " + name, rc == 2 and last(out).startswith("START: NOT STARTED " + word)
                  and c.calls() == [] and list(c.ws.iterdir()) == [], out + repr(c.names()))
        c.prompt.write_text(PROMPT)
        c.clear()
        rc, out, _ = run_script("start", "--repo", str(linked), "--name", "vil-7-test", "--ticket", "VIL-7",
                                "--prompt-file", str(c.prompt), env=c.env())
        check("start, nothing created: a linked worktree as --repo", rc == 2
              and last(out).startswith("START: NOT STARTED repo:") and c.calls() == [], out)
        rc, out, _ = c.start(env=c.env(ORCA_CLI_COMMAND=str(c.root / "no-such-orca")))
        check("start, nothing created: an Orca CLI that can't be found", rc == 2
              and last(out).startswith("START: NOT STARTED orca:") and c.calls() == [], out)
        (c.main / "AGENTS.md").write_text("- Worktree setup: orca\n")
        rc, out, _ = c.start()
        check("start, nothing created: the gate off", rc == 2
              and last(out).startswith("START: NOT STARTED gate: PLAIN SETUP: off") and c.calls() == []
              and list(c.ws.iterdir()) == [], out)
    finally:
        c.close()


def test_start_failures():
    c = StartCase(create="fail")
    try:
        rc, out, _ = c.start()
        check("start: a failed create that left nothing is NOT STARTED", rc == 2
              and last(out).startswith("START: NOT STARTED create:") and c.names() == ["worktree create"], out)
    finally:
        c.close()
    c = StartCase(create="fail", create_leaves=True)
    try:
        rc, out, _ = c.start()
        check("start: a failed create that left a worktree is PARTLY STARTED", rc == 1
              and last(out) == "START: PARTLY STARTED worktree %s, session unknown: the create failed" % c.wt, out)
    finally:
        c.close()
    c = StartCase(setup="echo broke >&2\nexit 4")
    try:
        rc, out, _ = c.start()
        check("start: a setup that did not pass starts no Manager", rc == 1
              and "SETUP: FAILED exit 4" in out and "  broke" in out
              and last(out) == "START: PARTLY STARTED worktree %s, no session: setup did not pass" % c.wt
              and c.names() == ["worktree create"], out + repr(c.names()))
        check("start: it prints the resume command", ("resume --worktree %s --ticket VIL-7 --prompt-file %s"
              % (c.wt, c.prompt)) in out, out)
        # The retry, once the cause is fixed: same worktree, nothing created.
        (c.wt / "orca.yaml").write_text("scripts:\n  setup: |\n    echo fixed\n")
        c.clear()
        rc, out, _ = c.resume()
        res = json.loads((Path(subprocess.check_output(["git", "-C", str(c.wt), "rev-parse", "--absolute-git-dir"],
                                                       text=True).strip()) / "dv-setup" / "result.json").read_text())
        check("resume: reruns setup in the same worktree and launches", rc == 0
              and last(out) == "START: started worktree %s, chat sess-1" % c.wt and res.get("attempt") == 2
              and res.get("ok") is True
              and c.names() == ["worktree show", "worktree show", "agent list", "agent launch"], out + repr(c.names()))
        check("resume: guard (b) never holds without a create reply",
              "SHELL: left open: guard (b): this run made no worktree create reply" in out, out)
        wts = subprocess.check_output(["git", "-C", str(c.main), "worktree", "list"], text=True).strip().split("\n")
        check("resume: no second worktree", len(wts) == 2, repr(wts))
    finally:
        c.close()
    c = StartCase(launch="fail")
    try:
        rc, out, _ = c.start()
        check("start: a failed launch is PARTLY STARTED with the relaunch command", rc == 1
              and "LAUNCH: FAILED" in out and "--retry-launch op-9" in out
              and last(out) == "START: PARTLY STARTED worktree %s, session unknown: the launch failed" % c.wt, out)
        c.set(launch="ok")
        c.clear()
        rc, out, _ = c.resume("--retry-launch", "op-9")
        launch = [x for x in c.calls() if x[:2] == ["agent", "launch"]]
        check("resume --retry-launch: relaunches with the id, no setup and no agent list", rc == 0
              and c.names() == ["worktree show", "worktree show", "agent launch"]
              and launch and launch[0][launch[0].index("--retry-launch") + 1] == "op-9"
              and not any(x.startswith("SETUP:") for x in out.splitlines()), out + repr(c.names()))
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
            ("an agent listed in the worktree", dict(agents=[{"orcaSessionId": "s-9"}]), (), "agents"),
            ("another ticket's link", dict(link="VIL-8"), (), "worktree"),
            ("another repoId", dict(main_repo_id="repo-2"), (), "worktree"),
            ("--retry-launch on a setup that did not pass", {}, ("--retry-launch", "op-9"), "setup"),
        ]
        for name, scen, extra, word in cases:
            c.set(agents=[], link="VIL-7", main_repo_id="repo-1")
            c.set(**scen)
            c.clear()
            rc, out, _ = c.resume(*extra)
            check("resume, nothing changed: " + name, rc == 2
                  and last(out).startswith("START: NOT STARTED " + word) and attempts() == before
                  and "agent launch" not in c.names(), out + repr(c.names()))
        (c.main / "AGENTS.md").write_text("no line\n")
        c.set(agents=[], link="VIL-7", main_repo_id="repo-1")
        c.clear()
        rc, out, _ = c.resume()
        check("resume, nothing changed: the gate off", rc == 2 and last(out).startswith("START: NOT STARTED gate:")
              and c.calls() == [], out)
    finally:
        c.close()


def test_nothing_to_run():
    r = Repo()
    try:
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("nothing to run: no orca.yaml", rc == 0 and first(out) == "SETUP: ok (nothing to run: no orca.yaml)", out)
        (r.wt / "orca.yaml").write_text("foo: 1\n")
        rc, out, _ = run_script("run", "--worktree", str(r.wt))
        check("nothing to run: no scripts.setup", rc == 0 and first(out) ==
              "SETUP: ok (nothing to run: orca.yaml has no scripts.setup)" and r.result().get("attempt") == 2, out)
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
        check("NOT RUN: bad arguments", rc == 2 and first(out) == "SETUP: NOT RUN bad arguments", out)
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
    test_nothing_to_run()
    test_not_run()
    test_main_checkout()
    test_start()
    test_start_not_started()
    test_start_failures()
    test_resume_refusals()
    print()
    if failures:
        print("%d FAILED: %s" % (len(failures), ", ".join(failures)))
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
