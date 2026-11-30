#!/usr/bin/env python3
"""Runs dv:director-mode's plain_setup.py (2b's plain-setup start) against throwaway git
repositories, never a real Orca worktree.

Each run case gets a temp root holding a main checkout with one commit and a linked worktree
(`git worktree add`), with the orca.yaml the case needs written into the worktree. The script
runs as a subprocess, as the skill runs it (`python3 -I plain_setup.py ...`).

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
    stopped, a background child included
  - nothing to run (no orca.yaml, or none under scripts) is `SETUP: ok`, with the reason
  - NOT RUN, exit 2, nothing run: an orca.yaml it can't read, a subdirectory, a directory that
    isn't a checkout, a path that doesn't exist, a held lock, a bad --timeout and bad arguments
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


def test_timeout():
    r = Repo()
    try:
        r.yaml('sleep 60 &\necho $! > "$ORCA_WORKTREE_PATH/child.pid"\nsleep 60')
        t0 = time.monotonic()
        rc, out, _ = run_script("run", "--worktree", str(r.wt), "--timeout", "2")
        took = time.monotonic() - t0
        check("timeout: first line and exit 1", rc == 1 and first(out) == "SETUP: FAILED timed out after 2 s"
              and took < 30, "%s (%.1f s)" % (out, took))
        res = r.result()
        check("timeout: result.json", res.get("timedOut") is True and res.get("ok") is False, repr(res))
        pid = int((r.wt / "child.pid").read_text().strip())
        alive = True
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                alive = False
                break
            time.sleep(0.1)
        check("timeout: the background child stopped with its group", not alive, "pid %d" % pid)
    finally:
        r.close()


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
    test_nothing_to_run()
    test_not_run()
    test_main_checkout()
    print()
    if failures:
        print("%d FAILED: %s" % (len(failures), ", ".join(failures)))
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
