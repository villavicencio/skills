# dv — v0.65.0

Minor release. `dv:closeout`'s Step 4 (the handoff archive) now runs a read-only block first. No
command in it writes a file. It finds this session's handoff by the archive block's own rules,
proves an inherited `HANDOFF.md` with the archive block's own function, and fails closed the same
way. When nothing needs archiving it prints one of the two success lines, and Step 4 is done
without the archive block. Only when it finds a handoff does it print `handoff found, not archived
yet: <each file> — run Step 4's archive block next`, and the archive block, unchanged, runs after
it. Only `dv:closeout` changes. The other fifteen skills have no behaviour changes; their version
moves to `0.65.0` only because the suite is released as one plugin (and the `VERSION` in
`head_wait.py` and `head_request_check.py` with it).

Numbering: the Director assigned 0.65.0 on 2026-11-28. It follows 0.64.2 (skills PR 136), the
highest dv version on main when main was merged into this branch.

Why: Step 4 was one bash block holding the `mv` and `cp`. Claude Code 2.1.332 refused that block
in headless and unattended sessions even when the session had no handoff to archive, so the
closeout could not reach `safe` and the worktree could not be removed (VIL-1264).

## Changed

- **`dv:closeout`, Step 4, a new read-only block, run first.** Its first line is the marker
  `# Step 4, read-only block.` It makes the archive block's checks before anything would move, with
  the same failure messages: not a repo, the top, main checkout, store and branch reads, the
  slug and detached-HEAD name, the symlink and wrong-kind checks on the store, `_done` and
  `HANDOFF.md`, and the sentinel-checked clean-tree check. Then it runs the archive block's
  selection: the store listing and its non-regular `.md` check, `HANDOFF.md` added to the list,
  the sentinel-checked list loop with its front-matter reads and its rule for "this session's"
  (`<store>/<slug>.md`, or `branch:` and `worktree:` naming this branch and worktree), the
  `HANDOFF.md` duplicate check against `_done`, the final `_done` listing and the last symlink
  checks.
  - It holds `dv_inherited_handoff` (dv 0.63.1, skills PR 143) word for word. A `HANDOFF.md` that
    names another branch or worktree is left in place, with the same `left in place: …` line, when
    the proof holds. When the proof fails, the block ends in `ARCHIVE INCOMPLETE` with the same
    reason as the archive block.
  - Its last line is `ARCHIVE INCOMPLETE: … — nothing archived; offer no removal until this is
    fixed`, `handoff found, not archived yet: <files> — run Step 4's archive block next`,
    `(no handoff for this session — nothing to archive)` or `archive complete: this session's
    handoff is in <store>/_done`, or one of the main-checkout and `uncommitted changes` lines.
  - No command in it writes a file: no `mv`, `cp`, `rm`, `mkdir`, `ln`, `touch` or `tee`, and no
    redirect except to `/dev/null`. `git status` runs as `git --no-optional-locks status`, since
    plain `git status` rewrites `.git/index`.
  - It differs from the archive block on purpose in three ways. It has no `date` check: the
    timestamp only names an archive. It stops before anything moves on any failure, where the
    archive block can move this session's store file and then print `ARCHIVE INCOMPLETE` (for
    example when the inherited-`HANDOFF.md` proof fails); both end "not confirmed". And it prints
    `ARCHIVE INCOMPLETE` when this session's store slot is taken by a file the loop did not read as
    its handoff, which cannot happen in a state where the archive block succeeds.
- **`dv:closeout`, Step 4, the archive block.** Its text is main's, byte for byte (PR 143's
  version). A label before it says it runs only after the `handoff found` line.
- **`dv:closeout`, the prose.**
  - Step 4's intro says which block runs when. After a success line, Step 4 is done. After
    `handoff found`, the archive block runs in the same turn; if it is refused or prints nothing,
    the archive is not confirmed, and the handoff is not moved or copied any other way. After
    anything else, Step 4 stops and archives nothing.
  - "The archive is confirmed only when" now reads Step 4's result as the last line it printed,
    from either block, names `handoff found` as not confirming, and splits the failure list by
    block.
  - "An inherited `HANDOFF.md`" speaks of both blocks and says that a failed proof stops Step 4 in
    the read-only block, before anything moves, so this session's store handoff stays in the store
    (it is archived as always when the proof holds).
  - Step 3, "The note follows Step 4": case 1 reads Step 4's last line as the last line it
    printed, from either block; case 2 adds `handoff found, not archived yet: …` with no
    archive-block result after it.
  - "With a Head", "The losses": an open losses item closes once Step 4's last line is one of its
    two success lines (it said "printed", which a later failing block could contradict).
