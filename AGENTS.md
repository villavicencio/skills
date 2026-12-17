# villavicencio/skills

Personal Agent Skills library, spec-conformant per `agentskills.io/specification`,
distributed as a Claude Code plugin marketplace. Originating plan:

  /Users/dvillavicencio/Projects/openclaw/docs/plans/2026-05-22-001-feat-skills-library-foundation-plan.md

Source requirements doc (Proof):
  https://www.proofeditor.ai/d/7bcoylxb?token=60d0bd1b-17ba-42fb-abaa-78ac0603efca

**Scope shift (2026-05-23):** v0.1.0 pivoted to the plugin marketplace layout
(`.claude-plugin/marketplace.json` + `plugins/<name>/`) instead of the original
symlink-install model. The plan's "v0.2+ tripwire" for plugin distribution was
pulled forward. Hermes-side install via `hermes skills tap add` was dropped
entirely — Mac-style session-bracket /pickup-handoff is an anti-pattern for
persistent agents, and Atlas already has its own runtime-correct variant via
the openclaw canonicals/ deploy. v0.1.0 ships for Claude Code only (Mac +
Axiom). Multi-runtime support (`.codex-plugin/`, `.cursor-plugin/` siblings)
is deferred to v0.2+ if/when the need surfaces.

## Where the working copy lives
Since 2026-10-21 the working copy is on hal, as the `david` account: `/Users/david/Projects/skills`,
Orca project `skills` on the `hal-svc` environment. The Mac checkout is archived, so do the work
there. Installing the plugin (below) still pulls from GitHub on every machine and needs no local
checkout.

## Workflow
- Branch-first for substantive work; small doc/typo updates may commit directly to main
- If you change what a skill does, update its README entry (`README.md`, “Skills at a glance”)
  in the same PR. In that PR, also update each dv description that mentions the changed
  behavior in `plugins/dv/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`.
