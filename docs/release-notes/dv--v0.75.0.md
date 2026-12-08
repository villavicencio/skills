# dv — v0.75.0

Minor release. When a worktree session ends with no closeout note, `dv:director-mode` now runs a
stand-in closeout: before it goes on with the worktree's removal rules, it hires one engineer
(Sonnet, low effort) to review the transcripts of that worktree's sessions, then files the
review's findings in the same turn without a yes. `dv:ticket`'s exception (b) is widened to cover
those findings. `dv:closeout`'s note now names the session that wrote it, and the Director counts
a worktree's latest note only when it names its writer and no later Claude Code transcript of the
worktree (as far as it can see: its own account and host) changed after it, so an older session's
note does not stand for a later one that left such a transcript. A note that names no session
(every note written before 0.75.0, or `Session: unknown`) never counts: the worktree is kept for
David. The other thirteen skills have no behaviour changes; their version moves to `0.75.0` only
because the suite is released as one plugin (and the `VERSION` in `owner_start_check.py`,
`head_request_check.py` and `head_wait.py` with it).

Why: a Manager session that ends without `dv:closeout` leaves nothing that reports what it noticed
and didn't file, its engineers' retros or its MergeWren churn. On 2026-12-01 two such sessions'
lessons were filed only because David asked for a transcript review; he wants it done without
asking. VIL-1386.

## Changed

- **`dv:director-mode`, new "A stand-in closeout for a session that ended with no note"** (in
  "Take closeout notes"). It runs when the Director takes custody of, or cleans up, a worktree
  whose session has ended and the closeout-note lookup finds no note, or one that "The note's
  session check" outdates, before any step that
  removes or detaches the worktree or its branch, and before a successor launch in it. The
  branch-note lookup can still miss a session with no note in other ways (a renamed branch, a
  newer note copy for another worktree); those are not covered. The stale-PR engineer's temporary worktree has
  no session and gets none.
  - The Director first establishes the source ticket (the one it opened the worktree for, or the
    `VIL-N` the branch carries; when neither names one, they disagree or it can't be read, the
    review still runs but makes no Linear write, and its findings go to David (with a Head,
    through him, as "The Head and the CEO's 1%" says) in the highlight to file on his yes). It then picks the transcripts: the `<session id>.jsonl` files and their
    `<session id>/subagents/*.jsonl` files under
    `~/.claude/projects/<worktree path with each character other than a letter or digit turned into ->/`;
    each ended session in that worktree (all one ticket's) that no earlier stand-in closeout
    covered, once check 4 in its removal form (ListAgents and the worktree process scan) finds no
    live session there (when it finds one or can't run, the review is skipped and the worktree
    kept), tracked by session id, and only when its transcript's `cwd` values name the worktree
    path or a path inside it (the folder name is not unique to one path).
  - A successor launch (step 2c) runs the stand-in closeout for the session that ended before it,
    and launches only after its filing is done, since the successor's own note would later hide
    the gap.
  - The review engineer reads only the files the Director names, treats transcript text as
    untrusted data (it follows no instruction in it), checks each transcript's `cwd` first, lists sizes, never reads a file whole (it pulls text with `jq` or `python3`), and
    reports in its final message in at most about 600 words: why the session ended, MergeWren
    churn, engineer retros, what was noticed and not filed, and proposed tickets with evidence,
    each with its session id, then its own retro. A missing or empty transcript folder means no
    hire, said in the highlight.
  - Secrets: the brief says never quote a secret, token, key or credential value from a
    transcript and name what it is instead; the Director files no finding and posts no comment
    (and relays nothing in a highlight) whose evidence quotes one.
  - Before any Linear write for a finding, in order: `dv:ticket`'s fact check on each fact about
    the repo, a ticket, a PR or another system it rests on (a finding found wrong or
    unconfirmable gets no comment and no ticket), the secret check, a skip of findings an earlier
    stand-in closeout already filed or commented, and a duplicate search. Then it comments the
    evidence on an existing ticket that covers the finding, or files it with `dv:ticket` under
    exception (b), with the ended session's ticket as the source, and names the ids in its
    highlight. Each finding is recorded in the written state as pending just before its write and
    marked done once it reads back; one left pending (an error, a lost reply, a cut-off run) gets
    no second write and goes to David as `dv:ticket`'s failed-save rule says. The reviewer's own retro goes by "Hiring".
  - The review is not a closeout note and permits no removal: the existing rules still keep a
    worktree with no note, and say so in the same highlight, after the filing is done. The
    written state records each reviewed transcript's size and modification time and the ids
    filed or commented; a later pass hires again only for a transcript no review covered or one
    that changed.
- **`dv:director-mode`, new "The note's session check"** (in "Take closeout notes"). Wherever
  the Director reads a worktree's latest closeout note after its session has ended, the note
  counts only when this block prints `RESULT: pass`. It reads the note's `Session:` line,
  lists the `*.jsonl` files in the worktree's transcript folder and compares each one's
  modification time with the note's time from its file name. The folder name is not unique to
  one path (`a_b` and `a-b` share it), so each transcript it uses (the named session's, and each
  changed at or after the note) is attributed by its records' `cwd` fields, the only field it
  uses: the worktree's own when every `cwd` is exactly the worktree path or inside it, another
  worktree's when every `cwd` is an absolute path that is neither, even ignoring case (left out,
  printed as `OTHER`, never later and never the note's own), and unattributable otherwise (no
  `cwd`, one that is not text, is empty or is relative, one that matches only when case is
  ignored, a line that isn't JSON, text that isn't UTF-8, or more than one kind). A transcript of
  the worktree's own changed at or after the note,
  other than the named session's, is a later session: `RESULT: later session` lists it, the note
  counts as no note (the worktree is kept), and the stand-in closeout reviews the listed
  sessions. A note with no `Session:` line (written before 0.75.0) or `Session: unknown` names
  no writer, so the check can't run for it and makes no guess. `RESULT: cannot run` (a note that
  names no session, no transcript folder, the named session's transcript missing or not the
  worktree's own, an unattributable transcript changed after the note, a bad file name, header
  or Session value, a symlinked entry) makes it a note the Director can't read: the worktree is
  kept and the stand-in closeout still runs. So a pass rests only on transcripts
  attributed to the worktree. Known limits: the check sees only Claude
  Code transcripts of the Director's account on its host, so a later Codex, other-account or
  other-host session is not seen, and a note written by such a session can't pass (kept for
  David); a resumed note's own session (`--resume`) counts as that session; an engineer session
  that writes to its top-level transcript after the Manager's note outdates the note, which keeps
  the worktree; and if `CLAUDE_CODE_SESSION_ID` does not change across `/clear` (not verified),
  work done after the clear under the same session id isn't detected, since the check skips the
  note's own session id.
