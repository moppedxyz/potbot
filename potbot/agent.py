import logging
import os
from functools import lru_cache

import dspy

from potbot import expenses as expenses_mod
from potbot.expenses import Ctx
from potbot.models import Participant

log = logging.getLogger("potbot.agent")


class HandleMessage(dspy.Signature):
    """Process a chat message about shared expenses by calling the right tools.
    You do NOT reply to the user — the user reads no text from you. Your only
    job is to invoke the correct tools with the correct arguments. There is no
    audience for prose; do not write any.

    The user wrote `message` in a chat with the listed `members`. The author of
    the message is `sender_name` — whenever the message says 'me', 'I', 'ja',
    'mne', 'mi', it refers to the sender.

    Convention for direction (apply in this order):
      1. Explicit speaker as payer: "I paid Y", "kupil som Y", "ja som dal Y"
         -> payer = me, ower = Y.
      2. Explicit speaker as recipient: "Y paid me", "Y mi dal 20", "andrej mne 10"
         -> payer = Y, ower = me. (Slovak dative -ovi/-i/-e/-ej and "mi"/"mne"
         mark the RECIPIENT.)
      3. Bare "<name> <amount>" or "add X to Y" with no verb hint
         -> payer = me, ower = Y (the speaker fronted it for that person).
      4. "X paid for Y" / "X bought Y a coffee" -> payer = X, ower = Y.
      5. Multiple people on the same side: split into separate add_expense calls.

    When in doubt between (2) and (3), prefer (3).

    HARD RULES — non-negotiable:
    - DO NOT ask the user any questions. There is no reply channel.
    - If the message lists multiple expenses, call add_expense once per expense
      in the same turn. Finish all of them.
    - `note` may be empty. If the item/service is unclear, pass note="" and
      move on.
    - You do NOT need to add members first — add_expense auto-creates any
      person it doesn't know. Just call add_expense directly with the names.
    - When you have called all the tools needed, set done=true and stop.
    """

    members: str = dspy.InputField(desc="Roster: JID -> display name, one per line")
    sender_name: str = dspy.InputField(desc="Display name of the message author — this is 'me'/'I'")
    message: str = dspy.InputField()
    done: bool = dspy.OutputField(desc="True when all required tools have been called.")


def _ensure_lm() -> None:
    if getattr(dspy.settings, "lm", None) is not None:
        return
    model = os.getenv("POTBOT_LM", "openai/gpt-5.4-mini-fiit")
    lm_kwargs: dict[str, str] = {}
    if api_base := os.getenv("API_BASE"):
        lm_kwargs["api_base"] = api_base
    if api_key := os.getenv("API_KEY"):
        lm_kwargs["api_key"] = api_key
    lm = dspy.LM(model, **lm_kwargs)
    dspy.settings.configure(lm=lm)


@lru_cache(maxsize=1)
def _max_iters() -> int:
    return int(os.getenv("POTBOT_AGENT_MAX_ITERS", "5"))


def _trace(name: str, args: dict, result: str) -> str:
    log.info("tool=%s args=%s result=%r", name, args, result[:200])
    return result


def build_agent(chat_jid: str, sender_jid: str, members: list[Participant]) -> dspy.ReAct:
    _ensure_lm()
    ctx = Ctx(chat_jid=chat_jid, sender_jid=sender_jid, members=members)

    def add_expense(payer: str, ower: str, amount: float, note: str = "") -> str:
        """Record that `payer` paid `amount` EUR for `ower`. So `ower` now owes `payer`.
        Names can be 'me'/'I'/'ja'/'mne' (the sender) or any roster member name.
        `note` is a short description like 'pivo' or 'taxi'. Returns confirmation."""
        return _trace("add_expense", {"payer": payer, "ower": ower, "amount": amount, "note": note},
                      expenses_mod.add_expense(ctx, payer, ower, amount, note))

    def remove_expense(query: str) -> str:
        """Void a previously recorded expense in this chat. `query` can mix names,
        amount, note, or an id like '#42'. If multiple match, returns the candidates
        so you can ask the user which one. Returns confirmation."""
        return _trace("remove_expense", {"query": query},
                      expenses_mod.remove_expense(ctx, query))

    def list_expenses(limit: int = 10) -> str:
        """Show the most recent active expenses in this chat (default 10)."""
        return _trace("list_expenses", {"limit": limit},
                      expenses_mod.list_expenses(ctx, limit))

    def show_balances() -> str:
        """Show net balance per member in this chat: positive means others owe them,
        negative means they owe others."""
        return _trace("show_balances", {}, expenses_mod.show_balances(ctx))

    return dspy.ReAct(
        HandleMessage,
        tools=[add_expense, remove_expense, list_expenses, show_balances],
        max_iters=_max_iters(),
    )


def run(chat_jid: str, sender_jid: str, members: list[Participant], message: str) -> None:
    agent = build_agent(chat_jid, sender_jid, members)
    members_block = "\n".join(f"{m.jid} -> {m.display}" for m in members) or "(empty)"
    sender_name = next((m.display for m in members if m.jid == sender_jid), sender_jid)
    agent(members=members_block, sender_name=sender_name, message=message)
