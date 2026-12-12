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
    python3 -I transfer_authority.py --check-record <file>   (the new Merger's record check)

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
`orca` from PATH when it is unset or empty) and every gh call runs `"${GH_CLI_COMMAND:-gh}"` the
same way. It sends nothing and changes nothing in Orca or on GitHub; its one write is the claim
file. It reads, in this order, and refuses at the first check that fails:

  1. request     the file (at most 64 KiB) is one JSON object with exactly the fields above (no
                 duplicate key, no NaN): schema 1; old_key a PR key; new_merger an
                 `orca_session_id:` address; approval exactly {item, answer}, item a number from
                 1 to 999999999 and answer an event id. Any other field (a Head receipt, a
                 `head_decision`, an approval's text, an `Approved by:` claim) is refused.
  2. fixture     the old key's repository is in FIXTURE_REPOS, compared exactly, case included
                 (GitHub ignores case in names; this check does not, so the fixture written in
                 another case, a fork owner, a suffix or a trailing character are refused). No
                 read is made for any other repository.
  3. environment this host's own Orca only: ORCA_PAIRING_CODE or ORCA_REMOTE_PAIRING set, or
                 ORCA_ENVIRONMENT anything but unset, empty or `local`, is refused before any
                 call; then every call of the run (its own and owner_start_check.py's, which
                 inherit this process's environment) runs with all three unset, which the Orca
                 CLI takes as this host's own Orca (it reads ORCA_ENVIRONMENT=local as a saved
                 server named `local`, and fails), and gh with no GH_HOST, so it reads
                 github.com.
  4. repo        git: this checkout's top level and `origin`, which must be the old key's
                 repository exactly (the check runs from a checkout of the PR's repository).
  5. runtime     `orca status --environment local --json` gives this host's Orca runtime id
                 (its `_meta.runtimeId`), recorded in the claim and the decision line.
  6. replayed    no claim file for this item and answer exists yet (see 14).
  7. item        `orca bot item show <item> --json` and its further pages, read and checked as
                 owner_start_check.py reads them (one item, rising event ids, ending at its
                 lastEventId; at most 100 pages).
  8. bot         `orca bot list --json` lists the item's bot on this host by its id and name.
  9. answer      the event is a comment whose actor is exactly {kind: owner, device: <id>} (a
                 bot's event, a bot's comment that quotes or relays an approval, and David's plain
                 comment all fail) and whose data answer an ask, with no field the check doesn't
                 read.
 10. ask         the event it answers is an earlier comment on the same item by the item's own
                 bot, an ask of context and questions.
 11. form        the ask has one question, exactly
                     prompt   Transfer merge custody of <the old key> to a new Merger?
                     options  Transfer to orca_session_id:<the new Merger's session ID>
                              Do not transfer
                 in that order, with no detail on either option, no `multi` and no `recommended`
                 (a transfer ask recommends neither), where <the old key> is the request's old_key
                 and the session ID the request's new_merger, character for character. An ask for
                 another repository, PR, head or Merger, or in other words, authorizes nothing.
 12. choice      the answer's text is the transfer option exactly (the decline, and David's own
                 words, a reply that only starts with the option included, fail).
     answer      no other owner event on the item answers the same ask (two answers are
                 ambiguous), and no later owner event on any item of this host's Orca answers
                 another ask whose question names this same old key (`Transfer merge custody of
                 <the old key> ...`, for any Merger, whatever he chose): David's newest answer
                 about the transfer is the one that counts, so a later decline or a later answer
                 for another Merger, on this item or another, takes this approval back. A change
                 of mind goes on a new ask: a second answer to the same ask is ambiguous, whatever
                 its order. Other items are read through `orca bot list --json` and, for each
                 listed bot, its whole `orca bot item list --bot <name> --all --everyone --limit
                 100 --json` (every page, by its cursor); each item whose lastEventId is above the
                 answer's is read in full with `orca bot item show`, and an owner answer there
                 counts as later when its event id is above the answer's or its time is not
                 before it. No item's change time decides what is read, so a clock stepped back
                 hides nothing. More than SCAN_LIST_PAGES
                 pages for one bot, or more than SCAN_ITEMS such items, is refused: his newest
                 answer can't be established in the run.
 13. pr          `gh pr view <N> --repo <owner>/<repo> --json number,state,headRefOid`, read just
                 before allowing: the PR is <N> (else `pr`), `OPEN`, with headRefOid exactly the
                 old key's head (else `stale`: MERGED, CLOSED or a moved head).
     unchanged   one more `orca bot item show <item> --json`, the run's last Orca read, right
                 before the claim: the item's lastEventId is still the one read at 7, else
                 `answer` (the scan skips this item, so an answer that lands on it during the
                 check refuses the run; a rerun reads it afresh).
 14. claim       a new file `~/.local/state/dv/transfer-claims/item-<item>--<event id>.json`
                 (the folder is per account on this host, outside any repository: `~` is the
                 account's home as the password database records it, never HOME),
                 created only if absent (exclusive create, never through a symlink, in a folder
                 that is a real directory), so an answer is claimed at most once across every
                 checkout of the account, for this transfer or any other. It records the
                 transfer, the approval, the bot, the device, the host, the Orca runtime id and
                 the Manager.

Outcomes, on the first line of stdout:
  exit 0  `ALLOWED: <the old key> to orca_session_id:<id>: owner approval <item>/<event id>,
          claimed`, then lines naming the evidence. Its `decision:` line, `decision: owner
          approval <item>/<event id> on <host>, runtime <runtime id> (bot <bot name>)`, is what
          the transfer's `Custody transfer started` reply and record carry as `Decision:`.
  exit 5  `REFUSED: <check>: <why>`: every refusal, an unreadable, malformed or replayed request,
          any request for another repository, a stale approval, and a read that fails, gives no
          JSON or times out. <check> names the step: `request`, `fixture`, `environment`, `repo`
          (origin is not the key's repository), `runtime`, `replayed`, `form`, `choice`,
          `answer` (a later answer about the same transfer, or one that can't be ruled out),
          `pr`, `stale`, `claim`, or `setup` when owner_start_check.py is missing. What
          owner_start_check.py's code reports comes as `unreadable <check>` or `not verified
          <check>`: its git reads (`repo`), the item, the bot, the answer and the ask, two
          answers to one ask (`answer`), and any call that doesn't fit the budget (the step it
          was for, `pr` included). A crash prints `REFUSED: unexpected error (<its type>)` and
          exits 5 too.
  exit 2  a bad argument (argparse's usage text, on stderr, `-h` included); also a refusal.
Anything but exit 0 is a refusal, and a refusal moves nothing. A refusal claims nothing: the
answer stays unclaimed, and a later run may use it while it still applies. An allowed run's
claim stands whatever happens next.

The record check, `--check-record <file>` (in place of --request), is for a transferred
record's new Merger, just before it merges the PR (dv:director-mode, "The record check"). The
file holds the record's identifiers only, with exactly these fields:

    {"schema": 1,
     "old_key": "<the record's Transferred from: key>",
     "key": "<the record's key: the same PR at the custody commit>",
     "merger": "orca_session_id:<the record's Merger session ID>",
     "approval": {"item": <the Decision's item number>, "answer": "<the Decision's event id>"}}

It only reads: it runs no git command and writes nothing (owner_start_check.py is loaded with no
bytecode written). It checks, in this order: the input (as 1, with these fields; both keys the same
PR at two different heads) and the fixture (both keys, before any read); the environment and the
runtime (3 and 5); step 1's claim, read never through a symlink from a real directory (a regular
file of at most 64 KiB, one JSON object), which must name exactly this transfer (the old key, its
repository, PR and head, the Merger, the item and the answer) and this host's runtime id, else
`claim`: so it runs on the host and in the account where step 1 ran; then 7 to 12 above for the old
key and the record's Merger (David's owner answer to the item's own bot's ask in the form naming
exactly them, the transfer option, the only answer to that ask and his newest about that old key on
any item); then `gh pr view` shows the PR `OPEN` at the record's custody commit (else `stale`);
then `gh api repos/<owner>/<repo>/commits/<custody commit>` shows that commit empty (an empty
`files` list), with the old key's head as its one parent and, as its message's first line, the
custody message `Custody transfer, VIL-N: <the old key> to <a name>, <the record's Merger>` exactly
(lines after it, such as a Co-Authored-By trailer, are not read; else `commit`); last, the item
unchanged since it was read (as after 13, else `answer`).
  exit 6  `RECORD VERIFIED: <the key> transferred from <the old key> to <the Merger>: owner
          approval <item>/<event id>`, then the evidence, its `decision:` line first; the new
          Merger compares that line with the record's `Decision:` text.
  exit 5  `REFUSED: <check>: <why>` (`record`, `fixture`, `environment`, `runtime`, `claim`,
          `commit` and the names above), and a crash. Exit 2 for a bad argument (--request and
          --check-record together included).
It never exits 0: a transfer's step 1 goes on only on exit 0, so nothing reads a record check
as an authority to transfer; and no other director-mode script uses 6.

Every git, orca and gh call starts only while its 60 s fit in the run's 540 s, so a run ends with
its first line inside a 10-minute tool timeout; a call that doesn't fit is refused. Text from a
request or a record is printed on its own line only after every newline and other control
character in it is escaped (`\\n`, `\\x1b`, `\\u2028`), so it can't start a line or drive the
terminal.

Limits: the check reads Orca's record, so it trusts Orca's `owner` actor to mean an answer made in
David's app; a process in the same account that writes Orca's own store could forge one, and so
could whoever controls the executables ORCA_CLI_COMMAND, GH_CLI_COMMAND or PATH name. The claim
folder comes from the password database, not HOME, so a changed HOME neither resets nor forges a
claim. It stops a forged or relayed claim, a quote, a bot's own words, a Head receipt and a paired
or saved-server Orca (ORCA_ENVIRONMENT, ORCA_PAIRING_CODE, ORCA_REMOTE_PAIRING), not that. Item
numbers are per computer: the item, its bot, the runtime and the claim are read on this host only,
so run it where the bot asked. The asking bot, the PR's Manager running step 1 and the new Merger
running the record check must all use one Orca runtime in one account; otherwise the transfer is
refused at step 1 or held at the record check. The claim folder is per account: a run in another
account on this host keeps its own claims, so there only the moved head stops a second use of the
answer, and only while the head stays moved (a force-reset to the old head would not stop it). It
doesn't read the ask's context or any plain comment, so a plain comment that takes an approval back
is not seen (a second answer to the ask, and a later answer to another ask for the same old key on
any item of a listed bot, are), nor is an item whose owner is no bot this host lists now (a removed
bot's items are never scanned). The scan of other items rests on one thing Orca shows but does not
document: event ids rise across every item of a runtime (observed on Orca 1.4.299). An approval has
no expiry until it is claimed, but it names an exact head, so any push to the PR makes it stale.
The GitHub read is one moment: steps 2 and 3 of the procedure and the merge's `--match-head-commit`
bind what happens after it. Likewise the last read of the item: an answer that lands after it, on
that item or another, is not seen by step 1, and the record check reads it before the merge. It
authorizes only the move of custody: the new Merger still merges only after a fresh MergeWren pass
and CI at the new head. The record check trusts the same records and executables, runs on the host
and in the account where step 1 ran, and sees GitHub as it is when it runs; the merge's
`--match-head-commit` binds what follows.

Stdlib only, Python 3.9+. It loads owner_start_check.py from its own directory (`-I` leaves that
off sys.path), so the two must ship side by side.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import pwd
import re
import socket
import stat
import subprocess
import sys
import time
import unicodedata
from typing import NamedTuple

EXIT_ALLOWED, EXIT_USAGE, EXIT_REFUSED = 0, 2, 5
# the record check's pass: its own code, which no caller reads as allowed (a transfer's step 1
# goes on only on 0) and no other director-mode script uses (they use 0 to 5)
EXIT_RECORD_VERIFIED = 6

# The one place transfers are turned on: the isolated fixture, compared exactly. Adding a
# repository here is its own ticket and needs David's own separate approval.
FIXTURE_REPOS = ("villavicencio/vil1563-transfer-fixture",)

GH = "gh"                  # used when GH_CLI_COMMAND is unset or empty
REQUEST_MAX_BYTES = 64 * 1024
REQUEST_KEYS = frozenset(("schema", "old_key", "new_merger", "approval"))
APPROVAL_KEYS = frozenset(("item", "answer"))
ITEM_MAX = 999_999_999
# one folder per account on this host, outside any repository, so every clone and worktree of
# the fixture in the account shares its claims: `~` is the account's home as the password database
# records it (pwd), never HOME, so a changed HOME neither resets nor forges a claim
CLAIM_FOLDER = "~/.local/state/dv/transfer-claims"
CLAIM_MAX_BYTES = 64 * 1024
# Orca's routing: every orca call goes to this host's own Orca, never a paired server. The CLI
# reads ORCA_PAIRING_CODE (else ORCA_REMOTE_PAIRING) as a pairing code and ORCA_ENVIRONMENT as the
# name of a saved paired server, where `local` is unknown; only the --environment flag takes
# `local`. So the check runs every call with all three unset, which is this host's own Orca.
ORCA_LOCAL = "local"
ORCA_ROUTING = ("ORCA_ENVIRONMENT", "ORCA_PAIRING_CODE", "ORCA_REMOTE_PAIRING")
# the scan for a later answer on another item: every listed bot's whole item list, and each item
# whose last event id is above the answer's read in full
SCAN_LIST_PAGES = 20       # list pages per bot (100 items a page)
SCAN_ITEMS = 100           # other items read in full, across every bot
RECORD_KEYS = frozenset(("schema", "old_key", "key", "merger", "approval"))
RECORD_VERIFIED = "RECORD VERIFIED: "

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


def decision_line(item, answer, host, runtime, bot) -> str:
    return f"owner approval {item}/{answer} on {host}, runtime {runtime} (bot {bot})"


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
        sys.dont_write_bytecode = True  # load it without writing __pycache__ beside the script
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


# ------------------------------------------------------------------------------ 11. 12. form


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
    if "recommended" in q:
        raise Refuse("form", f"the question recommends option {q['recommended']!r}; a transfer "
                     "ask recommends neither")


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


def check_elsewhere(item: dict, ans: dict, key: str) -> int:
    """No owner answer on any other item of this host's Orca, later than `ans`, answers an ask for
    the same old key; the number of other items read. Each listed bot's whole item list is read
    (`orca bot item list --all --everyone`, every page), and every item whose last event id is
    above the answer's is read in full (event ids rise across every item of a runtime); no item's
    change time is trusted, so a clock stepped back hides nothing. More than SCAN_LIST_PAGES pages
    for a bot, or SCAN_ITEMS items to read, can't be checked in the run and refuses."""
    osc = shared()
    at, num = ans["at"], osc.event_number(ans["id"])
    bots = osc.orca("answer", ["bot", "list"]).get("bots")
    if not isinstance(bots, list):
        raise Refuse("answer", "orca bot list listed no bots field")
    found = []
    for b in bots:
        bid, name = (b.get("id"), b.get("name")) if isinstance(b, dict) else (None, None)
        if not isinstance(bid, str) or not bid or not isinstance(name, str) \
                or not osc.RE_BOT_NAME.fullmatch(name):
            raise Refuse("answer", "orca bot list lists a bot with no id or name a list can take")
        cursor = None
        for _ in range(SCAN_LIST_PAGES):
            res = osc.orca("answer", ["bot", "item", "list", "--bot", name, "--all", "--everyone",
                                      "--limit", "100"] + (["--cursor", cursor] if cursor else []))
            rows = res.get("items")
            if res.get("botId") != bid or not isinstance(rows, list):
                raise Refuse("answer", f"orca bot item list --bot {name!r} answered for another "
                             "bot, or gave no items")
            for it in rows:
                n = it.get("number") if isinstance(it, dict) else None
                last = osc.event_number(it.get("lastEventId")) if isinstance(it, dict) else None
                if not is_int(n) or last is None:
                    raise Refuse("answer", f"bot {name}'s item list has an item with no number "
                                 "or last event id")
                if n != item["number"] and last > num and n not in found:
                    found.append(n)
            cursor = res.get("nextCursor")
            if cursor in (None, ""):
                break
            if not isinstance(cursor, str):
                raise Refuse("answer", f"bot {name}'s item list names no readable next page")
        else:
            raise Refuse("answer", f"bot {name} has more than {SCAN_LIST_PAGES} pages of items; "
                         "his newest answer can't be established")
    if len(found) > SCAN_ITEMS:
        raise Refuse("answer", f"{len(found)} other items have events after the answer, more "
                     f"than {SCAN_ITEMS}; his newest answer can't be established")
    for n in found:
        _, events = osc.read_item(str(n))
        asks = {e.get("id"): e for e in events}
        for e in events:
            actor, data = e.get("actor"), e.get("data")
            target = data.get("answers") if isinstance(data, dict) else None
            later = (osc.event_number(e.get("id")) or 0) > num or (is_int(e.get("at"))
                                                                   and e["at"] >= at)
            if isinstance(actor, dict) and actor.get("kind") == "owner" and later \
                    and isinstance(target, str) and asks_about(asks.get(target), key):
                raise Refuse("answer", f"David answered again about {key} later, on item {n} "
                             f"({e.get('id')}), and his newest answer is the one that counts")
    return len(found)


def check_unchanged(item: dict) -> None:
    """The approval's item has no event since it was read: one more `orca bot item show`, the
    run's last Orca read, right before the claim or the record check's verdict. The scan of other
    items skips this item, so an answer David gives on it during the check would otherwise go
    unseen; any new event on it refuses (a rerun reads it afresh), rather than reading it again
    here, which would leave the same gap after the second read."""
    n = str(item["number"])
    it = shared().orca("answer", ["bot", "item", "show", n]).get("item")
    if not isinstance(it, dict) or it.get("number") != item["number"] \
            or it.get("uid") != item.get("uid"):
        raise Refuse("answer", f"orca bot item show {n} answered for another item")
    if it.get("lastEventId") != item.get("lastEventId"):
        raise Refuse("answer", f"item {n} changed during the check (its last event is now "
                     f"{one_line(str(it.get('lastEventId')))[:20]}, not "
                     f"{item.get('lastEventId')}): David may have answered again; run the check "
                     "again")


def check_choice(ans: dict, merger: str) -> None:
    text = ans["data"]["text"]
    if text != transfer_option(merger):
        what = f"the decline, `{DECLINE_OPTION}`" if text == DECLINE_OPTION else \
            "other words than the transfer option"
        raise Refuse("choice", f"the answer is {what}, not exactly `{transfer_option(merger)}`")


# ------------------------------------------------------------------------------ 3. environment


def pin_environment() -> None:
    """Refuse a paired or saved-server Orca routing, then pin every call this run makes (its own
    and owner_start_check.py's, which inherit this process's environment) to this host's own
    Orca, by unsetting ORCA_ROUTING, and gh to github.com, by unsetting GH_HOST."""
    for name in ("ORCA_PAIRING_CODE", "ORCA_REMOTE_PAIRING"):
        if os.environ.get(name, ""):
            raise Refuse("environment", f"{name} is set: the check reads this host's own Orca "
                         "only, never a paired server")
    env = os.environ.get("ORCA_ENVIRONMENT", "")
    if env not in ("", ORCA_LOCAL):
        raise Refuse("environment", f"ORCA_ENVIRONMENT names {one_line(env)[:80]!r}: the check "
                     "reads this host's own Orca only (unset, empty or `local`)")
    for name in ORCA_ROUTING:
        os.environ.pop(name, None)
    os.environ.pop("GH_HOST", None)  # gh's default host, github.com


def read_runtime() -> str:
    """This host's own Orca runtime id, from `orca status --environment local --json`."""
    osc = shared()
    name = "orca status --environment local"
    osc.fits("runtime", name, osc.CALL_TIMEOUT_S)
    exe = osc.orca_exe()
    try:
        code, out = osc.run([exe, "status", "--environment", ORCA_LOCAL, "--json"])
    except FileNotFoundError:
        raise Refuse("runtime", f"the Orca CLI {exe!r} was not found")
    except subprocess.TimeoutExpired:
        raise Refuse("runtime", f"{name} gave no answer in {osc.CALL_TIMEOUT_S} s")
    except OSError as e:
        raise Refuse("runtime", f"{name} could not start: {e}")
    try:
        reply = json.loads(out)
    except (ValueError, RecursionError):
        raise Refuse("runtime", f"{name} exited {code} with no JSON")
    meta = reply.get("_meta") if isinstance(reply, dict) else None
    runtime = meta.get("runtimeId") if isinstance(meta, dict) else None
    if code != 0 or reply.get("ok") is not True or not isinstance(runtime, str) \
            or not osc.RE_UUID.fullmatch(runtime):
        raise Refuse("runtime", f"{name} gave no runtime id (exit {code})")
    return runtime


# ------------------------------------------------------------------------------ 13. pr


def gh_exe() -> str:
    return os.environ.get("GH_CLI_COMMAND") or GH


def gh_json(check: str, name: str, args: list):
    """One read-only gh call; its JSON, or Refuse(check)."""
    osc = shared()
    osc.fits(check, name, osc.CALL_TIMEOUT_S)
    exe = gh_exe()
    try:
        code, out = osc.run([exe] + list(args))
    except FileNotFoundError:
        raise Refuse(check, f"the gh CLI {exe!r} was not found")
    except subprocess.TimeoutExpired:
        raise Refuse(check, f"{name} gave no answer in {osc.CALL_TIMEOUT_S} s")
    except OSError as e:
        raise Refuse(check, f"{name} could not start: {e}")
    if code != 0:
        raise Refuse(check, f"{name} exited {code}")
    try:
        return json.loads(out)
    except (ValueError, RecursionError):
        raise Refuse(check, f"{name} gave no JSON")


def check_pr(repo: str, pr: int, head: str, what: str = "the old key's head") -> None:
    name = f"gh pr view {pr}"
    data = gh_json("pr", name, ["pr", "view", str(pr), "--repo", repo,
                                "--json", "number,state,headRefOid"])
    if not isinstance(data, dict) or not is_int(data.get("number")) or data["number"] != pr:
        raise Refuse("pr", f"{name} answered for another PR or gave no PR")
    state, at = data.get("state"), data.get("headRefOid")
    if state != "OPEN" or at != head:
        state = state if isinstance(state, str) and re.fullmatch(r"[A-Z_]{1,20}", state) \
            else "an unreadable state"
        at = at if isinstance(at, str) and re.fullmatch(r"[0-9a-f]{40}", at) \
            else "an unreadable head"
        raise Refuse("stale", f"the PR reads {state} at {at}, not OPEN at {what} {head}")


# ------------------------------------------------------------------------------ 14. claim


def claim_folder() -> str:
    """CLAIM_FOLDER under the account's home as the password database records it, never HOME."""
    try:
        home = pwd.getpwuid(os.getuid()).pw_dir
    except KeyError:
        raise Refuse("claim", "this account has no entry in the password database, so it has no "
                     "claim folder")
    if not isinstance(home, str) or not os.path.isabs(home):
        raise Refuse("claim", "this account's home in the password database is not an absolute "
                     "path")
    return os.path.join(home, CLAIM_FOLDER[2:])


def claim_name(item, answer) -> str:
    return f"item-{item}--{answer}.json"


def claim(folder: str, name: str, rec: dict) -> str:
    path = os.path.join(folder, name)
    try:
        os.makedirs(os.path.dirname(folder), 0o700, exist_ok=True)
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


def read_claim(folder: str, name: str) -> dict:
    """The claim file, read only (never through a symlink, in a folder that is a real
    directory, a regular file of at most CLAIM_MAX_BYTES), or Refuse(claim)."""
    path = os.path.join(folder, name)
    try:
        dfd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
        finally:
            os.close(dfd)
    except FileNotFoundError:
        raise Refuse("claim", f"no claim {path}: step 1 claims the approval in this folder on "
                     "the host and account where it ran, so run the record check there")
    except OSError as e:
        raise Refuse("claim", f"{path} can't be read as a file in a real directory: {e}")
    try:
        with os.fdopen(fd, "rb") as fh:
            if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
                raise Refuse("claim", f"{path} is not a regular file")
            raw = fh.read(CLAIM_MAX_BYTES + 1)
        if len(raw) > CLAIM_MAX_BYTES:
            raise Refuse("claim", f"{path} is larger than a claim")
        rec = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates,
                         parse_constant=_no_constant)
    except Refuse:
        raise
    except Exception:  # noqa: BLE001 - unreadable or malformed
        raise Refuse("claim", f"{path} is not one readable JSON object")
    if not isinstance(rec, dict):
        raise Refuse("claim", f"{path} is not one readable JSON object")
    return rec


# ------------------------------------------------------------------------------ decide


def _decide(request) -> Decision:
    r = check_request(request)
    check_fixture(r["repo"])
    pin_environment()
    osc = shared()
    osc.START = time.monotonic()  # one budget for every git, orca and gh call of this run
    osc.git(["rev-parse", "--show-toplevel"])
    origin = osc.canonical_repo(osc.git(["remote", "get-url", "origin"]))
    if origin != r["repo"]:
        raise Refuse("repo", f"this checkout's origin is {origin or 'not a GitHub repository'}, "
                     f"not {r['repo']}; run the check from a checkout of the PR's repository")
    runtime = read_runtime()
    approval = f"{r['item']}/{r['answer']}"
    folder, name = claim_folder(), claim_name(r["item"], r["answer"])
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
    others = check_elsewhere(item, ans, r["key"])
    check_pr(r["repo"], r["pr"], r["head"])
    host = socket.gethostname()
    own = os.environ.get("ORCA_AGENT_SESSION_ID", "").strip().lower()
    rec = {"schema": 1, "approval": approval, "oldKey": r["key"], "newMerger": r["merger"],
           "repo": r["repo"], "pr": r["pr"], "head": r["head"], "item": r["item"],
           "itemUid": item.get("uid"), "answer": r["answer"], "ask": ask["id"],
           "bot": {"id": item["owner"]["botId"], "name": bot}, "runtimeId": runtime,
           "device": ans["actor"]["device"], "answeredAt": osc.iso(ans["at"]), "host": host,
           "manager": f"orca_session_id:{own}" if osc.RE_UUID.fullmatch(own) else None,
           "claimedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    check_unchanged(item)  # the last read of the approval's item, right before the claim
    where = claim(folder, name, rec)
    return Decision(True, f"{r['key']} to {r['merger']}: owner approval {approval}, claimed", (
        f"decision: {decision_line(r['item'], r['answer'], host, runtime, bot)}",
        f"repo: {r['repo']} (origin)",
        f"item: {r['item']} ({item.get('uid')}), bot {bot}, {len(events)} events read; "
        f"{others} other items changed since the answer read",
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


# ------------------------------------------------------------------------------ record check


class RecordResult(NamedTuple):
    verified: bool
    reason: str
    lines: tuple = ()


def check_record_input(rec) -> dict:
    if not isinstance(rec, dict):
        raise Refuse("record", "not one readable JSON object of identifiers")
    extra, missing = sorted(set(rec) - RECORD_KEYS), sorted(RECORD_KEYS - set(rec))
    if extra:
        raise Refuse("record", "fields a record check never takes: " + json.dumps(extra)[:200])
    if missing:
        raise Refuse("record", "missing " + ", ".join(missing))
    if not is_int(rec["schema"]) or rec["schema"] != 1:
        raise Refuse("record", "schema is not 1")
    old, key = (RE_KEY.fullmatch(k) if isinstance(k, str) else None
                for k in (rec["old_key"], rec["key"]))
    if old is None or key is None:
        raise Refuse("record", "old_key or key is not <owner>/<repo>#<N>@<40 lowercase hex>")
    merger, appr = rec["merger"], rec["approval"]
    if not isinstance(merger, str) or not RE_MERGER.fullmatch(merger):
        raise Refuse("record", "merger is not orca_session_id:<a lowercase session ID>")
    if not isinstance(appr, dict) or set(appr) != APPROVAL_KEYS or not is_int(appr["item"]) \
            or not 1 <= appr["item"] <= ITEM_MAX or not isinstance(appr["answer"], str) \
            or not RE_EVENT.fullmatch(appr["answer"]):
        raise Refuse("record", "approval is not {item: <an Orca item number>, answer: <an event "
                     "id>}")
    for m in (old, key):
        check_fixture(m.group("repo"))
    if (old.group("repo"), old.group("pr")) != (key.group("repo"), key.group("pr")):
        raise Refuse("record", "the record's key and its Transferred from key name different PRs")
    if old.group("head") == key.group("head"):
        raise Refuse("record", "the record's key is the old key: no custody commit moved the head")
    return {"old_key": rec["old_key"], "key": rec["key"], "repo": key.group("repo"),
            "pr": int(key.group("pr")), "old_head": old.group("head"), "head": key.group("head"),
            "merger": merger, "item": appr["item"], "answer": appr["answer"]}


def custody_subject(msg) -> str | None:
    """A commit message's first line (git's own line break, \\n, alone ends it), or None."""
    return msg.split("\n", 1)[0] if isinstance(msg, str) else None


def custody_message_names(msg, old_key: str, merger: str) -> bool:
    """Whether `msg`'s first line is step 2's custody message for this old key and this new
    Merger, exactly (lines after it, such as a Co-Authored-By trailer, are not read)."""
    subject = custody_subject(msg)
    return subject is not None and re.fullmatch(
        r"Custody transfer, VIL-[1-9][0-9]{0,6}: " + re.escape(old_key) + r" to [^\n,]+, "
        + re.escape(merger), subject) is not None


def check_commit(r: dict) -> str:
    """GitHub's record of the custody commit: an empty commit (no files) whose one parent is the
    old key's head, and whose message's first line is the custody message naming this new Merger.
    The first line, for the evidence."""
    name = f"gh api repos/{r['repo']}/commits/{r['head'][:12]}"
    data = gh_json("commit", name, ["api", f"repos/{r['repo']}/commits/{r['head']}"])
    commit = data.get("commit") if isinstance(data, dict) else None
    parents = data.get("parents") if isinstance(data, dict) else None
    if not isinstance(commit, dict) or not isinstance(parents, list) or data.get("sha") != r["head"]:
        raise Refuse("commit", f"{name} gave no commit, or another one")
    first = parents[0].get("sha") if parents and isinstance(parents[0], dict) else None
    if first != r["old_head"]:
        raise Refuse("commit", f"the custody commit's first parent is {first!r}, not the old "
                     f"key's head {r['old_head']}")
    if len(parents) != 1:
        raise Refuse("commit", f"the custody commit has {len(parents)} parents, not one")
    if data.get("files") != []:
        raise Refuse("commit", "the custody commit changes files (or GitHub gave no file list); "
                     "step 2's custody commit is empty")
    if not custody_message_names(commit.get("message"), r["old_key"], r["merger"]):
        raise Refuse("commit", "the custody commit's first line is not `Custody transfer, VIL-N: "
                     f"{r['old_key']} to <name>, {r['merger']}`")
    return custody_subject(commit["message"])


def check_claim(rec: dict, r: dict, runtime: str) -> None:
    """The claim step 1 wrote names exactly this transfer, on this runtime."""
    want = {"schema": 1, "approval": f"{r['item']}/{r['answer']}", "oldKey": r["old_key"],
            "newMerger": r["merger"], "repo": r["repo"], "pr": r["pr"], "head": r["old_head"],
            "item": r["item"], "answer": r["answer"], "runtimeId": runtime}
    for k, v in want.items():
        if rec.get(k) != v or (k in ("schema", "pr", "item") and not is_int(rec.get(k))):
            raise Refuse("claim", f"the claim's {k} is {json.dumps(rec.get(k))[:120]}, not "
                         f"{json.dumps(v)}: it is not step 1's claim of this transfer on this "
                         "runtime")


def _check_record(record) -> RecordResult:
    r = check_record_input(record)
    pin_environment()
    osc = shared()
    osc.START = time.monotonic()  # one budget for every orca and gh call of this run
    runtime = read_runtime()
    folder, name = claim_folder(), claim_name(r["item"], r["answer"])
    check_claim(read_claim(folder, name), r, runtime)
    item, events = osc.read_item(str(r["item"]))
    bot = osc.check_bot(item)
    ai, ans = osc.check_answer(events, r["answer"])
    _, ask = osc.check_ask(events, item, ai, ans)
    check_form(ask, r["old_key"], r["merger"])
    check_choice(ans, r["merger"])
    osc.check_only_answer(events, ans)
    check_newest(events, ai, r["old_key"])
    others = check_elsewhere(item, ans, r["old_key"])
    check_pr(r["repo"], r["pr"], r["head"], "the record's custody commit")
    message = check_commit(r)
    check_unchanged(item)  # the last read of the approval's item, right before the verdict
    approval = f"{r['item']}/{r['answer']}"
    return RecordResult(True, f"{r['key']} transferred from {r['old_key']} to {r['merger']}: "
                        f"owner approval {approval}", (
        f"decision: {decision_line(r['item'], r['answer'], socket.gethostname(), runtime, bot)}",
        f"claim: {os.path.join(folder, name)} (read: step 1's claim of this transfer)",
        f"item: {r['item']} ({item.get('uid')}), bot {bot}, {len(events)} events read; "
        f"{others} other items changed since the answer read",
        f"answer: {r['answer']} by the owner (device {ans['actor']['device']}) at "
        f"{osc.iso(ans['at'])}: {json.dumps(transfer_option(r['merger']))}",
        f"ask: {ask['id']} by {bot} (chat {ask['actor']['chatId']}) at {osc.iso(ask['at'])}",
        f"pr: {r['repo']}#{r['pr']} OPEN at {r['head']}",
        f"commit: {r['head']} on {r['old_head']}: {json.dumps(message)}",
        "claimed: nothing (the record check only reads, and never exits 0)"))


def check_record(record) -> RecordResult:
    """Re-check, read-only, a transferred record's approval for its new Merger: verified only
    for David's own newest answer approving exactly this transfer, with the custody commit on
    GitHub where step 2 put it. Never claims; refuses everything else, a failed read included."""
    try:
        return _check_record(record)
    except Refuse as e:
        return RecordResult(False, f"{e.check}: {e.why}")
    except Exception as e:  # noqa: BLE001 - every failure is a refusal
        if _OSC is not None and isinstance(e, _OSC.Stop):
            return RecordResult(False, f"{e.word.lower()} {e.detail}")
        return RecordResult(False, f"unexpected error ({type(e).__name__})")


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


def one_line(text: str) -> str:
    """Text from a record or a request never starts a line of its own or drives the terminal:
    a newline is printed as `\\n`, and every other control character (Unicode category Cc, such
    as ESC, CR and NEL) and line or paragraph separator (U+2028, U+2029) as its `\\xNN` or
    `\\uNNNN` escape."""
    out = []
    for c in text:
        if c == "\n":
            out.append("\\n")
        elif unicodedata.category(c) in ("Cc", "Zl", "Zp"):
            out.append(f"\\x{ord(c):02x}" if ord(c) < 256 else f"\\u{ord(c):04x}")
        else:
            out.append(c)
    return "".join(out)


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(prog="transfer_authority.py",
                                 description=__doc__.split("\n\n")[0], add_help=False)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--request", help="a transfer request: a JSON file, or - for stdin")
    mode.add_argument("--check-record", help="a transferred record's identifiers, for its new "
                      "Merger (read-only; never exits 0)")
    args = ap.parse_args(argv)
    if args.check_record is not None:
        res = check_record(read_request(args.check_record))
        for line in ((RECORD_VERIFIED if res.verified else "REFUSED: ") + res.reason, *res.lines):
            print(one_line(line))
        sys.stdout.flush()
        return EXIT_RECORD_VERIFIED if res.verified else EXIT_REFUSED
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
