# dv — v0.103.0

Minor release. `dv:manager-mode` has a new "Workflow rules" section that applies only in a
project whose `AGENTS.md` or `CLAUDE.md` has a line starting `Workflow rules: on`. A project
without that line reads and behaves as before. A project adds the line only once the Director
can start a successor chat on a Manager's request, which is the `dv:director-mode` follow-up
("Put David's 2026-12-11 Skills workflow rules into dv:director-mode under the same opt-in
line"; the Director's check in rule 7 is part of it), so the rules are never on without a
route to resume. No project carries the line yet.

Why: David said most of the time lost in Skills work is agents waiting on him and repeated
review rounds. His own turns of 2026-12-11 in the Skills Home chat (19:05Z and 19:35Z) set the
rules; the Director decided they ship as an opt-in, because a dv change that binds another
department is reserved to David.

## Changed

- **`dv:manager-mode`, new "Workflow rules" section.** Seven rules, each changing only what it
  names; the Director's authority, the merge rules, MergeWren and the project's approvals stand.
  1. *No reload or start chores for David.* A Manager never asks him to `/clear`, reload or
     type a start command, and a session never refreshes its own chat with `/clear`; a refresh
     is a new chat. The "Expected setting" `/model` and `/effort` hints, the offer in "Ticket
     work belongs in a worktree session" and a successor a person starts under "Metered chats"
     are not asks under this rule. The `dv-latest-check` holds and its line to a verified
     Director stand as written, and the words about reloading in the line a Manager quotes are
     information, not a request to him.
  2. *Authority-off shipping.* Pushing a branch (a normal push) and opening its PR ready go
     ahead without asking again, with every exact-head MergeWren, CI, approval, `dv-latest-check`
     hold and Director merge gate kept. A routine release is the Director's, under the
     project's own release line and its conditions. A push to the default branch is not covered,
     and shipping this way grants no live authority, reserved decision or unrelated start.
  3. *Preflight and test cadence*, as brief lines for a brief that changes rule text or code: a
     table of each rule the new text keeps or overrides, the preconditions of each existing
     procedure a new path goes through and who may trigger it, a check of the change against
     every rule and helper it crosses with each finding closed on the final candidate and one
     push, the tests the change touches (a relevant test CI does not run included) before a
     push, with a green CI on the current head as the full-suite check for what it runs (in
     this repo `validate`: `agentskills validate`, the placeholders check, the parity checks
     and the globbed `tooling/evals/test_*.py`; the release-notes gate and the release
     workflow's PR job stay separate gates), and a test that asserts an invariant at the moment
     of the action.
  4. *Rethink after two substantive review rounds* (a verdict answered with a pushed fix, with the
     "Fix rounds" numbering).
     The engineer stops and proposes a rethink; the revised plan or reduced scope is recorded
     before any further revision, which still gets a fresh review and CI. A stale-PR update is
     not held up, and who may approve a further round is unchanged.
  5. *No lab rehearsal* unless the change touches money or security (a safety boundary
     included); the brief says so in a `Lab rehearsal:` line, and one that qualifies grants no
     new access or live transfer.
  6. *Replies to David are one plain sentence* with at most one action for him, where a report
     would have been given; the evidence goes on the issue, the PR or the Orca item, and the
     sentence names a failure, a blocker or anything skipped or not verified. Each line or block
     a skill requires in its own form stays as it is, outside the sentence (the "Expected
     setting" line or warning, the `dv-latest-check:` line, the one-line notices, the
     `Merge handoff held` line, and what `dv:closeout`, `dv:handoff`, `dv:pickup` and `dv:ticket`
     require), and an ask keeps the form "Every ask to me stands on its own" gives it.
  7. *After a production brief, a successor chat or a merge handoff, the first step is checked
     within 10 minutes*, with the evidence each kind already has: the engineer's transcript,
     the first `dv-latest-check:` line of a successor chat the Director launches (read with the
     outcomes the first step defines: `current`, `patch-behind`, `own-release`, `stale`,
     `not verified`), the record's Merger's acknowledgement. A highlight, question, retro or
     closeout note keeps its own wait rule.
- **`dv:manager-mode`, four short pointers** to that section: one in "How to write a brief" (the
  project's rules), two in "Running the team" (the rerun of `dv-latest-check` and the review
  rounds), and one in "Reporting to me". No other existing text changes, and the first-step
  block stays identical in every dv skill.

Numbering: 0.103.0 is the next minor after 0.102.0, the higher of main's plugin.json version and the highest dv release or tag.
