from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Query

from app.config import Settings
from app.deps import get_current_user, get_db, get_settings
from app.schemas import RecommendationResponse
from app.services import recommender

router = APIRouter(prefix="/api", tags=["recommendations"])


@router.get("/recommendations", response_model=RecommendationResponse)
def get_recommendations(
    size: int = Query(default=10, ge=1, le=50),
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(get_current_user),
) -> dict:
    return recommender.get_recommendations(
        db=db,
        settings=settings,
        user_id=user["userId"],
        size=size,
    )
