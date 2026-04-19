import logging

from potbot.classifier import classify
from potbot.commands import COMMAND_RE, COMMANDS
from potbot.models import ChatContext, Classification, IncomingMessage, Reply
from potbot.participants import participants

log = logging.getLogger("potbot")


def _handle_agent(c: Classification, chat: ChatContext) -> Reply | None:
    from potbot.agent import run as run_agent
    text = c.note or ""
    log.info(
        "agent.invoke chat=%s by=%s roster=%d text=%r",
        chat.chat_id, chat.sender.display, len(chat.members), text[:120],
    )
    try:
        run_agent(chat.chat_id, chat.sender.jid, chat.members, text)
    except Exception:
        log.exception("agent failed")
    return None


def _handle_comment(_c: Classification, chat: ChatContext) -> Reply | None:
    log.info("comment chat=%s by=%s roster=%d", chat.chat_id, chat.sender.display, len(chat.members))
    return None


DISPATCH = {
    "agent": _handle_agent,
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
    handler = DISPATCH.get(c.decision)
    if handler is None:
        return None
    try:
        return handler(c, chat)
    except Exception:
        log.exception("handler %s failed", c.decision)
        return None
