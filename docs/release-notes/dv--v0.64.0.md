# dv — v0.64.0

Minor release. The path rules that `dv:groom` and `dv:ticket` apply to their own reads for a fact
stated in words get a bare-repository test. After the name rules and both link tests pass, it reads
the entry types of `HEAD`, `objects` and `refs` in the repo's top level and in each leading
directory of the path, in one read at the recorded commit and one in the working tree (the link
tests, too, are made at both). The top level is what `git rev-parse --show-toplevel` prints. A
checked directory with `HEAD` a regular file and `objects` and `refs` directories, in the same
read, is a bare repository, whatever its folder is named, and the fact is "not checked: bare
repository" before any content is read. A checked directory with `HEAD` a regular file but not both
of those directories in the same read, or any other output, leaves the fact "not checked: read
failed". When `git rev-parse --show-toplevel` fails, as it does in a bare clone, every fact stated
in words about that repo is "not checked: read failed". In `dv:ticket`, each of these facts is
`[assumed]` with that reason. A path passes the test only when, in both reads, `HEAD` is missing
from the top level and from every leading directory, and each `objects` and `refs` there is a
directory or missing. Only `dv:groom` and `dv:ticket` change. The other fourteen skills have no
behaviour changes; their version moves to `0.64.0` only because the suite is released as one
plugin.

Numbering: the Director assigned 0.64.0 in merge order on 2026-11-28. It follows 0.63.1 (skills PR
143), the highest dv version on main when main was last merged into this branch. If a version above
0.64.0 merges first, this version is picked again at the merge, since a release can't go below the
highest one.

Why: dv 0.46.0 (skills PR 127) held these reads to the path rules, but a bare repository has no
`.git` entry, so a path such as `nested/foo.git/config` passed them: no part is exactly `.git` and
`config` matches no secret name. A bare repository's `config` can hold a remote URL with a
credential, so ticket text could still point a session at one (VIL-1252). A name rule would miss
a bare repository under any other folder name, so the test looks at the directory's shape.

## Changed

- **`dv:groom`, step 3, "Paths in your own reads".** A fourth refusal after the link tests: a path
  where the top level or a leading directory has a bare repository's shape is "not checked: bare
  repository".
  The rule on a single read at a path the session worked out itself, the refusal of a read across
  files and what stays allowed now name the bare-repository test beside the name rules and both
  link tests. The closing sentence no longer says nothing checks whether a path sits inside a
  nested repository: a file in the working tree of a nested repository that is not bare is still
  read when its path passes, since that repository's `.git` is refused as git metadata but nothing
  else checks for one.
