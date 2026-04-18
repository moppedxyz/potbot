from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

Decision = Literal["log_expense", "comment", "question", "ignore"]


@dataclass
class Classification:
    decision: Decision
    amount: float | None = None
    currency: str | None = None
    note: str | None = None
    question: str | None = None


@dataclass
class Participant:
    jid: str
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    is_bot: bool = False

    @property
    def display(self) -> str:
        if self.username:
            return f"@{self.username}"
        name = " ".join(p for p in (self.first_name, self.last_name) if p)
        return name or self.jid


@dataclass
class ChatContext:
    chat_id: str
    chat_title: str | None
    sender: Participant
    members: list[Participant]


@dataclass
class IncomingMessage:
    chat_id: str
    chat_title: str | None
    sender: Participant
    text: str
    attachments: list[Path] = field(default_factory=list)


@dataclass
class Reply:
    text: str
