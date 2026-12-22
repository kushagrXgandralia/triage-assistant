"""Step 2, gather: find what we know about the affected service. No AI here."""
import json
from datetime import datetime

from ..lib.storage import read_json
from ..models import Evidence, Found, Report


def related_services(service: str | None, services: dict[str, dict]) -> set[str]:
    """The service and everything it depends on, directly or not."""
    if service not in services:
        return set()
    related = {service}
    for dependency in services[service]["depends_on"]:
        related |= related_services(dependency, services)
    return related


def gather(storage, case: str, report: Report) -> Found:
    services = {s["name"]: s for s in read_json(storage, "shared/services.json")}
    related = related_services(report.service, services)
    evidence, missing = [], []

    for key in storage.files("shared/runbooks"):
        text = storage.read(key)
        heading, covers = text.splitlines()[0], text.splitlines()[2].removeprefix("Services: ").split(", ")
        if "all" in covers or report.service in covers:
            id, title = heading.removeprefix("# ").split(": ", 1)
            evidence.append(Evidence(id=id, kind="runbook", title=title, detail=text))

    for key in storage.files("shared/incidents"):
        i = read_json(storage, key)
        if report.service in i["services"]:
            detail = f"{i['status']}, opened {i['opened_at']}. {i['symptoms']} Cause: {i['cause']} Fix: {i.get('fix', 'none yet')}"
            evidence.append(Evidence(id=i["id"], kind="incident", title=i["title"], detail=detail,
                                     data={"open": i["status"] == "open"}))

    health = (read_json(storage, f"cases/{case}/health.json") or {"services": {}})["services"]
    for name in services:
        if name in health:
            h = health[name]
            evidence.append(Evidence(id=f"HEALTH-{name}", kind="health", title=f"{name} is {h['status']}",
                                     detail=f"Error rate {h['error_rate_percent']}%. {h.get('note', '')}".strip(),
                                     data={"service": name, "status": h["status"]}))
        else:
            missing.append(f"There is no health data for {name}, so we don't know if it is healthy.")

    problem_began = report.started_at or report.received_at
    for d in read_json(storage, f"cases/{case}/deployments.json") or []:
        minutes = round((problem_began - datetime.fromisoformat(d["deployed_at"])).total_seconds() / 60)
        when = f"{abs(minutes)} minutes {'before' if minutes >= 0 else 'AFTER'} the " + (
            "problem began" if report.started_at else "report arrived (start time unknown)")
        evidence.append(Evidence(id=d["id"], kind="deployment", title=f"{d['service']} {d['version']}: {d['summary']}",
                                 detail=f"Deployed {d['deployed_at']}, {when}",
                                 data={"service": d["service"], "before_problem": minutes >= 0}))

    # Related services in full, plus any warning or error from the rest.
    for number, line in enumerate((storage.read(f"cases/{case}/logs.jsonl") or "").splitlines(), 1):
        entry = json.loads(line)
        if entry["service"] in related or entry["level"] in ("warn", "error"):
            evidence.append(Evidence(id=f"LOG-{number}", kind="log", title=f"{entry['service']}: {entry['message']}",
                                     detail=line, data={"service": entry["service"], "level": entry["level"]}))
    return Found(services=services, evidence=evidence, missing=missing)