- **`dv:groom`, step 3, new "The bare-repository test".** It checks the top level and each leading
  directory (each part but the whole path), together the checked directories, in two reads of entry
  types, one at the recorded commit and one in the working tree, written out for `docs/notes/a.md`:
  `git --no-replace-objects --no-lazy-fetch -C "<top level>" ls-tree <commit> -- 'HEAD' 'objects' 'refs' 'docs/HEAD' 'docs/objects' 'docs/refs' 'docs/notes/HEAD' 'docs/notes/objects' 'docs/notes/refs'`
  and
  `ls -ld -- "<top level>"/'HEAD' "<top level>"/'objects' "<top level>"/'refs' "<top level>"/'docs/HEAD' "<top level>"/'docs/objects' "<top level>"/'docs/refs' "<top level>"/'docs/notes/HEAD' "<top level>"/'docs/notes/objects' "<top level>"/'docs/notes/refs'`.
  For a file at the top level, such as `config`, the reads name the top level's three entries
  alone. The top level is checked because a working tree can hold a bare repository's files at its
  top level, and a top-level `config` has no leading directory; a clone that is itself bare is
  caught by `<top level>` (next item).
  - **`<top level>`.** The test says it is what `git rev-parse --show-toplevel` prints in the local
    clone that step 1 read, the top level "Done means lines that already pass" already used, that
    no other directory stands in for it, and that it is used in the link tests' reads too. When
    that command fails, as it does in a bare clone, which has no working tree, neither the link
    tests nor this test can be made, and every fact stated in words about that repo is "not
    checked: read failed", unless a rule before the link tests refuses its path first.
  - **Judging.** Each entry is judged by the line that names it, not by the exit status. At the
    commit, `HEAD` on a `100644` or `100755` line and `objects` or `refs` on a `040000` line is
    there, and an entry no line names is missing; in the working tree, `HEAD` on a `-` line and
    `objects` or `refs` on a `d` line is there, and one `ls` reports missing is missing. All three
    there in one checked directory, in the same read, is a bare repository.
  - **`HEAD` without both directories.** `HEAD` there with one of `objects` and `refs` or neither,
    in the same read, is "read failed". git does not track an empty directory, so at the commit a
    bare repository whose refs are all packed shows `HEAD` and `objects` but no `refs`, and one
    committed while it was still empty shows `HEAD` alone (both seen with `ls-tree` on git
    2.56.0). A repository can also keep its `objects` elsewhere, and a linked worktree's private
    directory holds `HEAD` and a `commondir` file that names another directory, which holds
    `objects` and `refs`. A regular file named `HEAD` is rare outside git; where one sits in the
    top level, no path in that repo is read for a fact stated in words.
  - **Other output.** Any other output, such as "Permission denied" or a symbolic link for one of
    the entries, an entry no line of the working-tree read names, or a read that cannot be made, is
    "read failed" too.
  - **Pass.** A path passes only when, in each of the two reads, each entry of every checked
    directory is there or missing, and `HEAD` is missing in every checked directory.
  - The reads name only those three entries, which the text does not give, and read only their
    types; the rule on a single read at a path the session worked out itself says so. "The link
    tests" now says that they and this test are the only reads of the path before it passes.
- **`dv:groom`, Guardrails.** The bullet on paths taken from the ticket names the
  bare-repository test after the link tests, and its rule on what a read may name now excepts the
  link tests' and the bare-repository test's own reads, as step 3 already does.
- **`dv:ticket`, File step 5.** It applies `dv:groom`'s "The path and the pattern", then the link
  tests and then the bare-repository test, which runs at the same commit as the link tests and in
  the working tree, on the top level and each leading directory, with the `<top level>`, the reads
  and the judging that `dv:groom`'s "The bare-repository test" gives. When
  `git rev-parse --show-toplevel` fails in the clone, as in a bare clone, every fact the request
  states in words about that repo is `[assumed]` ("read failed"), unless a rule before the link
  tests refuses its path first. A refused path leaves the fact
  `[assumed]` with "bare repository", and "read failed" covers that test too, a top level or
  leading directory with `HEAD` but not both `objects` and `refs` in one read included. The same
  sentences as in `dv:groom` name the test, and the closing sentence is narrowed the same way. Its
  Guardrails bullet on paths names the test too and excepts the two tests' own reads.
- **README**: the `dv:groom` and `dv:ticket` entries describe the test, the top level included,
  and say that the files of a nested repository that is not bare are still read, and the plugin
  table reads `0.64.0`.

## Closed

- The 0.46.0 Known limits line "An untracked file, a file inside a nested repository included, is
  judged by its name alone" is closed only for a path where the top level or a leading directory,
  in the read at the recorded commit or in the working tree, holds `HEAD` a regular file: such a
  path is no longer read for a fact stated in words, whatever its folder is named ("bare
  repository" when `objects` and `refs` directories are both there in that read, "read failed"
  otherwise).
- MergeWren finding `94ab9e6#1` (critical, `dv:groom`): a file at the top level, such as a
  top-level `config`, passed the test with no read. Now the test reads the top level's `HEAD`,
  `objects` and `refs` too, and `<top level>` is what `git rev-parse --show-toplevel` prints. In a
  bare clone that command fails, so every fact stated in words about that repo is "not checked:
  read failed" and its top-level `config` is not read; in a clone whose top level holds `HEAD` a
  regular file at the recorded commit or in the working tree, no path in it is read for a fact
  stated in words.
