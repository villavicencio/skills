#!/usr/bin/env python3
"""Checks that seven of dv:director-mode's blocks take their inputs byte for byte (VIL-1303).

The Director fills these blocks with values from a closeout note's header or an Orca receipt:

  1. the supervised start's setup block ("- Finish the setup with one block"): <dispatch id>,
     <ticket id>
  2. "**The worktree process scan.**": <worktree path>, <claude pid>
  3. "**The handoff check.**": <worktree path>
  4. "#### Release a supervised Manager chat": <worktree path>, <claude pid>, <note timestamp>
  5. "**The standing-yes pairing.**": <note path>
  6. "#### The note's session check": <worktree path>, <note path>
  7. "**The hold recheck.**": <wrapper pid>, <wrapper start time>, <claude pid>,
     <claude start time>

Each block used to assign them in double quotes (`W="<worktree path>"`), so a value holding `$`,
a backtick, `$()` or a quote was expanded or run by the shell before the block checked
anything. Each now reads them with `IFS= read -r` from a quoted here-document, as the transcript
test does. These checks cut each block's input part from the shipped SKILL.md, never a copy: the
block's first line and, when that line opens a here-document, every line through the line that
ends it. They fill the placeholders, add a probe that prints each variable (NUL-terminated), and
run that under bash, which is required (with no bash on PATH the test fails), and under zsh when
it is installed (Claude Code's Bash tool runs zsh), in an empty directory with a stand-in HOME:

  a. hostile values, a different one for each placeholder, holding a leading space, a tab, two
     spaces in a row, $HOME and ${HOME}, a backtick command and a $() command that would each
     create a file, $(( )), both quote kinds, backslashes (one at the very end, which a read
     without -r takes as a line continuation), ;, *, ! and ~: each variable holds its value
     exactly, the run exits 0 with nothing on stderr, and no file appears anywhere under the
     run's directory or HOME
  b. command values with no quote or backslash ($HOME, a backtick command, a $() command), the
     shape a double-quoted assignment runs rather than failing to parse: the same checks
  c. plain values: each variable holds its value
  d. each placeholder in turn left empty (an empty line): that variable is empty and every
     other one still holds its own value
  e. a control, so the checks can't pass vacuously: written into a double-quoted assignment of
     the block's variables (the old form), the hostile values are caught, and the command
     values make their files

Static checks: each block names each of its placeholders exactly once, inside its input part,
and no line of the SKILL.md assigns a placeholder in double quotes (`^[A-Z_]+="<`).

Every value is hand-written: no real paths or ids. Stdlib only, no network.

    python3 tooling/evals/test_director_block_inputs.py

Exits non-zero on any failure. It takes one optional argument, the path of another SKILL.md to
test in place of the shipped one, which lets you prove the test is load-bearing: point it at a
copy where any one block is put back to its double-quoted assignment and it fails.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_MD = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "SKILL.md"
WT = "/work/space/skills/vil-0000-example"

# (block, the line it follows, ((placeholder, the block's variable, a plain value), ...))
BLOCKS = (
    ("setup block", "- Finish the setup with one block",
     (("<dispatch id>", "D", "dispatch-0000_example"), ("<ticket id>", "T", "VIL-0000"))),
    ("process scan", "**The worktree process scan.**",
     (("<worktree path>", "W", WT), ("<claude pid>", "T", "40000"))),
    ("handoff check", "**The handoff check.**",
     (("<worktree path>", "W", WT),)),
    ("supervised release", "#### Release a supervised Manager chat",
     (("<worktree path>", "W", WT), ("<claude pid>", "CP", "40000"),
      ("<note timestamp>", "NT", "20261128T120000Z"))),
    ("standing-yes pairing", "**The standing-yes pairing.**",
     (("<note path>", "N", "/work/notes/closeout-0000.txt"),)),
    ("note's session check", "#### The note's session check",
     (("<worktree path>", "W", WT), ("<note path>", "N", "/work/notes/closeout-0000.txt"))),
    ("hold recheck", "**The hold recheck.**",
     (("<wrapper pid>", "WP", "40001"), ("<wrapper start time>", "WS", "Sat Dec  5 22:00:58 2026"),
      ("<claude pid>", "CP", "40000"), ("<claude start time>", "CS", "Sat Dec  5 22:00:59 2026"))),
)

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        failures.append(name + (f"\n     {detail}" if detail else ""))


def bash_block_after(md: str, anchor: str) -> str:
    """The first ```bash block after the one line that starts with `anchor`, before any heading."""
    lines = md.splitlines()
    starts = [i for i, l in enumerate(lines) if l.startswith(anchor)]
    if len(starts) != 1:
        raise SystemExit(f"FAILED: {len(starts)} lines start with {anchor!r} in SKILL.md, not 1")
    body: list[str] = []
    inside = False
    for line in lines[starts[0] + 1:]:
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
    raise SystemExit(f"FAILED: no closed ```bash block after {anchor!r} before the next heading")