- Each plugin release ideally lands as one PR
- **Releases publish themselves (VIL-809); a dv version changes only in a release PR
  (VIL-1463).** A PR that changes anything under `plugins/dv/` changes no version. It adds a
  release-notes fragment, `docs/release-notes/unreleased/<VIL-N>.md` (its ticket's id): the
  first line is `bump: patch`, `bump: minor` or `bump: major`, and the other lines are the notes
  text, written like `docs/release-notes/dv--v0.88.0.md` (what changed and why). A change only
  to `tooling/`, `.github/` or `docs/` ships in no plugin, so it needs no fragment (skills PR
  117, VIL-924). A fix to a guard on a safety boundary (deletes, secrets, closeout, cleanup and
  removal checks) uses `bump: minor`, never `bump: patch`: `dv-latest-check` lets a session on
  the older dv go on to its next seam past a patch release (`patch-behind`), not past a minor
  release from another PR (VIL-1334).
  The Director makes the release whenever main holds a fragment and no other open, non-draft PR
  changes `plugins/dv/`, or when David asks. Before work resumes on a draft dv PR or it is marked
  ready for review, merge current `main` into its branch. From a checkout of main the Director
  runs `python3 tooling/release_plugins.py prepare`.
  That reads every fragment, raises the version by the largest bump above the higher of main's
  version and dv's highest release or tag, writes it to every place the version lives
  (`plugins/dv/.claude-plugin/plugin.json`'s `version`; every skill's `metadata.version` in
  `plugins/dv/skills/*/SKILL.md`; the `VERSION` constant in
  `plugins/dv/skills/director-mode/scripts/owner_start_check.py`, `head_request_check.py`,
  `head_decision_check.py` and `head_wait.py`; the version cell of the `dv` row in
  `README.md`), joins the fragments into
  `docs/release-notes/dv--v<version>.md`, deletes them, and opens the release PR from
  `release/dv-v<version>`. MergeWren reviews it like any PR. Before merging it, if anything
  merged to main since `prepare` ran, the Director runs `prepare --replace-release-pr`, which
  closes it and opens a new one; a stale release PR is replaced this way, never merged up.
  Merging the release PR publishes the release: `.github/workflows/release.yml` runs after
  `validate` passes on a push to `main`: for each plugin whose `plugin.json` version has no
  GitHub release yet, it creates the tag `<plugin>--v<version>` at that push's commit, publishes
  the release with `docs/release-notes/<plugin>--v<version>.md` as its notes, and starts
  `validate` on the tag. If `validate` didn't pass, the run fails naming the commit and the
  `validate` run, and nothing is released. Don't tag or create a release by hand for a version the workflow will release; that races it.
  Logic and rules are in `tooling/release_plugins.py` (unit tests:
  `python3 tooling/test_release_plugins.py`, which both jobs run first). Its checks run before
  it creates anything; any of these fails the run with nothing tagged or released: a directory
  under `plugins/` without a readable `.claude-plugin/plugin.json`, a missing or empty notes
  file, a draft release on the tag, a malformed name or version, or a version below the
  plugin's highest release with no tag of its own. A tag with no release gets its release on
  that tag (`--verify-tag`, no `--target`, so the tag stays put); a version that already has a
  release is skipped. "Latest" goes only to a version above every earlier release of that
  plugin (with one plugin, that is the highest release).
  A run releases only the version in its own checkout's `plugin.json`, so a version gets no
  automatic release when it is replaced before a commit carrying it passes `validate`, or when
  two quick merges finish `validate` out of order and the newer version releases first (the
  older one is then refused as lower). To release such a version by hand, at a commit that
  carries it and passed `validate` (if none did, leave it unreleased), run from a checkout
  that has its notes file:
  `gh release create <plugin>--v<version> --repo villavicencio/skills --target <sha> --title "<plugin> v<version>" --notes-file docs/release-notes/<plugin>--v<version>.md --latest=false`
  If starting `validate` on the tag fails, the run fails and its error gives the
  `gh workflow run` command to start it by hand; a re-run will not retry it, since the release
  then exists. On a pull request the same workflow runs `release_plugins.py --dry-run` with a
  read-only token, so a release PR without its notes file fails before it merges; run that
  locally to see what a merge would publish. That job runs the PR's own copy of the workflow and
  the script, so it is not the release-notes gate.
  The gate is `.github/workflows/release-notes-gate.yml`, on `pull_request_target` for a PR into
  main: GitHub runs it from the default branch's copy of the workflow and checkout, whatever the
  PR changes, so a PR that edits the gate's workflow or `tooling/release_plugins.py` changes the
  gate only once it merges. Its token can only read contents. It runs
  `release_plugins.py pr-check`, which fetches the PR's head commit as git objects, runs nothing
  from it, and fails a PR that changes `plugins/dv/` without adding or changing a fragment, a PR
  with a fragment that does not parse, a PR that deletes a fragment or changes the version in any
  of the places listed above (unless it is a release PR), and a release PR
  (`release/dv-v<version>` from this repository, not a fork) whose changes are not exactly what
  `prepare` would write from its merge base (the same version, every version place, the notes
  text, every fragment deleted, nothing else), that leaves a version place main has gained since
  at the old version, or that would leave a fragment after it merges.
  Its limits: it is not yet a required status check (main has no branch protection; VIL-1494
  makes it one), so a failing gate does not block the merge button; and it runs on the
  `pull_request_target` types opened, synchronize, reopened and edited, and each run judges main
  as of the event that started it (a re-run uses the same commit), so a release PR that passed
  before another fragment merged to main stays green, which the Director's
  `prepare --replace-release-pr` before the merge covers; and its token cannot see a draft
  release, so a draft above every published release makes it expect a lower version than
  `prepare` would (it then fails `prepare`'s release PR and passes one made by hand for that
  lower version). The publisher makes no drafts; don't leave one on a `dv--v` tag.
- **PR review: MergeWren (review-stack) is the gate, since 2026-11-03.** It reviews every new
  head of a non-draft PR here on its own (onboarded with posting on, VIL-540); there is no
  trigger and no quota, so pushing a fix starts the next round. Wait for its verdict with
  `mergewren_review <N>` from dotfiles `bin/lib/mergewren-review.sh`; the procedure is
  "Merging on a MergeWren review" in dotfiles `docs/agents/code-review.md`. Fix each finding
  or decline it with the reason on the thread and in the PR body, resolve the threads, and
  merge with the unresolved-threads check empty. **Don't request CodeRabbit here**:
  `@coderabbitai review` spends the per-developer quota that other repos still use, and a
  CodeRabbit check or comment that shows up anyway is informational. (`.coderabbit.yaml` sets
  `auto_review.enabled: false`, so CodeRabbit reviews only when asked.)
  Repo-specific: **`validate` going green is not the merge signal** (it is the spec/parity
  gate, not a review). Why the switch: CodeRabbit's free plan allows 1 review an hour shared
  across every repo, and on #56 it found nothing actionable while MergeWren found two real bugs.
  (History: 2026-08-24, #33 merged on `validate` 52 s before CodeRabbit posted four valid
  findings; that is the origin of the global "never merge on a green CI gate" rule.)
- Test fixtures that need review don't go in a `fixtures/` folder: MergeWren treats
  `**/fixtures/**` as default-path exclusions, so files there are not reviewed, and PR 159's
  fixture JSONs ended the run partial (`policy-excluded-path`). Keep fixture data in the test
  file or another reviewed path.
- Validating a skill locally before pushing: `python3` on the Mac is Xcode's 3.9 but
  `skills-ref==0.1.1` requires **≥3.11**, so `pip install skills-ref` fails with "no matching
  distribution". Use `uv venv --python 3.11 <dir> && uv pip install --python <dir>/bin/python
  'skills-ref==0.1.1'`, then `<dir>/bin/agentskills validate plugins/dv/skills/<name>`.
  **In an Orca worktree this is already done:** `orca.yaml`'s setup script builds `.venv`
  (Python 3.12, matching CI), so run `.venv/bin/agentskills validate plugins/dv/skills/<name>`.
  The script copies no files. Orca itself copies the gitignored files `.worktreeinclude`
  names (`.compound-engineering/config.local.yaml`, `.claude/settings.local.json`; not
  `HANDOFF.md`) before setup runs. It reads `.worktreeinclude` from the main checkout, takes
  literal paths only (it skips any line with `*`, `?` or a leading `!`), and copies a path only
  if it exists there and this repo ignores it, so list each file literally and ignore it in
  `.gitignore`. Keep anything that changes state other checkouts depend on out of the script
  (uv's shared cache is fine); `dv:orca-setup` covers how to change it.
- Live-checking a skill change before merge (VIL-908, 2026-11-22): in a throwaway clone of
  this repo, run `claude -p --plugin-dir <worktree>/plugins/dv --allowed-tools "Bash(git rev-parse:*)" -- "<prompt>"`.
  The branch's copy loads as `dv@inline` over the installed dv. The headless session needs
  every command the skill runs allowed with `--allowed-tools` (that check needed
  `git rev-parse`). Use a throwaway clone, not the main checkout, when the skill's behavior
  depends on which checkout it runs in. A skill whose fenced bash block is one compound command
  (`dv:closeout`'s Step 1 is one) is refused by the headless permission checker under a narrow
  `--allowed-tools` list (`Contains brace with quote character (expansion obfuscation)`;
  VIL-869, 2026-11-22): allow `Bash` in the throwaway clone (`--allowed-tools "Bash" -- "<prompt>"`) and say in the
  prompt which steps to skip. `--allowed-tools` takes every argument after it, so put the prompt after `--`.
  With `--plugin-dir` outside the throwaway clone, the headless session can't Read the plugin's
  own reference files (both VIL-1239 live checks were denied `references/ticket-format.md`,
  2026-11-27); add `--add-dir <worktree>/plugins/dv` so it can.
  `dv:closeout`'s archive block (Step 4) was refused headless with `--permission-mode bypassPermissions`
  and no `--allowed-tools` (Claude Code 2.1.332, 2 of 2 runs, VIL-1264, 2026-11-28: "Claude Code
  can't be sure it read this command the way the shell will, so it can't rule out a dangerous
  removal"); the read-only block ran 3 of 3 times, and a refusal that is intermittent makes a clean
  run weak evidence. In probes before the merge, the `mv`, `cp` and `mkdir` text was not needed to
  trip it: the block with all three replaced by `true` was still refused, with or without its
  comment lines. The archive block differs from the read-only block by the archive section (the
  `dest` loop, the `mkdir` check and the `cp`/`mv` if-chains, `ANAMES`) and by the `rest` loop
  after the per-file loop; any of these, or none, may be the trigger, and the probes did not
  narrow it further.
  Every dv skill first runs `dv-latest-check` (`plugins/dv/scripts/dv_latest_check.py`, VIL-1083).
  A `--plugin-dir` copy is a development copy: the check compares its `metadata.version` with the
  latest stable release and passes when the branch's version is at or above it. To see the
  stale or install-behind outcomes, copy the plugin into a stand-in
  `<home>/plugins/cache/villavicencio-skills/dv/<older version>/` and pass that as `--plugin-dir`.
  A stand-in release list goes through `DV_LATEST_CHECK_GH=<stand-in gh>`, not `PATH`.
  Codex has no `--plugin-dir`. Live-check a dv change there with a stand-in `CODEX_HOME` (VIL-1083,
  2026-11-27): a `config.toml` with `[marketplaces.villavicencio-skills]` `source_type = "local"`,
  `source = "<copy of the repo>"` and `[plugins."dv@villavicencio-skills"] enabled = true`, a copy
  of `~/.codex/auth.json` (mode 600, removed afterwards), then
  `CODEX_HOME=<home> codex plugin add dv@villavicencio-skills` (installs into that home's
  `plugins/cache/villavicencio-skills/dv/<plugin.json version>/`, replacing the older version
  directory) and `CODEX_HOME=<home> codex exec --skip-git-repo-check -C <throwaway clone> -s
  workspace-write -c sandbox_workspace_write.network_access=true "<prompt>"`. Codex's default
  sandbox has no network, so without that flag `gh` fails and dv-latest-check says not verified.
  `codex exec resume` takes `-c sandbox_mode="workspace-write"`, not `-s`. Codex runs commands in
  `zsh -lc`, which rebuilds `PATH` from the login profile.
  Claude Code's Bash tool reports a search that exits 1 (`grep` or `git grep` with no match) as
  "completed with no output", the same as exit 0 with `-q`, so a skill step that reads a
  search's result must judge by printed output, such as `git grep -l` (VIL-1203, 2026-11-26).
- CI gates (`.github/workflows/validate.yml`):
  - `agentskills validate plugins/*/skills/*` — spec conformance per skill
  - `tooling/check_skill_placeholders.py` — no `$` followed by a digit in any SKILL.md: Claude Code replaces `$0`, `$1`, ... with the words typed after the skill command, code blocks included (VIL-517). Write awk's `$0` as `$(0)`, don't use shell `$1`, write prices as `USD 350`
  - `tooling/check_trigger_fixtures.py` — every `plugins/*/skills/*/` directory has `evals/triggers.json`; the standard-library-only, no-network check runs in the `validate` job and names each skill missing a fixture
  - Per-plugin skill-version-parity — skills in the same plugin must share a version
  - plugin.json ↔ skill version-parity — plugin manifest version must match skills'
  - The eval-harness unit tests (`tooling/evals/test_*.py`, standard library only, no API key or
    network) run on every PR, push to `main` and manual dispatch as parallel `evals (<shard>)`
    jobs: one shard per heavy file (`merge_custody`, `head_wait`, `required_checks`,
    `plain_setup`) and a `rest` shard for every other file. `tooling/eval_scope.py` names the
    shards, and the check named `validate` passes only when the `scope` and `structure` jobs and
    every eval shard passed (VIL-1591). The shards are skipped only when `tooling/eval_scope.py`
    proves a generated release: a release PR or release commit that is exactly `prepare`'s output
    on a base whose own push run passed every shard (the conditions are in
    `tooling/eval_scope.py`); on any doubt they run in full. The `structure` job also runs
    `tooling/test_eval_scope.py` and `tooling/test_opencode_usage_report.py`.
  - A model check in `tooling/evals` asserts its list is non-empty before it loops, so an empty list cannot pass the check (PR 226, VIL-1574).
  - A skill change that adds a `merge_ready` mention to `dv:manager-mode` or `dv:director-mode` fails the tripwire in `tooling/evals/test_head_wait.py` until the new phrase is added to its `MERGE_READY_ALLOWED` list; prose and code mentions alike, whitespace-collapsed before matching (VIL-1555, VIL-1574).
  - Run the targeted `tooling/evals/test_*.py` files a change touches by default; the full
    local suite is not a step before a push (a green `validate` at the pushed head is the
    full-suite check). For an already authorized long `tooling/evals` run (all of
    `tooling/evals/test_*.py` or a heavy file), start it in the background with your harness's
    background option where it has one, keep a bounded deadline, and wait for that shell's real
    exit and exit code, not its printed summary. If the harness moves a foreground run to the
    background, wait for that same shell and start no second copy.
  - Run the targeted tooling tests a change touches under CI's Python 3.12 as well as the host's
    `python3`: `.github/workflows/validate.yml` sets `python-version: "3.12"` for the `structure`
    and `evals` jobs, and an Orca worktree's `.venv/bin/python` is 3.12 (VIL-1380).
  - The release workflow's pull-request job `dry-run` (`.github/workflows/release.yml`) runs
    `tooling/test_release_plugins.py` and `python3 tooling/release_plugins.py --dry-run` on every
    PR.
  - The `behavioral-evals` job runs only on release tags and manual dispatch (other than a
    dispatch with the `compatibility_attestation_smoke` input set); on a release tag only
    `behavioral-evals` runs. Its real steps skip without the `ANTHROPIC_API_KEY` secret and the
    job stays green; its method is in `tooling/evals/README.md`.
  - The `compatibility-attestation-smoke` job runs only on a manual dispatch with that input set,
    on a non-`main` branch of `villavicencio/skills`.
- A tooling script that promises no traceback catches every parser exception, including
  `RecursionError` from deeply nested JSON, and guards its output encoding against
  `UnicodeEncodeError` (a lone surrogate on print) (PR 159, VIL-1380).

## Direct Skills Lead launch

Only for a Skills Ticket Lead explicitly authorized to merge by Skills Home under
David's decision on item 496, Home uses its existing `orca orchestration worker-start`
directly. Keep the usual start and supervision safeguards. Take this brief from trusted
GitHub main and include it in the `--spec` with the ticket, branch, worktree and explicit merge authorization.
For authorized queued starts too, replace the Director brief and its read-back with
this direct brief and its read-back. Before dispatch verify the exact brief and
assignment in the outgoing spec, with no Director handoff or dv kickoff prompt.
Hold on missing, changed or conflicting instructions. Keep the existing review
limits and all other launches unchanged.

```text
You are the sole Skills Lead for this assignment. Follow “Direct Skills Lead launch”
in AGENTS.md on trusted main. Merge only your own eligible ticket PR under that rule.
Report the verified result or any hold to Skills Home.
```

This narrow exception to home-session merge ownership requires the original Home
authorization and this rule already on main. Verify the live Orca assignment, session,
worktree and branch against the original dispatch and your PR creation and push records.
Match the ticket, PR number, same-repository head branch and full SHA to GitHub and
local HEAD. A shared login alone proves nothing. Hold on another writer, transfer,
competing merger, release PR, missing approval or any uncertain evidence.

- Pin the authorized base `villavicencio/skills` main and its current tip. At both that tip
  and the exact reviewed SHA, inspect the complete GitHub root tree for `AGENTS.md` and
  `CLAUDE.md`. Only a missing tree entry proves absence. Read each present regular file
  fully by blob ID. Hold on incomplete reads, nonregular entries or conflicting rules,
  including authority or Home identity. Proposed changes can never grant permission.
- Apply the existing review and release-notes gates. Require `mergewren_review <N> villavicencio/skills`
  exit 0 and a complete mergeable verdict marked for the exact reviewed SHA with zero
  critical and zero high findings. Verify finding dispositions and a successful, fully
  paginated thread query with no unresolved threads.
- From the trusted main checkout require exit 0 and PASS from
  `python3 -I plugins/dv/skills/director-mode/scripts/required_checks.py --repo villavicencio/skills --pr <N> --head <reviewed-sha> --base main --require validate --require dry-run --strict .github/workflows/release-notes-gate.yml=pr-check`.
  Also verify in GitHub Actions that each required job of the current attempt and its
  matching check run both concluded `success`. Skipped and neutral block even on PASS.
- Recheck authorization, custody, both policy reads and gates. Immediately before merging verify on GitHub
  the same open, non-draft, mergeable PR, exact head, base repository, main and unchanged
  base tip. Any failure or drift stops the merge. Use only
  `gh pr merge <N> -R villavicencio/skills --squash --match-head-commit <reviewed-sha>`.
  Verify the merged head, base and resulting commit on main before reporting success.

## Conventions
- Head: Head of Skills, Orca address `bot:Head of Skills`, Linear handle `head-of-skills`, chat reuse: on. The Head opted in to settled-chat reuse on 2026-11-28 (VIL-1271, his comment 66a36902), so a follow-up question for a ticket goes to a settled chat that carried that ticket's earlier question, as `dv:director-mode` ("Reuse a settled chat") says. He runs this department for David, the CEO; `dv:director-mode`, `dv:manager-mode` and `dv:groom` (only in forks-only mode from a worktree session) route escalations to him as `dv:director-mode` ("The Head and the CEO's 1%") says, so that only a verified Head receipt, run by the session that asked, settles a Head-only question as his decision and every other answer of his is advice (`dv:director-mode`, "A verified Head receipt"), and `dv:closeout` gives each open item of its note to a Director its probe verified, or mails it to him when that fails, and counts an item delivered only once one of those reads back (`dv:closeout`, "With a Head").
- Worktree setup: plain process. A Director's ordinary start (`dv:director-mode`, step 2b's plain-setup start) creates a ticket's worktree with Orca's setup skipped, runs `orca.yaml`'s `scripts.setup` there as a plain process (`plugins/dv/skills/director-mode/scripts/plain_setup.py`, no terminal and no model), saves the result under the worktree's git directory (`dv-setup/`), and starts the Manager chat only when setup passed, so Orca leaves no Setup tab (VIL-1325). Orca still opens its ordinary default shell in the new worktree; after a passing setup and a structured launch, the start closes it under the guards that step names (Director decision Q4), so it is opened, then closed. Remove this line to go back to Orca's own setup.
- Finished Manager removal: remove now. Once the checks in `dv:director-mode`'s "End a finished worktree session" pass, through the same-turn rechecks "Holding it" makes, the Director removes a finished ordinary Manager's worktree with its chat still in it (`orca worktree rm --worktree "path:<worktree path>" --force`, then the confirmations under "Removing it with its chat still in it"). When that command runs, nothing may still use the worktree but the session's `claude` process and its individually identified, session-owned Orca wrappers (the same block as the command checks the wrappers' identity and runs a final scan, after an `orca agent show` check of the chat); any other process of this user using it, any other descendant of `claude` wherever it runs, or a process of this user the scan can't read means the hold. It holds none otherwise, except a worktree whose loss is covered only by a standing yes of another kind that waits on the session's end (it also holds as before while it can't read this line); an `OWED hold` line carried forward from before is settled by that removal. Under this line, the session's end that David's 2026-11-21 standing yes (regenerable ignored output such as `.venv/` and `__pycache__/`, a stale `.claude/settings.local.json`, reflog-only superseded commits) and his 2026-11-28 `.venv` yes (e1408) wait for is met by the session going idle after its note, owing nothing and passing the one-session scan (the Director, skills-91, applied his decision to this timing for him on 2026-12-06). Only that timing changes, for those kinds of loss only: which losses a yes covers is still dv:director-mode's check 1, a yes of another kind that waits on the session's end still holds the worktree, and a loss no standing yes covers or a check that fails or can't run still keeps it, as before. David decided this at 2026-12-06T07:06Z (2026-12-05 23:06 PT; Skills Director chat, interview answer "Remove now, standing"), and he accepts the rare cost that a message arriving mid-removal could restart a chat that has no worktree left. For this project the line overrides the global rule that keeps a worktree while its session is in it (the Git bullet "Remove a finished Orca worktree yourself" and the guard in "Director exception for one finished ordinary Manager chat"), as the global instructions let a project's own instructions do; other departments keep that guard and the hold (VIL-1523). Remove this line to go back to the hold.
- Routine dv release: publish. David's standing yes (2026-12-07, Skills Director chat) for the Director to merge, and so publish, a routine dv release PR without asking him each time. This applies to the skills repo only. It replaces his per-release yes for the "a release" item among the CEO's 1% in `dv:director-mode` for this repo, and for no other repo or plugin.

  This line is inactive until all three of these hold: David's own yes to its exact merged text (this line and every indented paragraph under it) is recorded on VIL-1540; a dv release whose `dv:director-mode` recognizes this line ("Release dv") is published, and the acting Director has loaded it; and a supervised first release has passed. That first release goes through today's manual route: the Director runs every test below and posts the gate receipt on the ticket (the PR, the version, the `prepare` run it came from, the GitHub repository that run used, the head `prepare` pushed and the parent `prepare` built on), then waits for David's word before it merges. Until all three hold, every release still asks him.

  A release PR is routine only when all of these hold, each checked by the Director just before the merge:
  1. `python3 tooling/release_plugins.py prepare` opened it from `release/dv-v<version>`: the Director's state log records that `prepare` run, the GitHub repository it used, the head it pushed and the parent it built on, and the PR's head is still exactly that head. Matching bytes alone don't show that `prepare` opened it.
  2. Its changes are exactly what `prepare` writes from its merge base, as the `pr-check` check (`python3 tooling/release_plugins.py pr-check`, in `.github/workflows/release-notes-gate.yml`) verifies for a release PR: the version in every place `prepare` writes it, the generated `docs/release-notes/dv--v<version>.md`, and the consumed `docs/release-notes/unreleased/*.md` fragments deleted, and nothing else.
  3. The bump is `patch` or `minor`, never `major`.
  4. Its base is the current `main` of the GitHub repository that `prepare` run used: the PR's base branch, as `gh pr view <N> -R <owner>/<repo> --json baseRefName` reads it just before the merge, is `main`, and the parent `prepare` built on equals that repository's `main` as `gh api repos/<owner>/<repo>/commits/main -q .sha` shows it just before the merge, checked apart from the head match in test 1. A stale release PR is replaced with `python3 tooling/release_plugins.py prepare --replace-release-pr`, never merged up.
  5. `mergewren_review <pr>` (from dotfiles `bin/lib/mergewren-review.sh`, sourced first) returns exit 0 with `MergeWren: mergeable`, and its marker names the PR's current head.
  6. No MergeWren finding was declined.
  7. The required checks (`validate`, `dry-run`, `pr-check`) pass on that head.
  8. The unresolved-threads query prints nothing.
  9. No release or tag `dv--v<version>` exists yet in that repository, and no dv release or tag above `<version>` (every page of `gh api --paginate repos/<owner>/<repo>/releases`, drafts included, and of `gh api --paginate repos/<owner>/<repo>/tags`, read just before the merge; not `gh release list`, which stops at a limit, or `git ls-remote`, which a URL rewrite can send elsewhere). If one does, replace the PR.

  Every `gh pr` command here names that repository with `-R <owner>/<repo>`, and the PR it reads must belong to it.

  The merge is `gh pr merge <N> -R <owner>/<repo> --squash --match-head-commit <the reviewed head>`. After it, the Director checks that the merge commit's parent is the parent test 4 checked, and tells David at once if it isn't; then it confirms the release is published (the tag `dv--v<version>` at the merge commit, not a draft), updates hal's dv install and runs dv-latest-check with `--pr <N>` (`dv:director-mode`, "First step").

  Log each release:
  - a comment on each ticket whose fragment the release carries (version, tag, merge commit, reviewed head, MergeWren run id, publish time);
  - a line in the Director's state log;
  - a highlight to David.

  These stay with David, each needing his own yes:
  - a `major` bump;
  - a release PR that fails any test above;
  - a second MergeWren run with no verdict on one release (the Director may replace a release PR once for an incomplete review);
  - a failed or partial publish, or any repair to it (a workflow rerun, a tag, a draft);
  - turning on anything the release ships (live activation, such as provisioning `skills-start-authority.json`);
  - any cutover.

  A release publishes the code, and the Director then updates hal's install; it activates nothing. Remove this line to go back to asking him for every release.
- Push to main is NOT pre-authorized on this repo — confirm before `git push origin main`
- All file paths in docs are repo-relative
- Apache-2.0 root LICENSE; no per-skill LICENSE/CHANGELOG in v0.1.0
- Release tag format: `<plugin-name>--v<semver>` (double-dash, per `claude plugin tag` convention)
- AGENTS.md is the canonical project-instructions file; CLAUDE.md is a thin pointer kept for older Claude Code tooling that hasn't migrated
- **`HANDOFF.md` is gitignored in this repo** — it is local-only session state, never committed. `dv:handoff`'s auto-commit step is therefore a no-op here (expected, not a failure), and the file can silently drift from reality between sessions, so treat `git`/`gh` state as the source of truth over a stale handoff
- **Issue tracking lives in the Linear project `Argus — Skills & Agent Infrastructure`** (renamed from `Skills`; same project, workspace `Villavicencio`, team `VIL`; https://linear.app/villavicencio/project/skills-47ce141de4bc) as of 2026-08-24. Tools resolve it by its current name or id `P-VIL-5`, not by the old name. Don't open new GitHub issues here. Mark the Linear issue Done at merge time
- `docs/solutions/` — documented solutions to past problems (bugs, best practices, workflow patterns), organized by category with YAML frontmatter (`module`, `tags`, `problem_type`). Relevant when implementing or debugging in a documented area
- `CONCEPTS.md` — shared domain vocabulary (entities, named processes, status concepts) with project-specific meaning. Relevant when orienting to the repo or discussing domain concepts

## Install (canonical procedure)
```bash
# Register this repo as a marketplace (one-time per Claude Code instance)
claude plugin marketplace add villavicencio/skills

# Install the plugin from the marketplace
claude plugin install dv@villavicencio-skills

# Update after a release (both steps; the marketplace clone is not auto-fetched)
claude plugin marketplace update villavicencio-skills
claude plugin update dv@villavicencio-skills
```

`dv` is the only plugin — all skills were consolidated into it (PR #16). The
per-skill plugins (`pickup-handoff`, `tmux-window-namer`, `review-claudemd`) no
longer exist as install targets. Note the update command needs the **fully
qualified** `dv@villavicencio-skills`; bare `claude plugin update dv` reports
"not found". A plugin update applies on the next session restart.

## Vault

This project owns the Obsidian vault `~/Obsidian/skills/` (per-agent-vault standard,
2026-07-15). It holds durable cross-session notes plus the live agent memory
(`memory/` — the harness memory dir symlinks there). Manage it as this project sees
fit; read other vaults when helpful, write to them only when asked.