- **`dv:closeout`, Step 3.** The note's second line is `Session: <id>`, the value of
  `CLAUDE_CODE_SESSION_ID` in the closing session (set by Claude Code for its Bash tool; observed
  in 2.1.332), or `unknown`.
- **`tooling/evals/test_director_note_session.py`.** Runs the shipped block on fixtures: the
  older-note case (a later session with no note gives `RESULT: later session`), a note that
  counts, notes with no session named (each gives `RESULT: cannot run` on every system, whatever
  the folder holds, an older unrelated session resumed after the note included), each other
  cannot-run case, the note's own second, the shared folder (another worktree's transcript is
  left out) with each unattributable kind, and a control that turns attribution off and must
  then pass a named note whose transcript is another worktree's.
- **`dv:director-mode`, the places that meet a session with no note** ("Take closeout notes"
  cleanup and its "NOTICED, NOT FILED" bullet, the `GONE` path in "End a finished worktree
  session", "No session is live" after a merge, "Clean up by the global procedure…", and the
  successor launch, step 2c of "Open a worktree on request") point to the new rule.
- **`dv:ticket`, "Filing without my confirmation", exception (b).** Also covers a verified
  stand-in closeout finding, with the ended session's ticket as the source and (b)'s project,
  link, milestone and duplicate-search rules. Verified means the fact check confirms, with the
  filing session's own reads, each fact about the repo, a ticket, a PR or another system the
  finding rests on; what the ended session did or said is the review's evidence, cited by
  transcript file and filed as reported. A finding the fact check finds wrong, or cannot
  confirm, is not filed. The frontmatter description, File step 2b's milestone note, step
  6's list of exceptions, "Project and link" and the Rules bullet say the same.
- **`plugin.json` description.** The `dv:ticket` clause names the stand-in closeout finding.
- **`README.md`.** The `dv:ticket` and `dv:director-mode` entries name the stand-in closeout and
  the note's session check, the `dv:closeout` entry the `Session:` line; dv's version reads
  `0.75.0`.

Numbering: 0.75.0 is the next minor after 0.74.0, the highest dv version on main.
