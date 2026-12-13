"""Exercise handoff decisions with disposable evidence and no live writes."""

import json
from pathlib import Path
import subprocess
import sys
import unittest


GATE = (
    Path(__file__).resolve().parents[2]
    / "plugins/dv/skills/director-mode/scripts/skills_queue_gate.py"
)
ELIGIBLE = {
    "bound_to_queue": True,
    "start_record": "clear",
    "ownership_clear": True,
    "predecessor_finished": True,
    "predecessor_done": True,
    "next_eligible": True,
    "blocking_relation": "absent",
}


class SkillsQueueGateTests(unittest.TestCase):
    def check(self, action, **changes):
        result = subprocess.run(
            [sys.executable, "-I", str(GATE)],
            input=json.dumps({**ELIGIBLE, **changes}),
            text=True,
            capture_output=True,
            check=True,
            timeout=5,
        )
        self.assertEqual(result.stdout.strip(), action)

    def test_same_edge_from_watch_and_director(self):
        self.check("reserve")
        self.check("replay", start_record="started", ownership_clear=False)
        self.check("reconcile", start_record="uncertain")
        self.check("hold", bound_to_queue=False)

    def test_conditions_and_scope(self):
        self.check("hold", predecessor_done=False, blocking_condition_met=True)
        self.check("hold", ownership_clear=False)
        self.check("hold", predecessor_finished=False)
        self.check("hold", next_eligible=False)

    def test_dependency_reconciliation(self):
        self.check("hold", blocking_relation="present")
        self.check(
            "reconcile_dependency",
            blocking_relation="present",
            blocking_condition_met=True,
        )
        self.check(
            "reconcile_dependency",
            predecessor_done=False,
            blocking_relation="present",
            explicit_bypass_verified=True,
        )
        self.check("reserve", predecessor_done=False, explicit_bypass_verified=True)
        self.check("hold", blocking_relation=None)


if __name__ == "__main__":
    unittest.main()
