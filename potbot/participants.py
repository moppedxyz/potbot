from potbot.models import Participant


class Participants:
    """In-memory per-chat roster; swap for SQLite when persistence matters."""

    def __init__(self) -> None:
        self._by_chat: dict[str, dict[str, Participant]] = {}

    def upsert(self, chat_id: str, p: Participant) -> Participant:
        self._by_chat.setdefault(chat_id, {})[p.jid] = p
        return p

    def has(self, chat_id: str, jid: str) -> bool:
        return jid in self._by_chat.get(chat_id, {})

    def remove(self, chat_id: str, jid: str) -> None:
        self._by_chat.get(chat_id, {}).pop(jid, None)

    def list(self, chat_id: str) -> list[Participant]:
        return list(self._by_chat.get(chat_id, {}).values())


participants = Participants()
