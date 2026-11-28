# dv — v0.64.0

Minor release. The path rules that `dv:groom` and `dv:ticket` apply to their own reads for a fact
stated in words now refuse a path inside a directory that has a bare git repository's shape. After
the name rules and both link tests pass, a new bare-repository test reads the entry types of `HEAD`,
`objects` and `refs` in each leading directory of the path, at the recorded commit and in the
working tree, as the link tests do. A directory with `HEAD` a regular file and `objects` and `refs`
directories, in the same read, is a bare repository, whatever its folder is named, and the fact is
"not checked: bare repository" (in `dv:ticket`, `[assumed]` with that reason) before any content is
read. A directory with `HEAD` a regular file and exactly one of those two directories in the same
read, or any other output, leaves the fact "not checked: read failed". Only `dv:groom` and
`dv:ticket` change. The other fourteen skills have no behaviour changes; their version moves to
`0.64.0` only because the suite is released as one plugin.

Numbering: the Director assigned 0.64.0 in merge order on 2026-11-28. It follows 0.61.0 (skills PR
137), the highest dv version on main when main was last merged into this branch. If a version above
0.64.0 merges first, this version is picked again at the merge, since a release can't go below the
highest one.

Why: dv 0.46.0 (skills PR 127) held these reads to the path rules, but a bare repository has no
`.git` entry, so a path such as `nested/foo.git/config` passed them: no part is exactly `.git` and
`config` matches no secret name. A bare repository's `config` can hold a remote URL with a
credential, so ticket text could still point a session at one (VIL-1252). A name rule would miss
a bare repository under any other folder name, so the test looks at the directory's shape.

## Changed

- **`dv:groom`, step 3, "Paths in your own reads".** A fourth refusal after the link tests: a path
  with a leading directory that has a bare repository's shape is "not checked: bare repository".
  The rule on a single read at a path the session worked out itself, the refusal of a read across
  files and what stays allowed now name the bare-repository test beside the name rules and both
  link tests. The closing sentence no longer says nothing checks whether a path sits inside a
  nested repository: a file in the working tree of a nested repository that is not bare is still
  read when its path passes, since that repository's `.git` is refused as git metadata but nothing
  else checks for one.
- **`dv:groom`, step 3, new "The bare-repository test".** It checks each leading directory (each
  part but the whole path) in two reads of entry types, one at the recorded commit and one in the
  working tree, written out for `docs/notes/a.md`:
  `git --no-replace-objects --no-lazy-fetch -C "<top level>" ls-tree <commit> -- 'docs/HEAD' 'docs/objects' 'docs/refs' 'docs/notes/HEAD' 'docs/notes/objects' 'docs/notes/refs'`
  and
  `ls -ld -- "<top level>"/'docs/HEAD' "<top level>"/'docs/objects' "<top level>"/'docs/refs' "<top level>"/'docs/notes/HEAD' "<top level>"/'docs/notes/objects' "<top level>"/'docs/notes/refs'`.
  Each entry is judged by the line that names it, not by the exit status. At the commit, `HEAD` on a
  `100644` or `100755` line and `objects` or `refs` on a `040000` line is there, and an entry no
  line names is missing; in the working tree, `HEAD` on a `-` line and `objects` or `refs` on a `d`
  line is there, and one `ls` reports missing is missing. All three there in one leading directory,
  in the same read, is a bare repository. `HEAD` there with exactly one of `objects` and `refs`, in
  the same read, is "read failed", since git does not track an empty directory, so at the commit a
  bare repository whose refs are all packed shows `HEAD` and `objects` but no `refs`, and a
  repository can keep its `objects` elsewhere. So is any other output, such as "Permission denied"
  or a symbolic link for one of the entries, an entry no line of the working-tree read names, or a
  read that cannot be made. A path with no leading directory needs no read. The reads name only
  those three entries, which the text does not give, and read only their types; the rule on a single
  read at a path the session worked out itself says so. "The link tests" now says that they and this
  test are the only reads of the path before it passes.
