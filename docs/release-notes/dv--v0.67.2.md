# dv — v0.67.2

Patch release. Four of `dv:director-mode`'s bash blocks now read the values the Director fills in
with `IFS= read -r` from a quoted here-document, as its transcript test already does, instead of
taking them as double-quoted shell assignments. A value pasted from a closeout note's header or an
Orca receipt now reaches the block byte for byte, and nothing in it is expanded or run. Only
`dv:director-mode` changes. The other fifteen skills have no behaviour changes; their version
moves to `0.67.2` only because the suite is released as one plugin (and the `VERSION` in
`head_wait.py` and `head_request_check.py` with it).

Numbering: 0.67.2 follows 0.67.1 (skills PR 154), which follows 0.67.0 (skills PR 151); 0.67.1 is
the highest dv version on main when this branch was brought up to date with it.

Why: the blocks took their inputs as `W="<worktree path>"`, so a value holding `$`, a backtick,
`$(…)` or a quote was expanded or run by the shell, in the main checkout, before the block checked
anything: a worktree path such as `/tmp/x$(touch /tmp/pwned)` ran `touch` when the assignment line
ran. The transcript test was fixed the same way in skills PR 144. VIL-1303.

## Changed

- **`dv:director-mode`, four blocks.** Each now starts with
  `{ IFS= read -r <variable>; …; } <<'VALUES'`, one placeholder per line, then `VALUES`. The
  prose before each block says how to fill it, in the transcript test's words: write each value
  on its own line as it is, with no quotes or escapes, and don't run the block if a value has a
  line break in it. Each block's own checks on the values after the read are unchanged.
  - **The supervised start's setup block** (step 2a, "Finish the setup with one block"):
    `<dispatch id>` and `<ticket id>`, into `D` and `T`. A value with a line break: the chat takes
    the manual close and the worktree runs without its ticket link, as for a run with no
    `RESULT:` line.
  - **The worktree process scan** (check 4): `<worktree path>` and `<claude pid>`, into `W` and
    `T`; `U=$(id -u)` stays a computed value, on its own line after the read. An empty
    `<claude pid>` (after the chat is closed) is an empty line, and gives an empty `T` as before.
    A value with a line break: the check can't run, which fails it.
  - **The handoff check** (the closeout recheck): `<worktree path>`, into `W`. A path with a line
    break: with no `HANDOFF: pass` line, the recheck fails.
  - **The supervised release** ("Release a supervised Manager chat"): `<worktree path>`,
    `<claude pid>` and `<note timestamp>`, into `W`, `CP` and `NT`. A value with a line break:
    nothing is released; go on as for `RESULT: refused`.
- **README** and **plugin.json:** the version.

## Unchanged

- What each block does with its values after the read: the setup block's id checks, link and
  record; the scan's `ps` and `lsof` reads and its verdict; the handoff check's proof; the
  release's checks and release.
- The check under "After I close it" that passes `<wrapper pid>` and `<claude pid>` to `awk -v`
  in double quotes. It has its own ticket.
- Placeholders written into one-line commands in the prose (not in a block), such as
  `git -C "<worktree path>" …`.

## Known limits

- A value with a line break in it can't be passed; the prose says not to run the block then, as
  for the transcript test.
- A value that is the line `VALUES` alone would end the here-document early, as in the
  transcript test.

## Checked

- New `tooling/evals/test_director_block_inputs.py` cuts each of the four blocks' input part from
  the shipped `SKILL.md` (the first line and, when it opens a here-document, through its end),
  fills the placeholders, adds a probe that prints each variable, and runs it under bash, which
  it requires (it fails with no bash on PATH), and under zsh when it is installed:
  hostile values (a leading space, a tab, `$HOME`, `${HOME}`, a backtick command and a `$()`
  command that would each make a file, `$(( ))`, both quote kinds, backslashes with one at the
  very end, `;`, `*`, `!` and `~`), command values with no quote or backslash, plain values, and
  each value empty in turn all reach the block exactly, with exit 0, nothing on stderr and no file
  made. A control proves the checks can see the old form: the same values through a double-quoted
  assignment are caught, and the command values make their files. It also checks that each block
  names each placeholder once, inside its input part, and that no line of the `SKILL.md` assigns
  a placeholder in double quotes.
- Mutation, on scratch copies of the `SKILL.md`: the test fails when any one of the four blocks is
  put back to its double-quoted assignment (each time also on the run checks alone, not only on
  the static one), and on each block with an unquoted delimiter (`<<VALUES`), with `read` without
  `-r`, and with `read` without `IFS=`: 16 of 16 mutants fail.
- `tooling/evals/test_closeout_inherited_handoff.py` (which fills the handoff check's
  `<worktree path>` by string replace and checks it is named once) and
  `tooling/evals/test_director_owner_messages.py`: OK (bash, zsh).
