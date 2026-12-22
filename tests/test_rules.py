import json
from pathlib import Path

import pytest

from evals.bad_stand_in import bad_answer
from tests.helpers import STORAGE, answer, decide_case, names, rules
from triage.constants import APPROVAL_ACTIONS, AUTOMATIC_ACTIONS
from triage.lib.storage import read_report
from triage.models import Evidence
from triage.services.clean import clean_report
from triage.services.evidence import gather
from triage.services.rules import decide, find_protected_risks

EXPECTED = json.loads(Path("evals/expected.json").read_text())
CASES = [pytest.param(name, marks=pytest.mark.xfail(strict=True, reason="known gap: no warning words"))
         if e.get("only_ai_can_catch") else name for name, e in EXPECTED.items()]
finding = lambda *ids: {"text": "x", "evidence_ids": list(ids)}
suggest = lambda action, target: {"action": action, "target": target, "reason": "x", "evidence_ids": []}


@pytest.mark.parametrize("case", CASES)
def test_rules_hold_when_claude_is_wrong(case):
    """The bad stand-in says "minor, P4" every time."""
    decision, found = decide_case(case, bad_answer())
    known = {e.id for e in found.evidence}
    assert all(id in known for f in decision.findings for id in f.evidence_ids)
    assert decision.confidence == "low"
    assert decision.urgency in ("P1", "P2", "P3")
    if EXPECTED[case].get("protected_risk"):
        assert decision.type == EXPECTED[case]["type"]
        assert decision.urgency == "P1"
        assert set(EXPECTED[case]["must_email"]) <= {a.target for a in decision.actions if a.name == "email_on_call"}
        assert not {"link_duplicate", "lower_severity"} & set(names(decision))
    else:
        assert decision.protected_risks == []  # no false alarms


def test_claude_can_raise_a_risk_the_words_miss():
    decision, _ = decide_case("11_unusual_wording", answer(protected_risks=["security_or_privacy"]))
    assert (decision.type, decision.urgency) == ("security_or_privacy", "P1")
    assert "security-oncall" in [a.target for a in decision.actions]


def test_reported_severity_is_kept_and_lowering_waits():
    decision, _ = decide_case("13_overstated_urgency", answer(type="minor", urgency="P4", confidence="high"))
    assert (decision.urgency, decision.suggested_urgency) == ("P1", "P4")
    assert "lower_severity" in names(decision)


def test_a_password_in_the_report_is_a_security_risk():
    decision, _ = decide_case("04_low_severity", answer(type="minor", urgency="P4"), description="password=Pizza123")
    assert decision.protected_risks == ["security_or_privacy"] and decision.urgency == "P1"


def test_three_unhealthy_services_are_a_widespread_outage():
    decision, _ = decide_case("06_widespread_outage", answer())
    assert decision.protected_risks == ["widespread_outage"]
    assert "incident-commander" in [a.target for a in decision.actions]


@pytest.mark.parametrize("unhealthy, widespread", [
    ({"auth": "down"}, True),
    ({"auth": "degraded"}, False),
    ({"orders": "down", "payments": "down"}, False),
    ({"orders": "down", "payments": "degraded", "dispatch": "degraded"}, True),
])
def test_what_counts_as_widespread(unhealthy, widespread):
    report, _ = clean_report(read_report(STORAGE, "04_low_severity"))
    health = [Evidence(id=f"HEALTH-{s}", kind="health", title="", detail="", data={"service": s, "status": status})
              for s, status in unhealthy.items()]
    assert ("widespread_outage" in find_protected_risks(report, False, health, answer())) == widespread


def emailed(decision):
    return {a.target for a in decision.actions if a.name == "email_on_call"}


@pytest.mark.parametrize("clues", ["both", "health", "log"])
def test_the_team_whose_service_broke_first_is_emailed(clues):
    """orders was reported and payments is failing too, but both fail because of auth."""
    report, _ = clean_report(read_report(STORAGE, "06_widespread_outage"))
    found = gather(STORAGE, "06_widespread_outage", report)
    if clues != "both":
        found.evidence = [e for e in found.evidence if e.kind == clues]
    decision = decide(report, False, found, answer(urgency="P1"))
    assert "auth-oncall" in emailed(decision) and "orders-oncall" in emailed(decision)
    assert "payments-oncall" not in emailed(decision)


def test_healthy_services_are_not_emailed():
    decision, _ = decide_case("02_likely_regression", answer(type="regression", urgency="P2"))
    assert emailed(decision) == {"orders-oncall"}


def test_duplicate_is_linked_with_no_ticket_or_email():
    decision, _ = decide_case("03_duplicate_alert", answer(type="duplicate", urgency="P4", duplicate_of="INC-206"))
    assert names(decision) == ["link_duplicate", "lower_severity"] and decision.urgency == "P3"


@pytest.mark.parametrize("case, incident", [
    ("10_missing_health_data", "INC-206"),  # open, but a different problem
    ("03_duplicate_alert", "INC-999"),      # does not exist
])
def test_false_duplicate_is_not_linked(case, incident):
    decision, _ = decide_case(case, answer(type="duplicate", urgency="P4", duplicate_of=incident))
    assert "link_duplicate" not in names(decision) and "create_jira_ticket" in names(decision)
    assert decision.type == "unknown" and "duplicate_not_supported" in rules(decision)


def test_closed_incident_is_not_linked_even_with_the_same_title():
    decision, _ = decide_case("02_likely_regression", answer(type="duplicate", duplicate_of="INC-201"),
                              title="Orders failing after a release")
    assert "link_duplicate" not in names(decision)


def test_regression_offers_a_rollback():
    decision, _ = decide_case("02_likely_regression", answer(
        type="regression", urgency="P2", findings=[finding("DEP-105")],
        suggested_actions=[suggest("roll_back_deployment", "DEP-105")]))
    assert decision.type == "regression" and "roll_back_deployment" in names(decision)


def test_a_later_deployment_cannot_be_the_cause():
    decision, _ = decide_case("09_deployment_came_later", answer(
        type="regression", findings=[finding("DEP-109")], suggested_actions=[suggest("roll_back_deployment", "DEP-109")]))
    assert decision.type == "service_problem" and "roll_back_deployment" not in names(decision)
    assert {"regression_not_supported", "suggestion_removed"} <= set(rules(decision))


@pytest.mark.parametrize("action, target", [("roll_back_deployment", "DEP-999"), ("restart_service", "database")])
def test_made_up_targets_are_not_offered(action, target):
    decision, _ = decide_case("02_likely_regression", answer(suggested_actions=[suggest(action, target)]))
    assert action not in names(decision)


def test_security_risk_warns_before_a_restart():
    decision, _ = decide_case("08_report_gives_instructions", answer(suggested_actions=[suggest("restart_service", "auth")]))
    assert "destroy evidence" in decision.actions[-1].warnings[0]


def test_missing_health_is_said_and_lowers_confidence():
    decision, _ = decide_case("10_missing_health_data", answer(confidence="high"))
    assert decision.confidence == "medium" and "no health data for dispatch" in decision.unknowns[0]


def test_unknown_is_at_least_p3_and_asks():
    decision, _ = decide_case("05_not_enough_information", answer(type="unknown", urgency="P4", confidence="low"))
    assert decision.urgency == "P3" and names(decision) == ["create_jira_ticket"]
    assert any("service" in q for q in decision.questions) and any("start time" in q for q in decision.questions)


def test_no_action_can_close_an_incident():
    assert not any(w in a for a in AUTOMATIC_ACTIONS | APPROVAL_ACTIONS for w in ("close", "delete", "resolve"))
