# dv — v0.102.0

Minor release. The rules for a merge-custody transfer now say who holds a PR when the transfer
stops after its custody push, who recovers it, and how the Head's deadline wake treats it. They
also say how a transfer's new Merger receives its merge handoff. Transfers stay disabled:
`transfer_authority.py` still refuses every request, and a transfer still needs David's own
separate approval, which no Head receipt gives.

Why: `dv:director-mode` said these two questions had to be settled before transfers are ever
turned on. An earlier draft of the first rule was cut after review found two gaps. The Head's
wake took its holder only from the old Merger's own `Merge held`, so it would name a second
holder after the Manager's hold. And with the old Merger silent, nothing recovered the PR if the
Manager stopped after the push. This text closes both. It sits on a safety boundary (who may
merge), so it is a minor release.

## Changed

- **`dv:director-mode`, "An exceptional transfer of merge custody (disabled)".**
  - *Step 1* now has the Manager post a `Custody transfer started` reply under the old record
    before the push. It names the new Merger's session ID and David's approval, and says who
    holds the PR if the transfer stops after the push (that Manager, or David once no session is
    live), with David as the next check. A custody commit counts as a transfer's only with that reply
    behind it; a commit with the custody message and no reply is an ordinary moved head, so a
    stray commit can't switch off the failed-gate rule.
  - *The transfer hold* (new paragraph). When a custody push moved the head and no record that
    verifies stands at the new head, the Manager that pushed posts a `Merge held` reply under the
    old record naming itself as holder, with the custody commit in its reason and David as the
    next check. While the hold
    stands, it posts no ordinary record for the PR and makes no repeat send or re-hand under the
    old record. The PR moves again only by a new transfer authorized from the start, or by
    David's own word, and the record that ends the hold stands at a new head. David is the
    next check, with a Head or without one.
  - *Step 5* (new). The Manager sends the new Merger its handoff by Orca mail, type
    `merge_ready`, to the session ID the record names. The transfer request and David's approval
    name that same session ID. The handoff never goes by SendMessage, and a failed send is not
    retried.
  - *Step 2* gives the custody commit a fixed message, `Custody transfer, VIL-N: <the old key>
    to <the new Merger's name>, orca_session_id:<its session ID>`, so a fix commit that only
    quotes the key is never read as one.
  - The request names the new Merger by its Orca session ID. The sentence that said these rules
    would be settled later now points to the rules themselves.
- **`dv:director-mode`, "Merge and clean up".** A transfer's handoff mail is listed among the
  ways a handoff arrives, and the merge report goes back as a reply to it. The failed-gate rule
  has one exception: when the head moved past a custody commit for the record's key, backed by
  the Manager's started reply, the old Merger merges nothing, posts no `Merge held` of its own
  and hands nothing back. The Director announcement makes no second send under a transfer's
  record.
- **`dv:director-mode`, "Head's wake for a waiting item", "A merge handoff".** New "A transfer
  in progress" paragraph. When the PR's commits after the key's commit include a custody commit
  for the key, backed by the started reply, and no record stands at the PR's head (or the head
  is the custody commit the Manager's transfer hold names), the wake posts no holder of its
  own. Its hold names the Manager that pushed while Orca lists it open, and David once it
  doesn't; it never names the old Merger. At the deadline the wake holds the PR for David: its
  hold's next check is David, it sends nothing, and it arms no further wait. The hold line's
  `Holder:` follows this, and its `Next check:` can be David. An automated re-send to the
  Manager, through a second wait under the PR's new head, was drafted and cut in review: the
  Head's script can refuse to arm that wait, and closing it needed cases the merge-handoff wake
  doesn't have. It is a candidate for the rehearsal ticket.
  Once a later record at a new reviewed head supersedes the record (a completed transfer, for
  one), the hold names that later record's Merger, not the old one.
- **`dv:manager-mode`, "The merge handoff".** Step 1 now says how to send a transfer's handoff
  and how to post the transfer hold, matching `dv:director-mode`. Step 2's SendMessage, step
  4's acknowledgement and repeat send, the hand-back test (neither the Manager's own transfer
  hold nor the Head's hold is a hand-back), the Director announcement's repeat send, the note on
  which address names a record's Merger, and the list of `orca orchestration` uses now each
  account for a transfer's record. The Manager's transfer hold names David as its next check.

Not changed: `transfer_authority.py` (it refuses every request), who runs a transfer's steps
(the PR's live Manager; a PR with no live session stays with its Merger), and every version
line.

Tests: `tooling/evals/test_merge_custody.py` adds two subcommands. `transfer-hold` covers 216
stopped transfers. Six controls check the ordinary path. After a completed transfer and after a
recovered one, the Head's hold names the later record's Merger and nothing is sent to the
Manager. A custody message with no started reply, or with one that names another session ID,
leaves the failed-gate rule as written. With a record at the PR's head, a transfer hold keeps
the transfer reading only when that head is the backed custody commit and the hold names it; with
no record there, the transfer reads as stopped whichever commit the hold names.
`transfer-handoff` models delivery, where another session can answer a `from` address or name
but Orca mail reaches only the session ID it names. Fifteen new mutants each make the run
exit non-zero: the transfer-hold rule dropped; the wake naming the old Merger; the wake not
holding the PR for David; the wake re-sending to the Manager and arming a wait; the old Merger
posting a hold and handing the PR back; the Manager posting no hold; the Manager's hold naming
the Head's wake as next check; no started reply; a custody message alone, a started reply for
another session ID, a hold for another commit or a hold on a head that is no custody commit
taken as a transfer; the Head's hold naming the old Merger after a later record; and the new
Merger's handoff sent by SendMessage or to another session ID.
`tooling/evals/test_head_wait.py` allows the two new `merge_ready` phrases (the transfer's
handoff command and its subject).

Numbering: 0.102.0 is the next minor after 0.101.0, the higher of main's plugin.json version and the highest dv release or tag.
