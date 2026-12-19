### Step 3 — Write the parent note and copy it

Run this after Step 4, in the same turn, or right after Step 2 when Step 4 is skipped. Write the
note as plain text, no markdown, for a reader who was not in this session. Include only what the
parent needs to act on or to avoid redoing. Every state in it comes from Steps 1, 2 and 4 as run
in this turn. Use these headings in this order, and write "none" under one with nothing to say.
The `Standing yes for` lines appear only as case 1 below says, one per loss; otherwise leave
them out:

```
CLOSEOUT NOTE from <branch or "detached"> at <worktree path>, <date and time with zone>
Session: <this session's Claude Code session id, or "unknown">
Worktree: <safe to delete | safe once you accept losing: <losses> | NOT safe to delete: what would be lost, each nested git repo by path | not confirmed safe: what is unverified>, by these checks
Not checked: <the fixed list from Step 2>
Standing yes for <one loss, word for word as the Worktree line names it>: "<my words that name it and state its conditions, quoted>" (<source file>, <the date the words give for the yes, or else the file's modified date, saying which>); conditions: <each, with what in this run showed it>; still to be met at removal: <that this session has ended, or none>

WHAT SHIPPED
<ticket id, title and state now; each PR with number, merge state and link; releases and tags>

TICKETS FILED OR CHANGED
<id, what changed>

NOTICED, NOT FILED
<things seen along the way that nobody has written down anywhere else>

WAITING ON <the user's name; with a Head, the Head's name ("With a Head")>
<decisions only they can make, each with a recommendation>

CLEANUP THE PARENT OWNS
<pull the main checkout if it is behind; the removal command only where "The note follows Step 4" allows it, otherwise "no removal command" and why; anything else>

REPLY NEEDED: <no | yes: the question; with a Head, its Qk>
```

Reserve WAITING ON for decisions and required read failures. Keep verified loss reminders
on the Worktree and Standing yes for lines as case 1 prescribes, with outstanding removal
conditions in CLEANUP. Put independent future suggestions in NOTICED, NOT FILED if new,
or reference their ticket under TICKETS FILED OR CHANGED if filed here. Neither reminder
alone needs a decision. Never move an unresolved approval or an unreadable decision record
out of WAITING ON to clear a supervised session.

**The losses on the Worktree line.** `<losses>` is Step 2's verdict list, in one of these forms:

```
<build-output line>; <build-output line>
<build-output line>; reflog-only commits: <n> commit(s); list id <12 hex>: <the commits as listed>
<build-output line>; reflog-only commits: <n> commit(s); list id <12 hex>; the first 50: <the first 50 as listed>
```

Each `<build-output line>` is one build-output line Step 1 printed, whole and word for word, its
leading spaces aside. Write each one Step 1 printed, in its order, however many there are (none
when the reflog-only commits are the only loss), each two losses joined by `; `. `<n>` and
`<12 hex>` are the count and list id Step 1 printed for the reflog-only commits: the second form
is for 50 commits or fewer, the third for more, when Step 1's line goes on with `; the first 50:`.
`<the commits as listed>` is each commit line Step 1 listed under it, and
`<the first 50 as listed>` the 50 it listed, without their leading spaces, in its order, joined
by `; `. Nothing else goes between `safe once you accept losing: ` and `, by these checks`: no
parentheses, no other wording of a loss, no `reflog-only commits: none`, and no word on who
accepted what. Each `Standing yes for` line names one loss word for word as the Worktree line
names it: a build-output line whole, and the reflog-only commits from `reflog-only commits: ` to
the end of the losses, their list included. With `…` for the rest of the template's line:

```
Standing yes for <build-output line>: …
Standing yes for reflog-only commits: <n> commit(s); list id <12 hex>: <the commits as listed>: …
Standing yes for reflog-only commits: <n> commit(s); list id <12 hex>; the first 50: <the first 50 as listed>: …
```

**The Session line.** Write the value `printf '%s\n' "${CLAUDE_CODE_SESSION_ID:-unknown}"` prints
in this session (Claude Code sets that variable for its Bash tool), or `unknown` when it prints
nothing or anything but letters, digits and `-`. The Director matches the note to the session
that wrote it by this line, so an older session's note does not stand for a later session that
left none, as far as the Director can see that later session: one that left a Claude Code
transcript of its account on its host, attributed to this worktree by its `cwd`
(`dv:director-mode`, "The note's session check", which states its limits). A note that names no
session (`unknown`) never lets the Director remove the worktree: its check can't run, so the
worktree is kept for me.