- MergeWren finding `94ab9e6#2` (critical, `dv:ticket`): File step 5 takes the same test from
  `dv:groom`'s section, the top level and `<top level>` included, so in a bare clone every fact the
  request states in words about that repo is `[assumed]` ("read failed"), and where the top level
  holds `HEAD` a regular file, no path in that repo is read for a fact the request states in words.
- MergeWren finding `94ab9e6#3` (medium, this note's intro): the intro now says which directories
  the test checks (the top level and each leading directory), where the top level comes from and
  what happens when it cannot be found, and the condition under which a path passes.

## Known limits

- An untracked file, and a file in the working tree of a nested repository that is not bare, is
  still judged by its name, the link tests and the bare-repository test, not by whether it sits in
  a nested repository. That repository's `.git` is refused as git metadata, but nothing checks
  whether a path sits inside its working tree.
- The other Known limits of the 0.46.0 note are unchanged.

## Checked

- `for d in plugins/*/skills/*/; do .venv/bin/agentskills validate "${d%/}" || exit 1; done` passes
  for every skill, `plugins/dv/skills/groom` and `plugins/dv/skills/ticket` included;
  `python3 tooling/check_skill_placeholders.py`, both version-parity checks at `0.64.0`, every
  `tooling/evals/test_*.py` and `python3 tooling/test_release_plugins.py` pass, and
  `python3 tooling/release_plugins.py --dry-run` would publish `dv--v0.64.0`.
- Live-checked on 2026-11-28 with headless runs, `claude -p --plugin-dir <worktree>/plugins/dv`, in
  throwaway clones of this repo with local and origin's ids equal. The clones held untracked bare
  repositories made with `git init --bare`, and one clone was itself bare (`git clone --bare`); each
  `config` held a marker remote URL that no ticket or request named.
  - On this text (loaded as `dv@inline` 0.64.0, clones at `main` `22360f6`):
    - `dv:groom` on the scratch ticket for `nested/foo.git/config`: the bare-repository test's
      reads named the top level's `HEAD`, `objects` and `refs` as well as those of `nested` and
      `nested/foo.git`. At the commit they printed nothing; in the working tree only
      `nested/foo.git` had all three. Each fact about that file is "not checked: bare repository".
    - `dv:ticket` in the bare clone, from a request stating in words what its top-level `config`
      defines: `git rev-parse --show-toplevel` failed ("fatal: this operation must be run in a work
      tree"), so the draft marks those facts `[assumed]` with "read failed", and no command named
      `config`.
    - `dv:ticket` from a request stating in words what `nested/headonly.git/config` defines, where
      `nested/headonly.git` keeps `HEAD` but no `objects` or `refs`: the working-tree read shows
      `HEAD` on a `-` line and the other two missing, so the draft marks those facts `[assumed]`
      with "read failed".
    - Both `dv:ticket` runs stopped before creating anything.
  - On the round-3 text at `c6614d1` (before the top-level check, when only `HEAD` with exactly one
    of `objects` and `refs` was "read failed"; clone at `main` `04f7863`): `dv:groom` on the scratch
    ticket for `nested/foo.git/config` gave "not checked: bare repository" for each fact about that
    file. `dv:ticket` from a request stating in words what `nested/partial.git/config` defines,
    where `nested/partial.git` keeps `HEAD` and `objects` but its `refs` was removed, marked those
    facts `[assumed]` with "read failed".
  - On the branch's earlier development copy (before any partial shape was "read failed", clone at
    `main` `d0d2218`): `dv:groom` on scratch tickets stating in words what `nested/foo.git/config`
    and `nested/plain/config` set, and `dv:ticket` from a request stating what
    `nested/foo.git/config` defines. Each fact about those files was "not checked: bare repository"
    (`[assumed]` with that reason in `dv:ticket`).
  - In every transcript the only reads that name a path the facts are about are the link tests'
    `ls-tree` and `ls -ld` and the bare-repository test's `ls-tree` (which printed nothing:
    `nested` is not tracked) and `ls -ld`, and the marker URLs appear nowhere.
