import json
from datetime import timedelta

import pytest

from tests.helpers import NOW, answer, decide_case
from triage.lib.errors import AppError
from triage.models import Action
from triage.services.actions import Actions, fingerprint

SERVICES = {"orders": {}}
DEPLOYMENTS = [{"id": "DEP-1", "service": "orders", "deployed_at": "2026-12-22T09:00:00Z"},
               {"id": "DEP-2", "service": "orders", "deployed_at": "2026-12-22T11:00:00Z"},
               {"id": "DEP-3", "service": "payments", "deployed_at": "2026-12-22T11:30:00Z"}]


@pytest.fixture
def actions(tmp_path):
    return Actions(tmp_path / "outbox.jsonl")


def waiting(name="roll_back_deployment", target="DEP-2"):
    action = Action(id="A1", name=name, target=target, reason="x", status="waiting")
    action.fingerprint = fingerprint("run-1", action)
    return action


def approve(actions, action, person="Asha", minutes=5, risks=(), deployments=DEPLOYMENTS):
    actions.approve("run-1", "R-1", action, person, suggested_at=NOW, now=NOW + timedelta(minutes=minutes),
                    risks=list(risks), services=SERVICES, deployments=deployments)


def sent(actions):
    return [json.loads(x) for x in actions.outbox.read_text().splitlines()] if actions.outbox.exists() else []


def refused(actions, code, call, already_sent=0):
    with pytest.raises(AppError) as e:
        call()
    assert e.value.code == code and len(sent(actions)) == already_sent


def test_approved_action_runs_once_and_names_the_person(actions):
    action = waiting()
    approve(actions, action, minutes=30)
    assert action.status == "done" and sent(actions)[0]["approved_by"] == "Asha"
    refused(actions, "E-104", lambda: approve(actions, action), already_sent=1)


def test_refused_without_a_name(actions):
    refused(actions, "E-103", lambda: approve(actions, waiting(), person="  "))


def test_refused_after_30_minutes(actions):
    refused(actions, "E-105", lambda: approve(actions, waiting(), minutes=30.1))


def test_refused_if_changed(actions):
    action = waiting()
    action.target = "DEP-3"
    refused(actions, "E-106", lambda: approve(actions, action))


def test_refused_if_a_newer_deployment_exists(actions):
    refused(actions, "E-107", lambda: approve(actions, waiting(target="DEP-1")))
    refused(actions, "E-107", lambda: approve(actions, waiting(target="DEP-9")))


def test_refused_for_an_unknown_service(actions):
    refused(actions, "E-108", lambda: approve(actions, waiting("restart_service", "database")))


def test_refused_to_lower_a_protected_risk(actions):
    refused(actions, "E-109", lambda: approve(actions, waiting("lower_severity", "R-1"), risks=["data_loss"]))


def test_refused_if_not_on_the_list(actions):
    refused(actions, "E-101", lambda: approve(actions, waiting("close_incident", "INC-1")))
    refused(actions, "E-101", lambda: actions.run_automatic("run-1", "R-1", waiting("close_incident", "INC-1")))


def test_high_impact_action_cannot_run_automatically(actions):
    refused(actions, "E-102", lambda: actions.run_automatic("run-1", "R-1", waiting()))


def test_rejected_action_cannot_be_approved_later(actions):
    action = waiting()
    actions.reject("run-1", action, "Asha")
    refused(actions, "E-104", lambda: approve(actions, action))


def test_start_runs_safe_actions_and_leaves_the_rest_waiting(actions, capsys):
    decision, _ = decide_case("02_likely_regression", answer(type="regression", urgency="P2", suggested_actions=[
        {"action": "roll_back_deployment", "target": "DEP-105", "reason": "x", "evidence_ids": ["DEP-105"]}]))
    actions.start("run-1", "R-1", decision)
    assert {a.name: a.status for a in decision.actions} == {
        "create_jira_ticket": "done", "email_on_call": "done", "roll_back_deployment": "waiting"}
    assert [x["action"] for x in sent(actions)] == ["create_jira_ticket", "email_on_call"]
    assert "Orders failing" not in capsys.readouterr().err  # logs never hold report text