**Open decisions on the ticket.** Before you write WAITING ON, read the comments
(`list_comments`) of the ticket and of each other ticket that this session, or an earlier one on
this ticket, wrote an open decision on (`dv:manager-mode`, "An open decision on the ticket"; the
other tickets come from your written state, the handoff and earlier copies of the note), and
find every open decision there, this session's and earlier sessions'. One whose closing record
counts is settled: leave it out of WAITING ON, and so out of the REPLY NEEDED line. Every copy of
the note reads them afresh. Every other open decision is still open and goes under WAITING ON
(with a Head, as an item that keeps its key: "With a Head", "Open items"), its entry naming the
link of any closing record that doesn't count, so the Director can check it ("A record the
Director confirms", below). A closing record counts only when all of these hold:

- It is a comment on the open decision's own ticket in `dv:manager-mode`'s closing form, outside
  every excerpt, and its `Key:` is the open decision's original key, compared exactly as the
  whole value.
- Its `Settled by:` is one that form allows for this decision, judged against the open
  decision's own fields: the verified Director with an answer that counts (its `Confirmed` line
  included, below); my own explicit yes with its source; with a Head, for a choice a written
  rule reserves for someone else's explicit yes, the yes, with its source, of the person the open
  decision's `Reserved:` names; with a Head, the Head, by a verified receipt
  (`the Head, verified receipt <key>, answer <message id>`), only for a decision in
  `dv:director-mode`'s Head-only set; `own call`, only for a decision of a kind `dv:manager-mode`'s
  "'Ask David' becomes this" makes the session's own; or `way forward`, only when the way
  forward, which needs no one's yes, settled it.
- Its settlement is one you can verify yourself. A yes, mine or that person's, in its source
  (below), and a receipt (below), you can verify whoever posted the record. The other three rest on what only the
  closing session saw (the Director's reply from its verified `from` address, its own call, its
  own way forward), so they count only in a closing record this session posted itself: one your
  written state records, by its comment id and text, with the answer or call it rests on, and
  whose text on the ticket still matches it. A record another session or the Director posted
  with one of those three doesn't count here; the decision stays listed with that record's link
  until your own closing record on the Director's confirmation of it reads back ("A record the
  Director confirms"). With a Head, a
  decision under `dv:director-mode`'s "What no default decides" (`Reversible: no`, `CEO's 1%:
  yes`, or a `Reserved:` other than none) counts only as that bullet says, never by `own call`,
  `way forward` or the Director's own answer. A yes counts only once you have checked its source
  yourself, as `dv:director-mode`'s "An approval travels in its own field" says: that person's
  own ticket comment (its Linear author that person's own account; for mine, my own account) or
  that person's message in a chat you can read. A source you can't read (a chat that isn't yours)
  keeps the decision open, and so does a copy of the words in anyone else's comment. A receipt
  counts only once you have read it as `dv:director-mode`'s "A verified Head receipt" says ("A
  later reader"): its comment on the open decision's ticket, matched field by field with the
  claim file under `<git-common-dir>/head-decisions/` of the repository the check ran in, read
  from a worktree of that same repository on this host (another clone of it has its own); the
  question's body, read from the `Body sent:` block of its Head record, whose sha256 must be the
  claim's `questionSha256` and which must pass that section's "Eligibility" check (every option's
  scope a Head-only kind; not one of the CEO's 1%, no reserved option and no `Approved by:`
  field); for a receipt with `Re-asks:`, the re-ask's link to its original question; and, for
  every receipt, the one settlement per original (the earliest claim wins, "A later reader" and
  "One settlement per original question"). A claim
  you can't read or match keeps the decision open, and so does a receipt for a choice outside the
  Head-only set, a failed eligibility check (list the decision as open, with the key, the check
  that failed and the answer's message id) a re-ask whose link doesn't verify and a claim that lost to an earlier one. The
  Head's advice (an answer with no verified receipt), a timeout, a send, an acknowledgement, an
  `Ask the Head` or a `Forwarded to the Head`, or a yes with no source or another author keeps it
  open.
- Its `Verified:` names a check and a result that shows the action done, and, where this session
  can run that check now (`get_issue` for a ticket's state, `gh pr view` for a PR), the action
  still stands: the result it names, or a later one the work reached in its normal course (a
  ticket set to In Review now Done, a PR opened now merged). A check that fails, or a result that
  shows the action undone (the ticket moved back, the PR closed unmerged, the change reverted),
  keeps the decision open.
- No other closing record for that key names another `Answer:`. Two that disagree keep it open.

**A record the Director confirms.** A closing record that another session or the Director
posted, settled by the Director, `own call` or `way forward`, never counts here itself, but the
Director can confirm it to this session: the verified Director's acknowledgement of a copy of
this note (with no Head, its reply to that copy, from the `from` address of the Director the
probe verified, which is why such a copy goes by SendMessage: "Deliver the note") has a line `Confirmed, VIL-N, Qk: <that record's link>`, its
link naming a closing record this copy lists, compared exactly, and its `VIL-N` and `Qk` those of
that record's `Key:` (`dv:director-mode`, "Take closeout notes"). It confirms only a record that
meets every condition above but the third, which the line stands in for: so its `Settled by:`
must be one the form allows for this decision, and with a Head a `Confirmed` line for a decision
under "What no default decides" confirms nothing, and a receipt never counts through one. That line is then the Director's answer that
counts, given to this session. On it, run the record's `Verified:` check yourself, and when it shows the
action still standing, post your own closing record for that key in `dv:manager-mode`'s form:
its action and `Answer:` the confirmed record's, word for word; its `Verified:` your check and
its result; its `Settled by:` the verified Director, by its ListAgents name, with that
`Confirmed` line. Post it under the item's pickup note too when that note is on another ticket,
read it back, and write it and the line in your written state. Your own record then counts, so
write the note again (Step 3) and send that copy to the same Director as the first one went (a
later copy is a new note, not a resend: "Deliver the note", step 5): its WAITING ON leaves the
decision out, for the Director's check on the note (`dv:director-mode`, "End a finished worktree
session", check 1). When the check fails, or the line names no closing record this copy lists,
the decision stays listed: write the note again all the same, its entry saying the line was not
used and why, and send that copy the same way, so the Director's check reads why (with a Head,
the line takes nothing, and the item is mailed: "The acknowledgement"). A later session on the ticket lists the decision again until the Director
confirms it to that session too.

