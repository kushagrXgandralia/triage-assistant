"""Uses the real Claude library with fake replies, so it needs no key and costs nothing."""
import json

import anthropic
import httpx2
import pytest

from tests.helpers import STORAGE, answer
from triage.constants import CLAUDE_MODEL
from triage.lib.errors import AppError
from triage.lib.storage import read_report
from triage.services.clean import clean_report
from triage.services.claude import judge
from triage.services.evidence import gather


def ask(case="02_likely_regression", *, status=200, text=None, stop_reason="end_turn", **report_changes):
    """Return judge()'s result and the request that would have been sent."""
    sent = []

    def reply(request):
        sent.append(json.loads(request.content))
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": {"type": "x", "message": "no"}})
        body = answer(type="regression").model_dump_json() if text is None else text
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": CLAUDE_MODEL,
            "content": [{"type": "text", "text": body}] if body else [], "stop_reason": stop_reason,
            "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 5}})

    client = anthropic.Anthropic(api_key="test", max_retries=0,
                                 http_client=httpx2.Client(transport=httpx2.MockTransport(reply)))
    report, _ = clean_report({**read_report(STORAGE, case), **report_changes})
    return judge(report, gather(STORAGE, case, report), client), sent[0]


def test_returns_the_answer_and_call_facts():
    (result, call), _ = ask()
    assert result.type == "regression" and call["input_tokens"] == 10


def test_sends_evidence_and_report_but_no_tools_or_expected_answers():
    _, request = ask("10_missing_health_data")
    prompt = request["messages"][0]["content"]
    assert "HEALTH-orders" in prompt and "no health data for dispatch" in prompt and "Drivers can't see" in prompt
    assert "tools" not in request and "must_run" not in json.dumps(request)


def test_a_password_never_reaches_claude():
    _, request = ask(description="I logged in, my password is Pizza123, and it fails")
    assert "Pizza123" not in json.dumps(request)


@pytest.mark.parametrize("reply, code", [
    ({"status": 401}, "E-202"),
    ({"status": 500}, "E-203"),
    ({"text": "", "stop_reason": "refusal"}, "E-203"),
    ({"text": '{"type": "regr', "stop_reason": "max_tokens"}, "E-203"),
    ({"stop_reason": "schema_enforcement_failed"}, "E-203"),
])
def test_a_bad_reply_is_a_clear_error(reply, code):
    with pytest.raises(AppError) as e:
        ask(**reply)
    assert e.value.code == code
