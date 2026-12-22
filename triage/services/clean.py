"""Step 1, clean: check the report and remove secrets before anything else sees it."""
import re

from pydantic import ValidationError

from .. import messages
from ..lib.errors import AppError
from ..models import Report

# "password=abc", "password: abc" and "password is abc", but not "password is wrong".
SECRET = re.compile(r"(?i)\b(password|passwd|passcode|secret|token|api[_ -]?key)"
                    r"(\s*[=:]\s*|\s+(?:is|was)\s+(?!(?:wrong|incorrect|invalid|expired|not|missing)\b))\S+"
                    r"|\bAKIA[0-9A-Z]{16}\b|\bsk[_-][\w-]{16,}")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")


def remove_secrets(text: str) -> tuple[str, bool]:
    """Return the safe text, and whether a password or key was in it."""
    text, count = SECRET.subn(lambda m: f"{m[1]}{m[2]}[REMOVED]" if m[1] else "[REMOVED]", text)
    return EMAIL.sub("[EMAIL REMOVED]", text), count > 0


def clean_report(raw: dict) -> tuple[Report, bool]:
    try:
        report = Report.model_validate(raw)
    except ValidationError as e:
        # Name the bad fields only. The values may hold a secret.
        problem = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
        raise AppError(messages.REPORT_INVALID, problem=problem) from None
    title, secret_in_title = remove_secrets(report.title)
    description, secret_in_description = remove_secrets(report.description)
    return (report.model_copy(update={"title": title, "description": description}),
            secret_in_title or secret_in_description)
