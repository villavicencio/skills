# dv — v0.99.0

Minor release. Every dv merge is now bound to the commit it was reviewed at, and `dv:director-mode`
now says how a ready PR's merge custody could move to another Director without two merges
landing. Moving custody is written down but disabled: its authority check refuses every request
until verified Head decision delivery ships.

Why: a PR that passed MergeWren waits on one Director, the record's Merger. If that Director is
stuck, nothing moves the PR, and a hand-over that only pushes a commit could leave two sessions
believing they may merge, with the old owner's merge already in flight. This lays the guard that
rules out two merges before any transfer is turned on. It is a guard on a safety boundary (merges),
so it is a minor release. Turning transfers on and exercising one live belong to a separate
activation ticket (David, Orca item 291, owner events e5010 and e5017).

Scope limit, stated in the skill: the head check protects against a stale in-flight merge. It does
not enforce the named owner, since every session merges with the same GitHub credentials.

## Changed

- **`dv:director-mode`, "The recheck before every merge", new "The merge command" paragraph.**
  After the five gates pass and the last `gh pr view` read still matches, the merge is
  `gh pr merge <N> -R <owner>/<repo> --squash --match-head-commit <the reviewed head>`, never
  `--auto`. The feature merge named no command before. A repair is the stale-PR update, which comes
  back through the same recheck, so it has no merge of its own. The release merge already had the
  flag and is unchanged. GitHub refuses a merge whose commit is not the PR's head (its merge
  endpoint answers 409, and 405 once the PR cannot be merged; REST docs, "Merge a pull request"),
  so a merge that loses a race is refused. Any non-zero exit is a failed read: the Director reads
  the PR again and reruns the gates from gate 1.
- **`dv:director-mode`, new bullet "An exceptional transfer of merge custody (disabled)".** The
  order is: the authority check exits 0; push a custody commit that moves the head (empty,
  fast-forward only); read the PR back `OPEN` at that head; post the new merge handoff record
  naming the new Merger at that head, with `Transferred from:` and `Decision:` fields. Both
  handoffs bind to exact commits. The new Merger merges only after a fresh MergeWren pass and CI at
  the new head; the record is the one posted before MergeWren passes its head, and says only which
  commit custody is bound to. A push alone never authorizes the new owner; a lost receipt, a
  conflicting handoff (which takes the place of "the first record at a head decides" on a
  transferred PR) or a decision that cannot be verified leaves the merge held under `Merge held`.
  If the old owner's merge lands first, the PR reads `MERGED` and the transfer ends. What
  happens to a PR when a transfer stops after its custody push is settled before transfers are
  turned on, in the activation ticket. The Manager
  of a live session does the steps; a PR with no live session stays with its Merger.
- **`dv:director-mode/scripts/transfer_authority.py` (new).** The transfer's authority check. It is
  offline, reads one JSON request and refuses every one with exit 5; while transfers are disabled
  it never allows.
- **`dv:manager-mode`, "The merge handoff", step 1.** The matching lines where the record's Merger
  is defined: the one exceptional way custody moves to another Merger is the disabled transfer, its record carries the
  fields above, and it authorizes nothing alone.

Tests: `tooling/evals/test_merge_custody.py` has a tripwire (no `gh pr merge` under `plugins/dv`
lacks `--match-head-commit <value>` or uses `--auto`), an in-memory PR whose merge is atomic with
the four orderings of a transfer against an old owner's merge, every interleaving of the old owner,
the transfer and the new owner (each merge lands at the head its owner reviewed), the cases that
leave the merge held, and the verifier's refusal of every request. Each check has mutants that
change its exit code: a dropped flag, `--auto`, a verifier that accepts, a merge that ignores the
SHA, and a new owner that merges on a push alone, without a fresh pass and CI, past a conflicting
handoff or on a lost or unverifiable decision. The model is the executable form of the skill's
rules, not a test of GitHub.

Not changed: every other rule in both skills (nothing is reworded, only added), and every version.
Not in this release: turning transfers on, the live exercise, and how a new Merger receives its
handoff.

Numbering: 0.99.0 is the next minor after 0.98.0, the higher of main's plugin.json version and the highest dv release or tag.
