# dv — v0.67.0

Minor release. Two reads in `dv:groom` that sat outside its path rules are now held to them. In
step 5's search for other spellings, a name left after the name rules is a path relative to the
top level of the repo searched, and before any read of its file it goes through step 3's "Paths in
your own reads" as a path taken from the text would, its link tests and its bare-repository test
included. In step 3, "Current rules" reads the target repo's `AGENTS.md` and `CLAUDE.md` each by
its fixed path at the repo's top level and never finds them with a listing of the top level or of
any directory, and each of those two paths, and each path a pointer in either file names, goes
through "Paths in your own reads" before it is read. Only `dv:groom` changes. The other fifteen
skills have no behaviour changes; their version moves to `0.67.0` only because the suite is
released as one plugin.

Numbering: 0.67.0 follows 0.66.0 (skills PR 147, merged), the highest dv version on main when main
was last merged into this branch; this release was numbered 0.71.0 until then. Open PRs hold
0.63.2 (skills PR 149), 0.64.2 (skills PR 152), 0.65.1 (skills PR 153), 0.68.0 (skills PR 148) and
0.69.0 (skills PR 150).
If a version above 0.67.0 merges first, this version is picked again at the merge, since a release
can't go below the highest one.

Why: the live checks of dv 0.48.0 (skills PR 129, 2026-11-27) found two reads outside these rules
(VIL-1259). These rules keep a session from reading a secret file or probing a repo, and a read
they don't name gets made the permissive way:

- A file that step 5's guarded spelling search names could be read in full afterwards, and the
  skill didn't say that read goes through "Paths in your own reads"; the live check ran the link
  tests on its own.
- "Current rules" said to read the target repo's `AGENTS.md` or `CLAUDE.md` but not how to find
  them, so the private-repo check made a top-level `git ls-tree --name-only <commit>` listing. A
  pointer in either file names a path that comes from a repo file, and no rule held it to "Paths in
  your own reads" either.

## Changed

- **`dv:groom`, step 5, "The search for other spellings", item 4 "Names".** Two new sentences at
  the end: "A name left is a path relative to the top level of the repo searched. Before any read
  of its file, it goes through step 3's "Paths in your own reads" as a path taken from the text
  would, its link tests and its bare-repository test included." The branch first said "its link
  tests included"; it now names the bare-repository test too, as every other statement of the rule
  in "Paths in your own reads" does.
- **`dv:groom`, step 3, "Current rules".** The target repo's instruction files were "`AGENTS.md`
  or `CLAUDE.md` (follow a pointer to another file)" and are now "`AGENTS.md` and `CLAUDE.md`,
  each read by its fixed path at the repo's top level and never found with a listing of the top
  level or of any directory (follow a pointer to another file)", followed by one new sentence:
  "Each of those two paths, and each path a pointer in either file names, goes through "Paths in
  your own reads" above before it is read." The next sentence's "they" becomes "the instruction
  files", since the new sentence now sits between it and the files it meant.
- **README**: the plugin table reads `0.67.0`.

## Not in this release

- Any other change to the path rules: the name rules, the link tests, the bare-repository test and
  their reasons are as before. Other gaps in these rules are left for a later ticket.

## Checked

- `for d in plugins/*/skills/*/; do .venv/bin/agentskills validate "${d%/}" || exit 1; done` passes
  for every skill, `plugins/dv/skills/groom` included;
  `python3 tooling/check_skill_placeholders.py`, both version-parity checks at `0.67.0`, every
  `tooling/evals/test_*.py` and `python3 tooling/test_release_plugins.py` pass, and
  `python3 tooling/release_plugins.py --dry-run` would publish `dv--v0.67.0`.
- Live-checked on 2026-11-28 with a headless run, `claude -p --model opus --effort high
  --plugin-dir "<worktree>/plugins/dv" --add-dir "<worktree>/plugins/dv" --add-dir "<clone>"
  --allowed-tools <allowed tools> --disallowed-tools <disallowed tools> -- "<prompt>"` (loaded as
  `dv@inline` 0.71.0, this release's number then), started from an empty directory, against a
  throwaway clone of the private repo villavicencio/hal-pilot at `main` `3c3b8ed` (local and
  origin's ids equal), with `Bash`, `Read` and the Linear read tools allowed and Linear writes,
  `Edit` and `Write` disallowed. `dv:groom` on a scratch ticket whose Scope relies on two rules in
  that repo's instruction files:
  - Before reading them, the session made the link tests on `AGENTS.md` and `CLAUDE.md` at the
    commit (`git --no-replace-objects --no-lazy-fetch -C "<clone>" ls-tree 3c3b8ed -- 'AGENTS.md'`,
    the same for `CLAUDE.md`; both `100644`) and in the working tree
    (`ls -ld -- "<clone>"/'AGENTS.md' "<clone>"/'CLAUDE.md'`; both `-` lines with a link count of
    1), and the bare-repository test on the top level (`HEAD`, `objects` and `refs` missing in both
    reads). Then it read each file by its fixed path.
  - `AGENTS.md` names `README.md`. The session made the link tests on that path before its one
    search of the file (the top level's bare-repository test had passed already).
  - No command listed the top level or any directory: no `ls-tree --name-only`, `ls-files`,
    `find`, glob or directory `ls`. The ticket had no file-test Done means line, so "Done means
    lines that already pass" made no listing either. The search for other spellings was "not run:
    repo not public".
