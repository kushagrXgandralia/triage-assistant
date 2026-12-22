"""The saved record of one run: what was found, what Claude said, which rules applied and who approved what.

Different from logs. Logs say how the app is running; a trace explains one decision.
"""
import json
from datetime import datetime, timezone
from pathlib import Path


class Trace:
    def __init__(self, path: Path):
        self.path = path

    def add(self, step: str, **data) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "step": step, **data}) + "\n")

    def read(self) -> list[dict]:
        return [json.loads(line) for line in self.path.read_text().splitlines()]
