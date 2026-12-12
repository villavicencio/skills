# dv — v0.104.0

Minor release. Merge-custody transfers are now on for the isolated test fixture,
`villavicencio/vil1563-transfer-fixture`, and stay off for every other repository,
`villavicencio/skills` included. On the fixture, `transfer_authority.py` allows a transfer only
when David's own answer on an Orca bot's item approves that exact transfer, it is his newest
answer about it on any item of this host's Orca, the answer is claimed once for the account, and
GitHub still shows the PR open at the reviewed head. A new read-only record check gates the new
Merger's merge of a transferred PR. The merge tripwire now also fails `gh pr merge --admin`
(however the command is spelled), a dv file that names GitHub's REST merge endpoint or a GraphQL
merge mutation, and a new step-keeping check holds the skill text, the verifier and the test
model to each other.

Why: since skills PR 224 a transfer needs David's own separate approval, which no Head receipt
gives, and the verifier refused every request, so not even the rehearsal on the fixture
(VIL-1576) could run. This turns the verifier on for the fixture alone, with the fixture list as
one constant in the script. It sits on a safety boundary (what authorizes a merge), so it is a
minor release.

## Changed

- **`dv:director-mode/scripts/transfer_authority.py`, the authority check (`--request`).** The
  request is a JSON file of identifiers only: `schema`, `old_key`
  (`<owner>/<repo>#<N>@<the reviewed head>`), `new_merger` (`orca_session_id:<the new Merger's
  session ID>`) and `approval` (`item` and `answer`, the Orca item number and David's answer's
  event id), with no other field. It names no new head or decision: the check runs at step 1,
  before the custody commit exists, and the approval's text is read from Orca, never from the
  request. It refuses any repository but the fixture before it reads anything, compared exactly,
  case included.
  - It reads this host's own Orca only: it refuses when `ORCA_PAIRING_CODE` or
    `ORCA_REMOTE_PAIRING` is set or `ORCA_ENVIRONMENT` names anything but `local` (a saved paired
    server, such as another runtime on the same host), runs every call with those three unset
    (the Orca CLI reads `ORCA_ENVIRONMENT=local` as a saved server named `local`, so it is unset
    rather than set), and runs `gh` with no `GH_HOST`, so it reads github.com. It reads the local
    runtime id (`orca status --environment local --json`) and records it in the claim and the
    decision line.
  - On the fixture it requires that the checkout's `origin` is the fixture, then reads Orca's
    record of the item. The answer must be a comment whose actor is exactly
    `{kind: owner, device: <id>}`, answering an earlier ask by the item's own bot in this form,
    naming the request's old key and new Merger character for character, with no recommendation:
    `--ask "Transfer merge custody of <the old key> to a new Merger?" --option "Transfer to orca_session_id:<the new Merger's session ID>" --option "Do not transfer"`.
  - The answer must be the transfer option exactly, with no second owner answer to the ask, and no
    later owner answer to another ask for the same old key on this item or any other item of this
    host's Orca (David's newest answer about the transfer counts, so a later decline takes the
    approval back). Every listed bot's whole item list is read (`--all --everyone`), and each item
    whose last event id is above the answer's is read in full; no change time decides what is read,
    so a clock stepped back hides nothing. More than 20 list pages for a bot or more than 100 such
    items is refused, since his newest answer can't be established in the run. The items of a bot
    this host no longer lists are not read. The approval's own item is read once more, as the run's
    last Orca read, right before the claim; any new event on it refuses the run, so an answer David
    gives there during the check is never missed (a rerun reads it afresh).
  - `gh pr view` must show the PR `OPEN` at the old key's head, read just before it allows. Then
    it claims the answer once, as a new file in `~/.local/state/dv/transfer-claims/`, a folder per
    account on the host outside any repository (`~` is the account's home from the password
    database, never `HOME`, so a changed `HOME` neither resets nor forges a claim), created only
    if absent and never through a symlink. So a second use from any clone or worktree in the account is refused, including a
    fresh clone after the head was force-reset to the old head. A run in another account keeps
    its own claims, where only the moved head stops a second use, and only while it stays moved.
  - It exits 0 only then, and prints a `decision:` line,
    `owner approval <item>/<event id> on <host>, runtime <runtime id> (bot <bot name>)`. It
    refuses (exit 5, `REFUSED: <check>: <why>`) a Head receipt or any other extra field, a
    relayed or quoted approval (a bot's event, a bot's quote, David's plain comment), an answer
    in his own words, a replayed or stale approval, an approval for another repository, PR, head
    or Merger, an ask that recommends either option, two owner answers, a later answer anywhere,
    a paired or saved-server Orca, a malformed request, and any read that fails, gives no JSON or
    times out. A refusal claims nothing. A crash is a refusal too, and a bad argument exits 2.
  - Text from a record or a request is printed with every newline and other control character
    escaped (ESC, CR, U+2028), so it never starts a line or drives the terminal. It reuses
    `owner_start_check.py`'s reads and checks of the item, the bot, the answer and the ask,
    loaded from its own directory without writing bytecode, and the same 60 s calls within a
    540 s budget.
    `ORCA_CLI_COMMAND` and the new `GH_CLI_COMMAND` name the executables it runs.
- **`transfer_authority.py --check-record <file>`, the record check (new).** For a transferred
  record's new Merger, just before it merges. The file holds the record's identifiers only:
  `old_key` (its `Transferred from:` key), `key`, `merger` (`orca_session_id:` and the record's
  Merger session ID) and `approval` (the `Decision:`'s item and event id). It reads only: no git,
  no write, and it never exits 0, so nothing reads it as an authority to transfer. It passes
  only with exit 6 and `RECORD VERIFIED:`, whose `decision:` line the new Merger compares with
  the record's `Decision:`. That needs this host's own Orca, step 1's claim of exactly that
  transfer on this runtime (so it runs on the host and in the account where step 1 ran), David's
  newest owner answer approving it, and GitHub showing the PR `OPEN` at the record's key, an
  empty commit whose one parent is the old key's head and whose message's first line is the
  custody message naming that Merger. Every other case exits 5, or 2 for a bad argument. The
  asking bot, the PR's Manager running step 1 and the new Merger must all use one Orca runtime in
  one account; otherwise the transfer is refused at step 1 or held at the record check.
- **`dv:director-mode`, "An exceptional transfer of merge custody (the fixture only)".** It says
  transfers are on for the fixture alone, how the check is invoked, what the request holds, and
  that it reads this host's own Orca only. David's approval now has the parts of "An
  owner-approved start": who starts a transfer and chooses the new Merger (the asking bot
  proposes it, David chooses by answering), which bot asks (only where it would ask him anyway,
  adding no ask, with no `--recommended`), the one line
  `Transfer approval: item <item>, answer <event id>` the bot mails to the PR's Manager (who takes
  only the two ids from it), what the check reads, and what a refusal leaves (nothing claimed)
  against an allowed run (claimed for good). The `Decision:` field of step 1's reply and step
  4's record carries the runtime id. A new "The record check" paragraph makes passing it a
  precondition of the new Merger's merge of a transferred PR, in "Merge and clean up"'s recheck
  and the merge command; any other result holds the merge under `Merge held`, and the PR stays
  the record's Merger's. The intake rule now points to the transfer override for conflicting
  records. The rest is unchanged: the steps, the transfer hold, and the rule that a push alone
  never authorizes the new owner.
