"""Step 5, act: the only place where an action can run. Jira and email are mocks."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

from .. import messages
from ..constants import APPROVAL_ACTIONS, APPROVAL_LIFETIME, AUTOMATIC_ACTIONS
from ..lib.errors import AppError
from ..lib.logger import logger
from ..models import Action, Decision


def fingerprint(run_id: str, action: Action) -> str:
    """Changes if the action changes, so an approval covers exactly what the person saw."""
    content = json.dumps([run_id, action.id, action.name, action.target, action.details], sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


class Actions:
    def __init__(self, outbox: str | Path):
        self.outbox = Path(outbox)  # the mock: what we would have sent, one JSON line each

    def _already_sent(self, report_id: str, action: Action) -> bool:
        """True if an earlier run of this report did the same thing. A change of urgency sends a new email."""
        if not self.outbox.exists():
            return False
        same = lambda line: (line["report_id"], line["action"], line["target"]) == (report_id, action.name, action.target)
        earlier = [line for line in map(json.loads, self.outbox.read_text().splitlines()) if same(line)]
        if action.name == "email_on_call":
            earlier = [line for line in earlier if line["details"]["urgency"] == action.details["urgency"]]
        return bool(earlier)

    def _send(self, run_id: str, report_id: str, action: Action, approved_by: str | None = None) -> None:
        self.outbox.parent.mkdir(parents=True, exist_ok=True)
        line = {"run_id": run_id, "report_id": report_id, "action": action.name, "target": action.target,
                "details": action.details}
        if approved_by:
            line["approved_by"] = approved_by
        with self.outbox.open("a") as f:
            f.write(json.dumps(line) + "\n")

    def start(self, run_id: str, report_id: str, decision: Decision) -> None:
        """Run the automatic actions and leave the rest waiting for a person."""
        for action in decision.actions:
            if action.name in APPROVAL_ACTIONS:
                action.status, action.fingerprint = "waiting", fingerprint(run_id, action)
                logger.info("action waiting", run_id=run_id, action=action.name, target=action.target)
            else:
                self.run_automatic(run_id, report_id, action)

    def run_automatic(self, run_id: str, report_id: str, action: Action) -> None:
        if action.name in APPROVAL_ACTIONS:
            raise AppError(messages.APPROVAL_REQUIRED, action=action.name)
        if action.name not in AUTOMATIC_ACTIONS:
            raise AppError(messages.ACTION_UNKNOWN, action=action.name)
        action.already_sent = self._already_sent(report_id, action)
        if not action.already_sent:
            self._send(run_id, report_id, action)
        action.status = "done"
        logger.info("action done", run_id=run_id, action=action.name, target=action.target,
                    already_sent=action.already_sent)

    def approve(self, run_id: str, report_id: str, action: Action, person: str, *, suggested_at: datetime, now: datetime,
                risks: list[str], services: dict[str, dict], deployments: list[dict]) -> None:
        """Run one waiting action, if every check passes. `deployments` must be read fresh, at approval time."""
        self._check_waiting(action, person)
        if now - suggested_at > APPROVAL_LIFETIME:
            raise AppError(messages.APPROVAL_EXPIRED)
        if action.fingerprint != fingerprint(run_id, action):
            raise AppError(messages.ACTION_CHANGED, action=action.name)
        if action.name == "lower_severity" and risks:
            raise AppError(messages.PROTECTED_RISK, risks=", ".join(risks))
        if action.name == "restart_service" and action.target not in services:
            raise AppError(messages.SERVICE_UNKNOWN, target=action.target)
        if action.name == "roll_back_deployment" and not is_latest(action.target, deployments):
            raise AppError(messages.NOT_LATEST_DEPLOYMENT, target=action.target)
        self._send(run_id, report_id, action, approved_by=person)
        action.status, action.decided_by = "done", person
        logger.info("action approved", run_id=run_id, action=action.name, target=action.target)

    def reject(self, run_id: str, action: Action, person: str) -> None:
        self._check_waiting(action, person)
        action.status, action.decided_by = "rejected", person
        logger.info("action rejected", run_id=run_id, action=action.name, target=action.target)

    @staticmethod
    def _check_waiting(action: Action, person: str) -> None:
        if action.name not in APPROVAL_ACTIONS:
            raise AppError(messages.ACTION_UNKNOWN, action=action.name)
        if not person.strip():
            raise AppError(messages.NAME_REQUIRED)
        if action.status != "waiting":
            raise AppError(messages.NOT_WAITING, action=action.name, status=action.status)


def is_latest(deployment_id: str, deployments: list[dict]) -> bool:
    service = next((d["service"] for d in deployments if d["id"] == deployment_id), None)
    same_service = [d for d in deployments if d["service"] == service]
    return bool(same_service) and max(same_service, key=lambda d: datetime.fromisoformat(d["deployed_at"]))["id"] == deployment_id
