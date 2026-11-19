"""SQLite persistence for the single Pay-Lens application."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from app.core.config import get_settings

DEFAULT_CATEGORIES = (
    "Groceries", "Shopping", "Transport", "Bills", "Healthcare",
    "Entertainment", "Education", "Subscriptions", "Other",
)

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_category_user_name ON categories(user_id, name COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS receipts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  image_hash TEXT NOT NULL,
  merchant TEXT,
  total TEXT,
  currency TEXT,
  receipt_date TEXT,
  category_id INTEGER REFERENCES categories(id),
  document_type TEXT NOT NULL DEFAULT 'unknown',
  review_status TEXT NOT NULL DEFAULT 'pending_review',
  warnings_json TEXT NOT NULL DEFAULT '[]',
  reporting_amount TEXT,
  exchange_rate TEXT,
  exchange_rate_date TEXT,
  exchange_rate_source TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  confirmed_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_receipts_user_date ON receipts(user_id, receipt_date);
CREATE INDEX IF NOT EXISTS ix_receipts_user_hash ON receipts(user_id, image_hash);
"""


@contextmanager
def db():
    path = Path(get_settings().sqlite_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    with db() as connection:
        connection.executescript(SCHEMA)


def user_categories(connection, user_id: int, include_archived: bool = False):
    sql = "SELECT id, name, active FROM categories WHERE user_id=?"
    if not include_archived:
        sql += " AND active=1"
    return [dict(row) for row in connection.execute(sql + " ORDER BY name, id", (user_id,))]
