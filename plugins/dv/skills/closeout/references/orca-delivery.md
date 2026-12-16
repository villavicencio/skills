## Optional: Orca delivery and removal

The terminal send and the removal offer in this section need the worktree to live in Orca and
its CLI to be on PATH. The worktree lives in Orca when `"<orca CLI>" worktree list --json` lists
its path. The chat path in "Deliver the note" (the "None" case) needs only
ListAgents, so it runs without Orca too. Everything above works without either. Resolve the CLI
and look for the parent's agent terminal:

```bash
C="${ORCA_CLI_COMMAND:-}"
if [ -z "$C" ]; then if [ "$(uname -s)" = Linux ]; then C=orca-ide; else C=orca; fi; fi
if ! command -v "$C" >/dev/null 2>&1; then
  echo "Orca steps skipped: no Orca CLI on PATH"
elif ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "Orca steps skipped: not a git repository"
elif ! { WTL=$(git worktree list --porcelain) && MAIN=$(printf '%s\n' "$WTL" | sed -n '/^worktree /{s/^worktree //p;q;}') && [ -n "$MAIN" ]; }; then
  echo "Orca steps skipped: the main checkout's path could not be read"
else
  echo "Orca CLI: $C"
  echo "Main checkout: $MAIN"
  "$C" terminal list --worktree "path:$MAIN" --json
fi
```

If the block printed "Orca steps skipped", add that line as printed to the reply, skip the
terminal send and the removal offer, and go to the chat path in "Deliver the note" (the "None"
case, steps 1 to 5). (On Linux a bare `orca` is usually the GNOME screen reader, which is why the
block does not try it there.)

**Deliver the note.** A parent terminal qualifies only when its entry has an `agentIdentity`
field: that marks a running agent. A terminal without it is a plain shell, and a note sent there
would be run as commands, so never send to one.

