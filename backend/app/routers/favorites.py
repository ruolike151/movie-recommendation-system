from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Query

from app.deps import get_current_user, get_db
from app.errors import AppError
from app.schemas import FavoriteListResponse, FavoriteOut
from app.serializers import movie_public

router = APIRouter(prefix="/api", tags=["favorites"])


def _ensure_movie_exists(db: sqlite3.Connection, item_id: int) -> None:
    movie = db.execute(
        "SELECT 1 FROM movies WHERE item_id = ?", (item_id,)
    ).fetchone()
    if movie is None:
        raise AppError(404, "MOVIE_NOT_FOUND", "电影不存在")


@router.put("/movies/{item_id}/favorite", response_model=FavoriteOut)
def add_favorite(
    item_id: int,
    db: sqlite3.Connection = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    _ensure_movie_exists(db, item_id)
    db.execute(
        "INSERT OR IGNORE INTO favorites (user_id, item_id) VALUES (?, ?)",
        (user["userId"], item_id),
    )
    db.commit()
    return {"itemId": item_id, "isFavorited": True}


@router.delete("/movies/{item_id}/favorite", response_model=FavoriteOut)
def remove_favorite(
    item_id: int,
    db: sqlite3.Connection = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    _ensure_movie_exists(db, item_id)
    db.execute(
        "DELETE FROM favorites WHERE user_id = ? AND item_id = ?",
        (user["userId"], item_id),
    )
    db.commit()
    return {"itemId": item_id, "isFavorited": False}


@router.get("/me/favorites", response_model=FavoriteListResponse)
def list_favorites(
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> dict:
    total = db.execute(
        "SELECT COUNT(*) FROM favorites WHERE user_id = ?",
        (user["userId"],),
    ).fetchone()[0]
    rows = db.execute(
        "SELECT m.item_id, m.title, m.genres, m.release_date "
        "FROM favorites f JOIN movies m ON m.item_id = f.item_id "
        "WHERE f.user_id = ? "
        "ORDER BY f.favorited_at DESC, m.item_id ASC "
        "LIMIT ? OFFSET ?",
        (user["userId"], pageSize, (page - 1) * pageSize),
    ).fetchall()
    return {
        "items": [movie_public(row) for row in rows],
        "page": page,
        "pageSize": pageSize,
        "total": total,
    }
