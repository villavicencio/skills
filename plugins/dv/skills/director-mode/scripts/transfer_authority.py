#!/usr/bin/env python3
"""The authority check for an exceptional transfer of a ready PR's merge custody
(dv:director-mode, "An exceptional transfer of merge custody").

Transfers are on for the isolated fixture alone (FIXTURE_REPOS below, today
`villavicencio/vil1563-transfer-fixture`) and off for every other repository: a request for any
other is refused before anything is read. On the fixture a request is allowed only when it
carries David's own approval of that exact transfer: his answer on an Orca bot's item, checked
the way owner_start_check.py checks an owner-approved start, claimed here once, and still
applicable on GitHub. No Head receipt (a VERIFIED result of head_decision_check.py), relayed
claim or quoted text authorizes a transfer.

    python3 -I transfer_authority.py --request <file>        (`-` reads the request from stdin)

Run it from a checkout of the PR's repository (the PR's Manager's worktree), on the host where
the bot asked, with a tool timeout of 10 minutes. The request is one JSON object of identifiers
only, with exactly these fields:

    {"schema": 1,
     "old_key": "<owner>/<repo>#<N>@<the reviewed head: 40 lowercase hex>",
     "new_merger": "orca_session_id:<the new Merger's session ID: a lowercase UUID>",
     "approval": {"item": <the Orca item number>, "answer": "<David's answer's event id>"}}

It names no new head: the check runs at step 1, before step 2 makes the custody commit, and
steps 3 and 4 bind the new head. Every value the decision rests on comes from Orca's and GitHub's
own records, and every identifier the request gives must match David's approval exactly.

Every orca call runs `"${ORCA_CLI_COMMAND:-orca}"` (the one executable ORCA_CLI_COMMAND names, or
`orca` from PATH when it is unset or empty) and the gh call runs `"${GH_CLI_COMMAND:-gh}"` the
same way. It sends nothing and changes nothing in Orca or on GitHub; its one write is the claim
file. It reads, in this order, and refuses at the first check that fails:

  1. request   the file (at most 64 KiB) is one JSON object with exactly the fields above (no
               duplicate key, no NaN): schema 1; old_key a PR key; new_merger an
               `orca_session_id:` address; approval exactly {item, answer}, item a number from
               1 to 999999999 and answer an event id. Any other field (a Head receipt, a
               `head_decision`, an approval's text, an `Approved by:` claim) is refused.
  2. fixture   the old key's repository is in FIXTURE_REPOS, compared exactly, case included
               (GitHub ignores case in names; this check does not, so the fixture written in
               another case, a fork owner, a suffix or a trailing character are refused). No
               read is made for any other repository.
  3. repo      git: this checkout's top level, its common dir, and `origin`, which must be the
               old key's repository exactly (so the claim lands in a clone of that repository).
  4. replayed  no claim file for this item and answer exists yet (see 12).
  5. item      `orca bot item show <item> --json` and its further pages, read and checked as
               owner_start_check.py reads them (one item, rising event ids, ending at its
               lastEventId; at most 100 pages).
  6. bot       `orca bot list --json` lists the item's bot on this host by its id and name.
  7. answer    the event is a comment whose actor is exactly {kind: owner, device: <id>} (a bot's
               event, a bot's comment that quotes or relays an approval, and David's plain
               comment all fail) and whose data answer an ask, with no field the check doesn't
               read.
  8. ask       the event it answers is an earlier comment on the same item by the item's own bot,
               an ask of context and questions.
  9. form      the ask has one question, exactly
                   prompt   Transfer merge custody of <the old key> to a new Merger?
                   options  Transfer to orca_session_id:<the new Merger's session ID>
                            Do not transfer
               in that order, with no detail on either option and no `multi`, where <the old
               key> is the request's old_key and the session ID the request's new_merger,
               character for character. An ask for another repository, PR, head or Merger, or
               in other words, authorizes nothing.
 10. choice    the answer's text is the transfer option exactly (the decline, and David's own
               words, a reply that only starts with the option included, fail).
     answer    no other owner event on the item answers the same ask (two answers are
               ambiguous), and no later owner event on the item answers another ask whose
               question names this same old key (`Transfer merge custody of <the old key> ...`,
               for any Merger, whatever he chose): David's newest answer about the transfer is
               the one that counts, so a later decline or a later answer for another Merger
               takes this approval back. A change of mind goes on a new ask: a second answer to
               the same ask is ambiguous, whatever its order.
 11. pr        `gh pr view <N> --repo <owner>/<repo> --json number,state,headRefOid`, read just
               before allowing: the PR is <N> (else `pr`), `OPEN`, with headRefOid exactly the
               old key's head (else `stale`: MERGED, CLOSED or a moved head).
 12. claim     a new file `<git-common-dir>/transfer-claims/item-<item>--<event id>.json`,
               created only if absent (exclusive create, never through a symlink, in a folder
               that is a real directory), so an answer is claimed at most once across the
               checkouts (the clone and its worktrees) that share this common dir, for this
               transfer or any other.

Outcomes, on the first line of stdout:
  exit 0  `ALLOWED: <the old key> to orca_session_id:<id>: owner approval <item>/<event id>,
          claimed`, then lines naming the evidence. Its `decision:` line,
          `decision: owner approval <item>/<event id> on <host> (bot <bot name>)`, is what the
          transfer's `Custody transfer started` reply and record carry as `Decision:`.
  exit 5  `REFUSED: <check>: <why>`: every refusal, an unreadable, malformed or replayed request,
          any request for another repository, a stale approval, and a read that fails, gives no
          JSON or times out. <check> names the step: `request`, `fixture`, `repo` (origin is
          not the key's repository), `replayed`, `form`, `choice`, `answer` (a later answer
          about the same transfer), `pr`, `stale`, `claim`, or `setup` when owner_start_check.py
          is missing. What owner_start_check.py's code reports comes as `unreadable <check>` or
          `not verified <check>`: its git reads (`repo`), the item, the bot, the answer and the
          ask, two answers to one ask (`answer`), and any call that doesn't fit the budget (the
          step it was for, `pr` included). A crash prints
          `REFUSED: unexpected error (<its type>)` and exits 5 too.
  exit 2  a bad argument (argparse's usage text, on stderr, `-h` included); also a refusal.
Anything but exit 0 is a refusal, and a refusal moves nothing.

Every git, orca and gh call starts only while its 60 s fit in the run's 540 s, so a run ends with
its first line inside a 10-minute tool timeout; a call that doesn't fit is refused.

Limits: the check reads Orca's record, so it trusts Orca's `owner` actor to mean an answer made in
David's app; a process in the same account that writes Orca's own store could forge one, and so
could whoever controls the executables ORCA_CLI_COMMAND, GH_CLI_COMMAND or PATH name. It stops a
forged or relayed claim, a quote, a bot's own words and a Head receipt, not that. Item numbers
are per computer: the item, its bot and the claim are read on this host only, so run it where
the bot asked. The claim lives in this clone's common dir: another clone of the fixture has its
own claims, and there a second use of the answer for the same exact transfer is stopped only by
GitHub once the custody commit has moved the head (the old key then reads stale). It doesn't read
the ask's context or any plain comment, so a plain comment that takes an approval back is not seen
(a second answer to the ask, and a later answer to another ask for the same old key, are); nor is
an answer on another item. An approval has no expiry until it is claimed, but it names an
exact head, so any push to the PR makes it stale. The GitHub read is one moment: steps 2 and 3 of
the procedure and the merge's `--match-head-commit` bind what happens after it. It authorizes
only the move of custody: the new Merger still merges only after a fresh MergeWren pass and CI at
the new head, and this check does not verify a transfer's record later.

Stdlib only, Python 3.9+. It loads owner_start_check.py from its own directory (`-I` leaves that
off sys.path), so the two must ship side by side.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import time
from typing import NamedTuple

EXIT_ALLOWED, EXIT_USAGE, EXIT_REFUSED = 0, 2, 5

# The one place transfers are turned on: the isolated fixture, compared exactly. Adding a
# repository here is its own ticket and needs David's own separate approval.
FIXTURE_REPOS = ("villavicencio/vil1563-transfer-fixture",)

GH = "gh"                  # used when GH_CLI_COMMAND is unset or empty
REQUEST_MAX_BYTES = 64 * 1024
REQUEST_KEYS = frozenset(("schema", "old_key", "new_merger", "approval"))
APPROVAL_KEYS = frozenset(("item", "answer"))
ITEM_MAX = 999_999_999
CLAIM_DIR = "transfer-claims"

RE_SLUG = r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}"
RE_KEY = re.compile(r"(?P<repo>" + RE_SLUG + r"/" + RE_SLUG + r")#(?P<pr>[1-9][0-9]{0,6})"
                    r"@(?P<head>[0-9a-f]{40})")
RE_MERGER = re.compile(r"orca_session_id:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}"
                       r"-[0-9a-f]{12}")
RE_EVENT = re.compile(r"e[0-9]{1,12}")
RE_PROMPT = re.compile(r"Transfer merge custody of (?P<key>.+) to a new Merger\?")
RE_OPTION = re.compile(r"Transfer to (?P<merger>.+)")
DECLINE_OPTION = "Do not transfer"


def ask_prompt(old_key: str) -> str:
    return f"Transfer merge custody of {old_key} to a new Merger?"


def transfer_option(new_merger: str) -> str:
    return f"Transfer to {new_merger}"


def decision_line(item, answer, host, bot) -> str:
    return f"owner approval {item}/{answer} on {host} (bot {bot})"


class Decision(NamedTuple):
    allowed: bool
    reason: str
    lines: tuple = ()


class Refuse(Exception):
    def __init__(self, check: str, why: str) -> None:
        super().__init__(why)
        self.check, self.why = check, why


_OSC = None


def shared():
    """owner_start_check.py from this script's own directory, loaded once."""
    global _OSC
    if _OSC is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "owner_start_check.py")
        spec = importlib.util.spec_from_file_location("owner_start_check", path)
        if spec is None or spec.loader is None or not os.path.isfile(path):
            raise Refuse("setup", "owner_start_check.py is not next to this script")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _OSC = mod
    return _OSC


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


