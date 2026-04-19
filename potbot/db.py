import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(os.getenv("POTBOT_DB_PATH", "expenses.db"))

_SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
  id INTEGER PRIMARY KEY,
  chat_jid TEXT NOT NULL,
  created_at TEXT NOT NULL,
  created_by_jid TEXT NOT NULL,
  payer_jid TEXT NOT NULL,
  ower_jid TEXT NOT NULL,
  amount_cents INTEGER NOT NULL,
  currency TEXT NOT NULL DEFAULT 'EUR',
  note TEXT,
  source_msg_ts TEXT,
  voided_at TEXT,
  voided_by_jid TEXT,
  voided_reason TEXT
);
CREATE INDEX IF NOT EXISTS idx_expenses_chat ON expenses(chat_jid, voided_at);
"""

_conn: sqlite3.Connection | None = None


def connect(path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    global _conn
    if _conn is None:
        path.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.executescript(_SCHEMA)
    return _conn
