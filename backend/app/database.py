from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT,
    preferred_genres TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS movies (
    item_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    genres TEXT NOT NULL DEFAULT '[]',
    release_date TEXT
);

CREATE TABLE IF NOT EXISTS ratings (
    user_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    PRIMARY KEY (user_id, item_id),
    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES movies (item_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_ratings_item ON ratings (item_id);

CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    favorited_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    PRIMARY KEY (user_id, item_id),
    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES movies (item_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_favorites_user_time
    ON favorites (user_id, favorited_at DESC);

CREATE TABLE IF NOT EXISTS model_metrics (
    algo TEXT PRIMARY KEY,
    precision_at_10 REAL NOT NULL,
    recall_at_10 REAL NOT NULL
);
"""


def connect(database_path: str | Path) -> sqlite3.Connection:
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA temp_store = MEMORY")
    return connection


def init_db(database_path: str | Path) -> None:
    connection = connect(database_path)
    try:
        connection.executescript(SCHEMA_SQL)
        # MovieLens 原始用户保留 1～943；在线注册用户从 1000 开始分配。
        connection.execute(
            "INSERT INTO sqlite_sequence (name, seq) "
            "SELECT 'users', 999 "
            "WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'users')"
        )
        connection.execute(
            "UPDATE sqlite_sequence SET seq = 999 "
            "WHERE name = 'users' AND seq < 999"
        )
        connection.commit()
    finally:
        connection.close()
