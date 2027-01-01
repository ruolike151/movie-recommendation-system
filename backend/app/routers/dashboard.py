from __future__ import annotations

import sqlite3
from collections import defaultdict

from fastapi import APIRouter, Depends

from app.constants import GENRES
from app.deps import get_db
from app.errors import AppError
from app.schemas import (
    GenrePopularityResponse,
    ModelMetricsResponse,
    RatingDistributionResponse,
)
from app.serializers import load_genres

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/rating-distribution", response_model=RatingDistributionResponse)
def rating_distribution(
    db: sqlite3.Connection = Depends(get_db),
) -> dict:
    rows = db.execute(
        "SELECT rating, COUNT(*) AS rating_count FROM ratings GROUP BY rating"
    ).fetchall()
    counts = {int(row["rating"]): int(row["rating_count"]) for row in rows}
    buckets = [
        {"rating": rating, "count": counts.get(rating, 0)}
        for rating in range(1, 6)
    ]
    total = sum(counts.values())
    return {"total": total, "buckets": buckets}


@router.get("/genre-popularity", response_model=GenrePopularityResponse)
def genre_popularity(
    db: sqlite3.Connection = Depends(get_db),
) -> dict:
    rows = db.execute(
        "SELECT m.genres AS genres, COUNT(*) AS rating_count "
        "FROM ratings r JOIN movies m ON m.item_id = r.item_id "
        "GROUP BY m.item_id"
    ).fetchall()
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        rating_count = int(row["rating_count"])
        for genre in load_genres(row["genres"]):
            if genre in GENRES:
                counts[genre] += rating_count

    ordered = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    genres = [
        {"genre": genre, "count": count}
        for genre, count in ordered
        if count > 0
    ]
    return {"genres": genres}


@router.get("/model-metrics", response_model=ModelMetricsResponse)
def model_metrics(
    db: sqlite3.Connection = Depends(get_db),
) -> dict:
    rows = db.execute(
        "SELECT algo, precision_at_10, recall_at_10 FROM model_metrics "
        "ORDER BY CASE algo "
        "WHEN 'ItemCF' THEN 1 WHEN 'SVD' THEN 2 WHEN 'NCF' THEN 3 ELSE 4 END, "
        "algo ASC"
    ).fetchall()
    if not rows:
        raise AppError(500, "INTERNAL_ERROR", "模型指标尚未配置")
    return {
        "metrics": [
            {
                "algo": row["algo"],
                "precisionAt10": row["precision_at_10"],
                "recallAt10": row["recall_at_10"],
            }
            for row in rows
        ]
    }
