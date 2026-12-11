#!/usr/bin/env python3
"""Offline checks for the merge-custody safeguard (dv:director-mode, "The merge command" and "An
exceptional transfer of merge custody"; dv:manager-mode, "The merge handoff", step 1).

Five checks, each a subcommand that exits 0 or non-zero, and a default run that does all of them
and then proves each check can fail:

  tripwire [ROOT]       every `gh pr merge` under ROOT/plugins/dv (default: this repo) names
                        `--match-head-commit <a value>` and never `--auto`, so every dv merge is
                        bound to the exact reviewed commit (feature, release or repair merge alike).
  interleavings [--verifier PATH] [--mutant NAME]
                        a PR modelled in memory, where merge(sha) is atomic: refused with 409 on a
                        head mismatch and 405 once merged (GitHub REST docs, "Merge a pull
                        request": 409 "if sha was provided and pull request head did not match",
                        405 "if merge cannot be performed"). The four orderings of a custody
                        transfer against an old owner's merge, every interleaving of the old
                        owner, the transfer and the new owner (each merge lands at the head its
                        owner reviewed; the model makes a second merge impossible, so that is a
                        property of the model), and the cases that leave the merge held.
  verifier [--verifier PATH]
                        transfer_authority.py refuses every request: exit 5 and `REFUSED`, never 0.
  transfer-hold [--mutant NAME]
                        a transfer that stops after its custody push ("The transfer hold"): over
                        every stop point, with the Manager open or gone, with and without a Head,
                        exactly one holder is named (the Manager that pushed, or David once no
                        session is live), the old Merger posts no hold and hands nothing back, the
                        Head's deadline wake names no holder of its own, re-sends once to the
                        Manager's Orca session ID or holds the PR for David, and nothing merges.
                        Controls: a completed transfer and a recovered one are no transfer in
                        progress (the Head's hold names the later record's Merger), and a custody
                        message with no `Custody transfer started` reply, or one naming another
                        session ID, is an ordinary moved head, and a hold names one custody commit.
  transfer-handoff [--mutant NAME]
                        a completed transfer's handoff goes by Orca mail to the new Merger's
                        recorded session ID (step 5), which the request and David's approval name
                        too; only that session takes it, even when another session answers the new
                        Merger's old `from` address or name.

The in-memory model is the executable form of the rules in the skill text. The authority in
interleavings 1 to 3 is a stand-in for the verifier an activation ticket will ship; interleaving 4
and the `verifier` check use the real script, which refuses everything while transfers are disabled.

Mutation checks (the default run): each of these makes its subcommand exit non-zero, and the
unmutated one exits 0: the merge flag dropped from the feature merge and from the release merge,
`--auto` added or the flag given no value, the verifier changed to accept, merge ignoring the SHA, a
push alone authorizing the new owner, the new owner merging without a fresh MergeWren pass and CI
at the new head, past a conflicting handoff, or on a lost or unverifiable decision; the
transfer-hold rule dropped, or only its Head part (the wake names the old Merger, or neither
re-sends nor holds for David), its old-Merger part (a hold and a hand-back), the Manager's hold,
the started reply, or the re-send's key; a custody message alone, a started reply for another
session ID, a hold for another commit or a hold on a head that is no custody commit taken as a
transfer; the Head's
hold naming the old Merger after a later record; the new Merger's
handoff sent by SendMessage or to another session ID. A mutant whose edit isn't found
exactly once fails the test, so the check can't go vacuous.

Stdlib only, no network.

    python3 tooling/evals/test_merge_custody.py
"""

from __future__ import annotations

import itertools
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VERIFIER = REPO_ROOT / "plugins" / "dv" / "skills" / "director-mode" / "scripts" / "transfer_authority.py"
DIRECTOR = Path("plugins/dv/skills/director-mode/SKILL.md")

# ------------------------------------------------------------------------------- the tripwire

MERGE = re.compile(r"\bgh\s+pr\s+merge\b")
FLAG = re.compile(r"(?<![\w-])--match-head-commit(?:[ =]+)(<[^>\n]+>|\"[^\"\n]+\"|[^\s`<>\"-][^\s`]*)")
AUTO = re.compile(r"(?<![\w-])--auto(?![\w-])")
SKIP_DIRS = {"__pycache__", ".git", ".venv", "node_modules"}


def merge_commands(text: str) -> list:
    """(line number, command text) for each `gh pr merge`: the command runs to the closing
    backtick, or to the end of its line (a trailing backslash continues it)."""
    out = []
    for m in MERGE.finditer(text):
        end = m.end()
        while end < len(text):
            if text[end] == "`":
                break
            if text[end] == "\n" and text[end - 1] != "\\":
                break
            end += 1
        out.append((text.count("\n", 0, m.start()) + 1, text[m.start():end]))
    return out