# ------------------------------------------------------------------------------ 1. 2. request


def check_request(req) -> dict:
    if not isinstance(req, dict):
        raise Refuse("request", "not one readable JSON object of identifiers")
    extra, missing = sorted(set(req) - REQUEST_KEYS), sorted(REQUEST_KEYS - set(req))
    if extra:
        raise Refuse("request", "fields a request never has: " + json.dumps(extra)[:200]
                     + " (a Head receipt, an approval's text or any other claim authorizes "
                     "nothing; the request names identifiers only)")
    if missing:
        raise Refuse("request", "missing " + ", ".join(missing))
    if not is_int(req["schema"]) or req["schema"] != 1:
        raise Refuse("request", "schema is not 1")
    key, merger, appr = req["old_key"], req["new_merger"], req["approval"]
    m = RE_KEY.fullmatch(key) if isinstance(key, str) else None
    if m is None:
        raise Refuse("request", "old_key is not <owner>/<repo>#<N>@<40 lowercase hex>")
    if not isinstance(merger, str) or not RE_MERGER.fullmatch(merger):
        raise Refuse("request", "new_merger is not orca_session_id:<a lowercase session ID>")
    if not isinstance(appr, dict) or set(appr) != APPROVAL_KEYS:
        raise Refuse("request", "approval is not exactly {item, answer}")
    item, answer = appr["item"], appr["answer"]
    if not is_int(item) or not 1 <= item <= ITEM_MAX:
        raise Refuse("request", "approval.item is not an Orca item number")
    if not isinstance(answer, str) or not RE_EVENT.fullmatch(answer):
        raise Refuse("request", "approval.answer is not an Orca event id, such as e2399")
    return {"key": key, "repo": m.group("repo"), "pr": int(m.group("pr")),
            "head": m.group("head"), "merger": merger, "item": item, "answer": answer}


