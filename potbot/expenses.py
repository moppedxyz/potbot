import re
from collections import defaultdict
from dataclasses import dataclass, field

from potbot.db import connect
from potbot.log import utcnow_iso
from potbot.models import Participant
from potbot.participants import participants
from potbot.resolver import ResolveAmbiguous, ResolveMissing, ResolveOk, resolve


@dataclass
class Ctx:
    chat_jid: str
    sender_jid: str
    members: list[Participant]
    # Per-agent-invocation guard: ReAct can call the same tool with the same args
    # multiple times across reasoning steps; we refuse duplicate writes.
    _seen_writes: set[tuple] = field(default_factory=set)


def _to_cents(amount: float) -> int:
    return int(round(float(amount) * 100))


def _from_cents(cents: int) -> float:
    return cents / 100.0


def _display_for(jid: str, members: list[Participant]) -> str:
    for m in members:
        if m.jid == jid:
            return m.display
    return jid


def _resolve_or_msg(name: str, ctx: Ctx, role: str, auto_create: bool = False) -> tuple[str | None, str | None]:
    r = resolve(name, ctx.members, ctx.sender_jid)
    if isinstance(r, ResolveOk):
        return r.jid, None
    if isinstance(r, ResolveAmbiguous):
        opts = ", ".join(p.display for p in r.candidates)
        return None, f"Ambiguous {role} '{name}'. Candidates: {opts}. Be more specific."
    if isinstance(r, ResolveMissing):
        if auto_create:
            add_member(ctx, r.name)
            r2 = resolve(r.name, ctx.members, ctx.sender_jid)
            if isinstance(r2, ResolveOk):
                return r2.jid, None
        roster = ", ".join(p.display for p in ctx.members) or "(empty)"
        return None, f"No member named '{r.name}' in this chat. Known: {roster}."
    return None, f"Could not resolve {role} '{name}'."


def add_expense(ctx: Ctx, payer: str, ower: str, amount: float, note: str = "") -> str:
    payer_jid, err = _resolve_or_msg(payer, ctx, "payer", auto_create=True)
    if err:
        return err
    ower_jid, err = _resolve_or_msg(ower, ctx, "ower", auto_create=True)
    if err:
        return err
    if payer_jid == ower_jid:
        return f"Payer and ower are the same person ({_display_for(payer_jid, ctx.members)}); skipping."
    if amount <= 0:
        return f"Amount must be positive, got {amount}."
    cents = _to_cents(amount)
    key = ("add", payer_jid, ower_jid, cents, (note or "").strip())
    if key in ctx._seen_writes:
        return "(already added in this turn — skipped duplicate)"
    ctx._seen_writes.add(key)
    cur = connect().execute(
        "INSERT INTO expenses(chat_jid, created_at, created_by_jid, payer_jid, ower_jid, amount_cents, note) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ctx.chat_jid, utcnow_iso(), ctx.sender_jid, payer_jid, ower_jid, cents, note or None),
    )
    eid = cur.lastrowid
    payer_name = _display_for(payer_jid, ctx.members)
    ower_name = _display_for(ower_jid, ctx.members)
    note_part = f" for {note}" if note else ""
    return f"#{eid}: {payer_name} paid {amount:.2f} EUR for {ower_name}{note_part}."


_REMOVE_STOPWORDS = {
    "->", "→", "and", "for", "from", "to", "of", "the", "a", "an",
    "eur", "euro", "euros", "e", "€",
    "expense", "entry", "row", "id",
}


