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
  the repo's docs, or a spin-off ticket under "Decisions and escalation", "Spin-offs". It then
  sends the Director one message, "Retro, VIL-N:", that is not a highlight (highlights ask for no
  reply). It asks for a one-line reply: the id of the message the Director sent on to the Head, or
  "no Head". The Manager records its own send's `msg_id` (delivery, not reading) and the
  Director's forward id; the Head-to-CEO hop is the Head's and is not chased. With a Head and no
  Director that can be verified, the retro goes straight to the Head (`orca orchestration send`
  with `--body-file`) and its message id is the receipt; with neither, the lessons go in the
  Manager's report. With no reply, the Manager asks once more; a hop still open then goes in the
  report and in the closeout note's `NOTICED, NOT FILED` items, and blocks nothing. `dv:director-mode` is
  unchanged here: its side (relaying the retro and replying) is VIL-1319, so until that ships the
  Director may not reply.
- **`dv:manager-mode`, "How to write a brief", new bullet "Cross-runtime Orca work".** For work
  across more than one Orca runtime, account or paired host, the brief's first step has the
  engineer run `id`, `orca status --json` and `orca environment list --json`, which show the
  engineer's own account, runtime and saved environments only. The brief names every party's
  account, runtime, saved environment and live ids; the Manager takes the other parties' facts
  from the sources that show them (ListAgents, `orca bot chats`, `orca orchestration check
  --json`, the `Head:` line) and marks what it has not checked unverified; the engineer checks
  what it can from its own side and reports what it could not.
- **`dv:manager-mode`, "Maintaining this text":** last reviewed 2026-11-29.
- **README** and **plugin.json:** the version.

## Unchanged

- `dv:director-mode` and every other skill's text.
- The tier and effort tables.
- `dv:manager-mode`, "Highlights": unchanged from 0.67.2.
- The other Report format items. A separate slot for gaps noticed and not fixed is VIL-1296.

## Known limits

- The hop receipts rely on the Director answering with the id of what it sent on. Until
  VIL-1319 gives `dv:director-mode` its side, the Manager can only ask, and records an open hop
  as open.
- A paired Orca message's sender label proves nothing, and the three local commands cannot
  establish another party's account, runtime or live ids; those come from the sources named
  above, and what the Manager has not checked is marked unverified in the brief.

## Checked

- `grep -n -i "retro" plugins/dv/skills/manager-mode/SKILL.md` prints the Report format item,
  the "Collect a retro" bullet and its Retro message rule; "Highlights" is byte for byte as on
  0.67.2.
- `orca environment list --json` exists on hal's Orca (it lists the saved environment
  `hal-director`), and `orca agent-context --json` lists the `environment` commands.
- `agentskills validate`, the placeholder check, the version-parity checks and the release dry-run
  pass locally.
