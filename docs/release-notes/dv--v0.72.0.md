# dv — v0.72.0

Minor release. Metered agent chats default to a saved handoff: on a metered lane, `dv:handoff`
gains a "Metered chats" section that hands a long-lived chat off to a fresh chat at a safe seam,
and `dv:pickup` gains the successor's side. A new shared script decides when to hand off,
whether the successor may start, and when custody passes; it never closes, stops or moves a
chat. Only `dv:handoff` and `dv:pickup` change; the other fourteen skills have no behaviour
changes, and their version moves to `0.72.0` only because the suite is released as one plugin
(with the `VERSION` in `head_wait.py`, `head_request_check.py` and `owner_start_check.py`).

Numbering: 0.72.0 follows 0.71.0, the highest dv version on main when this branch was cut.

Why: a long-lived metered chat pays for its whole context again on every turn; OpenCode Go bot
chats re-read about 130k cached tokens a turn. A handoff to a fresh chat cuts the per-turn
context. OpenCode Go is the first lane; its numbers are configuration. VIL-1367.

## Added

- **`plugins/dv/scripts/metered_chat_policy.py`** (stdlib; reads only its config, the default
  beside it or `--config`, and the files named on its command line: no chat store, credentials,
  network or Orca call; writes only `remind`'s `--record-out`). Its header is the full contract.
  - `remind --chat <record>`: `REMINDER: due` when the chat's assistant turns or context tokens
    reach the lane's threshold (count >= threshold), else `REMINDER: none`; a `HANDOFF:` line
    (`not needed`, `not yet`, `allowed now` at a safe seam before the thresholds, `at the next
    safe seam`, `now`); and, for the last three, a pickup record (written as a new file with
    `--record-out`; a file it created but couldn't finish writing is removed) carrying a random
    record id, the saved handoff's reference and the ack line the successor must quote.
  - `admit`: may a new chat start on this harness and provider? `yes`, `wait` (the predecessor
    is still active: launch after it goes idle; it keeps custody), `no` (the
    lane's active or idle limit would break, and a person decides which chat to settle or close,
    by hand; or the predecessor is settled, so a replayed handoff can't start a second
    successor) or `unknown` (an unreadable or malformed input, a state it doesn't know, a null
    provider on the lane, or a predecessor missing from the list). Anything but `yes` starts
    nothing and sends neither chat a message; what follows depends on the reason (`dv:handoff`
    below). Every result, `unknown` included, ends `CLOSES: nothing`.
  - `verify-pickup`: custody passes to the successor only when the record passes the schema
    check in the script's header (exactly its keys; the integer version 1; a real UTC time;
    each value's type and range; a saved handoff named) and a line of the successor's first
    reply is exactly `<ack> BY <successor id>`, the id being the reply's sender's, which the
    caller supplies; otherwise the predecessor keeps it. The check covers types, ranges and formats, not the values
    `remind` would compute.
- **`plugins/dv/scripts/metered_chat_policy.json`**: the lanes (version and every limit must be
  JSON integers, not `1.0` or `true`). One ships, the OpenCode Go pilot
  (harness `opencode`, provider `opencode-go`): one active work chat plus at most one idle,
  reminders at 100 assistant turns or 150,000 context tokens. Tune these, or add a lane for
  another harness or provider, here or with `--config`.
- **`dv:handoff`, "Metered chats"**: when to run `remind`; on a handoff the chat saves the
  handoff and its pickup record, hands both to whoever directs it (the launcher), and ends its
  turn. The launcher, never the chat itself, runs `admit` (so the successor starts only once the
  predecessor is idle), starts the successor (a fresh chat on a bot: `orca orchestration send
  --to "bot:<the bot's name>" --chat new --type handoff`) and runs `verify-pickup`; nothing
  closes a chat, and after a verified pickup the old chat holds no work and is listed as
  `settled` until a person closes it. Every `admit` result but `yes` sends neither chat a
  message, and custody stays where it is. A settled predecessor's `no` (`predecessor <id> is
  settled: its work already passed to a successor`), whatever else the line names, is a
  replayed handoff: nothing more is done, and it is reported. An `unknown` means bad input or
  config: correct what its line names and rerun admission (a missing predecessor a person
  closed counts as settled, so as a replayed handoff). A capacity `no` (`<n> active chats after the launch, max_active <m>`, or the
  idle limit) or a `wait` (`predecessor <id> is active`) keeps the handoff pending until the lane
  has room or the predecessor is idle. The start command names no chat id (`orca orchestration
  send --help` and `orca agent-context` show none; a `--chat new --json` run returned only
  `messageId` and `next`, neither naming the chat), so the successor's id is the sender of the
  first reply, from a chat other than the predecessor or the launcher, that carries the record's
  ack. With no such reply the handoff stays pending: no `RESUME`, no second successor. One
  successor per record: after a failed pickup the record is spent. After a failed pickup the launcher sends the successor `STAND DOWN
  <record_id>` first, and the predecessor `RESUME <record_id>` only after the successor's `STOOD
  DOWN <record_id>` reply from that same chat id. Targeted source reads are the other pilot
  default. The section says what is enforced and what is advisory.
- **`dv:pickup`, "Metered chats"**: a successor with a pickup record puts the ack line with its
  own id in its first reply, starts the work only when the launcher's `CUSTODY: successor` line
  arrives, and on `STAND DOWN <record_id>` does nothing with the work and replies `STOOD DOWN
  <record_id>`.
- Tests: `tooling/evals/test_metered_chat_policy.py` (stdlib, made-up pilot fixtures inside the
  test), run by `validate` with the other `tooling/evals/test_*.py`.

## Known limit

Enforcement is advisory outside the script. The counts and the chat list are the caller's word,
nothing makes a chat run `remind` or stop after its hand-over, and nothing stops a launch that
skips `admit`. `orca agent list
--json` shows each chat's harness and a state, but not its provider or whether a finished chat
still holds work. Orca 1.4.277 documents a plugin hook that can refuse a launch
(`agent.launch.before`), for an agent CLI started in a terminal, with no provider in its event;
whether a chat or a bot's new chat fires it was not checked, and a trusted plugin needs David's
approval to install, so this release does not use it. The trial readout (fewer repeated cache
reads per completed comparable task) comes after release.
