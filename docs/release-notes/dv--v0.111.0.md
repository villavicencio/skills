# dv — v0.111.0

`dv:director-mode`'s session-start sweep moves a positively verified In Review ticket
back to In Progress when its only open linked PR is a draft, with a comment naming that PR.
It keeps every other state and explicit hold unchanged, and leaves tickets whose identity or
PR evidence is missing, mismatched or incomplete alone.

dv:director-mode's plain-setup start and resume calls now require a 10-minute tool timeout.
Its printed setup retries and lost-reply relaunches use the prompt file rebuilt in the current
shell call, and every lost-reply retry in steps 2a, 2b and 2c first reruns the ticket-state
and Ownership checks.

Every dv skill's shared first step now says dv-latest-check runs alone, in a tool call of
its own, and that it must complete and its first line be read before any dv-dependent
action is sent, with a dv-dependent write only in a later tool call. dv:director-mode and
dv:manager-mode's rerun bullets say the same, so a check batched with Linear, git or Orca
writes can no longer come back stale after those writes already landed. No outcome or
hold changed.

Clarify in `dv:groom`, `dv:director-mode` and `dv:manager-mode` that a grooming fork assigned to
the Head settles by a verified Head receipt, not by David's own verified answer for the same
choice, whether that answer arrives directly or is relayed in an `Approved by:` field. This aligns
the three passages with the existing Targets rule and dv 0.101.0's receipt-only grooming rule; it
adds no owner override and changes no routing or verification procedure.

David's verified approval still settles the choices reserved to him, under the existing
exact-choice, current-proposal and authenticated-original-source checks. Every other answer of the
Head's remains advisory, and the exclusions for owner-reserved choices, PR merges and transfers of
merge custody are unchanged. The minor bump records a clarification on a decision-authority
boundary, not a behavior change.

Make Head start-request claims atomic and clean up interrupted writes, so a failed claim no longer strands the request as REPLAYED. Report a transcript stat failure as UNREADABLE instead of crashing.

Skills Home now verifies the direct brief for queued Leads explicitly authorized
to merge their own PRs. This avoids giving the same merge to the Director.
Other supervised starts keep their existing checks.

Numbering: 0.111.0 is the next minor after 0.110.0, the higher of main's plugin.json version and the highest dv release or tag.
