# dv — v0.63.0

Minor release. `dv:director-mode`'s check 3 under "End a finished worktree session" ("Nothing
changed since the note") no longer counts a compaction summary as a message from David. Its
transcript test is now a block the Director runs, "The transcript test", instead of a rule the
Director applies by reading the transcript. It leaves out a generated record: one that carries any
of these marks and no other value (`"isCompactSummary":true`, `"isMeta":true` on the record or on
its attachment, or an `origin.kind` of `peer` or `task-notification`). Every other user record
that is not only tool results, and every queued command, counts as David's when it is dated at or
after the note: a message typed in an Orca chat (which carries no mark), one typed at a terminal
(`origin.kind` `human`), either one queued while the session was busy, a peer-started turn
included, a slash command and an interrupt. A record whose marks disagree, whose `origin` is
`null` or of a kind not named, whose `isCompactSummary` or `isMeta` is anything but `true` or
`false` (`null` included), or whose time is not in the UTC form ending in `Z` that Claude Code
writes counts as David's too, so the worktree is kept. A transcript that is missing, can't be
read, has a line that is not a JSON record (a blank line before the last included) or has no
record dated at or after the note makes the test print `RESULT: cannot run`, which fails check 3
as before. The other fifteen skills have no behaviour changes; their version moves to `0.63.0`
only because the suite is released as one plugin.

Numbering: 0.63.0 is the number the Director assigned this release; main is at 0.61.0 (skills PR
137, merged).

Why: during VIL-1191's closeout, Claude Code compacted the session's context after the closeout
note, inside a turn a peer message had started. The summary it wrote is a user record with
`isCompactSummary` true, `turnOrigin` `peer` and no `origin`. Check 3 left out only `isMeta`
records and records whose `origin.kind` is `peer` or `task-notification`, so the summary counted
as a message from David, and the Director had to override the check by hand (VIL-1280).

## Changed

- **`dv:director-mode`, "End a finished worktree session", check 3.** It now reads: the closeout
  recheck passes against the note, and the transcript test prints `RESULT: pass`. The rule moved
  to the new paragraph below.