def check_fixture(repo: str) -> None:
    if repo not in FIXTURE_REPOS:
        raise Refuse("fixture", f"{repo} is not the isolated fixture; transfers are off for "
                     "every other repository, so no request for it is authorized and nothing "
                     "moves")


# ------------------------------------------------------------------------------ 9. 10. form


def check_form(ask_event: dict, key: str, merger: str) -> None:
    qs = ask_event["data"]["ask"]["questions"]
    if len(qs) != 1 or not isinstance(qs[0], dict):
        raise Refuse("form", f"the ask has {len(qs)} questions, not one")
    q = qs[0]
    if not set(q) <= shared().QUESTION_KEYS or q.get("multi") not in (None, False):
        raise Refuse("form", "the question takes several options, or has fields this check "
                     "doesn't read")
    prompt = q.get("prompt")
    if prompt != ask_prompt(key):
        m = RE_PROMPT.fullmatch(prompt) if isinstance(prompt, str) else None
        raise Refuse("form", f"the approval is for {m.group('key')}, not this request's {key}"
                     if m else f"the question is not exactly `{ask_prompt(key)}`")
    want = [transfer_option(merger), DECLINE_OPTION]
    opts = q.get("options")
    if not isinstance(opts, list) or len(opts) != 2 \
            or not all(isinstance(o, dict) and set(o) <= {"label", "detail"}
                       and o.get("detail") in (None, "") for o in opts) \
            or [o.get("label") for o in opts] != want:
        first = opts[0].get("label") if isinstance(opts, list) and opts \
            and isinstance(opts[0], dict) else None
        m = RE_OPTION.fullmatch(first) if isinstance(first, str) else None
        raise Refuse("form", f"the approval names the new Merger {m.group('merger')}, not this "
                     f"request's {merger}" if m and m.group("merger") != merger else
                     f"the options are not `{want[0]}` and `{want[1]}`, in that order, with no "
                     "detail")
    rec = q.get("recommended")
    if rec is not None and not (is_int(rec) and 0 <= rec < 2):
        raise Refuse("form", f"the question recommends option {rec!r}")


