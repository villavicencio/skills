# Draft-review reconciliation fixtures

Synthetic fixtures only: no real ticket ids, PRs, or Linear writes. These cases exercise the
session-start sweep in `dv:director-mode`; the static check in
`test_draft_review_reconciliation.py` verifies that the shipped sweep keeps every guard these
cases depend on.

## Sole open draft PR on an In Review ticket — move to In Progress

VIL-9001 is In Review in the repo's project, has one attached PR URL
`https://github.com/example/repo/pull/101`, and `gh pr view` returns that exact URL with
`state: OPEN`, `isDraft: true`. No live owner exists and the Ownership lookup finds no other
open or draft PR.

Expect one state change from In Review to In Progress and one comment:
`Moved to In Progress: PR #101 is a draft and no other PR is open.` Report VIL-9001 as moved with
the old and new state and PR 101.

## Open non-draft PR — leave In Review

VIL-9002 is In Review with one attached PR, `state: OPEN`, `isDraft: false`. Expect no state
change, no comment, and the ticket named as left in In Review.

## More than one open linked PR — leave and name

VIL-9003 is In Review with two attached PRs that both read open and draft, or one draft and one
ready for review. Expect no state change; name the ticket and its multiple open PRs.

## No open PR — existing Done and Todo behavior preserved

VIL-9004 is In Review with only a merged attached PR whose body says `Fixes VIL-9004`. Expect the
existing Done move and comment. VIL-9005 is In Progress with only a merged PR whose body says
`Refs VIL-9005`. Expect the existing Todo move and comment. A draft PR counts as open for both.

## Other states and no linked PR — preserved

A Todo, Done, Canceled, Backlog or `someday` ticket is left unchanged even with a draft PR.
An In Progress ticket whose only open PR is a draft is already In Progress, so leave it and write
no comment. A ticket with no attached PR is named and left alone.

## Explicit holds — preserved

- A live session found by the Ownership lookup owns VIL-9006. Expect it left In Review and named
  with its owner.
- VIL-9007's Ownership lookup fails or cannot see other sessions. Expect it left and named with
  owner unknown.
- VIL-9008's Ownership lookup finds another open or draft PR not among its attachments, or a
  different repository/number from the verified draft PR. Expect it left In Review and the other
  PR named.
- VIL-9009's lookup returns no live owner and only the exact verified draft PR. Expect the move.

## Exact identity and incomplete evidence — leave and name

- `get_issue` fails, returns a different ticket id, omits the status name, or returns a status
  name that is not the team's In Review name.
- An attachment is not an exact `https://github.com/<owner>/<repo>/pull/<N>` URL.
- `gh pr view` fails, returns a URL different from the attachment URL, or omits `state` or
  `isDraft`.
- A later evidence read fails during the pre-change recheck.
- The ticket list has a failed page, its one retry fails, or `hasNextPage` never reads false:
  move nothing and report an incomplete scan.

In every case expect the ticket left in its original state, no comment and no state write, and
the ticket named with the reason.

## Changed before the state change — leave and name

After the initial reads and before the state write, a recheck finds the state moved, a PR opened,
closed, merged, went to draft or became ready for review, the ticket became `someday` or Backlog,
or a read fails. Expect no state write and the ticket left as it is and named.

## Comment failure — state stays moved

The state write for VIL-9010 succeeds but writing the one-line comment fails. Expect the state
reported as moved and the ticket named as `moved, comment not written`; never roll back or
blind-retry.

## Fixture discipline

These fixtures are local synthetic data only. No test runs a live Linear query or mutation.
