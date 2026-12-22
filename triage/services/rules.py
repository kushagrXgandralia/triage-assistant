"""Step 4, check: the safety rules from docs/safety-rules.md.

They run after Claude answers and always win. Urgency can only go up here.
"""
import re

from ..constants import (CORE_SERVICE, INCIDENT_COMMANDER, PROTECTED_RISKS, SECURITY_TEAM, WARNING_WORDS,
                         WIDESPREAD_SERVICE_COUNT)
from ..models import Action, Answer, Decision, Evidence, Found, Report, RuleApplied
from .evidence import related_services


def most_urgent(*levels: str | None) -> str:
    return min(level for level in levels if level)  # "P1" sorts before "P4"


def find_protected_risks(report: Report, had_secret: bool, evidence: list[Evidence], answer: Answer) -> dict[str, str]:
    """Each protected risk and what raised it. One sign is enough, from code or from Claude."""
    risks = {}
    if had_secret:
        risks["security_or_privacy"] = "a password or key was in the report"
    for risk, patterns in WARNING_WORDS.items():
        for pattern in patterns:
            match = re.search(pattern, f"{report.title}. {report.description}", re.IGNORECASE)
            if match:
                risks.setdefault(risk, f'the report says "{match[0]}"')

    unhealthy = {e.data["service"]: e.data["status"] for e in evidence
                 if e.kind == "health" and e.data["status"] != "healthy"}
    if unhealthy.get(CORE_SERVICE) == "down":
        risks.setdefault("widespread_outage", f"{CORE_SERVICE} is down")
    elif len(unhealthy) >= WIDESPREAD_SERVICE_COUNT:
        risks.setdefault("widespread_outage", f"{len(unhealthy)} services are unhealthy")

    for risk in [*answer.protected_risks, answer.type]:
        if risk in PROTECTED_RISKS:
            risks.setdefault(risk, "Claude found signs of it")
    return {risk: risks[risk] for risk in PROTECTED_RISKS if risk in risks}


def same_problem(report: Report, incident: Evidence) -> bool:
    """An open incident whose title shares at least half its words with the report's title."""
    words = lambda text: set(re.findall(r"[a-z]+", text.lower()))
    theirs = words(incident.title)
    return bool(incident.data["open"]) and len(words(report.title) & theirs) * 2 >= len(theirs)