def asks_about(event, key: str) -> bool:
    """Whether `event` is an ask with a question in the transfer form for this old key."""
    data = event.get("data") if isinstance(event, dict) else None
    ask = data.get("ask") if isinstance(data, dict) else None
    qs = ask.get("questions") if isinstance(ask, dict) else None
    for q in qs if isinstance(qs, list) else ():
        prompt = q.get("prompt") if isinstance(q, dict) else None
        m = RE_PROMPT.fullmatch(prompt) if isinstance(prompt, str) else None
        if m and m.group("key") == key:
            return True
    return False


def check_newest(events: list, ai: int, key: str) -> None:
    """No later owner answer on the item answers an ask for the same old key."""
    asks = {e.get("id"): e for e in events if isinstance(e, dict)}
    for e in events[ai + 1:]:
        actor, data = e.get("actor"), e.get("data")
        target = data.get("answers") if isinstance(data, dict) else None
        if isinstance(actor, dict) and actor.get("kind") == "owner" and isinstance(target, str) \
                and asks_about(asks.get(target), key):
            raise Refuse("answer", f"David answered again about {key} later ({e.get('id')}), "
                         "and his newest answer is the one that counts")


def check_choice(ans: dict, merger: str) -> None:
    text = ans["data"]["text"]
    if text != transfer_option(merger):
        what = f"the decline, `{DECLINE_OPTION}`" if text == DECLINE_OPTION else \
            "other words than the transfer option"
        raise Refuse("choice", f"the answer is {what}, not exactly `{transfer_option(merger)}`")


# ------------------------------------------------------------------------------ 11. pr


def gh_exe() -> str:
    return os.environ.get("GH_CLI_COMMAND") or GH


