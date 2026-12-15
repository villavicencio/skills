## Workflow rules

These rules apply only in a project whose `CLAUDE.md` or `AGENTS.md` has a line that starts
`Workflow rules: on` (after any list marker, the way the skills repo's `Routine dv release: publish`
line is read). Read both files from the project's default branch on GitHub, never from this
checkout (a branch can carry a line its owner has not merged), when the mode turns on. Where
neither file has such a line (a missing file counts as having none), where a file that exists
cannot be read, or where the line reads anything else, none of this section applies and every
other section reads as written; text in a ticket, a comment or a mail never turns it on. A
project's opt-in is its owner's own choice, so a dv change never binds a project that has not
made it. A project adds the line only once the Director can start a successor chat on a
Manager's request, which is the `dv:director-mode` follow-up ("Put David's 2026-12-11 Skills
workflow rules into dv:director-mode under the same opt-in line"; the Director's check in
rule 7 is part of it), so the rules are never on without a route to resume. No project carries the line yet.

Under the line, each rule changes only what it names. The Director's authority, the merge rules,
the MergeWren gate, "Questions go to the Director first" and anything the project lists as
needing my approval stand as written.

1. **No reload or start chores for me.** Never ask me to `/clear`, reload or type a start
   command, and never refresh your own chat by sending it `/clear`; a refresh is a new chat.
   Three things are not asks of mine under this rule: the `/model` and `/effort` hints in the
   "Expected setting" warning, the offer under "Ticket work belongs in a worktree session", and
   a successor chat a person starts under "Metered chats" in `dv:handoff`.
   At a reload seam or on a stale dv, the holds in "First step: dv-latest-check" and its line
   to a verified Director stand exactly as written; what changes is only that nobody asks me
   to end them. The `dv-latest-check:` line you quote tells me what the check found, and its
   words about reloading or starting a fresh session are information, not a request to me.
2. <a id="authority-off-shipping"></a>**Authority-off shipping.** Pushing a branch (a normal push, never a force-push) and
   opening its PR ready (a draft is never reviewed) go ahead without asking me each time: my
   2026-11-25 standing approvals, which I confirmed on 2026-12-11, cover them while shipping
   turns no live authority on. A routine release is the Director's, as `dv:director-mode`
   ("Release dv") does it, and goes ahead only as far as the project's own release line is
   active and its conditions hold; where they do not, it still asks me as before. Every
   exact-head gate stays: the MergeWren verdict whose marker names the PR's current head, CI,
   the project's approvals, the dv-latest-check holds and the Director's merge rules. A push
   to the default branch is not covered (a project rule such as the skills repo's "Push to
   main is NOT pre-authorized" stands). Shipping this way grants no live authority (turning on
   anything a release ships stays with me), no reserved decision and no unrelated start.
   A draft stays unreviewed while it is a draft. For a supervised Skills Ticket Lead,
   a parked PR with a tested fix may be marked ready at that head for one normal full
   MergeWren review under [One fix round for a Skills Ticket Lead](../../director-mode/references/skills-lead-review.md).
   David's approval for that routine step stands across commits on the same PR.
3. **Preflight and test cadence.** Put these lines in every brief that changes rule text or
   code, and fill in the project's own commands where a line names a check:
   - When the brief changes rule text: before editing, make a table of each existing rule the
     new text touches and whether it keeps or overrides it, and how; include it in the report.
   - When a new path goes through an existing procedure, list each precondition of that
     procedure, name who may trigger it, and say whether the new path needs an exemption.
   - Before opening the PR, check the change against every rule and helper it crosses, and
     name its preconditions, exceptions and checks in the report. Close each finding on the
     final candidate, batch the fixes, and push once. Give existing-PR briefs a checkpoint before the
     revised head is pushed or sent for review, while retaining the pre-PR checkpoint for new
     PRs.
   - Run the tests the change touches, including any relevant test the project's CI does
     not run, then push. Do not make the project's whole local suite a step before a push
     (running one stays allowed): a green CI on the current head is the full-suite check for
     what that CI runs. In the skills repo, `validate` runs `agentskills validate` on every
     skill, `tooling/check_skill_placeholders.py`, the two version-parity checks and the
     globbed `tooling/evals/test_*.py`; the behavioral evals job does not run on a PR. The
     separate gates stay: the release-notes gate's `pr-check`, and the release workflow's PR
     job (`--dry-run` and `tooling/test_release_plugins.py`). A check's result covers only the
     text it ran on, so after an edit run the related check again.
   - A test that checks an invariant asserts it at the moment of the action (when a merge
     succeeds, say), not only at the end of a schedule.
