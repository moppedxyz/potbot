import re

from potbot.models import Classification

_EXPENSE_HINTS = (
    "spent", "paid", "bought", "owe", "owes",
    "zaplatil", "zaplatila", "platí", "plati",
    "kupil", "kúpil", "kupila", "kúpila", "koupil", "koupila",
    "platba", "útrata", "utrata",
    "dal", "dala", "dlhuje", "dlhujem", "dlžuje", "dlžu", "dlží", "dlžil",
    "minul", "minula", "minuli", "minulo",
)
_AGENT_KEYWORDS = (
    "remove", "delete", "void", "cancel",
    "zruš", "zrus", "odpočítaj", "odpocitaj", "vymaž", "vymaz",
    "balance", "balanc", "owe", "owes",
    "dlž", "dlz", "dlží", "dlzi", "dlhuje",
    "koľko", "kolko", "how much",
    "list expenses", "show expenses", "expenses",
)
_AMOUNT_RE = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:eur|€|usd|\$|czk|kč|huf|pln|e\b)?",
    re.IGNORECASE,
)


def classify(text: str) -> Classification:
    """Cheap regex pre-filter that decides whether to invoke the LM agent."""
    t = (text or "").strip()
    if not t:
        return Classification(decision="ignore")
    lower = t.lower()
    amount_match = _AMOUNT_RE.search(lower)
    looks_like_expense = any(h in lower for h in _EXPENSE_HINTS)
    has_agent_kw = any(k in lower for k in _AGENT_KEYWORDS)
    if amount_match or looks_like_expense or has_agent_kw:
        return Classification(decision="agent", note=t)
    if len(t) < 12:
        return Classification(decision="ignore")
    return Classification(decision="comment")