def check_pr(repo: str, pr: int, head: str) -> None:
    osc = shared()
    name = f"gh pr view {pr}"
    osc.fits("pr", name, osc.CALL_TIMEOUT_S)
    exe = gh_exe()
    try:
        code, out = osc.run([exe, "pr", "view", str(pr), "--repo", repo,
                             "--json", "number,state,headRefOid"])
    except FileNotFoundError:
        raise Refuse("pr", f"the gh CLI {exe!r} was not found")
    except subprocess.TimeoutExpired:
        raise Refuse("pr", f"{name} gave no answer in {osc.CALL_TIMEOUT_S} s")
    except OSError as e:
        raise Refuse("pr", f"{name} could not start: {e}")
    if code != 0:
        raise Refuse("pr", f"{name} exited {code}")
    try:
        data = json.loads(out)
    except (ValueError, RecursionError):
        raise Refuse("pr", f"{name} gave no JSON")
    if not isinstance(data, dict) or not is_int(data.get("number")) or data["number"] != pr:
        raise Refuse("pr", f"{name} answered for another PR or gave no PR")
    state, at = data.get("state"), data.get("headRefOid")
    if state != "OPEN" or at != head:
        state = state if isinstance(state, str) and re.fullmatch(r"[A-Z_]{1,20}", state) \
            else "an unreadable state"
        at = at if isinstance(at, str) and re.fullmatch(r"[0-9a-f]{40}", at) \
            else "an unreadable head"
        raise Refuse("stale", f"the PR reads {state} at {at}, not OPEN at the old key's head "
                     f"{head}")


# ------------------------------------------------------------------------------ 12. claim


def claim(folder: str, name: str, rec: dict) -> str:
    path = os.path.join(folder, name)
    try:
        try:
            os.mkdir(folder, 0o700)
        except FileExistsError:
            pass
        dfd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600,
                         dir_fd=dfd)
        finally:
            os.close(dfd)
    except FileExistsError:
        raise Refuse("replayed", f"approval {rec['approval']} was claimed before (or its claim "
                     f"path is taken); claim file {path}")
    except OSError as e:
        raise Refuse("claim", f"{path} can't be created in a real directory: {e}")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, indent=1) + "\n")
    except OSError as e:
        raise Refuse("claim", f"{path} was created but not written ({e}); the approval stays "
                     "claimed")
    return path


# ------------------------------------------------------------------------------ decide


