from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends

from app.config import Settings
from app.deps import get_current_user, get_db, get_settings
from app.errors import AppError
from app.schemas import RatingOut, RatingRequest
from app.services import algo_sync

router = APIRouter(prefix="/api", tags=["ratings"])


@router.put("/movies/{item_id}/rating", response_model=RatingOut)
def submit_rating(
    item_id: int,
    payload: RatingRequest,
    db: sqlite3.Connection = Depends(get_db),
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict:
    if not 1 <= payload.rating <= 5:
        raise AppError(400, "INVALID_RATING", "评分必须是 1–5 的整数")

    movie = db.execute(
        "SELECT 1 FROM movies WHERE item_id = ?", (item_id,)
    ).fetchone()
    if movie is None:
        raise AppError(404, "MOVIE_NOT_FOUND", "电影不存在")

    db.execute(
        "INSERT INTO ratings (user_id, item_id, rating) VALUES (?, ?, ?) "
        "ON CONFLICT(user_id, item_id) DO UPDATE SET "
        "rating = excluded.rating, "
        "updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')",
        (user["userId"], item_id, payload.rating),
    )
    db.commit()
    algo_sync.sync_rating(settings, user["userId"], item_id, payload.rating)
    return {"itemId": item_id, "rating": payload.rating}
