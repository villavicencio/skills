# dv — v0.83.0

Minor release. The Director now picks a model and an effort for every Manager it launches, under
the Head of Skills' model-selection pilot (item 120), instead of picking only when it chose to.
Every 2a and 2b start selects a setting by a table, posts the `Pilot setting (item 120): …`
comment and reads it back before the launch. A 2c (successor) launch keeps the setting of the
ticket's latest pilot comment when it names one, since that earlier pick counts as the pick for
the ticket, and selects only when there is none or the latest reads `none`. A launch with no
selection, on Orca's default, happens only on the existing fallback, when the comment can't be
posted or read back as the latest.

Why: a launch with no pick got Orca's default for new chats, which on hal is Opus at `xhigh`, so
routine tickets spent `xhigh` tokens on every Manager turn. David decided on 2026-12-03 that the
Director picks the setting for every Manager it launches. VIL-1420.

## Changed

- **`dv:director-mode`, "Open a worktree on request", step 2, the "Pilot setting" bullet.** The
  choice is required: "You decide whether a ticket is eligible; this skill sets no threshold" and
  the path for selecting none are gone. The bullet holds the selection table:

  | The ticket | Model | Effort |
  |---|---|---|
  | Touches a safety boundary: deletes, worktree or branch removal checks, secrets, merge or release gates | Opus | `xhigh` |
  | Docs-only, or small and mechanical | Opus | `medium` |
  | Any other ticket (the default) | Opus | `high` |

  A ticket on a safety boundary takes `xhigh` even when it is also docs-only or small. `<id>` is a
  full Opus model ID, the form a system prompt names, never the bare word Opus, since
  `dv:manager-mode` compares it with its own model ID; a 2c launch may still keep an earlier
  setting on another model. The comment's reason names the row that applied (`safety boundary`,
  `docs-only or small` or `default`). The post, read-back and fallback mechanics are unchanged; the
  bullet now names 2c's `agent launch` line among the launch lines that take the flags, says the
  fallback is the only launch with no selection, and says a 2c launch that keeps an earlier pick
  passes its flags once that comment was read as the latest.
- **The same step's "Pass no `--model`…" and "Before any default launch" bullets** no longer
  describe a launch with no setting selected, or a retry with none, as a normal path: a launch
  with no pilot flags happens only on the "Pilot setting" fallback.
- **Step 2b's plain-setup start** settles the pilot setting as the read-back of the Director's
  pilot comment, or, only on that fallback, the default-launch check. Its `resume` retry passes
  the latest pilot comment's flags, and none only when there is none or it reads `none`, which
  only that start's fallback leaves.
- **Step 2c.** When the latest pilot comment names a model and an effort, it is the pick for the
  launch: the Director selects and posts nothing. When there is none, or it reads `none`, the
  Director selects, posts and reads back as the "Pilot setting" bullet says, and launches on the
  default only on that bullet's fallback. Any other latest pilot comment stops the launch, as the
  launch bullet already said.
- **Step 3, the kickoff prompt.** The pilot line goes into every prompt except a launch on the
  default; its bracket reads `[left out only on a launch on the default]`. The line itself,
  `- Pilot setting (item 120): model <id>, effort <level>. Reason: <one line>.`, is unchanged, so
  `dv:manager-mode`'s "A pilot setting" still matches it.
- **Step 4, the reply.** For 2c it says whether the Director kept the latest comment's setting or
  selected one; for a selected setting it gives the table row; and it says the fallback is the
  only launch with no selection.
- **The opening of "Open a worktree on request"** says the command posts the pilot comments step
  2 asks for (its setting, and on the fallback, when one is needed, a `none` comment), not that it
  may post one.
- **`README.md`'s `dv:director-mode` entry** describes the required pick, the table and 2c's rule.
- **`README.md`, `plugin.json`, every skill's `metadata.version`, and the `VERSION` in
  `owner_start_check.py`, `head_request_check.py` and `head_wait.py`** read `0.83.0`.

Not changed: the name and format of the `Pilot setting (item 120)` comment and kickoff line
(ending item 120, or any rename, stays the Head of Skills' call); Orca's own default for new
chats; `dv:manager-mode` (its file changes only in its version line), whose "Expected setting"
still takes a kickoff pilot line as the expected setting.

Numbering: 0.83.0 is the next minor after 0.82.0, the highest dv version on main and released.
Minor because it changes how the Director launches every Manager.