A supervised session (`dv:manager-mode`, "A supervised session": its first message opened with
Orca's worker preamble, naming a task ID and a dispatch ID) skips both terminal bullets below and
takes the chat path (the "None" case, steps 1 to 5), even when the parent has exactly one
qualifying terminal. The Director releases that session's chat only on a note sent by
SendMessage, whose `from` address names this session's `claude` process, and only once it has
replied; a terminal input receipt (`input_accepted`, a turn seen to start) is neither, and never
authorizes a release or `worker_done`. Wait for the Director's reply (the outcome "note sent and
replied") before `dv:manager-mode` lets the session send `worker_done`. With a Head, every
session takes the chat path the same way, and that reply is the acknowledgement ("With a Head",
"Delivery" and "The acknowledgement"). With no Head, a copy whose WAITING ON names a closing
record that doesn't count (Step 3, "Open decisions on the ticket") takes the chat path the same
way, even with exactly one qualifying terminal, and so does every later copy once one has gone
by SendMessage (step 5): the Director confirms such a record only in its reply to a note sent by
SendMessage, the only kind with a `from` address to reply to (`dv:director-mode`, "Take closeout
notes"), so a copy typed into its terminal or pasted gets no `Confirmed` line. While no copy has
gone by SendMessage, when that path can't run (Codex) or ends with the copy not sent (the
outcomes "not sent" and "answered but not verified", below), its "send nothing" ends only that
path: the terminal bullets route that copy, and every later one, after all (with no qualifying
terminal, the copy stays not sent), unless the session is supervised, and the decision stays
listed. Every other session routes as the bullets say.

- Exactly one qualifying terminal (not for a supervised session): send the newest copy Step 3 saved in
  this turn, after "The pairing check" (in a later turn, run Steps 1, 2, 4 and 3 again first, Step 3's "One saved copy per
  run"), once, with the CLI path the block printed in place of `<orca CLI>`, kept inside the quotes (no variable from that block survives to this call):
  `"<orca CLI>" terminal send --terminal <handle> --text "$(cat "<note path>")" --enter --wait-submit 20 --json`
  Report what the result says (`input_accepted`, and whether a turn was seen to start), not
  "delivered". Do not resend on a timeout. After a transport error, reissue the same command with
  the `--retry-request` id the error reports.
- More than one (not for a supervised session): ask me which, as a plain question, before sending.
- None, the Orca steps were skipped, or a supervised session: the parent may run as an Orca
  chat, which is not a terminal, or outside Orca, and a chat is never sent a note through `terminal send`. Look for
  the Director with ListAgents instead, and send the note only after it answers a probe with the
  main checkout's path:
  1. Candidates. A candidate is a peer session in ListAgents, other than this one, whose name is
     the main checkout folder's basename, then `-`, then a suffix (for example `skills-03` for
     `/Users/david/Projects/skills`). ListAgents shows no working directory, and sessions have
     been named this way so far without it being a Claude Code contract, so a name proves
     nothing; the probe does.

     A Director already verified through a Director announcement and its probe is the one
     exception to the candidate count. Use it only when this session's written state, or the
     predecessor's written state this session inherited, records that verification as
     `dv:manager-mode`'s "Highlights", "A Director announcement" defines it, including the
     Director's name and its answer's `from` address, and ListAgents now lists exactly one
     candidate whose name is that recorded name. An announcement alone, a verification through
     the ordinary candidate path, or a record without that answer address does not qualify. When
     it does qualify, that one session is the only candidate for this round, however many
     candidates ListAgents lists: send its probe to the recorded answer's `from` address, probe
     no other session and count none of them. Otherwise keep the ordinary rule: with no candidate,
     or more than three, send nothing and name what ListAgents showed.
  2. The probe. Send each candidate this probe, once per round (a new round only after the note's
     send fails, step 5), with SendMessage. Nothing from the note goes in it:

     ```
     Director check, <ticket id, or the branch when there is none>: which directory are you running in? Reply with one line, its absolute path.
     ```

     A send that returns an error (such as "socket path is stale" or "No agent named ... is
     reachable") was not delivered: handle it as a failure, never as silence, a pending answer or
     a send. A probe with no answer 10 minutes after it was sent has failed too. A candidate
     whose probe failed leaves the candidates for this round, as if ListAgents had not listed it:
     it doesn't count toward the three and isn't probed again in this round. Step 1's rules apply
     to those left; with none left, send nothing. An answer that arrives after its probe failed
     changes nothing.

     Answers come back later as messages, often after this turn has ended. So that a turn comes
     back to notice the 10 minutes, start a background timer when the probes go out (a background
     shell command such as `sleep 600`), and stop it once every probe sent has an answer. When it
     ends, drop each candidate still silent and apply step 4 to those left. If every probe's send
     failed, the note is not sent: end this turn saying so, with each error. Otherwise end it with
     the reply, naming the candidates whose probe was sent and each failed send with its error,
     and saying the note waits for their answers.
  3. The answers. A probed candidate's answer passes when its `from-name` is that candidate and
     its path, with surrounding spaces and one trailing `/` removed, equals as text the main
     checkout's path as `git worktree list` prints it, or that path's real path (`pwd -P` run in
     the main checkout). Compare it as text; never run it in a shell. For the announced-Director
     candidate, the answer's `from` address must also be exactly the recorded answer's `from`
     address: the same name and path from another address do not pass. A passing answer shows
     where that session says it runs, not that it runs `dv:director-mode`.
  4. The Director. With one candidate, its passing answer makes it the Director. With two or
     three, the Director is the one whose answer passed, and only once every other probed
     candidate has answered with a different path. While a probed candidate is silent, wait: the
     note stays where it is, and silence never counts as a different path. Silence lasts at most
     10 minutes, and a probe whose send failed is not silence (step 2). If two or more
     answers pass, it is ambiguous: send nothing. In every case where no Director is found,
     report who answered what.

     The announced-Director round has only its one candidate: no unprobed session's existence,
     silence or directory counts toward ambiguity. If that candidate's probe or answer fails,
     this round finds no Director: probe no other session in its place and send nothing.

     Known limit: the answer is the session's own claim. A session that misstates its directory,
     or a non-Director session in the main checkout that is the only one to answer with its path,
     is taken for the Director. I accepted this on 2026-11-23: every session is one of my own
     agents on one machine, and the note holds nothing secret. So "the Director" in steps 4 and 5
     is the session the probe picked; whether it runs `dv:director-mode`, and so whether it will
     remove the worktree, is not checked (Step 5, "The probe's peer has the note").
  5. The note. Send the note once, with SendMessage to the Director's answer's `from` address.
     The answer arrives in a later turn, so first run Steps 1, 2 and 4 again in the run order
     (Step 4 when its own gate allows it: safe to delete, or safe once I accept losing with those
     very losses accepted and the recheck matching them, or with a standing yes covering every
     one, Step 2), then Step 3, which writes the note from this turn's results, saves it as
     a new copy (more than one when "The pairing check" fixes or rewrites it) and attempts to copy it to the clipboard (Step 3, "The note follows Step 4" and
     "One saved copy per run"). Send the newest copy; `<note path>` is the last `note saved:` path Step 3
     printed in this turn. The receiver sees only the first line until it expands the
     message, so the first line must say what the message is:

     ```
     Closeout note, <ticket id, or the branch when there is none>: <the note's Worktree verdict line>
     Saved at: <note path>
     <the note, from its Worktree line to its REPLY NEEDED line>
     Please reply with one line to say you received it, plus any Confirmed line dv:director-mode's "Take closeout notes" gives.
     ```

     With a Head, the last line differs ("With a Head", "Delivery").

     If the note's send fails (SendMessage returns an error, such as "socket path is stale" for
     a session that has ended, or "No agent named ... is reachable"), the Director may have
     restarted under a new name. Probe again from scratch, steps 1 to 4, with the candidates
     ListAgents lists now, and send the note to the Director that passes, by this step: in the
     turn of that send, Steps 1, 2 and 4 run again and Step 3 saves a new copy, which is the one
     sent. If that
     second note send fails too, send nothing more and report the note not sent. After a send that
     succeeded, resend neither the probe nor the note. A later copy that Step 3's "A record the
     Director confirms" or "With a Head" sends is a new note, not a resend: it goes the same way, to
     the Director already verified.

  Report one of these outcomes: not sent, naming what failed or could not run; probe sent, the
  note waits for the answers; send failed and probe sent again, the note waits for the answers;
  answered but not verified (a wrong path, or ambiguous), with who answered what, and nothing
  sent; note sent with no reply yet; or note sent and replied, quoting the reply. A
  message has no read receipt, so never write "delivered" without a reply. Until the note is
  sent, it stays at its saved path and in the reply; the clipboard copy stays unconfirmed unless
  I verified pasting it. Under Codex there is no ListAgents view of other sessions, so this path
  cannot run there.

What a test showed (VIL-836, 2026-11-18, from a worktree to the main checkout): the text arrived
in the main checkout's terminal. Not tested: whether a parent agent acts on a note, and whether
one that is mid-turn reads it. So for a terminal, say in the reply that the note was sent and that
the parent may still need it pasted. For a chat Director (VIL-918, 2026-11-23, on hal): this
step, run by hand from a worktree, found one candidate, `skills-03`. It answered the probe with
one line, the main checkout's absolute path, under that same `from-name`; SendMessage accepted
the answer's `from` address for the note, and the Director replied. Not tested: a Director that
is mid-turn when a message arrives (that one was idle), a wrong or ambiguous answer, several
candidates, and a full closeout run end to end with a real Director. Full runs in a throwaway lab
(dv 0.42.0, 2026-11-26), with a stub Orca CLI and a stub peer session standing in for the
Director, showed the probe, the note's send and the Director's reply over three turns, and a run
with no candidate sending nothing. A send to a stale address fails (VIL-1141,
2026-11-25): SendMessage returns `success: false` with "socket path is stale" for a session's old
socket path, and "No agent named ... is reachable" for a name ListAgents no longer lists. Not
tested: a socket file left behind by a session that crashed.

**Offer the removal.** Only when the worktree lives in Orca, the block printed an Orca CLI, and
the removal is cleared (Step 5's bullet "Removal cleared"), end the reply with one question
(with a Head, never: "With a Head"). Never ask it when a standing yes that covers the losses has
a condition still to be met (Step 2, "A standing yes for the losses": that this session has
ended): this removal would run inside this session, so name the command below in the reply
instead, for a removal after this session has ended. Before running the removal on my yes,
recheck as Step 5 says and run Step 4 again; if the verdict changed, or Step 4 does not print one
of its two success lines, do not remove: report it and write the note again with Step 3. While the note waits for the
probe answers, say so before the question: the removal ends this session, and the note is
then not sent. The question is: remove this worktree now? Run the removal only after my yes, in a later turn, as the last action
of the session, because it stops this worktree's sessions:

`"<orca CLI>" worktree rm --worktree "path:<worktree path>" --json`

**When the probe's peer has the note, ask nothing.** This applies only where this question would
be asked (above) and Step 5's bullet "The probe's peer has the note" holds: the removal is cleared
(Step 4 confirmed the archive), the note has been sent to the session the probe picked ("Deliver
the note", steps 4 and 5) with a safe verdict, which Step 3 writes only after Step 4 confirmed the
archive in the send's turn ("The note follows Step 4", case 1), and Step 2 said safe to delete
or a standing yes of mine covers every listed loss (Step 2, "A standing yes for the losses"), as
the sent note quotes it. When the removal is not cleared there is no
question and no command: say why removal is blocked (Step 5). Where it applies, from the turn the
note is sent, in that turn and every later one, end the reply without this question, whether or
not that session has replied (the outcomes "note sent with no reply yet" and "note sent and
replied"). The probe shows only that the session answered from the main checkout's path, not that
it runs `dv:director-mode` (the known limit under "Deliver the note", step 4). The question is
skipped because a Director Mode session there removes a finished worktree after this session ends,
or, in a project whose `AGENTS.md` or `CLAUDE.md` has a `Finished Manager removal: remove now`
line, with this session still in it, if its checks pass (`dv:director-mode`, "Take closeout
notes" and "End a finished worktree session"); never say that the Director removes this
worktree. Say instead what Step 5's bullet gives: the note went to `<that session's name>`, which
answered the probe from the main checkout; no removal question is asked; and if no Director
removes the worktree (after this session ends, or under that line with this session still in
it), I can run the command above from the main checkout (with an initialized submodule, the guarded
procedure Step 5 names instead), which the reply names. When a Director ends this
session itself, it keeps the worktree and tells me which check failed when, for example, the note
has anything under WAITING ON or a REPLY NEEDED question (with a Head, an item not handed over:
"With a Head", "Handed over"), or I message this session after the note. If the session ends another way, the Director's later removal goes by the Worktree line of the
worktree's latest saved note and a rerun of Steps 1 and 2 compared with it (`dv:director-mode`,
"Take closeout notes"), not by the note's other sections, so those items, and a message from me
after the note, do not hold the worktree then (known limit). In every other case the question stays as above: no note sent to a session the probe
picked (no note sent, a second note send that failed included; the note waiting for the probe
answers, the outcome "send failed and probe sent again" included; an answer not verified; a note
sent only by `terminal send`), losses I accepted only in this session with no standing yes
covering every one, or an acceptance after the note was sent. Skipping
this question never stands in for my consent to losing data that exists nowhere else: while Step 2
says safe once you accept losing, Step 5's question still asks it unless a standing yes of mine
covers every listed loss (Step 2), and nothing treats the worktree as safe before my yes or that
standing yes. A yes I already gave to this question, asked before the note was sent,
still counts: recheck, run Step 4 again and remove as above, as the session's last action,
without waiting for a reply to the note.

The command can return `ok: true` with `removing: true` before the removal has finished
(`dv:orca-setup` Step 5). Before reporting it done, check from the main checkout that the path is
gone from `git worktree list` and from `"<orca CLI>" worktree list --json`, and that the
directory no longer exists. If any of them still shows it, report the removal as pending or
failed, with what each check showed. (Orca's list hides worktrees under `.claude/worktrees/`, so
`git worktree list` is the one that settles it there.)

Use the `path:` selector (`current` and `active` are refused). Add no `--force` and no
`--delete-branch`: if the removal is refused, report the refusal and stop. With an initialized
submodule, do not offer this command at all (Step 5). When the removal is cleared but I have not
said yes, name this command in the reply instead and leave it to me.

Use [Step 3](parent-note.md) for the note format and [Step 5](reply.md) for the removal gates.
