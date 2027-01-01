"""FastAPI 推荐服务：供 A 的后端在 http://localhost:8000 调用。

对外（A 调用）：
    GET /recommend?userId=<用户ID>&size=<条数>
    GET /health

内部同步（A 在用户评分/偏好变化后调用，写入 B 的持久化资料库）：
    PUT /internal/users/{userId}/profile
    PUT /internal/users/{userId}/ratings/{itemId}
    PUT /internal/users/{userId}/preferences
    GET /internal/users/{userId}/profile
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from .recommender import Recommender

logger = logging.getLogger("algorithm.service")


class RatingBody(BaseModel):
    rating: int


class RatingItem(BaseModel):
    itemId: int
    rating: int


class ProfileBody(BaseModel):
    preferredGenres: List[str] = Field(default_factory=list)
    ratings: List[RatingItem] = Field(default_factory=list)


class PreferencesBody(BaseModel):
    preferredGenres: List[str]


def create_app(recommender: Optional[Recommender] = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if getattr(app.state, "recommender", None) is None:
            app.state.recommender = Recommender.load()
        logger.info("推荐算法服务已就绪，默认算法：%s", app.state.recommender.default_algo)
        yield

    app = FastAPI(
        title="个性化电影推荐系统 · 算法服务（任务 B）",
        version="1.0.0",
        description="MovieLens 100K 上训练的热门 / ItemCF / SVD 推荐服务",
        lifespan=lifespan,
    )
    app.state.recommender = recommender

    def get_recommender(request: Request) -> Recommender:
        return request.app.state.recommender

    @app.get("/health")
    def health() -> dict:
        return {"status": "UP"}

    @app.get("/recommend")
    def recommend(request: Request, userId: int, size: int = 10) -> dict:
        recommender = get_recommender(request)
        try:
            return recommender.recommend(userId, size)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/internal/users/{userId}/profile")
    def sync_profile(userId: int, payload: ProfileBody, request: Request) -> dict:
        recommender = get_recommender(request)
        try:
            ratings = [(item.itemId, item.rating) for item in payload.ratings]
            return recommender.sync_profile(userId, payload.preferredGenres, ratings)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/internal/users/{userId}/ratings/{itemId}")
    def sync_rating(userId: int, itemId: int, payload: RatingBody, request: Request) -> dict:
        recommender = get_recommender(request)
        try:
            return recommender.sync_rating(userId, itemId, payload.rating)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/internal/users/{userId}/preferences")
    def sync_preferences(userId: int, payload: PreferencesBody, request: Request) -> dict:
        recommender = get_recommender(request)
        try:
            return recommender.sync_preferences(userId, payload.preferredGenres)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/internal/users/{userId}/profile")
    def read_profile(userId: int, request: Request) -> dict:
        recommender = get_recommender(request)
        profile = recommender.get_profile(userId)
        if profile is None:
            raise HTTPException(status_code=404, detail=f"用户 {userId} 的资料尚未同步")
        return profile

    return app


app = create_app()
