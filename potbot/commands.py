import re
from collections.abc import Callable

from potbot.log import DEFAULT_LOG_PATH, read_expenses
from potbot.models import ChatContext, Reply

COMMAND_RE = re.compile(r"^/(\w+)(?:\s+(.*))?$")


def _is_jid_like(s: str | None) -> bool:
    return bool(s) and "@" in s


def _build_name_map(entries: list[dict], chat: ChatContext) -> dict[str, str]:
    """Collect the best human name per JID across roster + all log entries.
    Prefer non-JID-looking strings; fall back to JID only if no real name exists."""
    names: dict[str, str] = {}

    def record(jid: str | None, name: str | None) -> None:
        if not jid or not name or _is_jid_like(name):
            return
        names.setdefault(jid, name)

    for m in chat.members:
        if m.first_name or m.last_name or m.username:
            record(m.jid, m.display)
    for e in entries:
        s = e.get("sender") or {}
        record(s.get("jid"), s.get("name"))
        for mm in e.get("members") or []:
            record(mm.get("jid"), mm.get("name"))
    return names


def _display(jid: str, names: dict[str, str]) -> str:
    return names.get(jid) or jid


def cmd_expenses(_args: str | None, chat: ChatContext) -> Reply:
    entries = read_expenses(DEFAULT_LOG_PATH, chat.chat_id)
    if not entries:
        return Reply(text="No expenses recorded in this chat yet.")
    names = _build_name_map(entries, chat)
    entries.sort(key=lambda e: e.get("ts", ""), reverse=True)
    recent = entries[:20]
    rows = []
    for e in recent:
        ts = e.get("ts") or ""
        date = ts[:10]
        sender_info = e.get("sender") or {}
        payer_jid = sender_info.get("jid") or "?"
        payer = _display(payer_jid, names)
        extracted = e.get("extracted") or {}
        price = extracted["price"]
        what = extracted.get("what") or "—"
        rows.append(f"{date}  {payer:<12}  {price:>7.2f} EUR  {what}")
    table = "\n".join(rows)
    return Reply(text=f"```\n{table}\n```")


COMMANDS: dict[str, Callable[[str | None, ChatContext], Reply]] = {
    "expenses": cmd_expenses,
}
