import re
from collections.abc import Callable

from potbot.expenses import Ctx, list_expenses, show_balances
from potbot.models import ChatContext, Participant, Reply
from potbot.participants import participants

COMMAND_RE = re.compile(r"^/(\w+(?:-\w+)*)(?:\s+(.*))?$")


def _ctx(chat: ChatContext) -> Ctx:
    return Ctx(chat_jid=chat.chat_id, sender_jid=chat.sender.jid, members=chat.members)


def cmd_expenses(args: str | None, chat: ChatContext) -> Reply:
    limit = 20
    if args:
        try:
            tokens = args.strip().split()
            limit = int(tokens[0])
        except (ValueError, IndexError):
            pass
    body = list_expenses(_ctx(chat), limit)
    return Reply(text=f"```\n{body}\n```")


def cmd_balance(_args: str | None, chat: ChatContext) -> Reply:
    body = show_balances(_ctx(chat))
    return Reply(text=f"```\n{body}\n```")


def cmd_seed(args: str | None, chat: ChatContext) -> Reply:
    """Test helper — add fake participants to this chat under synthetic JIDs."""
    names = (args or "").split()
    if not names:
        return Reply(text="Usage: /seed name1 name2 ...")
    added: list[str] = []
    for name in names:
        jid = f"{name.lower()}@local"
        participant = Participant(jid=jid, first_name=name)
        participants.upsert(chat.chat_id, participant)
        added.append(name)
    return Reply(text=f"Seeded: {', '.join(added)}")


COMMANDS: dict[str, Callable[[str | None, ChatContext], Reply]] = {
    "expenses": cmd_expenses,
    "balance": cmd_balance,
    "seed": cmd_seed,
}
