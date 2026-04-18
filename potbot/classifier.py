import re

from potbot.models import Classification

_EXPENSE_HINTS = (
    "spent", "paid", "bought",
    "zaplatil", "kupil", "kúpil", "platba", "útrata",
)
_AMOUNT_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(eur|€|usd|\$|czk|kč|huf|pln)?",
    re.IGNORECASE,
)
_CURRENCY_MAP = {"€": "EUR", "$": "USD", "KČ": "CZK"}


def classify(text: str) -> Classification:
    """Cheap regex-based fallback classifier. The DSPy extractor is authoritative."""
    t = (text or "").strip()
    if not t:
        return Classification(decision="ignore")
    lower = t.lower()
    amount_match = _AMOUNT_RE.search(lower)
    looks_like_expense = any(h in lower for h in _EXPENSE_HINTS)
    if amount_match and looks_like_expense:
        amount_str = amount_match.group(1).replace(",", ".")
        amount = float(amount_str)
        raw_currency = (amount_match.group(2) or "eur").upper()
        currency = _CURRENCY_MAP.get(raw_currency, raw_currency)
        return Classification(decision="log_expense", amount=amount, currency=currency, note=t)
    if "?" in t:
        return Classification(decision="question", question=t)
    if len(t) < 12:
        return Classification(decision="ignore")
    return Classification(decision="comment")
