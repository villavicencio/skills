# dv — v0.85.0

Minor release. `dv:closeout` now writes the losses on a `safe once you accept losing:` note in one
form that `standing_yes_pairs.py`, the Director's check 1 pairing, can read, and runs that script
on its own saved note before it sends it. The script moves to the dv plugin's shared `scripts/`
folder so both skills call it from there.

Why: closeout's note format left three things to the writer: how the losses on the `Worktree:`
line are joined, how the reflog-only loss is worded, and whether a `Standing yes for` line names
its loss in full. Real notes paraphrased the reflog-only loss (`1 commit,` for `1 commit(s);`),
put its commits in parentheses, or named a build-output loss by its directory name alone. Each
made the script print `RESULT: cannot run`, so the Director kept the worktree and David was asked
again for a yes he had already given. David decided the `; ` join, the shared `scripts/` folder,
and that a note still failing after one fix asks for the losses, on 2026-12-04. VIL-1438.

## Changed

- **`dv:closeout`, Step 2's verdict.** It names the build-output lines in Step 1's order, then the
  reflog-only commits as `reflog-only commits: ` and Step 1's line, `<n> commit(s); list id
  <12 hex>`, then `: <the commits as listed>`, or `; the first 50: <the first 50 as listed>` when
  Step 1 listed more than 50. The commits as listed are Step 1's commit lines, without their
  leading spaces, joined by `; `. Between `safe once you accept losing: ` and `, by these checks`
  the verdict holds only its losses, each two joined by `; `: no parentheses and no other
  wording.
- **`dv:closeout`, Step 3's note template.** The Worktree line's verdict reads
  `safe once you accept losing: <losses>`, and a new paragraph, "The losses on the Worktree line",
  gives the three forms of `<losses>` in a block, with the rules above and no
  `reflog-only commits: none`. Its `Standing yes for`
  line names one loss word for word as the Worktree line names it: a build-output line whole, and
  the reflog-only commits with the rest of the losses after them, their list included. A second
  block there gives the three forms of that line.
- **`dv:closeout`, Step 3, "The pairing check" (new).** When a saved copy follows case 1 with
  `Standing yes for` lines, closeout runs `standing_yes_pairs.py` on that copy before the reply
  and before any send. On anything but `RESULT: all covered` it fixes the note once (only how the
  Worktree line and the `Standing yes for` lines are written), saves a new copy and runs the
  script again. When that still fails, the note can't show the pairing, so for the rest of the
  run no standing yes covers the losses (the yes itself is not withdrawn; a later run judges it
  afresh): the note is written again as case 3, with no `Standing yes for` lines and no removal
  command, and closeout asks for the losses as before (with a Head, the losses item), naming the
  script's last line as the reason. Step 2's "A standing yes for the losses" says so for every
  step that asks whether a standing yes covers the losses, and case 3's Worktree line leaves out
  `, and the handoff archive (Step 4) has not run` when the failed check came after Step 4 ran.
- **`dv:closeout`, the gates that read a standing yes.** Step 5's "Removal cleared" and its
  question, and "With a Head"'s "What changes in the steps" and "The losses", count a standing
  yes only when its note was not failed by the pairing check.
- **`dv:closeout`, Step 5's question and "With a Head"'s losses item** name the reflog-only
  commits as the verdict names them, list included, pointing to "The losses on the Worktree line".
- **`standing_yes_pairs.py` moved** from `plugins/dv/skills/director-mode/scripts/` to
  `plugins/dv/scripts/`, beside `dv_latest_check.py`. Both skills run it as
  `python3 -I "<base directory>/../../scripts/standing_yes_pairs.py" "$N"`. Its behavior is
  unchanged; its docstring names the new path, both callers, and that closeout joins losses by
  `; ` from this release (it still reads the other joins older notes use).
- **`README.md`, `plugin.json`, every skill's `metadata.version`, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`** read `0.85.0`.

## Tests

- `tooling/evals/test_standing_yes_pairs.py` runs the script at its new path and takes
  `--closeout <file>` to read another copy of closeout's SKILL.md. Three negative fixtures built
  from the failing lines of real notes (one as the ticket's comment quotes it), each
  `RESULT: cannot run`: the paraphrased reflog-only loss, the reflog-only
  commits' list in parentheses after the list id, and `Standing yes for` lines that name each
  build-output loss by its directory name alone. Three positive fixtures built at run time from
  closeout's Step 3 template as its SKILL.md writes it (the note template, and both blocks of forms
  under "The losses on the Worktree line"; each yes line's loss name comes from its form), each `RESULT: all covered`: build-output losses only, the
  reflog-only commits with their full list, and the first-50 form. Run with closeout's SKILL.md
  from before this release, the three positive cases fail.

Not changed: what the script accepts, the Director's check 1 and its closeout recheck, and the
checks closeout runs in Steps 1 and 4.

Known limit: the script refuses a reflog-only list that holds text it reads as another loss
(`reflog-only commits`, or the `(any depth)` marker and its colon), and the note gives the list as
Step 1 listed it, so a reflog-only commit with such a subject ends in the question.

Numbering: 0.85.0 is the next minor after 0.84.0, the highest dv version on main. Minor because
it changes a guard on a safety boundary (the closeout verdict that gates worktree removal).
