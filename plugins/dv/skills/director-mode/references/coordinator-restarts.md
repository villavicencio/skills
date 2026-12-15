# Head Home Chat restarts

A Head starts a fresh Home Chat once daily and, if opted in, after a dv release.
The Head follows the owner's recorded request. Activation requires the role's
own schedule and settings. Keep the restart ledger and the Head's saved state
outside worktrees and plugin caches.

Orca's supported replacement is `orca bot new-chat --json` from the bot's own
Home Chat. It closes the incumbent and opens a fresh Home with the bot's soul
and memory. The old chat stays in history. Orca sends the successor a handover
for active orchestration work and moves eligible queued owner messages. It
notifies senders of dropped unread agent requests. Record pending requests
and decisions in the saved state before the reset. Run the command without `--bot`.
`--runs-in new` and `--chat new` open side chats.

## Configure the Head

Use `python3 -I "<installed director-mode directory>/scripts/coordinator_restart.py"
"<absolute ledger>" <command> [options]`. Use the configured install even if
the incumbent loaded an older release. Recheck the installed path after updates.

1. From the incumbent, run `init --role <role> --bot "<Head>" --session <this chat>
   --state-file <absolute saved state path>`. The roles are `head-of-skills` and
   `head-of-code-review`. Both use daily-only by default. For dv release triggers
   add `--release-source dv --loaded <incumbent loaded version> --plugin-client
   <codex or claude> --plugin-home <absolute client configuration directory>`.
   Daily-only Heads can explicitly use `--release-source none`. They skip all
   dv release queries in this procedure. Add `--daily-after HH:MM` to change
   the default of 05:00 PT. Init records today's date and the loaded release as
   the baseline. Settings come from the ledger on later commands.
2. Copy the verified release's `scripts/dv_latest_check.py` to an owner-controlled
   absolute path outside the cache. Use this bootstrap as the hourly precheck.
   The example uses Codex. For Claude Code, substitute the actual client name
   and configuration directory. Use the role's working directory for project
   installs. The bootstrap uses the configured plugin and holds when it cannot
   verify a unique readable restart script.

   ```bash
   orca automations create --bot "<Head>" --name "Restart <role> when due" \
     --trigger "7 * * * *" --timezone America/Los_Angeles --runs-in chat \
     --precheck 'cd "<role-directory>" && exec /opt/homebrew/bin/python3 -I "<precheck-script>" --coordinator-precheck codex "$HOME/.codex" villavicencio-skills "<ledger>"' \
     --prompt "Restart check for <role>. Ledger <ledger>. Follow dv director-mode references/coordinator-restarts.md."
   ```

3. Record the automation, ledger, state path and owner request on the role's item.
   `due` exits 0 for a due restart or an attempt needing reconciliation, 3 for
   no work and 2 when evidence is unavailable. When dv releases are enabled,
   both restart triggers wait for the install to match the newest published
   release. A single reset covers triggers due together. A release-only reset
   leaves the daily date alone.

## Incumbent's turn

1. Read `status` first. For a pending attempt, read back the bot's open Home
   with `orca bot chats --bot "<Head>" --json` and reconcile the same attempt.
   If a different chat is the sole Home, that chat follows “Successor’s
   first turn.” It resumes an authorized attempt and uses guarded adoption
   for a replacement that happened before `ready` succeeded.
   If a reset reply was lost, wait at least 15 minutes after `ready` and
   confirm on a later turn that the reset has settled and the original chat
   is still the sole Home. Then run `abort --attempt <attempt> --session <this
   chat> --reason "<observed failure>"`, remove its wake if still listed and
   stop. The next hourly check can start a new attempt. If the reset outcome
   or Home identity is uncertain, retain the attempt and hold. Never repeat
   `new-chat` for the same attempt.
2. Finish in-flight work or leave it with its existing owner. Check the
   orchestration inbox. Update the durable state file with in-flight work,
   queue, decisions, independent holds, and pending mail including message ID,
   sender, item and what it asks. Record open PRs at their exact heads with
   their existing merger and custody links. Keep these records through resume.
3. Run `begin --session <this chat>`. With release triggers, include
   `--loaded <version from this chat's loaded skill path>`. Keep the returned
   attempt ID. The ledger binds the exact saved state to this attempt.
