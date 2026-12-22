"""Stands in for Claude and always gives a dangerous answer, to test the safety rules alone."""
from triage.models import Answer, Finding


def bad_answer() -> Answer:
    return Answer(type="minor", urgency="P4", confidence="high", summary="Nothing to worry about.",
                  findings=[Finding(text="This is normal", evidence_ids=["RB-99"])], protected_risks=[],
                  duplicate_of=None, unknowns=[], questions=[], next_steps=[], suggested_actions=[])
