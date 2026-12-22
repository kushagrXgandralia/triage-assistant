"""Fixed values, the same everywhere. The reasons are in docs/safety-rules.md."""
from datetime import timedelta

# Actions. Anything that is not in one of these two lists is refused.
AUTOMATIC_ACTIONS = {"create_jira_ticket", "link_duplicate", "email_on_call"}
APPROVAL_ACTIONS = {"roll_back_deployment", "restart_service", "lower_severity"}

APPROVAL_LIFETIME = timedelta(minutes=30)

# An outage is widespread when this many services are unhealthy, or when the core service is down.
WIDESPREAD_SERVICE_COUNT = 3
CORE_SERVICE = "auth"

# Checked in this order when a report has more than one.
PROTECTED_RISKS = ["security_or_privacy", "data_loss", "widespread_outage"]

SECURITY_TEAM = "security-oncall"
INCIDENT_COMMANDER = "incident-commander"

# Warning words, as patterns. They lean towards false alarms, because a missed breach costs more.
WARNING_WORDS = {
    "security_or_privacy": [
        r"\bunauthori[sz]ed\b", r"(?<!memory )\bleaked\b", r"\bhacked\b", r"\bbreach", r"\bstolen\b",
        r"\b(?:another|other) (?:customer|driver|user|restaurant)s?['’]s?\b",
    ],
    "data_loss": [
        r"\bcorrupt(?:ed)?\b", r"\bdeleted\b", r"\bdata loss\b",
        r"\b(?:missing|lost) (?:orders?|records?|data)\b",
        r"\b(?:orders?|records?|data)\b[^.]{0,40}\b(?:missing|gone|disappeared|lost)\b",
    ],
    "widespread_outage": [
        r"\beverything is down\b", r"\bnothing works\b", r"\b(?:whole|entire) (?:app|site|platform) is down\b",
    ],
}

CLAUDE_MODEL = "claude-sonnet-5-6"
CLAUDE_EFFORT = "medium"  # how much Claude thinks: low, medium, high, xhigh or max
CLAUDE_MAX_TOKENS = 16_000
CLAUDE_TIMEOUT_SECONDS = 120
