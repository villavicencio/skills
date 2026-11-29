# dv — v0.68.0

Minor release. `dv:manager-mode` now collects a retro from every engineer it hires and carries the
lessons on, and its briefs for cross-runtime Orca work name every party's account, runtime and
ids. Only `dv:manager-mode` changes. The other fifteen skills have no behaviour changes; their
version moves to `0.68.0` only because the suite is released as one plugin (and the `VERSION` in
`head_wait.py` and `head_request_check.py` with it).

Numbering: 0.68.0 follows 0.67.2 (skills PR 153), the highest dv version on main when this branch
was cut.

Why: an engineer's lessons reached only its Manager and died with the session. The VIL-1316
engineer spent about 249k tokens, about 47k of them wasted, mostly because its brief named no
party's account or runtime. VIL-1317.

## Changed

- **`dv:manager-mode`, "How to write a brief", "Report format".** Every brief asks for a retro in
  the report: blockers, each with what would have removed it; where its tokens and time went and
  which reads were waste; the expensive workarounds it built; what was wrong or missing in the
  brief; and up to five lessons, each with where it belongs.
- **`dv:manager-mode`, "Running the team", new bullet "Collect a retro from every engineer you
  hire".** An engineer that finished without a retro is asked for it by message. The Manager acts
  on each lesson in the same turn: the next brief, this skill (through "Maintaining this text"),
  the repo's docs, or a spin-off ticket under "Decisions and escalation", "Spin-offs" (a spin-off
  of the session's own ticket; any other lesson that needs work is a question, asked as "Questions
  go to the Director first" says). It then
  sends the Director an ordinary highlight, "Highlight, VIL-N: retro", with the lessons it acted
  on and where each went, "no reply needed", and, when it sends it, records the `msg_id` its
  send returned as its hop's receipt (delivery, not reading). With no verified Director it goes as
  "Highlights" says for any highlight (held while the probe waits or no Director is verified, then
  sent in one message); under Codex nothing is sent or held, and a Director that is never verified
  never gets it, so in either case the lessons go in the Manager's written state, for the closeout
  note, and in its report. Only the Manager's hop is a rule here: the Director-to-Head and Head-to-CEO hops, their
  receipts and the live relay check belong to VIL-1319, and `dv:director-mode` is unchanged.
- **`dv:manager-mode`, "How to write a brief", new bullet "Cross-runtime Orca work".** For work
  across more than one Orca runtime, account or paired host, the brief's first step has the
  engineer run `id`, `orca status --json` and `orca environment list --json`, which show the
  engineer's own account, runtime and saved environments only. The brief names every party's
  account, runtime, saved environment and live ids; the Manager takes the other parties' facts
  from the sources that show them (ListAgents, `orca bot chats`, `orca orchestration check
  --json`, the `Head:` line when there is one) and marks what it has not checked unverified; the engineer checks
  what it can from its own side and reports what it could not.
- **`dv:manager-mode`, "Highlights".** The retro is added to the moments as one plain bullet: it is
  an ordinary highlight, one or two lines, no reply needed.
- **`dv:manager-mode`, "Maintaining this text":** last reviewed 2026-11-29.
- **README** and **plugin.json:** the version.

## Unchanged

- `dv:director-mode` and every other skill's text.
- The tier and effort tables.
- The other Report format items. A separate slot for gaps noticed and not fixed is VIL-1296.

## Known limits

- Only the Manager's own send has a receipt. Whether the Director passes the retro on, and the
  later hops and their receipts, are VIL-1319's.
- A paired Orca message's sender label proves nothing, and the three local commands cannot
  establish another party's account, runtime or live ids; those come from the sources named
  above, and what the Manager has not checked is marked unverified in the brief.

## Checked

- `grep -n -i "retro" plugins/dv/skills/manager-mode/SKILL.md` prints the Report format item,
  the "Collect a retro" bullet with its highlight rule, and the new Highlights moment.
- `orca environment list --json` exists on hal's Orca (it lists the saved environment
  `hal-director`), and `orca agent-context --json` lists the `environment` commands.
- `agentskills validate`, the placeholder check, the version-parity checks and the release dry-run
  pass locally.
