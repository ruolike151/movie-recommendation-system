from __future__ import annotations

import json
import sqlite3
from typing import Any


def load_genres(raw: Any) -> list[str]:
    try:
        value = json.loads(raw or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    return value if isinstance(value, list) else []


def user_public(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    return {
        "userId": row["user_id"],
        "username": row["username"],
        "preferredGenres": load_genres(row["preferred_genres"]),
    }


def movie_public(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    return {
        "itemId": row["item_id"],
        "title": row["title"],
        "genres": load_genres(row["genres"]),
        "releaseDate": row["release_date"],
    }