- **`dv:manager-mode`, "The merge handoff", step 1.** Transfers are on for the fixture alone; the
  Manager runs the check with the two ids from the bot's `Transfer approval` line and goes on
  only on exit 0; a transfer's record waits for no Director address and names the new Merger;
  it carries the same `Decision:` form; and the new Merger merges only once its record check
  verifies the record. Reading that line is added to the Manager's allowed `orca orchestration`
  uses.
- **`tooling/evals/test_merge_custody.py`.**
  - *tripwire* fails a dv `pr … merge` with `--admin` or `--auto` or without
    `--match-head-commit`, however the executable is spelled (`"${GH_CLI_COMMAND:-gh}"`), with
    flags between `pr` and `merge` (`gh pr -R <owner>/<repo> merge`), and as an argument list in
    code. It also fails any dv file that names GitHub's REST merge endpoint (`pulls/<n>/merge`)
    or a GraphQL merge mutation. A direct API merge fails with or without `sha`. A path or
    command built at run time is not seen.
  - *verifier* runs the real script against stand-in `orca` and `gh` executables in temp
    directories, through a launcher that gives it the lab's home as the account's home, never the
    real ones. It covers every case above for both
    modes, including a second clone and a force-reset (refused as replayed), a paired Orca, a
    later decline on another item or bot (also one stamped before the answer), a fresh `HOME`, a
    custody commit with two parents or file changes, and the scan's bound. The record check never exits 0
    (asserted at each call) and writes nothing (a before and after listing of the checkout and
    HOME).
  - *interleavings* case 4 uses the real verifier and the real record check on the model's PR.
    The model's new owner now runs a record-check step, which reads the claims step 1 made in
    that world, instead of comparing the decision to a constant.
  - *step-keeping* (new) checks that both skills, the script and the model agree on what the
    verifier and the record check accept, and pins a digest of each of ten sources (the
    verifier's rule, the transfer hold, the new Merger's handoff and the record check in each
    skill, with the Head-receipt exclusions and every other transfer passage as whole sentences;
    the script with the `owner_start_check.py` code it runs; and the model), so a change to any
    one alone fails.
  - The default run proves each check can fail: 15 tripwire mutants, 36 verifier mutants (each
    must fail first in the case meant for it), and 24 step-keeping mutants, at least one for each
    source.

Not changed: transfers for any repository but the fixture (still refused, and turning them on is
its own change with David's own separate approval), the custody steps other than their
`Decision:` fields, the transfer hold, the new Merger's handoff route, `owner_start_check.py`,
and every version number. The live rehearsal on the fixture is VIL-1576.

Numbering: 0.104.0 is the next minor after 0.103.0, the higher of main's plugin.json version and the highest dv release or tag.
