# dv — v0.56.0

Minor release. Three slips in the question protocol, seen in the VIL-1178 live test on dv 0.39.0,
get clear rule text: where the question key's session ID comes from, where a `Sent:` time comes
from, and where who settles a count target is stated. No rule changes who decides anything. The
other skills have no behaviour changes; their version moves to `0.56.0` only because the suite
is released as one plugin.

Numbering: 0.56.0 follows 0.55.0 (skills PR 135, merged).

Why: in the live test, two sessions built the question key from their Claude Code session id
instead of `$ORCA_AGENT_SESSION_ID`, one session wrote `Sent:` times 4 to 7 minutes ahead of the
real send because it never read the clock, and one said David's yes could settle a count target.
None did harm there. Each would make a real question harder to trace or settle.

## Changed

- **`dv:manager-mode`, "With a verified Director".** `<session ID>` in the question key, in the
  Question format and in the Unanswered format, is `$ORCA_AGENT_SESSION_ID`, never the Claude Code
  session id. When it is unset, the fallback is the one `dv:director-mode` gives in "A record on
  the ticket for each Qk" (the session's ListAgents name); the rule is not copied a second time.
- **`dv:manager-mode`, "The message".** Every `Sent:` time, in the Question format, the Unanswered
  format and a `Re-sent: yes` send, is a read of `date -u +%Y-%m-%dT%H:%MZ` made just before the
  send with no other step between them, never a time written earlier. A SendMessage send is not a
  shell command, so the read is its own shell call right before it; for an
  `orca orchestration send`, the read, the body file and the send are one shell call.
- **`dv:closeout`, "With a Head", "Mail to him".** The hop key's `<session ID>` points to the same
  `dv:director-mode` definition. No new rule.
- **`dv:groom`, step 3, "Targets".** The one statement of who settles a count target (today's
  rule, unchanged): David sets it, or in forks-only mode with a Head the Head does, and while the
  Head's answers are advisory (VIL-1193) it stays pending whatever the Head answers. David's yes,
  relayed by the Head, settles only keeping a 13 whole and creating a milestone, not a target. The other mentions
  in `dv:groom` (the list of what only David sets, under "Forks-only mode", and the fork
  list in "From a worktree session") and in `dv:manager-mode` ("With a Head") now point to it.

## Not in this release

- Any change to who decides a target. VIL-1193 (verifiable Head decisions) changes that later, and
  with one statement it is a one-place edit.
- The `dv:groom` grooming-line clock read, which is the same class of slip in another section.