A read that fails or can't be done keeps every open decision this session knows of (from its
written state, the handoff and earlier copies of the note) under WAITING ON, and WAITING ON also
gets the line `Open decisions on <ticket id>: not read (<the error, or why the read can't be
done>)`, so it is never `none` while a ticket's open decisions are unread. That line is not an
item: it has no Qk, is mailed to no one and is never handed over, and a later copy whose read
succeeds leaves it out. With no ticket, there is nothing on a ticket to read.

**The note follows Step 4.** The Worktree line and CLEANUP say what Step 4 printed in this
turn. Only the first case names a removal command:

1. Step 2 said safe to delete, or said safe once you accept losing and my answer for those
   losses is given (my yes, the recheck matching, Step 5; or a standing yes that covers every
   one, Step 2, "A standing yes for the losses"), and Step 4's last line in this turn (the last
   line it printed) is one of its two success lines: the Worktree line is Step 2's
   verdict word for word, with nothing added to it (the Director's recheck compares it word for
   word; say who accepted which losses elsewhere in the note: for a standing yes, one `Standing
   yes for` line per loss, under the Not checked line, each naming its loss as "The losses on the
   Worktree line" says, and the note then passes "The pairing check" below), and CLEANUP names the removal command
   Step 5 gives (with an initialized submodule, the guarded procedure Step 5 names instead of a
   command), after the condition still to be met, when a standing yes has one (Step 2).
2. Step 2 said either of those, but in this turn Step 4 printed anything else (`ARCHIVE
   INCOMPLETE`, `uncommitted changes`, the main-checkout line, `handoff found, not archived yet:
   …` with no archive block result after it, or nothing) or did not run: the Worktree line is
   `not confirmed safe: handoff archive not confirmed (Step 4 printed "<its last line>", or "Step
   4 has not run in this turn"), by these checks`.
3. Step 2 said safe once you accept losing and my answer for those losses is not given (I have
   not said yes to them, and no standing yes covers every one, Step 2): Step 4 has not run,
   since it waits on that yes. The Worktree line is `not confirmed safe: losing <each
   build-output line and the reflog-only commits, as Step 2's verdict lists them> waits on <the
   user's name>'s yes, and the handoff archive (Step 4) has not run, by these checks`, and
   CLEANUP says there is no removal command until those losses are accepted and Step 4 confirms
   the archive. When a failed pairing check ("The pairing check", below) brought the note here,
   Step 4 has already run in this turn: the line then leaves out `, and the handoff archive
   (Step 4) has not run`, and CLEANUP says what Step 4 printed. After my yes, the turn that acts on it rechecks (Step 5), runs Step 4 and writes
   the note again with this step, as a new copy that follows case 1 or case 2.
4. Step 2 said NOT safe to delete or not confirmed safe: Step 4 did not run, and the Worktree
   line is Step 2's verdict as it is.

Outside case 1 no removal command appears anywhere in the note: CLEANUP says `no removal command`
and why removal is blocked (what would be lost, the check that did not run, the archive not
confirmed, or the losses waiting on my yes), and, when Step 4 did not run, that the handoff was
left where it is. The Director's check on the note (`dv:director-mode`, "End a finished worktree
session", check 1) refuses `NOT safe to delete` and `not confirmed safe`, so it leaves the
worktree and tells me instead of holding it for removal or releasing the session. If the session
ends anyway, the Director reads the worktree's latest saved note before it removes the worktree,
a note that never reached it included, and keeps the worktree on those verdicts too, and when it
finds no note (one saved before a branch rename or a detached HEAD, or hidden by a newer copy
for another worktree, counts as none), or a note that a later session in the worktree, with no
note of its own, outdates (`dv:director-mode`, "The note's session check"). Its recheck before a removal also needs the worktree's
`HANDOFF.md`, if there is one, to match an archived copy in `handoffs/_done/`, byte for byte, or
to be proven on its own reads the inherited file the default branch had, as Step 4 proves it
(`dv:director-mode`, "Take closeout notes", "Merge and clean up" and "End a finished worktree
session", "The closeout recheck").

**One saved copy per run.** Each run of this step writes the note once and saves it once, with the
block below, which never overwrites a saved copy. The pairing check's fix and its case 3 rewrite
(below, "The pairing check") are such runs, in the same turn and from that turn's Steps 1, 2 and
4, which they don't run again; every other writing of the note again follows the rule below. Writing the note again later (after my yes,
after a recheck that found a change, and before every send of the note, "Deliver the note") first
runs Steps 1 and 2 again, and Step 4 when its gate allows it, then saves that note as a new copy
under a new `<branch slug>.<YYYYMMDDTHHMMSSZ>.txt` name (with `-<n>` on a clash). The newest copy
supersedes the earlier ones, and the reply shows it and names its path. A sent note is always the
copy saved for that send, in the send's own turn, after that turn's Steps 1, 2 and 4 (Step 4
when its gate allows it; by SendMessage, the copy its `Saved at:` line names): the Director reads that copy and takes the note's time from its
file name (`dv:director-mode`, "The note's header, time and sender"), and a copy from an earlier
turn would give it that turn's Step 4 result and time. An earlier copy stays in `closeouts/` as
the record of its own turn, written after that turn's Step 4.

Leave out secrets, credentials and tokens. Then save the note and attempt to copy it, with the note's text
in place of the placeholder line:

```bash
if git rev-parse --git-dir >/dev/null 2>&1; then
  GCD=$(git rev-parse --git-common-dir) && D="$(cd "$GCD" && pwd -P)/closeouts"
  B=$(git branch --show-current)
  SLUG=$(printf '%s' "${B:-detached-$(git rev-parse HEAD 2>/dev/null)}" | sed -e 's/%/%25/g' -e 's#/#%2F#g')
  BASEN="$D/$SLUG.$(date -u +%Y%m%dT%H%M%SZ)"; NOTE="$BASEN.txt"; n=0
  while [ -e "$NOTE" ]; do n=$((n+1)); NOTE="$BASEN-$n.txt"; done
  # set -C refuses to overwrite a file that appeared after the check above.
  if mkdir -p "$D" && ( set -C; cat > "$NOTE" ) <<'CLOSEOUT_NOTE_END'
[the note]
CLOSEOUT_NOTE_END
  then
    echo "note saved: $NOTE"
    COPY_HELPER=""; COPY_ACCEPTED=""
    if command -v pbcopy >/dev/null 2>&1; then COPY_HELPER=pbcopy; pbcopy < "$NOTE" && COPY_ACCEPTED=1
    elif command -v wl-copy >/dev/null 2>&1; then COPY_HELPER=wl-copy; wl-copy < "$NOTE" && COPY_ACCEPTED=1
    elif command -v xclip >/dev/null 2>&1; then COPY_HELPER=xclip; xclip -selection clipboard < "$NOTE" && COPY_ACCEPTED=1
    elif command -v xsel >/dev/null 2>&1; then COPY_HELPER=xsel; xsel --clipboard --input < "$NOTE" && COPY_ACCEPTED=1
    elif command -v clip.exe >/dev/null 2>&1; then COPY_HELPER=clip.exe; clip.exe < "$NOTE" && COPY_ACCEPTED=1
    fi
    if [ -n "$COPY_ACCEPTED" ]; then
      echo "clipboard command accepted the note ($COPY_HELPER); clipboard copy unconfirmed — paste from the reply if needed"
    elif [ -n "$COPY_HELPER" ]; then
      echo "!! clipboard command failed ($COPY_HELPER); clipboard copy unconfirmed — paste from the reply"
    else
      echo "(no clipboard command found — copy not attempted; paste from the reply)"
    fi
  else
    echo "!! the note could NOT be saved to $NOTE — nothing was copied; paste it from the reply"
  fi
fi
```

The saved copy lives in the repo's shared git directory (`<git-common-dir>/closeouts/`), so it
survives the worktree's removal and the parent session can read it by path. A clipboard command's
exit status only shows whether it accepted the note, not whether it reached the clipboard I paste from. This
also applies outside Orca: the command may run on another machine or in a different clipboard
context. A same-shell readback (`pbpaste` or `osascript`) does not confirm my paste either.
Report command accepted / copy unconfirmed, command failed / copy unconfirmed, or no command /
copy not attempted, as the block printed. Only say the clipboard copy is confirmed if I have
verified pasting this note in my UI. Always include the full note in the reply's code block,
whatever the clipboard status.

**The pairing check.** When the copy just saved follows case 1 with `Standing yes for` lines (a
`safe once you accept losing: …` verdict that a standing yes covers), run the pairing script that
`dv:director-mode` runs on the note (its check 1, "The standing-yes pairing") on that copy, before
the reply and before any send of it. This is the second guard: the pairing check before Step 4 (the
skill, "The pairing check before Step 4") proved the note's lines before the archive ran, and this
check validates the saved copy on its own terms — every loss its `Worktree:` line names has one
matching `Standing yes for` line in the same copy. It does not compare the copy against the
precheck's lines: the `Worktree:` line's fidelity to Step 2's verdict is the Director's recheck's
(case 1 above), so a copy that lost one loss and its line together can still pass — but only
while at least one other valid pair remains; removing the sole loss leaves no loss on the line,
which the script rejects. Its failure means the saved copy can't show its own pairing — the copy
can't be read, the script can't run on it, the writing lost or altered a line so a loss has no
matching yes, the full copy holds another line the script reads as a `Worktree:` line, a `Standing
yes for` line names a loss the `Worktree:` line does not list or pairs one loss twice, or no loss
remains — and when the script ran and produced a diagnostic, its last line names which; otherwise
the note records why the check could not run, or that it produced no output. `<note path>` is the path the block above printed after
`note saved: `. Write it on its own line as it is, with no quotes or escapes; if it has a line
break in it, don't run the block: the check fails.

```bash
IFS= read -r N <<'VALUES'
<note path>
VALUES
python3 -I "<base directory>/../../scripts/standing_yes_pairs.py" "$N"
```

Its last line decides what comes next:

- `RESULT: all covered`: go on to Step 5 with this copy.
- Anything else (`RESULT: uncovered: …`, `RESULT: cannot run (…)`, or no `RESULT:` line): fix
  the note once. Write it again with this step from this turn's Steps 1, 2 and 4 (not a later
  writing, so they don't run again), changing only how its Worktree line and its `Standing yes
  for` lines are written, to "The losses on the Worktree line" above with one line per loss,
  never which losses it lists or which yes covers each. Save it as a new copy with the block
  above and run the script on that copy.
- When the fixed copy's last line is still not `RESULT: all covered`, the note can't show the
  pairing, so for the rest of this run no standing yes covers the losses (Step 2, "A standing yes
  for the losses"), though the yes itself is not withdrawn. Write the note again as a new copy
  from the same Steps 1, 2 and 4, with no `Standing yes for` lines, as case 3 gives it, name no
  removal command (Step 5, "Removal cleared"), and ask for the losses as Step 5 does
  (with a Head, the losses item: "With a Head", "The losses"), naming the script's last line as the
  reason when it printed one — or, when it printed no line at all, naming that — either way as a
  pairing check that failed, not a yes withdrawn. Step 4's result stands: on this
  route Step 4 ran only after the pairing check before Step 4 passed — if it archived, the
  handoff stays in `_done` as Step 4 left it, and if it printed `(no handoff for this session —
  nothing to archive)`, that stays the result. The failure blocks removal and delivery of the
  cleared note, not Step 4's result.

The newest copy is the note: the reply shows it and names its path, and a send in this turn sends
it. The earlier copies stay in `closeouts/`.
