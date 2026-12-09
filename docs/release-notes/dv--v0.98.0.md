# dv — v0.98.0

Minor release. The Manager's copy of a merge handoff record to the Head of Skills now goes as
`--chat new --type handoff`, where it went as `--chat new --type merge_ready`. Orca refuses that
send with `invalid_argument` (hal, 2026-12-09, during VIL-1546's merge handoff, as that
ticket's record comment reads, per the Manager; the refusal names `--type handoff` and `--type
question` as the types a new chat on a bot takes), so the mail that arms the Head's independent
wake on the record's deadline was never delivered. Its body now names the one thing he takes
over, arming the deadline watch under the record's key, and says the record's Merger keeps the
merge and he has no merge authority. `dv:manager-mode` and `dv:director-mode` change; the other
skills have no behaviour changes.

Why: the Head's wake is the check on a merge handoff that no chat acknowledges, and it needs the
record's copy to arm. With the send refused, the Manager's only route to the Head was the Linear
mention on its record (VIL-1555). The repeat send to the record's Merger is not affected: it goes
to an `orca_session_id:` address and has no `--to bot:` or `--chat new`, which is what Orca's
refusal names. This is a fix to a guard on a safety boundary (the merge handoff's deadline), so
it is a minor release, not a patch.

## Changed

- **`dv:manager-mode`, "The merge handoff", step 3.** The command is `orca orchestration send
  --to "<his bot: address>" --chat new --type handoff --subject "VIL-N merge handoff:
  <owner/repo>#<N>" --body-file "<a file outside the repo>" --json`. The body starts with
  `The handoff line below is the Merger's, not yours. You take over one thing: arming the deadline
  watch under the record's key. The record's Merger keeps the merge, and you have no merge
  authority.` It comes first because the step 2 line the body carries is an imperative to the
  Director ("Merge it ... and reply with one line"). Then come the record, its link, the handoff
  line of step 2 and `No reply needed.` The step says why the type is
  `handoff`: Orca takes `--chat new` to a bot only with `handoff` or `question`. Unchanged: it is
  sent in the same turn as the record and the step 2 handoff, once per record and once per
  hand-back at the same head; a send that fails or prints no message id is never retried, and the
  Linear fallback (the record starting with `@Orca <his Linear handle> `) stands in for that
  attempt only.
- **`dv:manager-mode`, "A supervised session".** The list of what `orca orchestration` is used
  for names the mail to the Head as the merge handoff's `handoff` mail (step 3).
- **`dv:director-mode`, "A merge handoff" (the Head's wake for a waiting item).** The Manager's
  copy of each record arrives as type `handoff`, where it said `merge_ready`. Everything else in
  the bullet is unchanged: it needs no reply, one open item per PR, a wait armed with the record's
  key and Merger, and no merge authority for any session but the record's Merger.
- **`dv:director-mode`, "Reuse a settled chat".** The merge handoff's `handoff` mail to him
  always uses `--chat new`, where it said `merge_ready`.

Not changed: the repeat send to the record's Merger (`--to "orca_session_id:<the record's Merger
session ID>" --type merge_ready`, `dv:manager-mode` step 4, and `dv:director-mode`'s "Merge and
clean up" text about it), which keeps `merge_ready`; the retro readout's `--type status`, whose
reason (`--type handoff` would have him take it over) still holds, since this body names the one
thing he takes over; every version number.

Not tested live: that the Head's bot opens a chat on this `handoff` and arms the wait; no send
was made in this change. The `merge_ready` refusal was seen on 2026-12-09 (above); the same
message for a send with no `--type` was seen on 2026-11-30 (dotfiles
`docs/reference/orca-bots.md`). The accepted types are the ones its message names. This
replaces the assumption in the v0.96.0 notes ("Not tested here") that a `merge_ready` mail to a
bot opens a chat as a `question` mail does: Orca refuses it.

## Tests

- `tooling/evals/test_head_wait.py` adds one case. It checks that step 3 has the command with
  `--chat new --type handoff` and a body that opens with the takeover sentence, ahead of the
  record; that "A merge handoff", "Reuse a settled chat" and the supervised-session list name
  `handoff` and no longer `merge_ready`; and that the repeat send keeps `merge_ready`.
- The case also holds a tripwire on the word `merge_ready`. Every `merge_ready` in the two
  skills (`dv:manager-mode` and `dv:director-mode`) must lie inside one of three listed
  phrases: the repeat send's command in step 4, the step 3 sentence that says Orca refuses
  `merge_ready` for a bot, and `dv:director-mode`'s sentence that names the repeat send's type.
  Any other mention, in prose, in a code span or in a fenced block, in any flag order, fails with
  its line number. The text is compared with whitespace collapsed, so a line wrap hides
  nothing, and no other change is made to it. The tripwire parses no shell command.
- Its cost: a new legitimate mention of `merge_ready` fails the case until someone reads it and
  adds its phrase to the list in `tooling/evals/test_head_wait.py`. Its limit: it knows only
  the word `merge_ready`, so it says nothing about a send that has the wrong type or target
  under another word, and it does not check that an allowed phrase is used correctly beyond
  its exact text.
- Four mutant checks (a `merge_ready` send to a bot in an inline span, the same in a fenced
  block with reversed flags and a backslash-newline, a plain-prose mention, and a mention wrapped
  across two lines) each fail the tripwire, and a control shows the real skills pass and that
  each listed phrase covers a mention that would otherwise fail. The case fails on the files of
  `adb00c6`.

Numbering: 0.98.0 is the next minor after 0.97.0, the higher of main's plugin.json version and the highest dv release or tag.
