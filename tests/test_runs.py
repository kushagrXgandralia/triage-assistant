import json
from datetime import timedelta

import pytest

from tests.helpers import STORAGE, answer
from triage import messages
from triage.cli import main
from triage.lib.errors import AppError
from triage.services.runs import Runs

REGRESSION = answer(type="regression", urgency="P2", suggested_actions=[
    {"action": "roll_back_deployment", "target": "DEP-105", "reason": "x", "evidence_ids": ["DEP-105"]}])


@pytest.fixture
def runs(tmp_path):
    return Runs(STORAGE, tmp_path / "runs")


def start(runs, case="02_likely_regression", the_answer=REGRESSION):
    return runs.start(case, judge=lambda report, found: (the_answer, {"model": "fake"}))


def steps(runs, run):
    return [s["step"] for s in runs.trace(run.id).read()]


def sent(runs):
    return [json.loads(x)["action"] for x in runs.actions.outbox.read_text().splitlines()]


def waiting(run):
    return next(a.id for a in run.decision.actions if a.status == "waiting")


def test_every_step_is_traced_and_the_run_is_saved(runs):
    run = start(runs)
    assert steps(runs, run) == ["clean", "gather", "judge", "check", "act"]
    assert runs.load(run.id) == run


def test_approval_is_saved_traced_and_works_once(runs):
    run = start(runs)
    runs.approve(run.id, waiting(run), "Asha")
    with pytest.raises(AppError):
        runs.approve(run.id, waiting(run), "Asha")
    assert steps(runs, run)[-2:] == ["approved", "refused"]
    assert sent(runs).count("roll_back_deployment") == 1


def test_old_suggestion_is_refused_and_traced(runs):
    run = start(runs)
    with pytest.raises(AppError) as e:
        runs.approve(run.id, waiting(run), "Asha", now=run.created_at + timedelta(minutes=31))
    assert e.value.code == "E-105" and steps(runs, run)[-1] == "refused"
    assert "roll_back_deployment" not in sent(runs)


def test_editing_the_saved_run_breaks_the_approval(runs):
    run = start(runs)
    path = runs.folder / run.id / "run.json"
    path.write_text(path.read_text().replace('"target": "DEP-105"', '"target": "DEP-104"'))
    with pytest.raises(AppError) as e:
        runs.approve(run.id, waiting(run), "Asha")
    assert e.value.code == "E-106"


def test_same_report_twice_sends_one_ticket_and_one_email(runs):
    start(runs)
    second = start(runs)
    assert sorted(sent(runs)) == ["create_jira_ticket", "email_on_call"]
    assert all(a.already_sent for a in second.decision.actions if a.status == "done")


def test_higher_urgency_sends_a_new_email_but_no_new_ticket(runs):
    start(runs)
    start(runs, the_answer=REGRESSION.model_copy(update={"urgency": "P1"}))
    assert sorted(sent(runs)) == ["create_jira_ticket", "email_on_call", "email_on_call"]


def test_lowering_severity_changes_the_urgency_only_after_approval(runs):
    run = start(runs, "13_overstated_urgency", answer(type="minor", urgency="P4"))
    assert run.decision.urgency == "P1"
    assert runs.approve(run.id, waiting(run), "Asha").decision.urgency == "P4"


def test_if_claude_fails_nothing_is_sent(runs):
    def broken(report, found):
        raise AppError(messages.CLAUDE_FAILED, problem="test")
    with pytest.raises(AppError):
        runs.start("02_likely_regression", judge=broken)
    assert not runs.actions.outbox.exists()


def test_command_line_shows_approves_and_refuses(runs, capsys):
    run = start(runs)
    assert main(["show", run.id], runs) == 0
    assert "WAITING FOR YOUR APPROVAL" in capsys.readouterr().out
    assert main(["approve", run.id, waiting(run), "--by", "Asha"], runs) == 0
    assert "approved by Asha" in capsys.readouterr().out
    assert main(["approve", run.id, waiting(run), "--by", "Asha"], runs) == 1
    assert "E-104" in capsys.readouterr().err
    assert main(["show", "../data"], runs) == 1
    assert main(["trace", run.id], runs) == 0
    assert "REFUSED" in capsys.readouterr().out