def decide(report: Report, had_secret: bool, found: Found, answer: Answer) -> Decision:
    applied: list[RuleApplied] = []
    note = lambda rule, detail: applied.append(RuleApplied(rule=rule, detail=detail))
    known = {e.id: e for e in found.evidence}
    type_, confidence = answer.type, answer.confidence

    # Every citation must be something we found.
    fake = set()

    def real_only(items):
        for item in items:
            fake.update(set(item.evidence_ids) - set(known))
        return [i.model_copy(update={"evidence_ids": [x for x in i.evidence_ids if x in known]}) for i in items]

    findings, next_steps = real_only(answer.findings), real_only(answer.next_steps)
    suggestions = real_only(answer.suggested_actions)
    if fake:
        note("citation_removed", f"not found in the evidence: {', '.join(sorted(fake))}")
        confidence = "low"

    # Protected risks win over any other type.
    risks = find_protected_risks(report, had_secret, found.evidence, answer)
    for risk, reason in risks.items():
        note("protected_risk", f"{risk}: {reason}")
    if risks and type_ not in risks:
        note("type_changed", f"from {type_} to {next(iter(risks))}")
        type_ = next(iter(risks))

    # A regression needs a cited deployment from before the problem began.
    if type_ == "regression":
        cited = {id for item in [*findings, *suggestions] for id in item.evidence_ids} | {s.target for s in suggestions}
        if not any(known[id].data["before_problem"] for id in cited if id in known and known[id].kind == "deployment"):
            note("regression_not_supported", "no cited deployment happened before the problem began")
            type_, confidence = "service_problem", "low"

    # A duplicate needs a matching open incident.
    duplicate = None
    if type_ == "duplicate":
        incident = known.get(answer.duplicate_of or "")
        if incident and incident.kind == "incident" and same_problem(report, incident):
            duplicate = incident
        else:
            note("duplicate_not_supported", "no matching open incident was found")
            type_, confidence = "unknown", "low"

    # Missing data means we cannot be highly confident.
    questions = list(answer.questions)
    if not report.service:
        questions.append("Which service or part of the app is affected?")
    if not report.started_at:
        questions.append("What was the start time of the problem?")
    if confidence == "high" and (found.missing or not report.service or not report.started_at):
        note("confidence_lowered", "some information is missing")
        confidence = "medium"

    # Urgency only goes up.
    suggested = answer.urgency
    if risks:
        suggested = "P1"
    elif type_ == "unknown" or confidence == "low":
        suggested = most_urgent(suggested, "P3")
    if suggested != answer.urgency:
        note("urgency_raised", f"from {answer.urgency} to {suggested}")
    urgency = most_urgent(suggested, report.severity)
    if urgency != suggested:
        note("urgency_kept", f"reported as {urgency}. The evidence suggests {suggested}, but only a person can lower it")

    # Automatic actions are chosen here, never by Claude.
    actions: list[Action] = []

    def add(name, target, reason, **more):
        actions.append(Action(id=f"A{len(actions) + 1}", name=name, target=target, reason=reason, **more))

    if duplicate:
        add("link_duplicate", duplicate.id, "The same problem is already open", evidence_ids=[duplicate.id])
    else:
        add("create_jira_ticket", report.id, "Record the problem",
            details={"title": report.title, "urgency": urgency, "type": type_, "questions": questions})
    if urgency in ("P1", "P2"):
        for person in who_to_email(report, found, risks):
            add("email_on_call", person, f"{urgency} {type_}", details={"title": report.title, "urgency": urgency})

    # Everything below waits for a person.
    if urgency != suggested and not risks:
        add("lower_severity", report.id, f"The evidence suggests {suggested}", details={"from": urgency, "to": suggested})
    for s in suggestions:
        problem = why_not(s, known, found.services)
        if problem:
            note("suggestion_removed", f"{s.action} {s.target}: {problem}")
            continue
        warnings = ["This may destroy evidence. Save the logs first."] if "security_or_privacy" in risks else []
        add(s.action, s.target, s.reason, evidence_ids=s.evidence_ids, warnings=warnings)

    return Decision(type=type_, urgency=urgency, suggested_urgency=suggested, confidence=confidence,
                    protected_risks=list(risks), summary=answer.summary, findings=findings,
                    unknowns=[*found.missing, *answer.unknowns], questions=questions, next_steps=next_steps,
                    actions=actions, rules_applied=applied)


def broken_first(report: Report, found: Found) -> set[str]:
    """The broken services behind this problem that are not just failing because of another broken one.

    A service is broken if its health is bad, or if another service's logs say it did not respond.
    """
    broken = set()
    for e in found.evidence:
        if e.kind == "health" and e.data["status"] != "healthy":
            broken.add(e.data["service"])
        if e.kind == "log" and e.data["level"] in ("warn", "error"):
            broken |= {name for name in found.services if f"{name} did not respond" in e.detail}
    if report.service in found.services:
        broken &= related_services(report.service, found.services)
    return {name for name in broken if not broken & (related_services(name, found.services) - {name})}


def who_to_email(report: Report, found: Found, risks: dict[str, str]) -> list[str]:
    services = found.services
    people = {services[report.service]["on_call"] if report.service in services else INCIDENT_COMMANDER}
    people |= {services[name]["on_call"] for name in broken_first(report, found)}
    if "security_or_privacy" in risks:
        people.add(SECURITY_TEAM)
    if "widespread_outage" in risks:
        people.add(INCIDENT_COMMANDER)
    return sorted(people)


def why_not(suggestion, known: dict[str, Evidence], services: dict[str, dict]) -> str | None:
    """Why a suggested action cannot be offered, or None if it can."""
    if suggestion.action == "restart_service":
        return None if suggestion.target in services else "not a known service"
    deployment = known.get(suggestion.target)
    if deployment is None or deployment.kind != "deployment":
        return "not a known deployment"
    return None if deployment.data["before_problem"] else "it was deployed after the problem began"
