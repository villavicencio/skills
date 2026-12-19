### Step 5 — Reply, and leave the removal to me

When the removal is cleared (the bullet "Removal cleared", below), name the removal command for
the tool that made the worktree, to be run from the main checkout after this session has ended.
Do not run it.

- A worktree under `<main checkout>/.claude/worktrees/<topic>`, where `wt` is on PATH:
  `wt done <topic>`.
- Otherwise: `git -C <main checkout> worktree remove <worktree path>`. It keeps the branch;
  deleting a merged branch is a separate procedure and not this skill's.
- If the worktree lives in Orca and its CLI resolved (section below), the Orca removal offer
  replaces this command; otherwise keep the command above.
- While the note waits for the probe answers ("Deliver the note", below), say that removing the
  worktree ends this session, and the note is then not sent.
- **Removal cleared.** Name a removal command, in the reply or the note, only when Step 2 said
  safe to delete, or it said safe once I accept losing and my answer for those losses is given (I
  accepted those build-output lines and reflog-only commits, the recheck below still matching, or
  a standing yes of mine covers every one, Step 2, "A standing yes for the losses", its pairing
  proven by the pairing check before Step 4 (the skill, "The pairing check before Step 4"), the
  saved note not failed by Step 3's pairing check), and Step 4's
  latest run confirmed the archive (its two success lines, Step 4), before Step 3 wrote the latest
  note (Step 3, "The note follows Step 4"). When that standing yes has a condition still to be
  met (Step 2: that this session has ended), say with the command, in the reply and in CLEANUP,
  that it is only for a removal after this session has ended. Otherwise, whether or not the note went to the session the probe picked, name
  no command and don't leave the removal to a Director: say why removal is blocked (what would be
  lost, the check that did not run, or the archive not confirmed or not yet run), and for losses
  not yet accepted, and not covered by a standing yes (Step 2), ask the question in the paragraph
  below.
