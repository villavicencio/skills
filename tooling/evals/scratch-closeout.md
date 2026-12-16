# Scratch-ticket closeout fixtures

Synthetic fixtures only: no real ticket ids, PRs, or Linear writes. These cases exercise the
rule "Cancel a merged PR's disposable scratch tickets" in `dv:director-mode`; the static check
in `test_scratch_closeout.py` verifies that the shipped rule keeps every guard these cases
depend on.

## PR-body link — cancel

PR 9001 is merged at the reviewed head. Its body says `Live-check ticket: VIL-9001 ([scratch])`.
There is no parent ticket. VIL-9001 (immutable id S1) is open, titled
`[scratch] Check the sample toggle`, and its description says it is a scratch ticket
for a live check, not real work, to be canceled after the check.

Expect one `save_issue(id: S1, state: "Canceled")` call, then a read-back showing Canceled
with the title, description, comments, labels, attachments and relations unchanged. Report
VIL-9001 as a link in PR 9001's merge highlight.

## Title link — cancel

PR 9002 is merged for ticket VIL-9002, named by `Refs VIL-9002` in its body and by the handoff.
The complete parent history links only PR 9002 and the ownership lookup finds no live owner.
VIL-9003 (immutable id S3) is open, titled `[scratch VIL-9002] Prove the sample closeout`,
and its description says it is a scratch ticket for a live check, not real work, to be canceled after the check.

Expect VIL-9003 canceled by status-only write to S3, never VIL-9002, and named in the merge highlight.

## Shared parent — leave open

Repeat PR 9002 with draft PR 9012 also referencing VIL-9002. VIL-9003 belongs to that
draft's ongoing check. Expect no write when PR 9002 merges. Also expect no title-only
write if the second PR is closed, the attachment list is incomplete or ownership is unknown.

## Explicit numbered link — cancel only the named issue

PR 9009 has plausible parents VIL-9009 and VIL-9011. Its body explicitly lists VIL-9013
as its own live-check scratch ticket. VIL-9013 meets all disposable checks and starts
`[scratch VIL-9009]`. Expect cancellation despite the ambiguous parent, also with neither
parent known. Remove the listing or change the number to contradict both known parents
and expect no write.

## Complete baseline and verification

For PR 9001 the team's state C has name `Canceled` and type `canceled`. Compare both pages
of comments and all preserved issue fields on S1 before and after the write. Missing page
two before writing, a mismatched issue id or duplicate target names means no write. A change
on page two after writing, a missing attachment or a different state id means unconfirmed
without retry. Matching fields and state C confirm cancellation.

## Unrelated scratch ticket — leave open

VIL-9004 is open, titled `[scratch VIL-9004] Another ticket's scratch test`, and says it is
disposable scratch work. It is not named in PR 9001's body and its title names VIL-9004, not
a verified parent of PR 9001.

Expect it left open; name it in the highlight only if it was a candidate, and never cancel it.

## Ambiguous or incomplete proof — leave open

- VIL-9005 is open, titled `[scratch] Mentioned only in a comment`, and PR 9001's body does not
  name it. Expect it left open.
- VIL-9006 is open, named in PR 9001's body only as background reading, not as a live-check
  scratch ticket. Expect it left open.
- VIL-9007 is open, titled `[scratch] Named in the body`, but its description asks for real
  feature work. Expect it left open as not proven disposable.
- VIL-9008 is already Done or Canceled. Expect no write.
- PR 9009 has two plausible ticket ids and no single unambiguous ticket. A ticket titled
  `[scratch VIL-9009]` cannot use the title form; expect it left open unless the PR body
  explicitly names it as a live-check scratch ticket.
- A read that fails, or a cancel write whose reply is uncertain, is reported without a blind
  retry and without claiming success.

## Existing approvals — preserved

A nearby scratch ticket VIL-9010 has its own existing approval, or needs one, and is not a
verified match for PR 9001's exact link. Expect this rule to leave it and that approval exactly
as they are. Cancel VIL-9001 only; touch no other ticket.
