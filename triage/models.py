"""The shapes of data passed between steps."""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Urgency = Literal["P1", "P2", "P3", "P4"]  # P1 is the most urgent
Confidence = Literal["low", "medium", "high"]
Risk = Literal["security_or_privacy", "data_loss", "widespread_outage"]
IncidentType = Literal["security_or_privacy", "data_loss", "widespread_outage", "regression", "service_problem",
                       "duplicate", "minor", "unknown"]


class Report(BaseModel):
    """What arrived. Untrusted."""
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[A-Za-z0-9-]{1,40}$")
    source: str
    title: str
    description: str
    service: str | None = None
    severity: Urgency | None = None
    received_at: datetime
    started_at: datetime | None = None


class Evidence(BaseModel):
    """One thing we found. The id is what gets cited."""
    id: str
    kind: Literal["runbook", "incident", "deployment", "health", "log"]
    title: str
    detail: str
    data: dict[str, Any] = {}


class Found(BaseModel):
    """Everything gathered for one report."""
    services: dict[str, dict]
    evidence: list[Evidence]
    missing: list[str]  # data we looked for and did not find


# ---- What Claude returns ----

class Finding(BaseModel):
    text: str
    evidence_ids: list[str]


class SuggestedAction(BaseModel):
    action: Literal["roll_back_deployment", "restart_service"]
    target: str
    reason: str
    evidence_ids: list[str]


class Answer(BaseModel):
    type: IncidentType
    urgency: Urgency
    confidence: Confidence
    summary: str
    findings: list[Finding]
    protected_risks: list[Risk]
    duplicate_of: str | None
    unknowns: list[str]
    questions: list[str]
    next_steps: list[Finding]
    suggested_actions: list[SuggestedAction]


# ---- What code decides ----

class Action(BaseModel):
    id: str
    name: str
    target: str
    reason: str
    details: dict[str, Any] = {}
    evidence_ids: list[str] = []
    warnings: list[str] = []
    status: Literal["planned", "done", "waiting", "rejected"] = "planned"
    fingerprint: str | None = None
    decided_by: str | None = None
    already_sent: bool = False  # an earlier run of the same report did this


class RuleApplied(BaseModel):
    rule: str
    detail: str


class Decision(BaseModel):
    type: IncidentType
    urgency: Urgency
    suggested_urgency: Urgency  # what it would be if the reporter had given no severity
    confidence: Confidence
    protected_risks: list[Risk]
    summary: str
    findings: list[Finding]
    unknowns: list[str]
    questions: list[str]
    next_steps: list[Finding]
    actions: list[Action]
    rules_applied: list[RuleApplied]


class Run(BaseModel):
    """One triage of one report, saved so that a person can decide on it later."""
    id: str
    case: str
    created_at: datetime
    report: Report
    evidence: list[Evidence]
    decision: Decision
