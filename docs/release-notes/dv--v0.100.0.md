# dv — v0.100.0

Minor release. A new offline checker, `head_decision_check.py`, checks an answer mailed to a
session against the Head's own transcript record and against the question body whose hash the
Head's answer names, and accepts it once. It is built and tested on synthetic inputs only, with
live authority off: no skill calls it, and a Head's mailed answer stays advisory until a later
ticket turns it on.

Why: a session can't tell a Head's answer from a forged or quoted one, because the sender field of
a message is set by the caller. `head_request_check.py` already solves this for a worktree-start
request by reading the Head chat's own Codex transcript. This applies the same record to a
decision (VIL-1193, criterion (d)): the answer counts only when that transcript holds exactly one
completed reply of the form's shape to the question's message, and its own output returned the
answer's message id. A question the Head answered more than once fails for every one of its
answers. It is a check on a safety boundary (who may settle a question), so it is a minor release.

## Added

- **`plugins/dv/skills/director-mode/scripts/head_decision_check.py`.**
  `python3 -I plugins/dv/skills/director-mode/scripts/head_decision_check.py --question
  VIL-N/<asker chat>/Qk --question-file <record> --message <answer msg id> [--check-only]`, run in
  the asking session. The question file is the asker's own copy of the question it sent: its
  message id and the exact body text. The options and their scopes are read from that body only,
  in one strict format the script documents (a `Question, VIL-N, Qk` line, a `Key:` line, then
  `<n>. <label> | scope: <scope>` lines), and the script computes sha256 of the body's UTF-8
  bytes. The check reads, in order and stopping at the first that fails: the repository's `Head:`
  registration; the answer in the asker's own mailbox; the answer line, which must be exactly
  `Decision VIL-N/<asker chat>/Qk: option <n> "<label>"; question sha256 <hash>` with the body's
  hash and an option that exists in the body with exactly that label (so an answer can't edit an
  option or widen a scope, and a record edited after the Head answered no longer matches the
  hash the Head's answer names); the sender chat as one of the Head's chats on this host; and
  that chat's Codex transcript. The head, mail, chat and record-locating checks are
  `head_request_check.py`'s own functions, imported unchanged. It then creates
  `<git-common-dir>/head-decisions/<VIL-N>--<asker chat>--Qk.json` only if absent: the claim is
  written in full to a temp file and linked into place, so a failed write leaves no claim. The
  first accepted answer is `VERIFIED`, a later check of that question is `REPLAYED` and settles
  nothing (a question the Head answered more than once is `NOT VERIFIED` instead). Outcomes and
  exit codes follow `head_request_check.py` (0 `VERIFIED` or `CHECK ONLY`, 1 `NOT VERIFIED` or
  `UNREADABLE`, 2 `REFUSED`, 3 `REPLAYED`).
- **`tooling/evals/test_head_decision_check.py`.** A fake `orca` and synthetic transcripts. A
  genuine answer is `VERIFIED` once and `REPLAYED` after; each of a forged sender field, a quoted
  answer, a send in place of a reply, a reply from another chat, a reply to another question, an
  edited option, a widened scope, a record whose scope was edited, a question hash mismatch, a
  non-Codex chat, a Head on another host and a question answered more than once fails; a body in
  another format is `REFUSED`; a claim write that fails leaves no claim. Every claim file goes
  into a temporary repository.

## Changed

- **Version places.** `head_decision_check.py` carries a `VERSION` constant like the other
  director-mode scripts, so `tooling/release_plugins.py` (`DIRECTOR_SCRIPTS`), the merge
  compatibility builder's version-field list, `AGENTS.md`'s list of version places and the release
  tool's tests now name it, so the next release writes its version there too.

## Limits

- Same-account limit, as for `head_request_check.py`: the transcript is a file in the same account
  as other sessions, so a process that writes into the Head's own transcript could forge a record.
  The check stops a forged sender field or a quoted answer, not that.
- The question body is the asker's own copy. A process in the same account could edit it, but an
  edit changes its hash, which then fails against the hash in the Head's answer. The check does
  not compare the body with any record of what was sent.
- Nothing settles a question yet: no `SKILL.md` calls the script or treats `VERIFIED` as a
  decision. Turning it on, and checking it against a real Head chat, belong to a later ticket. The
  reply's command line and output shapes the check reads are modelled on the send's and have not
  been read from a real chat.

Numbering: 0.100.0 is the next minor after 0.99.0, the higher of main's plugin.json version and the highest dv release or tag.
