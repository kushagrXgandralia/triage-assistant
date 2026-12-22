"""One JSON line per event. Import this logger everywhere.

Keep the message a fixed phrase and put values in fields:
    logger.info("action done", action="create_jira_ticket")
Never log report text, passwords or keys.

Lines go to stderr, so they don't mix with the answer the app prints on stdout.
"""
import json
import os
import sys
from datetime import datetime, timezone

LEVELS = ["debug", "info", "warn", "error"]


class Logger:
    def _write(self, level: str, message: str, fields: dict) -> None:
        if LEVELS.index(level) >= LEVELS.index(os.environ.get("LOG_LEVEL", "info")):
            line = {"timestamp": datetime.now(timezone.utc).isoformat(), "level": level, "service": "triage",
                    "message": message, **fields}
            print(json.dumps(line, default=str), file=sys.stderr)

    def debug(self, message: str, **fields): self._write("debug", message, fields)
    def info(self, message: str, **fields): self._write("info", message, fields)
    def warn(self, message: str, **fields): self._write("warn", message, fields)
    def error(self, message: str, **fields): self._write("error", message, fields)


logger = Logger()