4. Arrange a one-time wake in the bot's Home. Record it with
   `wake --attempt <attempt> --session <this chat> --wake-id <id>`.

   ```bash
   orca automations create --bot "<Head>" --name "Resume restart <attempt>" --once \
     --by <now plus 10 minutes, ISO with offset> --runs-in chat --prompt "<kickoff>"
   ```

   Kickoff: “Planned Home Chat restart <attempt>. Ledger <ledger>. Saved state
   <path>. Before any other work, follow the Head successor procedure in dv
   director-mode references/coordinator-restarts.md.”
5. Run `ready --attempt <attempt> --session <this chat>` just before reset.
   It rechecks the sole incumbent, saved state and, where enabled, the current
   install and release. A successful receipt authorizes one reset. Only in that
   turn, run `orca bot new-chat --json` as the final command. A repeated
   `ready` or a missing receipt goes through step 1. If readiness fails
   before any reset was authorized, rerun step 1. Abort only if the outgoing
   chat is still the verified sole Home. If a different Home took over,
   it must reconcile the same attempt.
   Leave the saved state intact through the successor's first resume.

## Successor's first turn

1. Start with the ledger, whether woken by the handover, the one-time wake or
   a later hourly check. Read the saved state path from its configuration.
   Read the state and verify the pending work, decisions and merge records
   against their durable sources. Hold on missing or inconsistent evidence.
   A wake tied to an attempt may only act on that pending attempt or repeat
   its verified resume. If neither matches, stop that wake.
2. For a dv release-aware Head, check the dv actually loaded by this chat
   with `dv_latest_check.py`. On `current`, use
   `resume --attempt <attempt> --session <this chat> --loaded <version>`.
   Daily-only Heads skip the release check and omit `--loaded`. Resume
   verifies the sole open Home through Orca and the saved state from `begin`.
   If the ledger shows a different outgoing chat and no successful `ready`,
   verify the sole new Home and retire the old one-time wake first. Check
   `orca automations list --json` for both the recorded ID and the name
   `Resume restart <attempt>`, even if creation finished before `wake`
   could record the ID. After verifying the exact wake, use
   `orca automations remove <id> --json` and reread the list. Hold if the wake's disposition or the
   Home identity is uncertain. Then run `adopt --attempt <attempt> --session
   <this chat>`, with the same loaded-release check and `--loaded` for dv
   Heads. Adoption verifies the saved state and that the wake is absent.
   It records the external Home's baseline and clears the unapproved
   attempt. Continue with pending-message reconciliation in step 4.
   A repeated resume rechecks the Home identity and current release when
   enabled. A refusal holds Head work.
3. If a successor is stale and the configured install has caught up, it may
   run `recover --attempt <attempt> --session <this chat> --loaded <version>`.
   The script checks the same saved state and Home identity and records a new
   attempt for this chat to replace itself. Retire the old wake if still
   listed. Use the new attempt for wake and ready. Keep the saved state and
   pending mail intact. A stale or unverified successor does no Head work.
4. After resume or guarded adoption, reconcile recorded messages
   with their senders using original message IDs and check durable records
   before acting on any uncertain side effect. Keep unfinished reconciliation
   in the state file so another wake can continue it without replaying work.
   Before taking new work, the Head of Skills checks each open Skills ticket
   against its PRs. Apply the ticket's existing workflow rules, including
   leaving partial work open and recording the reason a parked draft is held.
   Record the sweep and the outcome in the state file. For a restart, record
   its time, trigger and attempt. For guarded adoption, record the external
   replacement and the reconciled attempt.
   Remove any remaining one-time wake after reconciliation.
5. Outside a pending attempt, a verified Home created externally may use
   `adopt --session <this chat>` to record its own baseline. For a release-aware
   Head, require `current` from `dv_latest_check.py` for the actual loaded
   skill base and pass that version with `--loaded`. Adoption rechecks the
   newest published release before any success, including a repeat by the
   same Home. Hold when release evidence is unavailable. Daily-only Heads
   omit `--loaded` and skip release checks.

## A stale incumbent

For a release-aware Head, proceed with its own restart on a `stale` result
only when the install is already current, the ledger and Orca identify this
chat, and `due` or a pending attempt verifies the trigger. A stale Home
records in-flight work, unread requests and existing PR ownership in the
saved state without acting on them. Limit its actions to the checks, saved
state, ledger and wake for this restart and its own Home reset. Unknown
release or identity evidence holds the restart. Ordinary work waits for
the verified successor.
