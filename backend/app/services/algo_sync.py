from __future__ import annotations

import logging
import sqlite3
from typing import Any

import httpx

from app.config import Settings
from app.serializers import load_genres

logger = logging.getLogger(__name__)


def _put_json(url: str, payload: dict[str, Any], timeout: float) -> bool:
    try:
        response = httpx.put(url, json=payload, timeout=timeout)
    except Exception as exc:
        logger.warning("算法服务同步失败（%s）：%s", url, exc)
        return False
    if response.status_code != 200:
        logger.warning("算法服务同步失败（%s）：HTTP %s", url, response.status_code)
        return False
    return True


def sync_profile_from_db(
    db: sqlite3.Connection, settings: Settings, user_id: int
) -> bool:
    user = db.execute(
        "SELECT preferred_genres FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    if user is None:
        return False
    ratings = db.execute(
        "SELECT item_id, rating FROM ratings WHERE user_id = ? ORDER BY item_id",
        (user_id,),
    ).fetchall()
    payload = {
        "preferredGenres": load_genres(user["preferred_genres"]),
        "ratings": [
            {"itemId": row["item_id"], "rating": row["rating"]}
            for row in ratings
        ],
    }
    return _put_json(
        f"{settings.algo_service_url}/internal/users/{user_id}/profile",
        payload,
        settings.algo_timeout_seconds,
    )


def sync_rating(
    settings: Settings, user_id: int, item_id: int, rating: int
) -> bool:
    return _put_json(
        f"{settings.algo_service_url}/internal/users/{user_id}/ratings/{item_id}",
        {"rating": rating},
        settings.algo_timeout_seconds,
    )
