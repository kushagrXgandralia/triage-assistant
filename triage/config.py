"""Settings from the environment or the .env file. This is the only place that reads the API key."""
import os

from dotenv import load_dotenv

from . import messages
from .lib.errors import AppError

load_dotenv()  # real environment variables win over .env


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise AppError(messages.SETTING_MISSING, name=name)
    return value


def optional(name: str, default: str = "") -> str:
    return os.environ.get(name, "").strip() or default
