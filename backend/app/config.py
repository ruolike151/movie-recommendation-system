from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "app.db"


@dataclass(frozen=True)
class Settings:
    database_path: Path = DEFAULT_DB_PATH
    secret_key: str = "dev-only-change-me"
    token_ttl_seconds: int = 86400
    algo_service_url: str = "http://localhost:8000"
    algo_timeout_seconds: float = 2.0
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)

    @classmethod
    def from_env(cls) -> "Settings":
        cors_origins = os.getenv("APP_CORS_ORIGINS", "http://localhost:5173")
        return cls(
            database_path=Path(os.getenv("APP_DB_PATH", str(DEFAULT_DB_PATH))),
            secret_key=os.getenv("APP_SECRET_KEY", "dev-only-change-me"),
            token_ttl_seconds=int(os.getenv("APP_TOKEN_TTL_SECONDS", "86400")),
            algo_service_url=os.getenv(
                "ALGO_SERVICE_URL", "http://localhost:8000"
            ).rstrip("/"),
            algo_timeout_seconds=float(os.getenv("ALGO_TIMEOUT_SECONDS", "2")),
            cors_origins=tuple(
                origin.strip()
                for origin in cors_origins.split(",")
                if origin.strip()
            ),
        )
