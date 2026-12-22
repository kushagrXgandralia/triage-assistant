"""Every refusal the app can give. A code never changes meaning once it is used."""
from typing import NamedTuple


class Message(NamedTuple):
    code: str
    text: str


REPORT_INVALID = Message("E-001", "The report is not valid: {problem}")
CASE_NOT_FOUND = Message("E-002", "There is no data for case {case}")
RUN_NOT_FOUND = Message("E-003", "There is no run called {run}")
ACTION_NOT_FOUND = Message("E-004", "There is no action {action} in run {run}")
ACTION_UNKNOWN = Message("E-101", "{action} is not an allowed action")
APPROVAL_REQUIRED = Message("E-102", "{action} needs a person's approval")
NAME_REQUIRED = Message("E-103", "A person's name is required")
NOT_WAITING = Message("E-104", "{action} is not waiting for approval. It is already {status}")
APPROVAL_EXPIRED = Message("E-105", "This suggestion is more than 30 minutes old. Run triage again")
ACTION_CHANGED = Message("E-106", "{action} was changed after it was suggested")
NOT_LATEST_DEPLOYMENT = Message("E-107", "{target} is not the latest deployment of its service")
SERVICE_UNKNOWN = Message("E-108", "{target} is not a known service")
PROTECTED_RISK = Message("E-109", "Severity cannot be lowered while there is a protected risk: {risks}")
SETTING_MISSING = Message("E-201", "{name} is not set. Add it to the .env file")
STORAGE_FAILED = Message("E-204", "S3 could not be read: {problem}")
CLAUDE_KEY_REJECTED = Message("E-202", "Claude rejected the API key. Check ANTHROPIC_API_KEY in the .env file")
CLAUDE_FAILED = Message("E-203", "Claude did not give a usable answer: {problem}")
