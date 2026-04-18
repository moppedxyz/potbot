import logging
import re

from potbot.classifier import classify
from potbot.commands import COMMAND_RE, COMMANDS
from potbot.models import ChatContext, Classification, IncomingMessage, Reply
from potbot.participants import participants

log = logging.getLogger("potbot")


def _handle_log_expense(c: Classification, chat: ChatContext) -> Reply | None:
    sender = chat.sender
    others = [m.display for m in chat.members if m.jid != sender.jid and not m.is_bot]
    log.info(
        "log_expense chat=%s by=%s amount=%s %s split_with=%s note=%r",
        chat.chat_id, sender.display, c.amount, c.currency, others, c.note,
    )
    return Reply(text=f"Logged {c.amount:.2f} {c.currency} for {sender.display} ✓")


def _handle_comment(_c: Classification, chat: ChatContext) -> Reply | None:
    log.info("comment chat=%s by=%s roster=%d", chat.chat_id, chat.sender.display, len(chat.members))
    return None


DISPATCH = {
    "log_expense": _handle_log_expense,
    "comment": _handle_comment,
}


def process(msg: IncomingMessage) -> Reply | None:
    participants.upsert(msg.chat_id, msg.sender)
    members = participants.list(msg.chat_id)
    chat = ChatContext(
        chat_id=msg.chat_id,
        chat_title=msg.chat_title,
        sender=msg.sender,
        members=members,
    )
    text = (msg.text or "").strip()
    cmd_match = COMMAND_RE.match(text)
    if cmd_match:
        name = cmd_match.group(1).lower()
        args = cmd_match.group(2)
        log.info("command=%s chat=%s by=%s", name, chat.chat_id, chat.sender.display)
        handler = COMMANDS.get(name)
        if handler:
            try:
                return handler(args, chat)
            except Exception:
                log.exception("command %s failed", name)
                return Reply(text=f"Command /{name} failed.")
        known = ", ".join(f"/{k}" for k in COMMANDS)
        return Reply(text=f"Unknown command. Available: {known}.")
    try:
        c = classify(msg.text)
    except Exception:
        log.exception("classifier failed; defaulting to ignore")
        c = Classification(decision="ignore")
    text_preview = msg.text[:120]
    log.info(
        "decision=%s chat=%s by=%s roster=%d text=%r",
        c.decision, chat.chat_id, chat.sender.display, len(chat.members), text_preview,
    )
    try:
        handler = DISPATCH[c.decision]
        return handler(c, chat)
    except Exception:
        log.exception("handler %s failed", c.decision)
        return None
