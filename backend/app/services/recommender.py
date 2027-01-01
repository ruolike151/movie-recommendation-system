from __future__ import annotations

import sqlite3
from typing import Any

import httpx

from app.config import Settings
from app.services import algo_sync

FALLBACK_ALGO = "MostPopular"
FALLBACK_REASON = "当前热门，供你参考"


def call_algo_service(
    settings: Settings, user_id: int, size: int
) -> dict[str, Any] | None:
    url = f"{settings.algo_service_url}/recommend"
    try:
        response = httpx.get(
            url,
            params={"userId": user_id, "size": size},
            timeout=settings.algo_timeout_seconds,
        )
        if response.status_code != 200:
            return None
        payload = response.json()
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _normalize_algo_result(
    payload: dict[str, Any],
    db: sqlite3.Connection,
    user_id: int,
    size: int,
) -> tuple[str, list[dict[str, Any]]] | None:
    algo = payload.get("algo")
    raw_items = payload.get("items")
    if not isinstance(algo, str) or not algo.strip():
        return None
    if not isinstance(raw_items, list):
        return None

    rated_ids = {
        row["item_id"]
        for row in db.execute(
            "SELECT item_id FROM ratings WHERE user_id = ?", (user_id,)
        ).fetchall()
    }

    normalized: list[dict[str, Any]] = []
    seen: set[int] = set()
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        item_id = item.get("itemId")
        score = item.get("score")
        reason = item.get("reason")
        if (
            not isinstance(item_id, int)
            or isinstance(item_id, bool)
            or not isinstance(score, (int, float))
            or isinstance(score, bool)
            or not 0 <= float(score) <= 1
            or not isinstance(reason, str)
            or not reason.strip()
        ):
            continue
        if item_id in seen or item_id in rated_ids:
            continue
        movie = db.execute(
            "SELECT title FROM movies WHERE item_id = ?", (item_id,)
        ).fetchone()
        if movie is None:
            continue
        seen.add(item_id)
        normalized.append(
            {
                "itemId": item_id,
                "title": movie["title"],
                "score": float(score),
                "reason": reason.strip(),
            }
        )

    normalized.sort(key=lambda item: (-item["score"], item["itemId"]))
    normalized = normalized[:size]
    if not normalized:
        return None
    return algo.strip(), normalized


def most_popular(
    db: sqlite3.Connection, user_id: int, size: int
) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT m.item_id, m.title, COUNT(r.user_id) AS rating_count, "
        "AVG(r.rating) AS average_rating "
        "FROM movies m "
        "LEFT JOIN ratings r ON r.item_id = m.item_id "
        "WHERE m.item_id NOT IN "
        "(SELECT item_id FROM ratings WHERE user_id = ?) "
        "GROUP BY m.item_id "
        "ORDER BY rating_count DESC, COALESCE(average_rating, 0) DESC, "
        "m.item_id ASC "
        "LIMIT ?",
        (user_id, size),
    ).fetchall()

    total = len(rows)
    results: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        score = round(1.0 - index / total, 4) if total else 0.0
        results.append(
            {
                "itemId": row["item_id"],
                "title": row["title"],
                "score": score,
                "reason": FALLBACK_REASON,
            }
        )
    return results


def get_recommendations(
    db: sqlite3.Connection,
    settings: Settings,
    user_id: int,
    size: int,
) -> dict[str, Any]:
    if not algo_sync.sync_profile_from_db(db, settings, user_id):
        return {
            "algo": FALLBACK_ALGO,
            "items": most_popular(db, user_id, size),
        }

    payload = call_algo_service(settings, user_id, size)
    if payload is not None:
        normalized = _normalize_algo_result(payload, db, user_id, size)
        if normalized is not None:
            algo, items = normalized
            return {"algo": algo, "items": items}

    return {
        "algo": FALLBACK_ALGO,
        "items": most_popular(db, user_id, size),
    }
