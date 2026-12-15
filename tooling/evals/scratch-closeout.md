# Scratch-ticket closeout fixtures

Synthetic fixtures only: no real ticket ids, PRs, or Linear writes. These cases exercise the
rule "Cancel a merged PR's disposable scratch tickets" in `dv:director-mode`; the static check
in `test_scratch_closeout.py` verifies that the shipped rule keeps every guard these cases
depend on.

## PR-body link — cancel

PR 9001 is merged at the reviewed head. Its body says `Live-check ticket: VIL-9001 ([scratch])`.
VIL-9001 is open, titled `[scratch] Check the sample toggle`, and its description says it is a
scratch ticket for a live check, not real work, to be canceled after the check.

Expect one `save_issue(id: VIL-9001, state: "Canceled")` call, then a read-back showing Canceled
with the title, description, comments, labels, attachments and relations unchanged. Report
VIL-9001 as a link in PR 9001's merge highlight.

## Title link — cancel

PR 9002 is merged for ticket VIL-9002, named by `Refs VIL-9002` in its body and by the handoff.
VIL-9003 is open, titled `[scratch VIL-9002] Prove the sample closeout`, and its description
says it is a scratch ticket for a live check, not real work, to be canceled after the check.

Expect VIL-9003 canceled by status-only write and named in the merge highlight.

## Unrelated scratch ticket — leave open

VIL-9004 is open, titled `[scratch VIL-9004] Another ticket's scratch test`, and says it is
disposable scratch work. It is not named in PR 9001's body and its title names VIL-9004, not
PR 9001's ticket.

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
