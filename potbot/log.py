import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger("potbot.log")

DEFAULT_LOG_PATH = Path(os.getenv("POTBOT_LOG_PATH", "conversation_log.jsonl"))


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def append_entry(entry: dict[str, Any], path: Path = DEFAULT_LOG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_expenses(path: Path, chat_id: str) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                log.warning("skipping malformed JSONL at %s:%d", path, i)
                continue
            if entry.get("chat", {}).get("id") != chat_id:
                continue
            if entry.get("extracted", {}).get("price") is None:
                continue
            out.append(entry)
    return out