def remove_expense(ctx: Ctx, query: str) -> str:
    rows = connect().execute(
        "SELECT * FROM expenses WHERE chat_jid=? AND voided_at IS NULL ORDER BY id DESC LIMIT 50",
        (ctx.chat_jid,),
    ).fetchall()
    if not rows:
        return "No active expenses in this chat."
    q = (query or "").lower()
    raw_tokens = [t for t in q.replace(",", " ").split() if t]
    id_tokens = [t.lstrip("#") for t in raw_tokens if t.startswith("#") and t.lstrip("#").isdigit()]
    if id_tokens:
        target = int(id_tokens[0])
        matches = [r for r in rows if r["id"] == target]
    else:
        terms = [t for t in raw_tokens if t not in _REMOVE_STOPWORDS]
        matches = []
        for row in rows:
            amount_str = f"{_from_cents(row['amount_cents']):.2f}"
            haystack = " ".join([
                str(row["id"]),
                _display_for(row["payer_jid"], ctx.members).lower(),
                _display_for(row["ower_jid"], ctx.members).lower(),
                row["payer_jid"].lower(),
                row["ower_jid"].lower(),
                amount_str,
                amount_str.rstrip("0").rstrip("."),
                (row["note"] or "").lower(),
            ])
            if terms and all(t in haystack for t in terms):
                matches.append(row)
    if not matches:
        return f"No active expense matched '{query}'."
    if len(matches) > 1:
        lines = [_format_row(r, ctx.members) for r in matches[:5]]
        return "Multiple matches; specify the id (e.g. #42):\n" + "\n".join(lines)
    row = matches[0]
    connect().execute(
        "UPDATE expenses SET voided_at=?, voided_by_jid=?, voided_reason=? WHERE id=?",
        (utcnow_iso(), ctx.sender_jid, query, row["id"]),
    )
    return f"Voided #{row['id']}: {_format_row(row, ctx.members)}"


def list_expenses(ctx: Ctx, limit: int = 10) -> str:
    rows = connect().execute(
        "SELECT * FROM expenses WHERE chat_jid=? AND voided_at IS NULL ORDER BY id DESC LIMIT ?",
        (ctx.chat_jid, max(1, min(int(limit), 50))),
    ).fetchall()
    if not rows:
        return "No active expenses in this chat."
    return "\n".join(_format_row(r, ctx.members) for r in rows)


def show_balances(ctx: Ctx) -> str:
    rows = connect().execute(
        "SELECT payer_jid, ower_jid, amount_cents FROM expenses "
        "WHERE chat_jid=? AND voided_at IS NULL",
        (ctx.chat_jid,),
    ).fetchall()
    if not rows:
        return "No expenses to balance."
    net: dict[str, int] = defaultdict(int)
    for r in rows:
        net[r["payer_jid"]] += r["amount_cents"]
        net[r["ower_jid"]] -= r["amount_cents"]
    lines = []
    for jid, cents in sorted(net.items(), key=lambda kv: -kv[1]):
        if cents == 0:
            continue
        name = _display_for(jid, ctx.members)
        sign = "+" if cents > 0 else ""
        lines.append(f"{name}: {sign}{_from_cents(cents):.2f} EUR")
    if not lines:
        return "Everyone is settled."
    return "\n".join(lines)


_NAME_SLUG_RE = re.compile(r"[^a-z0-9]+")


def add_member(ctx: Ctx, name: str) -> str:
    clean = (name or "").strip().lstrip("@")
    if not clean:
        return "Empty name; nothing added."
    existing = resolve(clean, ctx.members, ctx.sender_jid)
    if isinstance(existing, ResolveOk):
        return f"'{clean}' already maps to {existing.name}; nothing added."
    normalized = _NAME_SLUG_RE.sub("-", clean.lower()).strip("-")
    slug = normalized or "person"
    jid = f"{slug}@external"
    if any(m.jid == jid for m in ctx.members):
        return f"{clean} already exists as {jid}."
    new_member = Participant(jid=jid, first_name=clean)
    participants.upsert(ctx.chat_jid, new_member)
    ctx.members.append(new_member)
    return f"Added {clean} ({jid}) to this chat."


def _format_row(row, members: list[Participant]) -> str:
    payer = _display_for(row["payer_jid"], members)
    ower = _display_for(row["ower_jid"], members)
    note = f" — {row['note']}" if row["note"] else ""
    return f"#{row['id']} {payer} -> {ower} {_from_cents(row['amount_cents']):.2f} EUR{note}"