def input_part(block: str, what: str) -> str:
    """The block's first line, and through the end of the here-document that line opens."""
    lines = block.splitlines()
    m = re.search(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1\s*$", lines[0])
    if not m:
        return lines[0] + "\n"
    end = next((i for i in range(1, len(lines)) if lines[i] == m.group(2)), None)
    if end is None:
        raise SystemExit(f"FAILED: the {what}'s here-document has no {m.group(2)} line")
    return "\n".join(lines[: end + 1]) + "\n"


def hostile(i: int) -> str:
    return (f" /work/v{i} $HOME ${{HOME}} `touch ran-{i}-tick` $(touch ran-{i}-paren) $((6*7))"
            f" \"dq\" 'sq' a\\b\\\\c ; * ! ~ tab\there  end\\")


def commands(i: int) -> str:
    return f"/work/c{i} $HOME `touch ran-{i}-tick` $(touch ran-{i}-paren)"


def run(shell: str, part: str, fills: list[tuple[str, str, str]], root: Path):
    """Fill the input part, add the probe, run it; (exit code, stdout, stderr, files made)."""
    script = part
    for ph, _var, value in fills:
        script = script.replace(ph, value)
    script += "printf '%s\\0'" + "".join(f' "${var}"' for _ph, var, _v in fills) + "\n"
    for d in ("cwd", "home"):
        shutil.rmtree(root / d, ignore_errors=True)
        (root / d).mkdir()
    env = {"HOME": str(root / "home"), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LC_ALL": "C"}
    p = subprocess.run([shell, "-c", script], cwd=root / "cwd", env=env, capture_output=True,
                       timeout=30)
    made = sorted(str(f.relative_to(root)) for f in root.rglob("*")
                  if f.relative_to(root).parts not in (("cwd",), ("home",)))
    return p.returncode, p.stdout, p.stderr, made


def expect(label: str, got, fills: list[tuple[str, str, str]]) -> None:
    code, out, err, made = got
    want = b"".join(v.encode() + b"\0" for _ph, _var, v in fills)
    fields = out.split(b"\0")[:-1] if out.endswith(b"\0") else [out]
    detail = f"exit {code}; stderr {err.decode(errors='replace').strip()!r}"
    check(f"{label}: exits 0 with nothing on stderr", code == 0 and not err, detail)
    check(f"{label}: nothing ran (no file was made)", not made, ", ".join(made))
    for n, (ph, var, value) in enumerate(fills):
        have = fields[n].decode(errors="replace") if n < len(fields) else "<missing>"
        check(f"{label}: {var} ({ph}) holds exactly {value!r}",
              out == want and have == value, f"got {have!r}; {detail}")


def scenario(shell: str, name: str, block: str, spec, root: Path) -> None:
    tag = f"[{Path(shell).name}] {name}"
    part = input_part(block, name)
    plain = [(ph, var, v) for ph, var, v in spec]
    bad = [(ph, var, hostile(i)) for i, (ph, var, _v) in enumerate(spec)]
    cmds = [(ph, var, commands(i)) for i, (ph, var, _v) in enumerate(spec)]
    # a. hostile values
    expect(f"{tag} a. hostile values", run(shell, part, bad, root), bad)
    # b. command values
    expect(f"{tag} b. command values", run(shell, part, cmds, root), cmds)
    # c. plain values
    expect(f"{tag} c. plain values", run(shell, part, plain, root), plain)
    # d. each value empty in turn
    for j, (ph, _var, _v) in enumerate(spec):
        fills = [(p, var, "" if k == j else v) for k, (p, var, v) in enumerate(spec)]
        expect(f"{tag} d. {ph} empty", run(shell, part, fills, root), fills)
    # e. control: the old double-quoted assignment of the same variables is caught
    old = "; ".join(f'{var}="{ph}"' for ph, var, _v in spec) + "\n"
    code, out, err, made = run(shell, old, bad, root)
    want = b"".join(v.encode() + b"\0" for _ph, _var, v in bad)
    check(f"{tag} e. control: a double-quoted assignment of the hostile values is caught",
          code != 0 or err or made or out != want, "the probe saw no difference")
    code, out, err, made = run(shell, old, cmds, root)
    ran = {f"cwd/ran-{i}-{k}" for i in range(len(spec)) for k in ("tick", "paren")}
    check(f"{tag} e. control: a double-quoted assignment of the command values runs them",
          ran <= set(made), f"files made: {made}")


def main() -> int:
    skill_md = Path(sys.argv[1]) if len(sys.argv) > 1 else SKILL_MD
    md = skill_md.read_text()
    assigned = [l for l in md.splitlines() if re.match(r'^[A-Z_]+="<', l)]
    check("no line assigns a placeholder in double quotes (^[A-Z_]+=\"<)", not assigned,
          "\n     ".join(assigned))
    blocks = []
    for name, anchor, spec in BLOCKS:
        block = bash_block_after(md, anchor)
        part = input_part(block, name)
        for ph, _var, _v in spec:
            n = block.count(ph)
            check(f"the {name} names {ph} once", n == 1, f"found {n}")
            check(f"the {name} reads {ph} in its input part", ph in part, part.rstrip())
        blocks.append((name, block, spec))
    bash, zsh = shutil.which("bash"), shutil.which("zsh")
    if not bash:
        raise SystemExit("FAILED: no bash on PATH, so no block's input part could run")
    shells = [bash] + ([zsh] if zsh else [])
    root = Path(tempfile.mkdtemp(prefix="director-inputs-")).resolve()
    try:
        for shell in shells:
            for name, block, spec in blocks:
                scenario(shell, name, block, spec, root)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if failures:
        print(f"FAILED: {len(failures)} check(s)")
        for f in failures:
            print("  -", f)
        return 1
    print(f"ok: the {len(blocks)} blocks take their inputs unchanged under "
          f"{', '.join(Path(s).name for s in shells)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
