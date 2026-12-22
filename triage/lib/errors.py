"""Raise AppError(messages.SOMETHING, field=value) for anything expected. Any other exception is a bug."""
from ..messages import Message


class AppError(Exception):
    def __init__(self, message: Message, **fields):
        self.code = message.code
        super().__init__(message.text.format(**fields))