- **`dv:director-mode`, "End a finished worktree session", new paragraph "The transcript test".**
  Holds the rule and a fenced bash block (`python3 -I` with a heredoc) that applies it. It takes
  the worktree path, the session id and the note's timestamp, each written as it is on its own
  line of a quoted here-document, so no character in them is expanded or run by the shell (a value
  with a line break can't be given, and the check then can't run). It finds the transcript where
  Claude Code keeps it, as check 3 said before, and prints a `MINE` line for each record that
  counts as David's and a `GENERATED` line for each it leaves out (line number, time and marks,
  plus each other value named by its field and type, never a value's text), then `RESULT: pass`,
  `RESULT: fail` or `RESULT: cannot run (…)` (exit 0, 1 or 2). Changes from the old rule:
  - `"isCompactSummary":true` is a generated mark.
  - `"isMeta":true` on a queued command's attachment is a generated mark (it was read on the
    record only).
  - A record with any `origin` other than `peer` or `task-notification` (`null` included), or
    with `isCompactSummary` or `isMeta` set to anything but `true` or `false` (`null` included),
    counts as David's even when it also carries a generated mark.
  - A user record counts unless its content is only tool results (an image with no text used to
    fall outside "content is text").
  - A record dated in the note's own second counts (the note's timestamp has whole seconds), and
    so does one whose time is not in Claude Code's UTC form ending in `Z` (a time with an
    offset, valid or not, or with no seconds, included).
  - `turnOrigin` is ignored: it names what started the turn, and a compaction summary carries
    the `turnOrigin` of the turn it was written in.
  - A line that is not a JSON record (a blank line before the last included), or a transcript
    that isn't UTF-8, means the test can't run.
  - The note's timestamp must be exactly `YYYYMMDDTHHMMSSZ`, fourteen digits, checked before it is
    parsed: an unpadded one such as `20261128T12345Z` makes the test print `RESULT: cannot run`
    (Python's `strptime` alone would read it as 12:34:05).
  The places that run check 3 again ("Asking me to close it", "After I close it", and through
  it the supervised release's `RESULT: released`) now run this block too.
- **`tooling/evals/test_director_owner_messages.py`, new.** Runs the block the skill ships
  (taken from the SKILL.md by its anchor paragraph, never a copy) under bash, and under zsh when
  it is installed, against hand-written transcripts under a stand-in `HOME`. Generated records
  alone pass, and so does the VIL-1191 shape end to end. Each owner record and each ambiguous
  record fails. Each case the block can't run prints `RESULT: cannot run`, and for a bad input (a timestamp,
  a session id or a worktree path) its reason is checked too, so a skipped validation can't pass
  by way of a missing transcript. The transcript folder
  name is checked too, and no run may print any fixture's text. CI's "Unit-test eval harness
  logic" step runs it with no workflow change.
- **`README.md`.** dv's version reads `0.63.0`.

## Not in this release

- `queue-operation` records. A message David types while the session is busy is first an
  `enqueue` record with no `origin`, and peers' messages are enqueued the same way, so the test
  counts the message once Claude Code delivers it (as a queued command or a user record), not
  while it waits in the queue. This was true before too.
- A prompt Orca or another SDK client sends on its own (a kickoff prompt, for example) carries the
  same `turnOrigin` `sdk` and no `origin` as one David types in an Orca chat, so after a note it
  counts as David's. That keeps the worktree.
- A manual `/compact`. All 31 compactions in the transcripts read were automatic. A `/compact`
  David types leaves its own slash-command record, which counts.
- Transcripts kept outside `~/.claude/projects` (a session started with `CLAUDE_CONFIG_DIR`), or
  in a folder whose name doesn't follow the mapping check 3 already gave: the test then can't
  find the file and can't run, which keeps the worktree.

## Checked

Read-only, on hal on 2026-11-28: 479 Claude Code session transcripts (`~/.claude/projects/*/*.jsonl`,
201,551 records, Claude Code 2.1.296 to 2.1.332), counted by field values, never by content.

- 3,178 user records are not only tool results. 31 are compaction summaries: every one has
  `isCompactSummary` true, and none has an `origin` or `isMeta`. Each comes within 5 records
  after a `compact_boundary` system record, and all 31 boundaries are `trigger` `auto`. Their
  `turnOrigin` is `sdk` 19 times, `peer` 4, `task_notification` 3 and missing 5: the turn's, not
  the summary's own. The 5 user records after a summary and before the next assistant record
  are new input, not copies of earlier prompts.
- Peer messages: 836 user records, all `isMeta` true and `origin.kind` `peer`; 482 queued
  commands, all with attachment `isMeta` true and `origin.kind` `peer`.
- Task notifications: 380 user records with `origin.kind` `task-notification` (not `isMeta`),
  107 queued commands.
- 673 `isMeta` user records with no `origin` (skill text, system reminders, command caveats,
  `turnOrigin` `system` prompts), and 1 queued command marked `isMeta` on its attachment with no
  `origin`.
- Typed messages: 1,111 user records with `turnOrigin` `sdk`, no `origin` and no mark (Orca
  chats and SDK clients); 79 with `origin.kind` `human` (terminal). Queued: 103 with no `origin`
  and no mark (98 of them `rowSource` `local`), 6 with `origin.kind` `human` and `humanTurn`.
  25 of these 109 queued commands came after a peer message with no other prompt between, so
  inside a turn the peer message started (24 with no `origin`, 1 with `origin.kind` `human`).
  68 more unmarked user records with no `turnOrigin` are slash commands, local command output,
  `!` commands and interrupts.
- No record has an `origin.kind` that disagrees with its own `turnOrigin`. A compaction summary
  shares its turn's `turnPromptId` and `turnOrigin` with the prompt that started that turn.
- A later read of the same store (504 transcripts, 134,341 timestamps): every timestamp is UTC
  ending in `Z`, every transcript ends with a newline, and none has a blank line before its end, so
  the stricter time and blank-line rules keep no worktree for a real transcript.
- The VIL-1191 session's transcript, with the shipped block: against its last closeout note,
  `RESULT: pass`, with the compaction summary and three peer messages listed as `GENERATED`.
  Against its earlier note, `RESULT: fail`, with two messages David typed in the Orca chat after
  it listed as `MINE`.

Tests: `python3 tooling/evals/test_director_owner_messages.py` passes under bash and zsh with
Python 3.14 and with Python 3.9. Against the e3763dc SKILL.md it fails (no transcript test
block). Against this block rewritten to the old rule, it fails 120 checks, the VIL-1191
shape among them.
