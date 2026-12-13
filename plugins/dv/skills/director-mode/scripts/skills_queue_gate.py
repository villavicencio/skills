#!/usr/bin/env python3
"""Evaluate verified observations for one edge of the approved Skills queue."""

import json
import sys


def decide(evidence):
    """Return the next action. Missing evidence keeps the queue waiting."""
    if evidence.get("bound_to_queue") is not True:
        return "hold"
    if evidence.get("start_record") == "started":
        return "replay"
    if evidence.get("start_record") != "clear":
        return "reconcile"
    if (
        evidence.get("ownership_clear") is not True
        or evidence.get("predecessor_finished") is not True
        or evidence.get("next_eligible") is not True
    ):
        return "hold"

    bypass = evidence.get("explicit_bypass_verified") is True
    if evidence.get("predecessor_done") is not True and not bypass:
        return "hold"

    relation = evidence.get("blocking_relation")
    if relation == "absent":
        return "reserve"
    if relation == "present" and (
        evidence.get("blocking_condition_met") is True or bypass
    ):
        return "reconcile_dependency"
    return "hold"


if __name__ == "__main__":
    try:
        observations = json.load(sys.stdin)
        if not isinstance(observations, dict):
            raise ValueError("expected an observation object")
    except ValueError as error:
        sys.exit(f"Queue evidence is unreadable: {error}")
    print(decide(observations))
