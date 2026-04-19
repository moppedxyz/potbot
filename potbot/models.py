from dataclasses import dataclass
from typing import Literal

Decision = Literal["agent", "comment", "ignore"]


@dataclass
class Classification:
    decision: Decision
    note: str | None = None


@dataclass
class Participant:
    jid: str
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None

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


@dataclass
class Reply:
    text: str
