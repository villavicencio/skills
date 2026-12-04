# dv — v0.82.0

Minor release. When a worktree's closeout note says `safe once you accept losing: …`, the
Director now pairs each listed loss with its `Standing yes for` line by a script,
`standing_yes_pairs.py`, instead of reading the note's lines itself. The script finds each loss on
the note's Worktree line by its shape and pairs it with the `Standing yes for` line, anywhere in
the note at the start of a line, that names it word for word. Check 1 passes the pairing only on `RESULT: all covered`;
any other output keeps the worktree, and the Director tells David which losses had no line, or
why the script could not pair the note.

Why: on 2026-12-02 the Director read a note with a grep that showed two lines after its Worktree
line, missed the `Standing yes for` line below them, and asked David for a yes he had already
given. A pairing done by eye or by grep can miss a covering line, and one that takes a line as
covering when it isn't could let a worktree holding David's data be removed. VIL-1419.

## Added

- **`plugins/dv/skills/director-mode/scripts/standing_yes_pairs.py`** (stdlib Python; it reads
  one note file and changes nothing): `python3 -I standing_yes_pairs.py <note file>`. For each
  loss it prints `COVERED <loss>: <line>` or `UNCOVERED <loss>`, then one last line:
  - `RESULT: all covered` (exit 0): the Worktree line lists at least one loss, and each has
    exactly one `Standing yes for` line.
  - `RESULT: uncovered: <the losses, joined by " | ">` (exit 1).
  - `RESULT: cannot run (<reason>)` (exit 2), with nothing before it, for a note it can't pair.
    The reason names the case: no `Worktree:` line or more than one; a verdict other than
    `safe once you accept losing:`; a Worktree line that doesn't end `, by these checks`; text on
    it that is no loss of a known shape; one build-output name twice; no loss; a
    `Standing yes for` line that names no loss on the Worktree line; two lines for one loss; or a
    bad argument, a note it can't read as UTF-8, or an internal error.

  What it reads as a loss: Step 1's build-output line, whole and word for word as Step 1 prints
  it, its leading spaces aside (per-kind counts, fingerprint and kinds hash included, both hashes
  known), and the reflog-only commits as `reflog-only commits: <n> commit(s); list id <id>`, last
  on the line, optionally followed by `: ` or `; the first 50: ` and the commits as listed,
  which it doesn't parse (a list holding ` (any depth): ` or `reflog-only commits` can't be
  paired). `reflog-only commits: none` and
  `no reflog-only commits` at the end are not losses. Losses may be joined by `; `, ` / `, ` | `,
  `, and `, ` and ` or `, `, the joins saved notes use, since closeout's format doesn't fix one.
  A `Standing yes for` line pairs with a loss only when it starts, at the line's first character,
  `Standing yes for <that loss>: `, or, for the reflog-only commits, `Standing yes for` and the
  loss in full as the Worktree line names it (`; the first 50: ` and the list included), then
  `: `, so a line whose count, fingerprint, kinds hash or list id differs, or that names the loss
  by its directory name alone, pairs with none.
- **`tooling/evals/test_standing_yes_pairs.py`**, which `validate`'s "Unit-test eval harness
  logic" step runs: notes where every loss is covered, where one is not, and where a
  `Standing yes for` line sits more than two lines below the Worktree line; one note for each
  cannot-run case; the joins and reflog forms above; and checks that the script's build-output
  names match closeout's Step 1 list and that a line made with closeout's own `printf` format
  parses as one loss.

## Changed

- **`dv:director-mode`, check 1 ("The note") under "End a finished worktree session".** For a
  `safe once you accept losing: …` verdict, the Director pairs each listed loss with its `Standing yes for` line by running the script on the
  note's saved copy, not by reading the note's lines. The pairing passes only when the script's
  last line is `RESULT: all covered`; any other output, no `RESULT:` line included, fails the
  check, and what the Director tells David names the `UNCOVERED` losses or the cannot-run reason.
  Each `Standing yes for` line on a `COVERED` line still goes through check 1's reading of the yes
  in its own source (Where, What and its conditions), unchanged. A new paragraph after the
  checks, "The standing-yes pairing", gives the command and what it prints.
- **`dv:director-mode`, "Take closeout notes", the bullet "Run the cleanup the note names".** Its
  verdict rule for `safe once you accept losing:` now needs the pairing to end
  `RESULT: all covered`, with each `COVERED` line's yes passing check 1's reading; a pairing that
  ends any other way keeps the worktree, and the highlight names the `UNCOVERED` losses or the
  cannot-run reason.
- **`README.md`, `plugin.json`, every skill's `metadata.version`, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`** read `0.82.0`.

Not changed: `dv:closeout` (its file changes only in its version line), check 1's reading of
each yes in its own source, and the closeout recheck.

Known limits: closeout's Step 3 asks each `Standing yes for` line to name its loss as the
Worktree line names it, whole. Some saved notes name the loss by its directory name alone
(`Standing yes for .venv/ (any depth): …`); such a note gets `RESULT: cannot run`, and the
Director brings its losses to David as before. So does a note whose Worktree line writes the
reflog-only commits other than as `reflog-only commits: <n> commit(s); list id <id>`, a form
closeout's template doesn't spell out.

Numbering: 0.82.0 is the next minor after 0.81.0, the highest dv version on main and released.
Minor, not patch, because this changes a removal check (`AGENTS.md`, "Workflow").