- **Tests.**
  - New `tooling/evals/test_closeout_step4_archive.py` runs both shipped blocks under bash and zsh
    in 34 states plus the main checkout and outside a repo. It checks that the read-only block
    names no write command (the same check flags the archive block's `mv`, `cp` and `mkdir`), that
    every run of it exits 0, prints a last line and leaves every fixture path as it was (`.git/index`
    and the scratch origin included), and that wherever it reports no handoff the archive block
    prints the same outcome, with the same reason for `ARCHIVE INCOMPLETE`. Eight of the states
    hold an inherited `HANDOFF.md`: proven alone, beside this session's store file, and beside an
    earlier archive; and not proven (an unstaged change, main no longer keeping it, an origin that
    cannot be read, origin's tip not fetched here, and an unstaged change beside this session's
    store file, where the read-only block stops before the archive block would move that file).
    It also checks that the two blocks' `dv_inherited_handoff` are the same text.
  - `tooling/evals/test_closeout_inherited_handoff.py` now runs closeout's archive block (the first
    Step 4 block that is not the read-only one) instead of Step 4's first block.

## Known limits

- The archive block is still refused headless. In the live check of the branch before PR 143
  merged into it, it was refused 2 of 2, so a headless closeout that has a handoff to archive still
  ends "not confirmed". Probes put the trigger in what only the archive block has (its archive
  section or the check after its loop), not in the `mv`, `cp` or `mkdir` text.
- "No command writes a file" is about the block's own commands, not what git may do under them,
  in either block. For an inherited `HANDOFF.md` the proof runs `git ls-remote` against origin,
  which over SSH or HTTPS can let ssh or a credential helper write their own files; in a partial
  clone, the proof's reads of origin's tip can fetch missing objects into `.git/objects`; and with
  `core.fsmonitor` on, `git status` can start the fsmonitor daemon, which makes its socket in
  `.git`.
- A missing here-doc sentinel is not tested: bash and zsh both fall back to another temp directory
  when TMPDIR cannot be written, so a test cannot make one fail.
- An unattended, supervised Orca worker was not live-checked.

## Checked

- `python3 tooling/evals/test_closeout_step4_archive.py`: OK (34 states plus the main checkout and
  outside a repo, bash and zsh). Pointed at main's closeout `SKILL.md` it stops (Step 4 has one
  block); pointed at the branch's pre-merge text it fails 26 checks, every one an inherited
  `HANDOFF.md` check. It also fails on each of these changes to the read-only block: an added
  `mv`, the proof's result ignored, the `left in place:` line removed, a failed proof ignored, one
  word of the function changed, a `git fetch` in the proof, and `handoff found` printed before a
  failure. Before the merge it failed on each of 11
  other changes (an `mv`, a redirect to a file, the found branch, the non-regular-entry check, the
  duplicate check removed or forced, plain `git status`, an exit 1, no output, the ambiguity check,
  a `_done` listing failure ignored).
- `python3 tooling/evals/test_closeout_inherited_handoff.py`: OK (bash, zsh).
- Every other `tooling/evals/test_*.py`, `tooling/test_release_plugins.py`,
  `python3 tooling/check_skill_placeholders.py`, `agentskills validate` on every skill and both
  version-parity checks at `0.65.0`: OK. `python3 tooling/release_plugins.py --dry-run` would
  publish `dv--v0.65.0`.
- Live, on hal with Claude Code 2.1.332, `claude -p --plugin-dir <worktree>/plugins/dv --add-dir
  <worktree>/plugins/dv --permission-mode bypassPermissions` in throwaway clones, the prompt
  asking for Step 4's read-only block alone:
  - On this text, with `dv_inherited_handoff` in the read-only block: it ran 3 of 3, each Bash call
    byte-identical to the shipped block, with no permission denials. Twice in a clean finished
    worktree with no handoff and a store holding only another branch's handoff, the last line was
    `(no handoff for this session — nothing to archive)`. Once in a finished worktree that inherited
    a tracked `HANDOFF.md` from a scratch origin's `main`, it printed `left in place: …/HANDOFF.md
    names another branch or worktree, and it is inherited: the same file (mode 100644, blob …) is
    in the worktree, the index, HEAD and main at origin's tip …`, then that same last line.
  - Before the merge (`ebcfa12`, the first fixture): the read-only block ran 3 of 3, and the archive
    block on the same fixture was refused 2 of 2.
