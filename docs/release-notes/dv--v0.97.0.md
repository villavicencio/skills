# dv — v0.97.0

Minor release. Gate 2 of `dv:director-mode`'s recheck before every merge
(`scripts/required_checks.py`) can now prove one kind of check requirement that the base branch
configures, instead of holding on every one: a required check pinned to GitHub Actions that names
exactly one declared gate of the call (a `--require` gate, or the `--strict` `pr-check`) and
doesn't require the branch to be up to date. It counts as proven once that gate passes on the
evidence the script already demands and the PR's test merge commit has no check result. Every
other configured requirement still holds with exactly `configured requirements: verify by hand`.
Only `dv:director-mode` changes, with its script and tests; the other skills have no behaviour
changes.

Why: VIL-1494 will make `pr-check` a required status check on `main`. Gate 2 held on any
configured requirement, so after that it would have held every PR and the Director could merge
nothing (VIL-1546).

## Changed

- **Gate 2's provable kind** (`dv:director-mode`, "The recheck before every merge", gate 2, and
  `scripts/required_checks.py`). A required check from classic protection (`checks[]`) or from a
  ruleset's `required_status_checks` rule is proven only when all of these hold:
  - it names exactly one declared gate of the call, by its exact name;
  - it is pinned to GitHub Actions (classic `app_id` or ruleset `integration_id` 15368). One
    from any source (`app_id` null or -1, no `integration_id`, a classic `contexts` name with no
    `checks` entry) or from another app holds, because GitHub's docs say any source lets anyone
    set the status;
  - the branch need not be up to date (classic `strict` and the rule's
    `strict_required_status_checks_policy` exactly false), which the script doesn't prove;
  - its gate passes (for `pr-check`, the full `--strict` proof: the trusted
    `pull_request_target` run for this PR, exactly `success`);
  - the PR's test merge commit (`merge_commit_sha`) has no check run and no commit status.
    GitHub requires a check on the test merge commit when that commit has a status and on the
    head otherwise ("Troubleshooting required status checks"), so with none there the head,
    where the gate was proven, is the commit GitHub evaluates. A test merge commit that can't be
    read holds with its own reason.

  A provable requirement whose gate is pending is `NOT YET` and one whose gate failed is `FAIL`,
  as that gate's own outcome; a held gate holds with `configured requirements: verify by hand`
  beside its own reason. A mix of a provable requirement and any other holds with `configured
  requirements: verify by hand`, and so does every other kind (another check name, another app,
  a `workflows`, `code_scanning`, `merge_queue` or `required_deployments` rule, an untyped rule,
  an unknown shape). A `PASS` line names the
  configured requirements it proved after the gates. The precedence stays `FAIL`, then `HOLD`,
  then `NOT YET`, then `PASS`.

## Tests

- `tooling/evals/test_required_checks.py` adds offline cases for a configured `pr-check` from
  classic protection, from a ruleset and from both, and a configured `validate` (app 15368), each
  passing once its gate is proven; and cases that still hold for another check name, another app,
  any source, the up-to-date setting, a mix, a name declared twice, a test merge commit with a
  result, and unreadable reads. Each new case has a mutant that changes its exit code.
  `tooling/evals/test_head_wait.py` checks gate 2's new text.

Numbering: 0.97.0 is the next minor after 0.96.0, the higher of main's plugin.json version and the highest dv release or tag.