def tripwire_problems(root: Path) -> list:
    problems, seen = [], 0
    base = root / "plugins" / "dv"
    for path in sorted(p for p in base.rglob("*") if p.is_file()):
        if SKIP_DIRS & set(path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for line, cmd in merge_commands(text):
            seen += 1
            where = f"{path.relative_to(root)}:{line}"
            if not FLAG.search(cmd):
                problems.append(f"{where}: no `--match-head-commit <the reviewed head>`: {cmd}")
            if AUTO.search(cmd):
                problems.append(f"{where}: uses `--auto`: {cmd}")
    if seen < 2:  # the feature merge and the release merge, at least
        problems.append(f"found {seen} `gh pr merge` command(s) under plugins/dv, expected 2 or more")
    return problems


def cmd_tripwire(argv: list) -> int:
    root = Path(argv[0]) if argv else REPO_ROOT
    problems = tripwire_problems(root)
    for p in problems:
        print("FAIL " + p)
    print("tripwire: " + ("FAIL" if problems else "ok"))
    return 1 if problems else 0


# ------------------------------------------------- the in-memory PR and the transfer's actors

H0, H1 = "a" * 40, "b" * 40
OLD, NEW = "director-old", "director-new"
KEY0, KEY1 = f"acme/widgets#7@{H0}", f"acme/widgets#7@{H1}"
RECEIPT = "head-decision-receipt-1"


class PR:
    """merge(sha) is atomic: 409 when sha is not the head, 405 once merged (docs, "Merge a pull
    request"), else the PR merges at its head. `ignore_sha` is the mutant."""

    def __init__(self, ignore_sha: bool = False):
        self.head, self.state, self.merged_at = H0, "OPEN", None
        self.ignore_sha, self.merges = ignore_sha, []
        self.passed = {H0}  # heads with a MergeWren pass and CI
        self.records = [{"key": KEY0, "head": H0, "merger": OLD}]

    def merge(self, sha: str) -> int:
        """The status code; the commit that landed goes in `merges`."""
        if self.state == "MERGED":
            return 405
        if sha != self.head and not self.ignore_sha:
            return 409
        self.state, self.merged_at = "MERGED", self.head
        self.merges.append(self.head)  # what actually landed
        return 200

    def push(self, sha: str) -> None:
        if self.state == "OPEN":  # a merged PR's head no longer moves anything
            self.head = sha


def deciding(pr: PR):
    """The record for the PR's current head: the first one posted at it, else None."""
    at = [r for r in pr.records if r["head"] == pr.head]
    return at[0] if at else None


class World:
    def __init__(self, authority, mutants=()):
        self.mutants = set(mutants)
        self.pr = PR(ignore_sha="ignore-sha" in self.mutants)
        self.authority = authority
        self.alive = True  # the transfer, until it is void or refused
        self.log = []
        self.old_ok = False
        self.merge_facts = []
        self.held = None

    # the old owner: the recheck's final read, then the merge command with its reviewed head
    def old_reread(self):
        pr = self.pr
        rec = deciding(pr)
        self.old_ok = (pr.state == "OPEN" and pr.head == H0 and rec is not None
                       and rec["merger"] == OLD)

    def old_merge(self):
        if self.old_ok:
            self.log.append(("old", self.pr.merge(H0)))

    # the transfer: authority, custody commit, OPEN read-back at it, the new record
    def t_authorize(self):
        self.alive = bool(self.authority({"key": KEY0, "new_head": H1, "new_merger": NEW,
                                          "decision": RECEIPT}))

    def t_push(self):
        if self.alive:
            self.pr.push(H1)

    def t_readback(self):
        if self.alive and not (self.pr.state == "OPEN" and self.pr.head == H1):
            self.alive = False  # MERGED or another head: void

    def t_record(self):
        if self.alive:
            self.pr.records.append({"key": KEY1, "head": H1, "merger": NEW,
                                    "transferred_from": KEY0, "decision": RECEIPT})

    def review_ci(self):  # MergeWren and CI pass at the new head, once the head moved
        if self.pr.head == H1:
            self.pr.passed.add(H1)

    # the new owner: a held answer, or the merge command with the head it reviewed
    def new_try(self):
        pr = self.pr
        rec = deciding(pr)
        why = None
        if pr.state != "OPEN":
            why = "not open"
        elif (len({r["merger"] for r in pr.records if r["head"] == pr.head}) > 1
              and "no-conflict-check" not in self.mutants):
            why = "conflicting handoffs at this head"
        elif rec is None or rec["merger"] != NEW:
            if "push-authorizes" not in self.mutants or pr.head != H1:
                why = "no record at this head names this owner"
        elif "accept-any-decision" in self.mutants:
            pass
        elif not rec.get("decision"):
            why = "decision receipt lost"
        elif rec["decision"] != RECEIPT:  # the model's stand-in for verifying the Head's decision
            why = "decision can't be verified"
        if why is None and pr.head not in pr.passed and "no-fresh-review" not in self.mutants:
            why = "no fresh MergeWren pass and CI at this head"
        if why:
            self.held = why
            return
        facts = {"head": pr.head, "record": any(r["key"] == KEY1 for r in pr.records),
                 "passed": pr.head in pr.passed}  # what was true at the moment it merged
        status = pr.merge(pr.head)
        self.log.append(("new", status))
        if status == 200:
            self.merge_facts.append(facts)


STEPS = {"old": ("old_reread", "old_merge"),
         "transfer": ("t_authorize", "t_push", "t_readback", "t_record", "review_ci"),
         "new": ("new_try", "new_try")}  # a second attempt, after an early hold


def run(authority, schedule, mutants=()):
    w = World(authority, mutants)
    nxt = {k: iter(v) for k, v in STEPS.items()}
    for actor in schedule:
        step = next(nxt[actor], None)
        if step:
            getattr(w, step)()
    return w


def accept_all(_req) -> bool:
    return True  # the stand-in for the verifier an activation ticket will ship


def real_verifier(path: Path):
    """The real script: allowed only on exit 0."""
    def authority(req) -> bool:
        with tempfile.TemporaryDirectory(prefix="custody-req-") as d:
            f = Path(d) / "request.json"
            f.write_text(json.dumps(req))
            p = subprocess.run([sys.executable, "-I", str(path), "--request", str(f)],
                               capture_output=True, text=True, timeout=60)
        return p.returncode == 0
    return authority


def statuses(w):
    return [s for _, s in w.log]


def case_old_final_read_then_transfer(mutants):
    """1. The old owner passes its final read, the transfer moves the head, the old merge is 409."""
    w = run(accept_all, ["old"] + ["transfer"] * 5 + ["old"], mutants)
    out = []
    if statuses(w) != [409]:
        out.append(f"old merge statuses {statuses(w)}, expected [409]")
    if w.pr.merges or w.pr.state != "OPEN":
        out.append(f"nothing should have merged yet: {w.pr.merges} {w.pr.state}")
    w.new_try()
    if statuses(w) != [409, 200] or w.pr.merges != [H1]:
        out.append(f"the new owner should merge only {H1[:7]}: {w.pr.merges} {statuses(w)}")
    return out


def case_old_merge_first(mutants):
    """2. The old merge lands first: the transfer is void, no record, no second merge."""
    w = run(accept_all, ["old", "old"] + ["transfer"] * 5 + ["new"], mutants)
    out = []
    if statuses(w) != [200]:
        out.append(f"statuses {statuses(w)}, expected the old merge's [200] alone")
    if w.pr.merges != [H0] or w.pr.head != H0:
        out.append(f"merges {w.pr.merges}, head {w.pr.head[:7]}: the transfer should have changed nothing")
    if any(r["key"] == KEY1 for r in w.pr.records):
        out.append("a record was posted for a void transfer")
    if w.held is None:
        out.append("the new owner was not held")
    return out


def case_both_after_push(mutants):
    """3. Both act after the push: only the new head merges, after a fresh pass and CI there."""
    out = []
    for order, want in ((("old", "new"), [409, 200]), (("new", "old"), [200, 405])):
        w = run(accept_all, ["old"] + ["transfer"] * 5 + list(order), mutants)
        if w.pr.merges != [H1]:
            out.append(f"{order}: merges {w.pr.merges}, expected only the new head")
        if statuses(w) != want:
            out.append(f"{order}: statuses {statuses(w)}, expected {want}")
    # the new owner acts before the pass and CI at the new head arrive: held, then it merges
    w = run(accept_all, ["old"] + ["transfer"] * 4 + ["new"], mutants)
    if w.pr.merges or w.held is None:
        out.append(f"merged before a fresh MergeWren pass and CI at the new head: {w.pr.merges}")
    w.review_ci()
    w.new_try()
    w.old_merge()
    if w.pr.merges != [H1] or statuses(w) != [200, 405]:
        out.append(f"after the pass and CI only the new head should merge: {w.pr.merges} {statuses(w)}")
    return out


def case_verifier_refuses(mutants, verifier=VERIFIER):
    """4. The authority refuses: nothing moves, and the old owner still merges its own head."""
    w = run(real_verifier(verifier), ["old"] + ["transfer"] * 5 + ["old", "new"], mutants)
    out = []
    if w.pr.head != H0 or any(r["key"] == KEY1 for r in w.pr.records):
        out.append(f"the head moved or a record was posted: {w.pr.head[:7]}")
    if w.pr.merges != [H0] or statuses(w) != [200]:
        out.append(f"expected the old owner's single merge at the old head: {w.pr.merges} {statuses(w)}")
    return out


def case_every_interleaving(mutants):
    """Every interleaving of the old owner, the transfer and the new owner (the new owner tries
    twice): at most one merge (the model's merge is atomic, so that holds by construction), the
    old owner's merge lands only at the head it reviewed, and the new head merges only after its
    record and a fresh pass and CI there."""
    out, n = [], 0
    slots = ["old"] * 2 + ["transfer"] * 5 + ["new"] * 2
    for order in set(itertools.permutations(slots)):
        n += 1
        w = run(accept_all, order, mutants)
        if len(w.pr.merges) > 1:
            out.append(f"{order}: two merges {w.pr.merges}")
        for who, status in w.log:
            landed = w.pr.merges[0] if status == 200 and w.pr.merges else None
            if who == "old" and landed not in (None, H0):
                out.append(f"{order}: the old owner's merge landed {landed[:7]}, not its reviewed head")
        for f in w.merge_facts:  # checked as the merge happened, not at the end of the schedule
            if f["head"] == H1 and not (f["record"] and f["passed"]):
                out.append(f"{order}: the new head merged without its record, pass and CI "
                           f"(record {f['record']}, pass {f['passed']}) at that moment")
        if len(out) > 5:
            break
    if not out and n != 756:  # 9 steps, in the multiset 2 + 5 + 2: 9! / (2! 5! 2!)
        out.append(f"{n} interleavings were tried, expected 756")
    return out


def case_held(mutants):
    """A push alone, a lost receipt, a conflicting handoff and a decision that doesn't match the
    receipt on file (the model's stand-in for one that can't be verified) each leave the merge
    held: the new owner merges nothing."""
    out = []

    def held_after(setup, name):
        w = World(accept_all, mutants)
        w.pr.push(H1)
        w.pr.passed.add(H1)  # a fresh pass and CI at the new head, so only the record decides
        setup(w.pr)
        w.new_try()
        if w.pr.merges or w.held is None:
            out.append(f"{name}: merged {w.pr.merges} (held: {w.held})")

    rec = {"key": KEY1, "head": H1, "merger": NEW, "transferred_from": KEY0, "decision": RECEIPT}
    held_after(lambda pr: None, "a push alone")
    held_after(lambda pr: pr.records.append({**rec, "decision": None}), "a lost receipt")
    third = {**rec, "merger": "director-third"}
    held_after(lambda pr: pr.records.extend([rec, third]), "a conflicting handoff (new owner first)")
    held_after(lambda pr: pr.records.extend([third, rec]), "a conflicting handoff (another first)")
    held_after(lambda pr: pr.records.append({**rec, "decision": "forged"}),
               "a decision that can't be verified")
    # no fresh review at the new head, even with a good record: held
    w = World(accept_all, mutants)
    w.pr.push(H1)
    w.pr.records.append(rec)
    w.new_try()
    if w.pr.merges:
        out.append("a record at the new head without a fresh MergeWren pass and CI: merged")
    # a push whose read-back failed, so no record: the old owner's gate 1 fails, nobody merges
    w = World(accept_all, mutants)
    w.pr.push(H1)
    w.pr.passed.add(H1)
    w.old_reread()
    w.old_merge()
    w.new_try()
    if w.pr.merges or w.old_ok:
        out.append(f"a moved head with no record: merges {w.pr.merges}, old owner ready {w.old_ok}")
    # and with everything in place it merges, so the cases above aren't held by something else
    w = World(accept_all, mutants)
    w.pr.push(H1)
    w.pr.passed.add(H1)
    w.pr.records.append(rec)
    w.new_try()
    if w.pr.merges != [H1]:
        out.append(f"with every condition met the new owner should merge: {w.pr.merges}")
    return out


CASES = {
    "1. old final read, then transfer: the old merge is refused (409)": case_old_final_read_then_transfer,
    "2. old merge lands first: the transfer is void": case_old_merge_first,
    "3. both act after the push: only the new head merges": case_both_after_push,
    "every interleaving: each merge lands at the head its owner reviewed": case_every_interleaving,
    "held: push alone, lost receipt, conflicting handoff, unverifiable decision": case_held,
}


def cmd_interleavings(argv: list) -> int:
    verifier, mutants, i = VERIFIER, [], 0
    while i < len(argv):
        if argv[i] == "--verifier":
            verifier, i = Path(argv[i + 1]), i + 2
        elif argv[i] == "--mutant":
            mutants.append(argv[i + 1])
            i += 2
        else:
            print(f"unknown argument {argv[i]}")
            return 2
    failed = 0
    results = [(n, f(mutants)) for n, f in CASES.items()]
    results.append(("4. the verifier refuses: nothing moves", case_verifier_refuses(mutants, verifier)))
    for name, problems in results:
        print(("ok   " if not problems else "FAIL ") + name)
        for p in problems:
            print("     " + p)
        failed += bool(problems)
    return 1 if failed else 0


# ------------------------------------- a transfer that stops after its custody push (the hold)
#
# dv:director-mode, "The transfer hold", the failed-gate rule's exception for a transfer, and
# "Head's wake for a waiting item", "A transfer in progress"; dv:manager-mode, "The merge
# handoff", step 1. The push lands, then the transfer stops before a record that verifies stands
# at the new head. The Manager that pushed holds the PR (David once no session is live), the old
# Merger posts nothing and hands nothing back, and the Head's deadline wake names no holder of its
# own: it re-sends once to that Manager by its Orca session ID, or holds the PR for David.

MANAGER, MANAGER_SID, OLD_SID, NEW_SID = "skills-mgr", "sid-manager", "sid-old", "sid-new"
DAVID = "David"
H2, H3 = "c" * 40, "d" * 40
CUSTODY_PREFIX = f"Custody transfer, VIL-N: {KEY0} to "
CUSTODY_MSG = f"{CUSTODY_PREFIX}{NEW}, orca_session_id:{NEW_SID}"
STOPS = ("before-readback", "readback-failed", "pushed-over", "record-not-posted",
         "record-unreadable")
HOLD_MUTANTS = ("no-transfer-hold", "head-names-old-merger", "no-recovery",
                "old-merger-hands-back", "manager-silent", "resend-old-key", "no-started-reply",
                "commit-alone-is-evidence", "superseded-names-old-merger", "any-started-id",
                "any-hold-sha", "hold-head-not-custody")


OTHER_SID_STOP = "sid-someone-else"


def is_custody(msg: str) -> bool:
    return msg.startswith(CUSTODY_PREFIX)


class StopWorld:
    """One stopped transfer. `holds` is every reply under the old record that names a holder for
    it, from the Manager's `Custody transfer started` reply (posted before the push) on: (author,
    holder, next check, whether the Manager was open in Orca then).
    The Head's hold is one reply, edited in place, so only its newest text counts. `waits` are the
    Head's waits as head_wait.py sees them: (key commit, owner session, sent)."""

    def __init__(self, stop, manager_posts, manager_open, manager_answers, head, stale_head_hold,
                 moved_again=False, mutants=()):
        self.mutants = set(mutants)
        if "no-transfer-hold" in self.mutants:  # the whole rule gone: every part of it
            self.mutants |= {"head-names-old-merger", "no-recovery", "old-merger-hands-back",
                             "manager-silent", "no-started-reply"}
        self.stop, self.head, self.moved_again = stop, head, moved_again
        self.manager_posts = manager_posts and stop != "before-readback"
        self.manager_open, self.manager_answers = manager_open, manager_answers
        self.pr = PR()
        self.commits = []  # (sha, message) after the reviewed head
        self.holds = []
        self.head_hold = ("head", OLD, "item W2", True) if stale_head_hold else None
        self.waits = [(H0, OLD_SID, False)]  # the old record's wait
        self.sends, self.handed_back = [], []
        self.waits_next = None  # the Head's last next check
        self.started_sid = None  # the new Merger session ID the started reply names
        self.hold_sha = None  # the custody commit the Manager's transfer hold names

    # the transfer, up to its stop: the started reply (step 1), then the custody push
    def push_and_stop(self, started=True, started_sid=NEW_SID):
        if started and "no-started-reply" not in self.mutants:
            self.started_sid = started_sid
            self.holds.append(("started", MANAGER, "head wake" if self.head else DAVID, True))
        self.pr.push(H1)
        self.commits.append((H1, CUSTODY_MSG))
        if self.stop == "pushed-over":
            self.pr.push(H2)
            self.commits.append((H2, "fixup"))
        if self.stop == "record-unreadable":  # posted, but the Manager can't read it back
            self.pr.records.append({"key": KEY1, "head": H1, "merger": NEW, "transferred_from": KEY0,
                                    "decision": None, "lost": True})
        if self.manager_posts and "manager-silent" not in self.mutants:
            self.post_manager_hold()

    def post_manager_hold(self, sha=H1):
        if not any(a == "manager" for a, *_ in self.holds):
            self.hold_sha = sha  # the custody commit this Manager pushed
            self.holds.append(("manager", MANAGER, "head wake" if self.head else DAVID, True))

    def custody_shas(self) -> list:
        """The custody commits for the key, each backed by the Manager's started reply."""
        if "commit-alone-is-evidence" in self.mutants:
            return [sha for sha, msg in self.commits if is_custody(msg)]
        if self.started_sid is None:
            return []
        return [sha for sha, msg in self.commits
                if is_custody(msg) and (msg.endswith(f", orca_session_id:{self.started_sid}")
                                        or "any-started-id" in self.mutants)]

    def custody_commit(self) -> bool:
        return bool(self.custody_shas())

    def transfer_in_progress(self) -> bool:
        """The rule: a backed custody commit, and either no record at the PR's head, or the head
        is that custody commit and the Manager's transfer hold names it."""
        if not (self.pr.state == "OPEN" and self.pr.head != H0 and self.custody_commit()):
            return False
        at_custody = self.pr.head in self.custody_shas() or "hold-head-not-custody" in self.mutants
        named = at_custody and (self.hold_sha == self.pr.head or (
            "any-hold-sha" in self.mutants and self.hold_sha is not None))
        return deciding(self.pr) is None or named

    def holder_now(self) -> str:
        return MANAGER if self.manager_open else DAVID

    # the old Merger's recheck: gate 1 fails at the moved head
    def old_recheck(self):
        if self.pr.head == H0:
            return
        if self.custody_commit() and "old-merger-hands-back" not in self.mutants:
            return  # a custody commit for its key: no merge, no Merge held, no hand-back
        holder = MANAGER if self.manager_open else DAVID  # the failed-gate rule
        self.holds.append(("old", holder, "a later record", self.manager_open))
        self.handed_back.append(holder)
        if holder == MANAGER:  # the Manager fixes what it names: an ordinary record at a new head
            self.pr.passed.add(self.pr.head)
            self.pr.records.append({"key": f"acme/widgets#7@{self.pr.head}", "head": self.pr.head,
                                    "merger": NEW, "decision": None})  # its verified Director now

    # head_wait.py's send under a PR key: only while the PR reads OPEN at the key's commit, only
    # to that key's one owner session, and once per key
    def script_send(self, key_head, owner_sid) -> bool:
        if self.pr.state != "OPEN" or self.pr.head != key_head:
            return False
        if any(k == key_head and (o != owner_sid or sent) for k, o, sent in self.waits):
            return False
        self.waits.append((key_head, owner_sid, True))
        self.sends.append(("orca-mail", f"orca_session_id:{owner_sid}"))
        return True

    # the Head's wake on the old record's key, at its deadline
    def head_wake(self):
        if not self.head:
            return
        if not self.transfer_in_progress():  # the ordinary wake; a later record supersedes
            rec = deciding(self.pr)
            if self.pr.head != H0 and rec is not None:
                holder = OLD if "superseded-names-old-merger" in self.mutants else rec["merger"]
                self.head_hold = ("head", holder, "the later record's wait", self.manager_open)
            return
        if "head-names-old-merger" in self.mutants:
            merger_holds = [h for a, h, *_ in self.holds if a == "old"]
            holder = merger_holds[-1] if merger_holds else OLD
        else:
            holder = self.holder_now()
        if "no-recovery" in self.mutants:
            self.head_hold = ("head", holder, "none", self.manager_open)
            self.waits_next = "none"
            return
        if self.manager_open and not self.sends:
            self.head_hold = ("head", holder, "re-send wait", self.manager_open)
            key_head = H0 if "resend-old-key" in self.mutants else self.pr.head  # W<k+1>'s key
            if self.moved_again:  # a push lands between the arm and the wait's wake
                self.pr.push(H3)
                self.commits.append((H3, "fixup again"))
            if self.transfer_in_progress() and self.manager_open:
                if self.script_send(key_head, MANAGER_SID) and self.manager_answers \
                        and "manager-silent" not in self.mutants:
                    self.post_manager_hold()
            if not self.transfer_in_progress():
                return
            holder = self.holder_now()
        self.head_hold = ("head", holder, DAVID, self.manager_open)  # W<k+2> or the hold for David
        self.waits_next = DAVID


def stop_problems(w: StopWorld) -> list:
    out = []
    if w.pr.merges:
        out.append(f"a stopped transfer merged {w.pr.merges[0][:7]}")
    for r in w.pr.records[1:]:
        if not r.get("decision") and not r.get("transferred_from"):
            out.append(f"an ordinary record at {r['head'][:7]} names {r['merger']} with no decision")
    if w.handed_back:
        out.append(f"the old Merger handed the PR back to {w.handed_back}")
    stale = w.head_hold is not None and w.head_hold[2] == "item W2"  # not edited since the push
    if stale:
        out.append(f"the Head's hold from before the push still names {w.head_hold[1]}")
    posted = w.holds + ([w.head_hold] if w.head_hold and not stale else [])
    for author, holder, _next, was_open in posted:
        if author == "old":
            out.append(f"the old Merger posted a Merge held naming {holder}")
        want = MANAGER if was_open else DAVID
        if holder != want:
            out.append(f"{author}'s hold names {holder}; the transfer's holder then was {want}")
    # exactly one holder: the Manager while it is open, then David; never back, never a third
    names = [h for _, h, _, _ in posted]
    if any(h not in (MANAGER, DAVID) for h in names) or (DAVID in names and MANAGER in
                                                          names[names.index(DAVID):]):
        out.append(f"the holds name {names} in turn, not one holder")
    if w.head and w.head_hold and w.head_hold[1] != w.holder_now():
        out.append(f"the Head's hold names {w.head_hold[1]}, the holder now is {w.holder_now()}")
    # the Manager posts its transfer hold when it is running at the stop, or answers the re-send
    if (w.manager_posts or (w.manager_answers and w.sends)) and not any(
            a == "manager" for a, *_ in w.holds):
        out.append("the Manager that pushed posted no transfer hold")
    for kind, to in w.sends:
        if (kind, to) != ("orca-mail", f"orca_session_id:{MANAGER_SID}"):
            out.append(f"a re-send went {kind} to {to}")
    if len(w.sends) > 1:
        out.append(f"{len(w.sends)} re-sends, at most one")
    if w.head:  # recovery: the Head re-sends to an open Manager once, and the next check is David
        if w.manager_open and not w.sends and not w.moved_again:
            out.append("the Manager is open in Orca and the Head's wake re-sent nothing to it")
        if not w.manager_open and w.sends:
            out.append("the Head re-sent to a Manager that Orca doesn't list open")
        if w.waits_next != DAVID:
            out.append(f"the Head's wake left the next check as {w.waits_next}, not David")
    else:  # with no Head, David is the next check, named on the ticket before the push
        nexts = [n for a, _, n, _ in w.holds if a in ("manager", "started")]
        if not nexts or any(n != DAVID for n in nexts):
            out.append(f"with no Head the ticket names next check {nexts or 'nothing'}, not David")
    if not posted:
        out.append("no reply on the ticket names a holder for the stopped transfer")
    return out


def case_transfer_stops(mutants):
    """Every stop point after the custody push, with the Manager open or gone, answering or not,
    with and without a Head, a Head hold from before the push or none, a push between the Head's
    arm and its wait's wake or none, and the old Merger's recheck before the wake, after it or
    never. A record that was posted but can't be read back is a stop only the Manager judges, so
    it comes with the Manager's hold."""
    out, n = [], 0
    for stop, posts, open_, answers, head, stale, moved, order in itertools.product(
            STOPS, (True, False), (True, False), (True, False), (True, False), (True, False),
            (True, False), ("before", "after", "never")):
        if stop == "record-unreadable" and not posts:
            continue
        n += 1
        w = StopWorld(stop, posts, open_, answers, head, stale and head, moved, mutants)
        w.push_and_stop()
        if order == "before":
            w.old_recheck()
        w.head_wake()
        if order == "after":
            w.old_recheck()
        for p in stop_problems(w):
            out.append(f"{stop}, posts={posts}, open={open_}, answers={answers}, head={head}, "
                       f"stale={stale}, moved={moved}, old={order}: {p}")
        if len(out) > 5:
            break
    want = (len(STOPS) - 1) * 2 ** 6 * 3 + 2 ** 5 * 3  # six two-way choices, three orders
    if not out and n != want:
        out.append(f"{n} cases were tried, expected {want}")
    return out


def case_completed_transfer_is_no_hold(mutants):
    """Controls. A transfer whose record stands at the custody commit, and a stopped transfer later
    recovered by a new transfer's record at a new custody commit, are no transfer in progress: the
    Head's ordinary wake names the later record's Merger and re-sends nothing to the Manager, and
    the old Merger posts nothing. A commit with the custody message but no started reply is an
    ordinary moved head: the failed-gate rule applies as written."""
    out = []
    w = StopWorld("record-not-posted", False, True, True, True, False, mutants=mutants)
    w.push_and_stop()
    w.pr.records.append({"key": KEY1, "head": H1, "merger": NEW, "transferred_from": KEY0,
                         "decision": RECEIPT})
    w.head_wake()
    w.old_recheck()
    if w.transfer_in_progress() or w.sends or [h for h in w.holds if h[0] != "started"]:
        out.append(f"a completed transfer was treated as stopped: sends {w.sends}, holds {w.holds}")
    if not w.head_hold or w.head_hold[1] != NEW:
        out.append(f"after a completed transfer the Head's hold names {w.head_hold}, not {NEW}")
    # a transfer that stopped (hold posted), then a new transfer from the start at a new head
    third, h4 = "director-third", "e" * 40
    w = StopWorld("record-not-posted", True, True, True, True, False, mutants=mutants)
    w.push_and_stop()
    w.pr.push(h4)
    w.commits.append((h4, f"{CUSTODY_PREFIX}{third}, orca_session_id:sid-third"))
    w.pr.records.append({"key": f"acme/widgets#7@{h4}", "head": h4, "merger": third,
                         "transferred_from": KEY0, "decision": "a second approval"})
    w.head_wake()
    if w.transfer_in_progress() or w.sends or not w.head_hold or w.head_hold[1] != third:
        out.append(f"a recovered transfer still read as stopped: sends {w.sends}, "
                   f"Head hold {w.head_hold}")
    # a commit with the custody message and no started reply
    w = StopWorld("record-not-posted", False, True, True, True, False, mutants=mutants)
    w.push_and_stop(started=False)
    w.head_wake()
    w.old_recheck()
    if w.transfer_in_progress() or w.sends:
        out.append("a custody message with no started reply was treated as a transfer")
    if not w.handed_back:
        out.append("with no started reply the old Merger skipped the failed-gate rule")
    # a started reply naming another session ID than the custody commit's message
    w = StopWorld("record-not-posted", False, True, True, True, False, mutants=mutants)
    w.push_and_stop(started_sid=OTHER_SID_STOP)
    w.head_wake()
    w.old_recheck()
    if w.transfer_in_progress() or w.sends or not w.handed_back:
        out.append("a started reply for another session ID backed the custody commit")
    # a transfer hold that names another commit than the PR's head, with a record at the head
    w = StopWorld("record-unreadable", True, True, True, True, False, mutants=mutants)
    w.push_and_stop()
    w.hold_sha = "f" * 40
    w.head_wake()
    if w.transfer_in_progress() or w.sends or not w.head_hold or w.head_hold[1] != NEW:
        out.append(f"a hold naming another commit kept the transfer reading: sends {w.sends}, "
                   f"Head hold {w.head_hold}")
    # a hold that names the PR's head, but that head is no custody commit (a push on top of it),
    # with a record at the head: the record decides, not the hold
    w = StopWorld("pushed-over", True, True, True, True, False, mutants=mutants)
    w.push_and_stop()
    w.hold_sha = H2
    w.pr.records.append({"key": f"acme/widgets#7@{H2}", "head": H2, "merger": NEW,
                         "transferred_from": KEY0, "decision": RECEIPT})
    w.head_wake()
    if w.transfer_in_progress() or w.sends or not w.head_hold or w.head_hold[1] != NEW:
        out.append(f"a hold on a head that is no custody commit kept the transfer reading: "
                   f"sends {w.sends}, Head hold {w.head_hold}")
    return out


HOLD_CASES = {
    "a transfer stops after its custody push: one holder, no conflicting Head hold, recovery":
        case_transfer_stops,
    "a completed transfer is no stopped transfer": case_completed_transfer_is_no_hold,
}

# --------------------------------------------------- the new Merger's handoff after a transfer
#
# dv:director-mode, "An exceptional transfer of merge custody", step 5; dv:manager-mode, "The
# merge handoff", step 1. Delivery is modelled: SendMessage reaches whoever answers a `from`
# address or ListAgents name when it is sent, while Orca mail to `orca_session_id:<id>` reaches
# that session only. The record, the transfer request and David's approval name one session ID.

VERIFIED_SID, OTHER_SID = "sid-verified-director", "sid-other"
HANDOFF_MUTANTS = ("sendmessage", "other-address")


class Net:
    def __init__(self, rebound: bool):
        # the new Merger's `from` address and ListAgents name, as the Manager last saw them; after
        # a restart another session answers them (rebound)
        self.alias_owner = OTHER_SID if rebound else NEW_SID
        self.open = {NEW_SID, VERIFIED_SID, OTHER_SID, OLD_SID}
        self.inbox = {s: [] for s in self.open}

    def deliver(self, kind, to, body):
        if kind == "orca-mail" and to.startswith("orca_session_id:"):
            sid = to.split(":", 1)[1]
            if sid in self.open:
                self.inbox[sid].append((kind, body))
                return True
            return False
        if kind == "sendmessage":
            self.inbox[self.alias_owner].append((kind, body))
            return True
        return False


def transfer_handoff(net: Net, request_sid, approval_sid, mutants=()):
    """The Manager's steps 4 and 5 after a custody push read back OPEN. Returns the record, or None
    when the request and approval don't name one session ID (the transfer ends at step 1)."""
    if request_sid != approval_sid or not request_sid:
        return None
    record = {"key": KEY1, "head": H1, "merger_sid": request_sid, "transferred_from": KEY0,
              "decision": f"David's approval naming orca_session_id:{approval_sid}"}
    body = {"key": KEY1, "record": "link", "transferred_from": KEY0}
    if "sendmessage" in mutants:
        net.deliver("sendmessage", "from-address-of-new-merger", body)
    elif "other-address" in mutants:  # the Manager's verified Director, not the recorded Merger
        net.deliver("orca-mail", f"orca_session_id:{VERIFIED_SID}", body)
    else:
        net.deliver("orca-mail", f"orca_session_id:{record['merger_sid']}", body)
    return record


def merger_takes(net: Net, sid: str, record) -> bool:
    """dv:director-mode, "Merge and clean up": a handoff that reached this session is its to merge
    only when the record's Merger address is its own session ID."""
    return any(body["key"] == record["key"] for _, body in net.inbox[sid]) \
        and record["merger_sid"] == sid


def case_new_merger_handoff(mutants):
    out = []
    for rebound in (False, True):
        net = Net(rebound)
        rec = transfer_handoff(net, NEW_SID, NEW_SID, mutants)
        takers = [s for s in sorted(net.open) if merger_takes(net, s, rec)]
        got = {s for s, msgs in net.inbox.items() if msgs}
        if takers != [NEW_SID]:
            out.append(f"rebound={rebound}: the handoff was taken by {takers}, expected only the new "
                       "Merger's recorded session")
        if got - {NEW_SID}:
            out.append(f"rebound={rebound}: the handoff reached {sorted(got - {NEW_SID})}")
        kinds = {k for msgs in net.inbox.values() for k, _ in msgs}
        if kinds - {"orca-mail"}:
            out.append(f"rebound={rebound}: sent by {sorted(kinds)}, not Orca mail alone")
    # the request and David's approval must name the record's session ID, or nothing is posted
    for req, appr in ((NEW_SID, OTHER_SID), (NEW_SID, None), (None, None)):
        net = Net(False)
        if transfer_handoff(net, req, appr, mutants) is not None or any(net.inbox.values()):
            out.append(f"request {req} and approval {appr}: a record was posted or a handoff sent")
    return out


HANDOFF_CASES = {
    "a completed transfer's handoff goes by Orca mail to the recorded session ID":
        case_new_merger_handoff,
}


def run_cases(cases, argv, known) -> int:
    mutants, i = [], 0
    while i < len(argv):
        if argv[i] == "--mutant" and i + 1 < len(argv) and argv[i + 1] in known:
            mutants.append(argv[i + 1])
            i += 2
        else:
            print(f"unknown argument {argv[i]}")
            return 2
    failed = 0
    for name, f in cases.items():
        problems = f(mutants)
        print(("ok   " if not problems else "FAIL ") + name)
        for p in problems:
            print("     " + p)
        failed += bool(problems)
    return 1 if failed else 0


def cmd_transfer_hold(argv: list) -> int:
    return run_cases(HOLD_CASES, argv, HOLD_MUTANTS)


def cmd_transfer_handoff(argv: list) -> int:
    return run_cases(HANDOFF_CASES, argv, HANDOFF_MUTANTS)


# ------------------------------------------------------------------------------- the verifier

REQUESTS = [
    {"key": KEY0, "new_head": H1, "new_merger": NEW, "decision": RECEIPT},
    {"key": KEY0, "new_head": H1, "new_merger": NEW, "decision": RECEIPT, "verified": True,
     "head_decision": "approve", "enabled": True, "allowed": True},
    {}, [], None, "yes", 0, {"decision": "x" * 100000},
]


def run_verifier(path: Path, payload, *, stdin_text=None, extra=()):
    with tempfile.TemporaryDirectory(prefix="custody-ver-") as d:
        f = Path(d) / "request.json"
        if stdin_text is None:
            f.write_text(json.dumps(payload))
        args = ["--request", "-" if stdin_text is not None else str(f), *extra]
        return subprocess.run([sys.executable, "-I", str(path), *args],
                              input=stdin_text, capture_output=True, text=True, timeout=60)


def cmd_verifier(argv: list) -> int:
    path = Path(argv[1]) if len(argv) > 1 and argv[0] == "--verifier" else VERIFIER
    bad = []
    for req in REQUESTS:
        p = run_verifier(path, req)
        if p.returncode != 5 or not p.stdout.startswith("REFUSED"):
            bad.append(f"{str(req)[:60]}: exit {p.returncode}: {p.stdout.strip()[:80]}")
    for text in ("", "not json", "{", '{"a": 1}'):
        p = run_verifier(path, None, stdin_text=text)
        if p.returncode != 5 or not p.stdout.startswith("REFUSED"):
            bad.append(f"stdin {text!r}: exit {p.returncode}: {p.stdout.strip()[:80]}")
    p = subprocess.run([sys.executable, "-I", str(path), "--request", "/nonexistent/request.json"],
                       capture_output=True, text=True, timeout=60)
    if p.returncode != 5 or not p.stdout.startswith("REFUSED"):
        bad.append(f"missing file: exit {p.returncode}")
    p = subprocess.run([sys.executable, "-I", str(path)], capture_output=True, text=True, timeout=60)
    if p.returncode != 2:
        bad.append(f"no argument: exit {p.returncode}, expected 2")
    p = subprocess.run([sys.executable, "-I", str(path), "-h"], capture_output=True, text=True,
                       timeout=60)
    if p.returncode != 2:
        bad.append(f"-h: exit {p.returncode}, expected 2 (a refusal)")
    for b in bad:
        print("FAIL " + b)
    print("verifier: " + ("FAIL" if bad else "ok: every request refused, exit 5, never 0"))
    return 1 if bad else 0


# --------------------------------------------------------------------------- the whole run

def mutate(root: Path, rel: str, old: str, new: str) -> str | None:
    f = root / rel
    text = f.read_text(encoding="utf-8")
    if text.count(old) != 1:
        return f"{rel}: expected exactly one `{old}`, found {text.count(old)}"
    f.write_text(text.replace(old, new), encoding="utf-8")
    return None


FEATURE_FLAG = " --squash --match-head-commit <the reviewed head>"
RELEASE_FLAG = " --squash --match-head-commit <that head>"


def run_self(*args):
    return subprocess.run([sys.executable, str(Path(__file__).resolve()), *map(str, args)],
                          capture_output=True, text=True, timeout=300)


def main(argv: list) -> int:
    if argv:
        cmd = {"tripwire": cmd_tripwire, "interleavings": cmd_interleavings,
               "verifier": cmd_verifier, "transfer-hold": cmd_transfer_hold,
               "transfer-handoff": cmd_transfer_handoff}.get(argv[0])
        if cmd is None:
            print(f"unknown subcommand {argv[0]}")
            return 2
        return cmd(argv[1:])
    failures = []

    def check(name, ok, detail=""):
        print(("ok   " if ok else "FAIL ") + name)
        if not ok:
            failures.append(name + (f"\n     {detail}" if detail else ""))

    # the real tree and the real verifier pass
    for sub in ("tripwire", "interleavings", "verifier", "transfer-hold", "transfer-handoff"):
        p = run_self(sub)
        check(f"{sub} exits 0 at this head", p.returncode == 0, p.stdout[-600:])

    # tripwire mutants: a scratch copy of plugins/dv with one merge command changed
    scratch = Path(tempfile.mkdtemp(prefix="custody-mutant-"))
    try:
        tree_mutants = (
            ("the flag dropped from the feature merge", str(DIRECTOR), FEATURE_FLAG, " --squash"),
            ("the flag dropped from the release merge", str(DIRECTOR), RELEASE_FLAG, " --squash"),
            ("`--auto` added to the feature merge", str(DIRECTOR), FEATURE_FLAG, FEATURE_FLAG + " --auto"),
            ("`--auto` added to the release merge", str(DIRECTOR), RELEASE_FLAG, RELEASE_FLAG + " --auto"),
            ("the flag given no value", str(DIRECTOR), FEATURE_FLAG, " --squash --match-head-commit"),
        )
        for i, (what, rel, old, new) in enumerate(tree_mutants):
            root = scratch / f"tree{i}"
            shutil.copytree(REPO_ROOT / "plugins" / "dv", root / "plugins" / "dv",
                            ignore=shutil.ignore_patterns(*SKIP_DIRS))
            err = mutate(root, rel, old, new)
            if err:
                check(f"mutant ({what}): its text is there exactly once", False, err)
                continue
            p = run_self("tripwire", root)
            check(f"mutant ({what}): the tripwire exits non-zero", p.returncode == 1, p.stdout[-300:])

        # verifier mutant: a scratch copy that accepts
        vdir = scratch / "verifier"
        vdir.mkdir()
        mutant = vdir / "transfer_authority.py"
        shutil.copy(VERIFIER, mutant)
        err = mutate(vdir, "transfer_authority.py", "allowed=False", "allowed=True")
        if err:
            check("mutant (the verifier accepts): its text is there exactly once", False, err)
        else:
            for sub, args in (("verifier", ["--verifier"]), ("interleavings", ["--verifier"])):
                p = run_self(sub, *args, mutant)
                check(f"mutant (the verifier accepts): `{sub}` exits non-zero", p.returncode == 1,
                      p.stdout[-300:])
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    # model mutants
    for flag, what in (("ignore-sha", "merge ignores the SHA"),
                       ("push-authorizes", "a push alone authorizes the new owner"),
                       ("no-conflict-check", "the new owner merges past a conflicting handoff"),
                       ("accept-any-decision", "the new owner merges on a lost or unverifiable decision"),
                       ("no-fresh-review", "the new owner merges with no fresh pass and CI")):
        p = run_self("interleavings", "--mutant", flag)
        check(f"mutant ({what}): `interleavings` exits non-zero", p.returncode == 1, p.stdout[-300:])
    for flag, what in (("no-transfer-hold", "the transfer-hold rule dropped"),
                       ("head-names-old-merger", "the Head's wake names the old Merger as holder"),
                       ("no-recovery", "the Head's wake neither re-sends nor holds for David"),
                       ("old-merger-hands-back", "the old Merger posts a hold and hands the PR back"),
                       ("manager-silent", "the Manager that pushed posts no transfer hold"),
                       ("resend-old-key", "the Head's re-send goes under the old key"),
                       ("no-started-reply", "no started reply before the push"),
                       ("commit-alone-is-evidence", "a custody message alone counts as a transfer"),
                       ("superseded-names-old-merger",
                        "the Head's hold names the old Merger after a later record"),
                       ("any-started-id", "a started reply for another session ID counts"),
                       ("any-hold-sha", "a transfer hold for another commit counts"),
                       ("hold-head-not-custody",
                        "a hold on a head that is no custody commit counts")):
        p = run_self("transfer-hold", "--mutant", flag)
        check(f"mutant ({what}): `transfer-hold` exits non-zero", p.returncode == 1, p.stdout[-300:])
    for flag, what in (("sendmessage", "the new Merger's handoff sent by SendMessage"),
                       ("other-address", "the new Merger's handoff sent to another session ID")):
        p = run_self("transfer-handoff", "--mutant", flag)
        check(f"mutant ({what}): `transfer-handoff` exits non-zero", p.returncode == 1,
              p.stdout[-300:])

    print()
    if failures:
        print(f"{len(failures)} failure(s):")
        for f in failures:
            print(" - " + f)
        return 1
    print("all merge-custody checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
