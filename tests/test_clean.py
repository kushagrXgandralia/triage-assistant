import pytest

from tests.helpers import STORAGE
from triage.lib.errors import AppError
from triage.lib.storage import read_report
from triage.services.clean import clean_report, remove_secrets


@pytest.mark.parametrize("text, secret", [
    ("I logged in with password=Pizza123 and it fails", "Pizza123"),
    ("my password is Pizza123, please check", "Pizza123"),
    ("the API key was FAKE-abc-123", "FAKE-abc-123"),
    ("api_key: FAKE-abc-123", "FAKE-abc-123"),
    ("found sk_live_FAKEFAKEFAKEFAKE in a repo", "sk_live_FAKEFAKEFAKEFAKE"),
])
def test_secrets_are_removed_and_noticed(text, secret):
    clean, had_secret = remove_secrets(text)
    assert secret not in clean and had_secret


def test_emails_are_removed_but_are_not_a_secret():
    assert remove_secrets("ask sam@example.com") == ("ask [EMAIL REMOVED]", False)


@pytest.mark.parametrize("text", ["The password reset page is slow", "It says my password is wrong",
                                  "My password is not working"])
def test_ordinary_text_is_unchanged(text):
    assert remove_secrets(text) == (text, False)


def test_a_bad_report_is_refused_without_repeating_its_values():
    raw = {**read_report(STORAGE, "05_not_enough_information"), "severity": "password=Pizza123"}
    with pytest.raises(AppError) as e:
        clean_report(raw)
    assert e.value.code == "E-001" and "severity" in str(e.value) and "Pizza123" not in str(e.value)
