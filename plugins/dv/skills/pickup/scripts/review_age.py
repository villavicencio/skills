#!/usr/bin/env python3
"""Render Pickup's stale-In-Review lines from `get_issue` output.

Reads a JSON array (or one JSON object) of Linear issue objects on standard
input. Each object needs `id`, `url`, `status`, `stateHistory` and `attachments`;
the script prints:

- a Needs you line for every ticket proven to be in its current In Review spell
  for more than 72 hours; and
- an Unverified In Review age note for a ticket whose status is In Review but
  whose stateHistory does not prove the current spell.

It reads no other ticket, writes nothing, and guesses no age. `--now` fixes the
current time for focused fixture checks; otherwise it uses the current UTC time.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone

THRESHOLD = timedelta(hours=72)
PR_URL = re.compile(r"^https://github\.com/([^/\s]+)/([^/\s]+)/pull/(\d+)(?:[/?#].*)?$")


def parse_time(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def ticket_label(ticket, fallback_id):
    ident = ticket.get("id") if isinstance(ticket.get("id"), str) else fallback_id
    url = ticket.get("url") if isinstance(ticket.get("url"), str) else ""
    if url:
        return f"[{ident}]({url})", ident, url
    return ident, ident, ""


def linked_prs(attachments):
    found = []
    if not isinstance(attachments, list):
        return found
    seen = set()
    for attachment in attachments:
        url = attachment.get("url") if isinstance(attachment, dict) else None
        if not isinstance(url, str):
            continue
        match = PR_URL.match(url)
        if not match or url in seen:
            continue
        seen.add(url)
        repo = match.group(2)
        number = match.group(3)
        found.append((repo, number, url))
    return found


def pr_text(attachments):
    prs = linked_prs(attachments)
    if not prs:
        return "no linked PR"
    links = [f"[{repo}#{number}]({url})" for repo, number, url in prs]
    noun = "PR" if len(links) == 1 else "PRs"
    return f"{noun} " + ", ".join(links)


def days_text(elapsed):
    # Round up to one decimal so a qualifying spell is never shown as fewer
    # whole calendar days than it has lasted.
    tenths = math.ceil(elapsed.total_seconds() * 10 / 86400)
    days = tenths / 10
    return f"{days:g}"


def classify(ticket, now, fallback_id):
    label, _ident, _url = ticket_label(ticket, fallback_id)

    def unverified(reason):
        return ("unverified", f"- {label}: In Review age unverified — {reason}")

    status = ticket.get("status")
    if not isinstance(status, str) or not status:
        return unverified("status missing")
    if status != "In Review":
        return None

    history = ticket.get("stateHistory")
    if not isinstance(history, list) or not history:
        return unverified("get_issue returned no stateHistory")
    open_entries = [
        entry
        for entry in history
        if isinstance(entry, dict) and "endedAt" in entry and entry["endedAt"] is None
    ]
    if len(open_entries) != 1:
        return unverified(
            "no open stateHistory entry"
            if not open_entries
            else "more than one open stateHistory entry"
        )
    entry = open_entries[0]
    state = entry.get("state")
    name = state.get("name") if isinstance(state, dict) else None
    if not isinstance(name, str):
        return unverified("open stateHistory entry has no state name")
    if name != "In Review":
        return unverified(f"open stateHistory entry is {name}, not In Review")
    started = parse_time(entry.get("startedAt"))
    if started is None:
        return unverified("open In Review entry has no readable startedAt")
    if started > now:
        return unverified("In Review startedAt is after now")

    elapsed = now - started
    if elapsed <= THRESHOLD:
        return None
    line = f"- {label} — {days_text(elapsed)} days In Review; {pr_text(ticket.get('attachments'))}"
    return ("stale", line)


def render(tickets, now):
    if isinstance(tickets, dict):
        tickets = [tickets]
    if not isinstance(tickets, list):
        raise ValueError("input must be a JSON array or object of get_issue objects")
    stale, unverified = [], []
    for index, ticket in enumerate(tickets):
        if not isinstance(ticket, dict):
            unverified.append(f"- (entry {index + 1}): In Review age unverified — not an object")
            continue
        result = classify(ticket, now, f"(entry {index + 1})")
        if not result:
            continue
        kind, line = result
        (stale if kind == "stale" else unverified).append(line)
    sections = []
    if stale:
        sections.append("Needs you:\n" + "\n".join(stale))
    if unverified:
        sections.append("Unverified In Review age (not a stale flag):\n" + "\n".join(unverified))
    return "\n\n".join(sections)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--now", help="current time as an ISO 8601 timestamp with timezone")
    args = parser.parse_args(argv)
    if args.now is None:
        now = datetime.now(timezone.utc)
    else:
        now = parse_time(args.now)
        if now is None:
            print("review_age: --now must be an ISO 8601 timestamp with timezone", file=sys.stderr)
            return 2
    try:
        tickets = json.load(sys.stdin)
    except (ValueError, UnicodeError) as exc:
        print(f"review_age: input is not valid JSON: {exc}", file=sys.stderr)
        return 2
    try:
        output = render(tickets, now)
    except ValueError as exc:
        print(f"review_age: {exc}", file=sys.stderr)
        return 2
    if output:
        print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
