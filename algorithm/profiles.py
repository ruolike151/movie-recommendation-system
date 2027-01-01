"""在线注册用户（userId >= 1000）的评分与偏好存储（SQLite 持久化）。"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Sequence, Tuple


class ProfileStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    user_id INTEGER PRIMARY KEY,
                    preferred_genres TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_ratings (
                    user_id INTEGER NOT NULL,
                    item_id INTEGER NOT NULL,
                    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, item_id)
                )
                """
            )

    def replace_profile(
        self,
        user_id: int,
        preferred_genres: Sequence[str],
        ratings: Sequence[Tuple[int, int]],
    ) -> None:
        """全量替换：用于 A 启动时对账或一次性同步完整用户资料。"""
        now = self._now()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO profiles (user_id, preferred_genres, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    preferred_genres = excluded.preferred_genres,
                    updated_at = excluded.updated_at
                """,
                (int(user_id), json.dumps(list(preferred_genres), ensure_ascii=False), now),
            )
            conn.execute("DELETE FROM user_ratings WHERE user_id = ?", (int(user_id),))
            conn.executemany(
                "INSERT INTO user_ratings (user_id, item_id, rating, updated_at) VALUES (?, ?, ?, ?)",
                [(int(user_id), int(item_id), int(rating), now) for item_id, rating in ratings],
            )

    def upsert_rating(self, user_id: int, item_id: int, rating: int) -> None:
        now = self._now()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO profiles (user_id, preferred_genres, updated_at)
                VALUES (?, '[]', ?)
                ON CONFLICT(user_id) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (int(user_id), now),
            )
            conn.execute(
                """
                INSERT INTO user_ratings (user_id, item_id, rating, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, item_id) DO UPDATE SET
                    rating = excluded.rating,
                    updated_at = excluded.updated_at
                """,
                (int(user_id), int(item_id), int(rating), now),
            )

    def set_preferences(self, user_id: int, preferred_genres: Sequence[str]) -> None:
        now = self._now()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO profiles (user_id, preferred_genres, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    preferred_genres = excluded.preferred_genres,
                    updated_at = excluded.updated_at
                """,
                (int(user_id), json.dumps(list(preferred_genres), ensure_ascii=False), now),
            )

    def get_profile(self, user_id: int) -> Optional[Tuple[List[str], List[Tuple[int, int]]]]:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT preferred_genres FROM profiles WHERE user_id = ?", (int(user_id),)
            ).fetchone()
            if row is None:
                return None
            try:
                preferred = json.loads(row["preferred_genres"])
                if not isinstance(preferred, list):
                    preferred = []
            except (TypeError, json.JSONDecodeError):
                preferred = []
            rows = conn.execute(
                "SELECT item_id, rating FROM user_ratings WHERE user_id = ? ORDER BY item_id",
                (int(user_id),),
            ).fetchall()
            ratings = [(int(rating_row["item_id"]), int(rating_row["rating"])) for rating_row in rows]
            return [str(g) for g in preferred], ratings
