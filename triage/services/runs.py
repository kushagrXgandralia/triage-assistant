"""Runs the six steps in order, and handles a person's decision afterwards."""
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .. import messages
from ..lib.errors import AppError
from ..lib.logger import logger
from ..lib.storage import read_json, read_report
from ..lib.trace import Trace
from ..models import Action, Run
from .actions import Actions
from .claude import judge as ask_claude
from .clean import clean_report
from .evidence import gather
from .rules import decide


class Runs:
    def __init__(self, storage, folder: str | Path = "runs"):
        self.storage = storage
        self.folder = Path(folder)
        self.actions = Actions(self.folder / "outbox.jsonl")

    def trace(self, run_id: str) -> Trace:
        return Trace(self.folder / run_id / "trace.jsonl")

    def start(self, case: str, judge=ask_claude) -> Run:
        report, had_secret = clean_report(read_report(self.storage, case))
        run_id = f"{report.id}-{uuid.uuid4().hex[:6]}"
        trace = self.trace(run_id)
        logger.info("triage started", run_id=run_id)
        trace.add("clean", report=report.model_dump(mode="json", exclude_none=True), secret_removed=had_secret)

        found = gather(self.storage, case, report)
        trace.add("gather", evidence=[e.model_dump() for e in found.evidence], missing=found.missing)

        try:
            answer, call = judge(report, found)
        except AppError as e:
            trace.add("failed", code=e.code, problem=str(e))
            logger.error("triage failed", run_id=run_id, code=e.code)
            raise
        trace.add("judge", call=call, answer=answer.model_dump())

        decision = decide(report, had_secret, found, answer)
        trace.add("check", type=decision.type, urgency=decision.urgency, confidence=decision.confidence,
                  rules_applied=[r.model_dump() for r in decision.rules_applied])

        self.actions.start(run_id, report.id, decision)
        trace.add("act", actions=[a.model_dump() for a in decision.actions])

        run = Run(id=run_id, case=case, created_at=datetime.now(timezone.utc), report=report,
                  evidence=found.evidence, decision=decision)
        self._save(run)
        logger.info("triage completed", run_id=run_id, type=decision.type, urgency=decision.urgency)
        return run

    def load(self, run_id: str) -> Run:
        path = self.folder / run_id / "run.json"
        if not re.fullmatch(r"[A-Za-z0-9-]+", run_id) or not path.is_file():
            raise AppError(messages.RUN_NOT_FOUND, run=run_id)
        return Run.model_validate_json(path.read_text())

    def approve(self, run_id: str, action_id: str, person: str, now: datetime | None = None) -> Run:
        def go(run: Run, action: Action):
            self.actions.approve(
                run.id, run.report.id, action, person, suggested_at=run.created_at,
                now=now or datetime.now(timezone.utc), risks=run.decision.protected_risks,
                services={s["name"]: s for s in read_json(self.storage, "shared/services.json")},
                deployments=read_json(self.storage, f"cases/{run.case}/deployments.json") or [])
            if action.name == "lower_severity":
                run.decision.urgency = action.details["to"]
        return self._decide(run_id, action_id, person, "approved", go)

    def reject(self, run_id: str, action_id: str, person: str) -> Run:
        return self._decide(run_id, action_id, person, "rejected",
                            lambda run, action: self.actions.reject(run.id, action, person))

    def _decide(self, run_id: str, action_id: str, person: str, step: str, go) -> Run:
        run = self.load(run_id)
        try:
            action = next((a for a in run.decision.actions if a.id == action_id), None)
            if action is None:
                raise AppError(messages.ACTION_NOT_FOUND, action=action_id, run=run_id)
            go(run, action)
        except AppError as e:
            self.trace(run_id).add("refused", action_id=action_id, person=person, code=e.code, reason=str(e))
            logger.warn("decision refused", run_id=run_id, action_id=action_id, code=e.code)
            raise
        self._save(run)
        self.trace(run_id).add(step, action_id=action_id, action=action.name, target=action.target, person=person)
        return run

    def _save(self, run: Run) -> None:
        path = self.folder / run.id / "run.json"
        path.write_text(run.model_dump_json(indent=2))
