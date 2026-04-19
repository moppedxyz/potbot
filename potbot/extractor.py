import os
from pathlib import Path

import dspy
from attachments.dspy import Attachments


class ExtractExpense(dspy.Signature):
    """Classify whether a message is an expense/shopping note, and if so
    extract payer, recipient, item/service, and price.

    Messages are usually Slovak or English and often mix both. Do NOT translate
    proper names — keep them as written (normalized to nominative case).

    is_expense is True only when the message describes a purchase, payment,
    debt, reimbursement, or shared cost — something that would belong in a
    shared expense log. Examples of is_expense=True:
      "kupil som pivo za 3", "andrej mne 10", "obed 50", "to andrej 15",
      "I paid 20 for taxi", "riso mi dal 20 za benzin".
    Examples of is_expense=False (set all other fields to None):
      "ahoj", "hi", "how are you?", "kto ide na obed?" (question about
      lunch, not a cost), "mam hlad", "thanks", "lol", pure reactions,
      scheduling/logistics without amounts, general chat.
    If is_expense is False, from_whom, to_whom, what, and price MUST all
    be None — do not guess.

    Direction (who paid whom) is the key thing to get right:
    - Slovak nominative case marks the PAYER (subject): "Andrej", "Rišo", "ja".
    - Slovak dative endings (-ovi, -i, -e, -ej, and the pronouns "mne"/"mi")
      mark the RECIPIENT: "risovi" -> Rišo, "andrejovi" -> Andrej,
      "mame" -> mama, "mne"/"mi" -> me.
    - First-person verb forms ("dal som", "kupil som", "zaplatil som", "I paid",
      "I bought") mean the speaker is the PAYER — use 'me' for from_whom.
    - If the speaker is the recipient (e.g. "andrej mne 10", "Andrej paid me"),
      use 'me' for to_whom and the named person for from_whom.
    - English "to <name>" or bare "<name> <amount>" without a verb usually
      means the speaker paid that person — from_whom='me', to_whom=<name>.

    Common Slovak nouns that are NOT people (never put these in from/to_whom):
      obed (lunch), večera (dinner), raňajky (breakfast), káva (coffee),
      pivo (beer), benzín (petrol), nákup (groceries), taxi, lístok (ticket).

    Rules:
    - from_whom: who paid. 'me' when the speaker paid (the default for most
      first-person or implicit expense notes); a person's name when someone
      else paid; None only if truly ambiguous.
    - to_whom: who received the money or who the expense was for. A person's
      name, 'me' when the speaker was paid, 'everyone' only if the message
      explicitly says it's a shared/group expense, or None if not stated.
      Do NOT invent one.
    - what: a short phrase (in the message's language) for the item or service.
      None if not stated. Never put a number here, never use the filler
      'expense'/'payment'.
    - price: numeric amount, or None if absent.

    If `attachments` is provided, treat it as receipt image(s) or PDF(s). Use
    them to fill `what` and `price` when the text alone doesn't. When the text
    contradicts the receipt (e.g. "len 5 za seba" on a 20€ total), the text
    wins — the sender is stating what they personally expense, not the total.
    """

    message: str = dspy.InputField()
    attachments: Attachments | None = dspy.InputField(
        desc="Optional receipt image(s) or PDF(s). None when the user sent only text."
    )
    is_expense: bool = dspy.OutputField(
        desc="True if the message is an expense/shopping note; False for chat, questions, greetings"
    )
    from_whom: str | None = dspy.OutputField(
        desc="Payer name in nominative case, 'me', or None"
    )
    to_whom: str | None = dspy.OutputField(
        desc="Recipient name in nominative case, 'me', 'everyone', or None"
    )
    what: str | None = dspy.OutputField(
        desc="Short phrase for the item/service, or None — never a number, never 'expense'"
    )
    price: float | None = dspy.OutputField(desc="Amount as a number, or None")


_predict: dspy.Module | None = None


def _clean_str(v: object) -> str | None:
    if v is None:
        return None
    s = str(v).strip().strip('"').strip("'").strip()
    if s.lower() in {"", "none", "null", "n/a", "na"}:
        return None
    return s


def extract(
    message: str, attachment_paths: list[Path] | None = None
) -> dspy.Prediction:
    global _predict
    if _predict is None:
        model = os.getenv("POTBOT_LM", "openai/gpt-5.4-mini-fiit")
        lm_kwargs: dict[str, str] = {}
        if api_base := os.getenv("API_BASE"):
            lm_kwargs["api_base"] = api_base
        if api_key := os.getenv("API_KEY"):
            lm_kwargs["api_key"] = api_key
        lm = dspy.LM(model, **lm_kwargs)
        dspy.settings.configure(lm=lm)
        _predict = dspy.Predict(ExtractExpense)
    if attachment_paths:
        path_strs = [str(p) for p in attachment_paths]
        attachments = Attachments(*path_strs)
    else:
        attachments = None
    pred = _predict(message=message, attachments=attachments)
    pred.is_expense = bool(pred.is_expense)
    pred.from_whom = _clean_str(pred.from_whom)
    pred.to_whom = _clean_str(pred.to_whom)
    pred.what = _clean_str(pred.what)
    if not pred.is_expense:
        pred.from_whom = pred.to_whom = pred.what = None
        pred.price = None
    return pred
