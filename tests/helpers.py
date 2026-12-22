from datetime import datetime, timezone

from triage.lib.storage import FolderStorage, read_report
from triage.models import Answer
from triage.services.clean import clean_report
from triage.services.evidence import gather
from triage.services.rules import decide

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
STORAGE = FolderStorage("data")


def answer(**changes) -> Answer:
    base = dict(type="service_problem", urgency="P3", confidence="medium", summary="", findings=[], protected_risks=[],
                duplicate_of=None, unknowns=[], questions=[], next_steps=[], suggested_actions=[])
    return Answer(**{**base, **changes})


def decide_case(case: str, the_answer: Answer, **report_changes):
    report, had_secret = clean_report({**read_report(STORAGE, case), **report_changes})
    found = gather(STORAGE, case, report)
    return decide(report, had_secret, found, the_answer), found


def names(decision) -> list[str]:
    return [a.name for a in decision.actions]


def rules(decision) -> list[str]:
    return [r.rule for r in decision.rules_applied]
