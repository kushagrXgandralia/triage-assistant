"""The command line. It only reads what was typed and prints the result. The work is in services/."""
import argparse
import json
import sys

from .config import optional
from .lib.errors import AppError
from .lib.storage import FolderStorage, S3Storage
from .models import Run
from .services.runs import Runs


def section(title: str, lines: list[str]) -> list[str]:
    return ["", title, *(f"  {line}" for line in lines)] if lines else []


def cite(ids: list[str]) -> str:
    return f"[{', '.join(ids)}]" if ids else "[from the report only]"


def describe(run: Run) -> str:
    d = run.decision
    label = lambda a: f"{a.id}  {a.name.replace('_', ' ')}: {a.target}"
    waiting = []
    for a in d.actions:
        if a.status == "waiting":
            waiting += [f"{label(a)}. {a.reason}", *(f"    Warning: {w}" for w in a.warnings),
                        f"    {optional('TRIAGE_COMMAND', 'python -m triage')} approve {run.id} {a.id} --by YOUR_NAME"]
    lines = [f"{d.urgency}  {d.type.replace('_', ' ')}  (confidence: {d.confidence})", run.report.title, f"Run: {run.id}"]
    if d.protected_risks:
        lines.append(f"PROTECTED RISK: {', '.join(d.protected_risks).replace('_', ' ')}. Severity cannot be lowered.")
    lines += section("Summary", [d.summary])
    lines += section("What we found", [f"- {f.text} {cite(f.evidence_ids)}" for f in d.findings])
    lines += section("Not sure about", [f"- {u}" for u in d.unknowns])
    lines += section("Ask the reporter", [f"- {q}" for q in d.questions])
    lines += section("Do next", [f"{n}. {s.text} {cite(s.evidence_ids)}" for n, s in enumerate(d.next_steps, 1)])
    lines += section("Done automatically (mock)", [label(a) + (" (already sent earlier)" if a.already_sent else "")
                                                   for a in d.actions if a.status == "done" and not a.decided_by])
    lines += section("WAITING FOR YOUR APPROVAL", waiting)
    lines += section("Decided by a person", [f"{label(a)} ({'approved' if a.status == 'done' else 'rejected'} by {a.decided_by})"
                                             for a in d.actions if a.decided_by])
    lines += section("Safety rules applied", [f"- {r.rule.replace('_', ' ')}: {r.detail}" for r in d.rules_applied])
    # Report text is untrusted, so drop characters that could control the terminal.
    return "\n".join("".join(c for c in line if c.isprintable()) for line in lines)


def main(arguments: list[str] | None = None, runs: Runs | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m triage", description="AI incident triage assistant")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list the sample cases")
    commands.add_parser("run", help="triage one sample case (calls Claude)").add_argument("case")
    for name, text in (("show", "show a saved run"), ("trace", "show every step of a run")):
        commands.add_parser(name, help=text).add_argument("run")
    for name in ("approve", "reject"):
        command = commands.add_parser(name, help=f"{name} a waiting action")
        command.add_argument("run")
        command.add_argument("action", help="such as A3")
        command.add_argument("--by", required=True, metavar="NAME", help="your name")
    typed = parser.parse_args(arguments)

    try:
        if runs is None:
            bucket = optional("S3_BUCKET")
            runs = Runs(S3Storage(bucket) if bucket else FolderStorage("data"))
        if typed.command == "list":
            print("\n".join(runs.storage.folders("cases")))
        elif typed.command == "trace":
            runs.load(typed.run)
            for step in runs.trace(typed.run).read():
                print(f"\n{step.pop('timestamp')}  {step.pop('step').upper()}\n{json.dumps(step, indent=2)}")
        elif typed.command == "run":
            print(describe(runs.start(typed.case)))
        elif typed.command == "show":
            print(describe(runs.load(typed.run)))
        else:
            decide = runs.approve if typed.command == "approve" else runs.reject
            print(describe(decide(typed.run, typed.action, typed.by)))
    except AppError as e:
        print(f"{e.code}: {e}", file=sys.stderr)
        return 1
    return 0