def _decide(request) -> Decision:
    r = check_request(request)
    check_fixture(r["repo"])
    osc = shared()
    osc.START = time.monotonic()  # one budget for every git, orca and gh call of this run
    osc.git(["rev-parse", "--show-toplevel"])
    common = osc.git(["rev-parse", "--path-format=absolute", "--git-common-dir"])
    origin = osc.canonical_repo(osc.git(["remote", "get-url", "origin"]))
    if origin != r["repo"]:
        raise Refuse("repo", f"this checkout's origin is {origin or 'not a GitHub repository'}, "
                     f"not {r['repo']}; run the check from a checkout of the PR's repository")
    approval = f"{r['item']}/{r['answer']}"
    folder = os.path.join(common, CLAIM_DIR)
    name = f"item-{r['item']}--{r['answer']}.json"
    if os.path.lexists(os.path.join(folder, name)):
        raise Refuse("replayed", f"approval {approval} was claimed before; claim file "
                     f"{os.path.join(folder, name)}")
    item, events = osc.read_item(str(r["item"]))
    bot = osc.check_bot(item)
    ai, ans = osc.check_answer(events, r["answer"])
    _, ask = osc.check_ask(events, item, ai, ans)
    check_form(ask, r["key"], r["merger"])
    check_choice(ans, r["merger"])
    osc.check_only_answer(events, ans)
    check_newest(events, ai, r["key"])
    check_pr(r["repo"], r["pr"], r["head"])
    host = socket.gethostname()
    own = os.environ.get("ORCA_AGENT_SESSION_ID", "").strip().lower()
    rec = {"schema": 1, "approval": approval, "oldKey": r["key"], "newMerger": r["merger"],
           "repo": r["repo"], "pr": r["pr"], "head": r["head"], "item": r["item"],
           "itemUid": item.get("uid"), "answer": r["answer"], "ask": ask["id"],
           "bot": {"id": item["owner"]["botId"], "name": bot},
           "device": ans["actor"]["device"], "answeredAt": osc.iso(ans["at"]), "host": host,
           "manager": f"orca_session_id:{own}" if osc.RE_UUID.fullmatch(own) else None,
           "claimedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    where = claim(folder, name, rec)
    return Decision(True, f"{r['key']} to {r['merger']}: owner approval {approval}, claimed", (
        f"decision: {decision_line(r['item'], r['answer'], host, bot)}",
        f"repo: {r['repo']} (origin)",
        f"item: {r['item']} ({item.get('uid')}), bot {bot}, {len(events)} events read",
        f"answer: {r['answer']} by the owner (device {ans['actor']['device']}) at "
        f"{osc.iso(ans['at'])}: {json.dumps(transfer_option(r['merger']))}",
        f"ask: {ask['id']} by {bot} (chat {ask['actor']['chatId']}) at {osc.iso(ask['at'])}",
        f"pr: {r['repo']}#{r['pr']} OPEN at {r['head']}",
        f"claim: {where}"))


def decide(request) -> Decision:
    """Allow only David's own verified, unclaimed, still-applicable approval of this exact
    transfer on the fixture; refuse everything else, a failed read and a crash included."""
    try:
        return _decide(request)
    except Refuse as e:
        return Decision(False, f"{e.check}: {e.why}")
    except Exception as e:  # noqa: BLE001 - every failure is a refusal
        if _OSC is not None and isinstance(e, _OSC.Stop):
            return Decision(False, f"{e.word.lower()} {e.detail}")
        return Decision(False, f"unexpected error ({type(e).__name__})")


# ------------------------------------------------------------------------------ main


def _no_duplicates(pairs):
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate key")
    return dict(pairs)


def _no_constant(name):
    raise ValueError(f"{name} is not JSON")


def read_request(where: str):
    """The parsed request, or None when it can't be read as one JSON object of at most
    REQUEST_MAX_BYTES with no duplicate key."""
    try:
        if where == "-":
            raw = sys.stdin.buffer.read(REQUEST_MAX_BYTES + 1)
        else:
            with open(where, "rb") as fh:
                raw = fh.read(REQUEST_MAX_BYTES + 1)
        if len(raw) > REQUEST_MAX_BYTES:
            return None
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates,
                          parse_constant=_no_constant)
    except Exception:  # noqa: BLE001 - unreadable or malformed: refused by decide
        return None


# every line boundary str.splitlines knows: \n \v \f \r, 0x1c-0x1e, NEL, U+2028, U+2029
LINE_BREAKS = frozenset(map(chr, (10, 11, 12, 13, 28, 29, 30, 133, 8232, 8233)))


def one_line(text: str) -> str:
    """Text from a record or a request never starts a line of its own: each line boundary in it
    is printed as `\\n`."""
    return "".join("\\n" if c in LINE_BREAKS else c for c in text)


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(prog="transfer_authority.py",
                                 description=__doc__.split("\n\n")[0], add_help=False)
    ap.add_argument("--request", required=True, help="a JSON file, or - for stdin")
    args = ap.parse_args(argv)
    d = decide(read_request(args.request))
    for line in (("ALLOWED: " if d.allowed else "REFUSED: ") + d.reason, *d.lines):
        print(one_line(line))
    sys.stdout.flush()
    return EXIT_ALLOWED if d.allowed else EXIT_REFUSED


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except SystemExit:
        raise
    except Exception as e:  # a crash is a refusal, never a pass
        print(f"REFUSED: unexpected error ({type(e).__name__})")
        sys.exit(EXIT_REFUSED)