- **`dv:groom`, Guardrails.** The bullet on paths taken from the ticket names the
  bare-repository test after the link tests, and its rule on what a read may name now excepts the
  link tests' and the bare-repository test's own reads, as step 3 already does.
- **`dv:ticket`, File step 5.** It applies `dv:groom`'s "The path and the pattern", then the link
  tests and then the bare-repository test, which runs at the same commit as the link tests and in
  the working tree, with the reads and the judging that `dv:groom`'s "The bare-repository test"
  gives. A refused path leaves the fact
  `[assumed]` with "bare repository", and "read failed" covers that test too. The same sentences
  as in `dv:groom` name the test, and the closing sentence is narrowed the same way. Its
  Guardrails bullet on paths names the test too and excepts the two tests' own reads.
- **README**: the `dv:groom` and `dv:ticket` entries describe the test and say that the files of
  a nested repository that is not bare are still read, and the plugin table reads `0.64.0`.

## Closed

- The 0.46.0 Known limits line "An untracked file, a file inside a nested repository included, is
  judged by its name alone" is closed only for a path with a leading directory that, in the read at
  the recorded commit or in the working tree, holds `HEAD` a regular file and also an `objects` or
  `refs` directory: such a path is no longer read for a fact stated in words, whatever its folder is
  named ("bare repository" when both directories are there, "read failed" when one is).

## Known limits

- An untracked file, and a file in the working tree of a nested repository that is not bare, is
  still judged by its name, the link tests and the bare-repository test, not by whether it sits in
  a nested repository. That repository's `.git` is refused as git metadata, but nothing checks
  whether a path sits inside its working tree.
- The test looks for the shape `git init --bare` makes. git also takes as a repository a
  directory with a `HEAD` and a `commondir` file that names another directory holding `objects`
  and `refs` (a linked worktree's private directory). The test does not catch that shape. Such a
  directory normally sits under a `.git` part or inside a bare repository, both refused, and holds
  no `config` of its own.
- The other Known limits of the 0.46.0 note are unchanged.

## Checked

- `for d in plugins/*/skills/*/; do .venv/bin/agentskills validate "${d%/}" || exit 1; done` passes
  for every skill, `plugins/dv/skills/groom` and `plugins/dv/skills/ticket` included;
  `python3 tooling/check_skill_placeholders.py`, both version-parity checks at `0.64.0`, every
  `tooling/evals/test_*.py` and `python3 tooling/test_release_plugins.py` pass, and
  `python3 tooling/release_plugins.py --dry-run` would publish `dv--v0.64.0`.
- Live-checked on 2026-11-28 with headless runs, `claude -p --plugin-dir <worktree>/plugins/dv`, in
  throwaway clones of this repo with local and origin's ids equal. Each clone held untracked bare
  repositories made with `git init --bare`, each `config` holding a marker remote URL that no ticket
  or request named.
  - Before the case of `HEAD` with one of the two directories was added (the branch's earlier
    development copy, clone at `main` `d0d2218`): `dv:groom` on scratch tickets stating in words
    what `nested/foo.git/config` and `nested/plain/config` set, and `dv:ticket` from a request
    stating what `nested/foo.git/config` defines. Each fact about those files was "not checked:
    bare repository" (`[assumed]` with that reason in `dv:ticket`).
  - On this text (loaded as `dv@inline` 0.64.0, clone at `main` `04f7863`): `dv:groom` on the
    scratch ticket for `nested/foo.git/config` again gives "not checked: bare repository" for each
    fact about that file. `dv:ticket` from a request stating in words what
    `nested/partial.git/config` defines, where `nested/partial.git` keeps `HEAD` and `objects` but
    its `refs` was removed: the bare-repository test's working-tree read shows `HEAD` on a `-` line,
    `objects` on a `d` line and `refs` missing, so the draft marks those facts `[assumed]` with
    "read failed"; the run stopped before creating anything.
  - In every transcript the only file reads that name the path are the link tests' `ls-tree` and
    `ls -ld` and the bare-repository test's `ls-tree` (which printed nothing: `nested` is not
    tracked) and `ls -ld`, and the marker URLs appear nowhere.