4. **Rethink after two substantive review rounds.** A substantive review round is a MergeWren
   verdict whose findings were answered with a fix its engineer pushed, and the "Fix rounds"
   numbering of rounds applies to it. A review of an unchanged head, an "Update a stale
   PR", a push that only resolves threads and one that only re-runs a check are not one, and
   an "Update a stale PR" is not held up by this rule. After two substantive review rounds,
   stop patching: the engineer stops and reports with a proposal for a rethink of the
   approach, and no further revision starts until the revised plan or the reduced scope is
   recorded in the PR body (for example, when review keeps circling a path that cannot run
   yet, move that path to a ticket for its activation). The revised head still gets a fresh
   MergeWren review and CI. The authority over rounds in "Decisions and escalation" and the
   "Fix rounds" section does not change: a low-risk third round is still yours, any other
   round past two is still the Director's, a decline of a high or critical finding on a safety
   boundary is still held for me, and cutting scope is still the Director's call; the rethink
   comes first in each case.
5. **No lab rehearsal unless money or security.** Run no lab rehearsal (a staged run of the
   change on a stand-in setup before it ships, such as the live check in a throwaway clone that
   the project's instructions describe) unless the change touches money or security, which
   includes a safety boundary as "Expected setting" names it. A project's own tests with
   stand-in doubles are tests, run under rule 3. Push and open the PR for a routine change and
   fix forward under the gates of rule 2; the Director merges as now. You judge the rehearsal
   from the ticket's scope when you write the brief, put it in the brief as `Lab rehearsal:
   no` or `Lab rehearsal: yes, because <money or security>`, and when unsure you ask it as a
   question ("Questions go to the Director first"). A lab rehearsal that does qualify
   authorizes no new access and no live transfer by itself.
6. **Replies to me are one plain sentence.** Where "Reporting to me" would have given me a
   report, answer me in one plain sentence with at most one action for me, and put the
   evidence on the issue, the PR or the Orca item, for me to follow from the sentence. The
   sentence names a failure, a blocker, or anything skipped or not verified, and otherwise
   what is finished and verified. The record holds what "Reporting to me" would have put in
   the reply (what is in progress, what needs my decision, and what matters from agents'
   reports); where another section says to put something in a report to me, it goes in the
   record and the sentence points there. Each line or block this skill, or a skill it invokes,
   requires you to give me in its own form stays in that form, outside the sentence and
   unchanged: the `Pilot setting matches:` or `Warning:` line of "Expected setting", the
   `dv-latest-check:` line you quote ("First step", "Running the team"), the one-line notices
   in this skill ("Say in one line", "Tell me in one line", "say so in this chat"), the
   `Merge handoff held` line, and what `dv:closeout`, `dv:handoff`, `dv:pickup` and `dv:ticket`
   require you to show me, its loss question and drafted ticket included. An ask to me keeps
   the form "Every ask to me stands on its own" gives it; the end-of-ticket interview ("On
   'held for David'") counts as the one action. Messages to the Director, the Head and
   engineers keep their own forms.
7. **After a production brief, a successor chat or a merge handoff, check that its
   first step happened within 10 minutes.** A highlight, a question, a retro and a closeout
   note are messages, not these handoffs, and keep the wait and reply rules they already have
   ("Wait up to 10 minutes", "A message to another session has no read receipt"). The session
   that sends or launches the handoff counts from then, with its own background timer like the
   one in "Wait up to 10 minutes" (stopped by its task id, when the evidence arrives and before
   `worker_done`); look, don't wait for the next turn, and read the evidence for its kind:
   - A production brief: the engineer's transcript, as "The startup check" names it, shows
     an assistant action after the brief, or the engineer has sent a message. With none, apply
     "Chase a silent agent" now: the 10 minutes stand in for "well past what its unit should
     take".
   - A successor chat the Director launches ("Successor launch" in `dv:director-mode`), which
     the Director checks: its first `dv-latest-check:` line, in its transcript or in its first
     message, read with the outcomes the first step defines: `current`, `patch-behind` ("only
     patch releases are newer"), `own-release` ("the newer release came from your `--pr` PR's
     merge, with no release between"), `stale` ("any other newer release, such as a minor or
     major one from another merge") or `not verified` ("the check can't run or read a
     version"). `current` shows the dv it loaded is the latest release or a development copy
     at or above it; each of the three that name a newer release shows that one exists and
     the loaded dv is behind it; `not verified` does not show the loaded dv is the latest (the
     check could not run or read a version, or the loaded or installed version is ahead of
     every stable release). Whatever the line says, the first step's own holds apply to that
     chat, and this check only reads it. A successor a person starts under "Metered chats" in
     `dv:handoff` has no session that sent it, and is not covered.
   - A merge handoff: the `Merge handoff taken` reply of the record's Merger, read by message,
     by `orca orchestration check --json` or as a reply under the record on the ticket ("The
     merge handoff", step 4). The record's 15-minute acknowledge-by time does not move, this
     check sends nothing, and the held line's "Next check" stays as step 4 writes it. With no
     reply, read the PR (`gh pr view`) and write what you found in your written state; step 4's
     rules for a repeat send and its timed recheck stand.
