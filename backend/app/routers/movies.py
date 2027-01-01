from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Query

from app.constants import GENRES
from app.deps import get_db, get_optional_user
from app.errors import AppError
from app.schemas import MovieDetailOut, MovieListResponse
from app.serializers import load_genres, movie_public

router = APIRouter(prefix="/api", tags=["movies"])


def _escape_like(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


@router.get("/movies", response_model=MovieListResponse)
def list_movies(
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=100),
    keyword: str | None = Query(default=None),
    genre: str | None = Query(default=None),
    db: sqlite3.Connection = Depends(get_db),
) -> dict:
    if genre is not None and genre not in GENRES:
        raise AppError(400, "INVALID_ARGUMENT", "genre 参数不合法")

    conditions: list[str] = []
    parameters: list[str] = []
    cleaned_keyword = (keyword or "").strip()
    if cleaned_keyword:
        conditions.append("LOWER(title) LIKE ? ESCAPE '\\'")
        parameters.append(f"%{_escape_like(cleaned_keyword.lower())}%")

    query = "SELECT item_id, title, genres, release_date FROM movies"
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY item_id ASC"
    rows = db.execute(query, parameters).fetchall()

    if genre is not None:
        rows = [
            row for row in rows if genre in load_genres(row["genres"])
        ]

    total = len(rows)
    start = (page - 1) * pageSize
    page_rows = rows[start : start + pageSize]
    return {
        "items": [movie_public(row) for row in page_rows],
        "page": page,
        "pageSize": pageSize,
        "total": total,
    }


@router.get("/movies/{item_id}", response_model=MovieDetailOut)
def get_movie(
    item_id: int,
    db: sqlite3.Connection = Depends(get_db),
    user: dict | None = Depends(get_optional_user),
) -> dict:
    row = db.execute(
        "SELECT item_id, title, genres, release_date FROM movies "
        "WHERE item_id = ?",
        (item_id,),
    ).fetchone()
    if row is None:
        raise AppError(404, "MOVIE_NOT_FOUND", "电影不存在")

    data = movie_public(row)
    if user is None:
        data["myRating"] = None
        data["isFavorited"] = False
        return data

    rating_row = db.execute(
        "SELECT rating FROM ratings WHERE user_id = ? AND item_id = ?",
        (user["userId"], item_id),
    ).fetchone()
    favorite_row = db.execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND item_id = ?",
        (user["userId"], item_id),
    ).fetchone()
    data["myRating"] = rating_row["rating"] if rating_row is not None else None
    data["isFavorited"] = favorite_row is not None
    return data