- **The probe's peer has the note.** This bullet applies when the removal is cleared, the note
  has been sent to the session the probe picked ("Deliver the note", steps 4 and 5) with Step 4's
  archive confirmed in that send's turn (so the note sent says safe: Step 3, "The note follows
  Step 4", case 1), and either Step 2 said safe to delete or a standing yes of mine covers every
  listed loss (Step 2, "A standing yes for the losses"), as the sent note's `Standing yes for`
  lines quote it. Closeout then knows only that the session the
  probe picked answered it with the main checkout's path: the answer is that session's own
  claim, not proof that it runs `dv:director-mode` ("Deliver the note", step 4, known limit). "Offer the
  removal", below, asks no removal question, because a Director Mode session in the main checkout
  removes a finished worktree after its session ends, or, in a project whose `AGENTS.md` or
  `CLAUDE.md` has a `Finished Manager removal: remove now` line, with this session still in it,
  if its checks pass (`dv:director-mode`, "Take closeout notes" and "End a finished worktree
  session"). Never say that the Director removes this worktree. Say that the note went to
  `<that session's name>`, which answered the probe from the main checkout; that no removal
  question is asked; and that if no Director removes the worktree (after this session ends, or
  under that line with this session still in it), I can run the removal command, which the reply always
  names (with an initialized submodule, the guarded procedure the bullet "Initialized
  submodules" names instead). Losses I accepted only in this session, with no standing yes
  covering every one, fail the Director's check on the note
  (`dv:director-mode`, "End a finished worktree session", check 1), and an acceptance after the
  note is a message from me after it (check 3), so in either case the removal stays mine and the
  question is asked, as when no note was sent. Those checks hold while a Director ends this
  session itself, removing the worktree after this session ends or, in a project whose
  `AGENTS.md` or `CLAUDE.md` has a `Finished Manager removal: remove now` line, with this session
  still in it; if the session ends another way, the Director reads the worktree's latest saved
  note before any removal and keeps the worktree on any verdict check 1 refuses, when it finds no
  note, or when the closeout recheck fails (`dv:director-mode`, "Take closeout notes" and "Merge
  and clean up").
- **Initialized submodules.** When the removal is cleared and Step 1 printed "initialized
  submodules" above 0, `wt done`, `git worktree remove` and a plain `orca worktree rm` all refuse
  this worktree. Say so, and point to the guarded procedure instead of a plain command:
  `dv:orca-setup` Step 5 (`orca worktree rm --force`, after its submodule checks) or dotfiles
  `docs/agents/code-review.md`, "Worktrees with submodules are detached, not removed". Do not
  offer `--force` yourself.

When the worktree is not safe, or not confirmed safe, name no removal command and offer none.
When a standing yes of mine covers every listed loss (Step 2, "A standing yes for the losses"),
its pairing proven by the pairing check before Step 4 (the skill) and the note not failed by Step
3's pairing check, ask no question about them: Step 4's gate lets it run, and a case 1 note quotes it (case 2 when
the archive is not confirmed; Step 3, "The note follows Step 4"). When Step 2 said safe once I accept losing (never while a nested git repo is
listed: that is not safe), I have not said yes yet, and no standing yes covers every listed loss,
the note says the losses wait on my yes (Step 3, "The note
follows Step 4", case 3). With a Head this question is not asked: it is an open item ("With a
Head", "The losses"). Otherwise end the reply with one plain question that names what would be lost:
each build-output line whole, as Step 1 printed it, per-kind counts, fingerprint and kinds hash included, for example
`__pycache__/ (any depth): 666 entries in 87 directories: 600 same as the main checkout, 66 only here, 0 different, 0 not examined; fingerprint 3f9a0c1e2b7d; kinds hash 8c41d07e5a93`,
and the reflog-only commits as the verdict names them, count, list id and list included (Step 3,
"The losses on the Worktree line"). Accept losing them? On my yes, recheck first
(below), then run Step 4, then write the note again with Step 3 (a new copy that follows this
Step 4), then, only if Step 4 confirmed the archive, name the removal command (or make the Orca
offer below); otherwise say why removal is blocked (the bullet "Removal cleared").

**Recheck in every later turn.** A yes arrives in a later turn, and the worktree may have changed
since the verdict. Before acting on any yes (accepting losses, archiving, removing), run the Step 1
block again and apply Step 2 to its output. Act only if the verdict is the same and, for "safe
once you accept losing", every build-output line is the same as printed, word for word: its
name, entry count, directory count, every per-kind count (same, only here, different, not
examined), its fingerprint and its kinds hash. The fingerprint covers each entry's path and a regular file's
contents or a symlink's target, so a build-output file edited, replaced or renamed in place, or a
symlink pointed elsewhere, changes it even when every count stays the same; file modes and times
are not part of it. The kinds hash covers each entry's path and kind, so a change only to the
main checkout's copy that moves any entry between same, only here and different changes it, even
when another entry's move the other way leaves every count as it was. A fingerprint or kinds hash
that reads `unknown` comes with a check that did not run, so the verdict is not the same. The reflog-only commit count and list id must be the same too, and
no nested git repo may be listed. If anything changed, act on nothing: report the new verdict,
write the note again with Step 3 if the saved one no longer holds (a new copy, after Step 4 only
when its gate allows it for the new verdict: safe to delete, or a standing yes that covers every
loss it lists, Step 2; otherwise a changed "safe once you accept losing" verdict waits on a new
yes, Step 3's case 3), and ask again for any yes still needed.

Reply in this order, short:

1. One line: the verdict as the note's Worktree line gives it (Step 3, "The note follows
   Step 4"): safe to delete; safe once you accept losing (each build-output line whole, as Step 1
   printed it, per-kind counts, fingerprint and kinds hash included, and the reflog-only commits,
   as the Worktree line gives them: Step 3, "The losses on the Worktree line"); not safe to delete (and what
   would be lost, each nested git repo by path); or not confirmed safe (and which check is
   missing, that the handoff archive is not confirmed, or that the listed losses wait on my yes).
   Then the Not checked list from Step 2.
2. **Needs you:** decisions waiting on me, and anything still owed on the ticket that this
   session could not close. Leave it out if there is none. With a Head, it holds only what "With
   a Head" leaves there.
3. The verified facts, one line each: the ticket and its state; each PR and its merge state; what
   the worktree holds beyond the default branch; the main checkout against its remote (behind,
   ahead, dirty); where the handoff went, or that it was left; each `Standing yes for` line the
   note gives, when a standing yes covers the losses (Step 2); where this turn's copy of the note
   was saved (when an earlier turn saved one, that this copy supersedes it) and
   the clipboard attempt status from Step 3 (unconfirmed unless I verified pasting this note);
   what happened with the Director, as one of the outcomes in "Deliver the note" (not sent and why, probe sent and the note waiting for the answers, send
   failed and probe sent again with the note waiting for the answers, answered but not verified
   (a wrong path, or ambiguous), note sent with no reply yet, note sent and replied); the removal
   command only when the removal is cleared (Step 5's bullet "Removal cleared"; otherwise no
   command, and why removal is blocked), and, when Step 5's bullet "The probe's peer has the
   note" applies, the words that bullet gives: the note went to `<that session's name>`, which
   answered the probe from the main checkout; no removal question is asked; and if no Director
   removes the worktree (after this session ends, or, in a project with the
   `Finished Manager removal: remove now` line, with this session still in it), I can run the
   removal command named here (with
   an initialized submodule, the guarded procedure Step 5 names instead).
4. The line the optional section below tells you to add, if any.
5. The full note itself in a fenced code block, whatever the clipboard status, so I can copy it.
