#!/usr/bin/env python3
"""The authority check for an exceptional transfer of a ready PR's merge custody
(dv:director-mode, "An exceptional transfer of merge custody").

Transfers are DISABLED. This script refuses every request, whatever it says: `decide` never
allows. A transfer needs its own separate approval from David, and no Head receipt (a VERIFIED
result of head_decision_check.py) authorizes one. A later change turns transfers on by replacing
`decide`; until then a Director or Manager that runs this script gets a refusal and moves nothing.

Offline: it reads one JSON file (`--request <file>`, or `-` for stdin), makes no network call and
no write, and prints one line.

  exit 5, `REFUSED: <reason>`: the only exit for a request, readable or not, an empty or
          malformed one included. Anything but exit 0 is a refusal.
  exit 0 never happens while transfers are disabled.
  exit 2: a bad argument, `-h` included (also a refusal).

    python3 -I plugins/dv/skills/director-mode/scripts/transfer_authority.py --request <file>
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass

EXIT_REFUSED = 5
REASON = ("transfers of merge custody are disabled; a transfer needs its own separate approval "
          "from David, and no Head receipt authorizes one, so no request is authorized and "
          "nothing moves")


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def decide(request) -> Decision:
    """Refuse every request. `request` is ignored on purpose: no field of it can authorize."""
    return Decision(allowed=False, reason=REASON)


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], add_help=False)
    ap.add_argument("--request", required=True, help="a JSON file, or - for stdin")
    args = ap.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.request == "-" else open(args.request, encoding="utf-8").read()
        request = json.loads(raw)
    except Exception:  # unreadable or malformed: still decided by the same refusal
        request = None
    d = decide(request)
    print(("ALLOWED: " if d.allowed else "REFUSED: ") + d.reason)
    return 0 if d.allowed else EXIT_REFUSED


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except SystemExit:
        raise
    except Exception as e:  # a crash is a refusal, never a pass
        print(f"REFUSED: unexpected error ({type(e).__name__})")
        sys.exit(EXIT_REFUSED)
