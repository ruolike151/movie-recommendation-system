from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings
from app.database import init_db
from app.errors import register_exception_handlers
from app.routers import (
    auth,
    dashboard,
    favorites,
    health,
    movies,
    ratings,
    recommendations,
)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    init_db(settings.database_path)

    app = FastAPI(
        title="个性化电影推荐系统后端",
        version="1.0.0",
        description="接口约定见仓库根目录的 接口文档-v1.0.md",
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(movies.router)
    app.include_router(ratings.router)
    app.include_router(favorites.router)
    app.include_router(recommendations.router)
    app.include_router(dashboard.router)
    return app


app = create_app()
