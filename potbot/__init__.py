"""potbot — a WhatsApp expense-logging bot."""

from potbot.bot import process
from potbot.models import (
    ChatContext,
    Classification,
    IncomingMessage,
    Participant,
    Reply,
)

__version__ = "0.1.0"

__all__ = [
    "ChatContext",
    "Classification",
    "IncomingMessage",
    "Participant",
    "Reply",
    "process",
    "__version__",
]
