from dataclasses import dataclass
from difflib import SequenceMatcher

from potbot.models import Participant

ME_TOKENS = {"me", "i", "myself", "ja", "mna", "mňa", "mne", "mi", "ma"}


@dataclass
class ResolveOk:
    jid: str
    name: str


@dataclass
class ResolveAmbiguous:
    candidates: list[Participant]


@dataclass
class ResolveMissing:
    name: str


ResolveResult = ResolveOk | ResolveAmbiguous | ResolveMissing


def _name_keys(p: Participant) -> list[str]:
    keys: list[str] = []
    for v in (p.username, p.first_name, p.last_name):
        if v:
            keys.append(v.lower())
    return keys


def resolve(name: str, members: list[Participant], sender_jid: str) -> ResolveResult:
    raw = (name or "").strip().lstrip("@")
    if not raw:
        return ResolveMissing(name=name)
    lower = raw.lower()
    if lower in ME_TOKENS:
        sender = next((m for m in members if m.jid == sender_jid), None)
        display = sender.display if sender else "me"
        return ResolveOk(jid=sender_jid, name=display)
    exact = [m for m in members if lower in _name_keys(m) or m.jid == raw]
    if len(exact) == 1:
        return ResolveOk(jid=exact[0].jid, name=exact[0].display)
    if len(exact) > 1:
        return ResolveAmbiguous(candidates=exact)
    scored: list[tuple[float, Participant]] = []
    for m in members:
        for key in _name_keys(m):
            ratio = SequenceMatcher(None, lower, key).ratio()
            if key.startswith(lower) or lower in key:
                ratio = max(ratio, 0.85)
            scored.append((ratio, m))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [(r, m) for r, m in scored if r >= 0.7]
    if not top:
        return ResolveMissing(name=raw)
    best_score = top[0][0]
    seen: set[str] = set()
    near_best: list[Participant] = []
    for r, m in top:
        if r < best_score - 0.05:
            break
        if m.jid in seen:
            continue
        seen.add(m.jid)
        near_best.append(m)
    if len(near_best) == 1:
        return ResolveOk(jid=near_best[0].jid, name=near_best[0].display)
    return ResolveAmbiguous(candidates=near_best)
