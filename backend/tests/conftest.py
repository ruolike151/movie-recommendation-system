from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

from tests.helpers import seed_movies  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    settings = Settings(
        database_path=tmp_path / "test.db",
        secret_key="test-secret-key",
        token_ttl_seconds=3600,
        algo_service_url="http://127.0.0.1:9",
        algo_timeout_seconds=0.2,
        cors_origins=("http://localhost:5173",),
    )
    return create_app(settings)


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _fast_fail_algo_sync(monkeypatch):
    """默认模拟算法服务不可用，避免每个测试都等待真实 HTTP 超时。"""

    def fail(url, **kwargs):
        raise RuntimeError("algo sync is disabled in tests")

    monkeypatch.setattr("app.services.algo_sync.httpx.put", fail)


@pytest.fixture()
def sample_movies(app):
    movies = [
        {
            "itemId": 1,
            "title": "Alpha",
            "genres": ["Drama"],
            "releaseDate": "1994-01-01",
        },
        {
            "itemId": 2,
            "title": "Beta",
            "genres": ["Action", "Sci-Fi"],
            "releaseDate": "1995-02-02",
        },
        {
            "itemId": 3,
            "title": "Gamma",
            "genres": ["Comedy"],
            "releaseDate": None,
        },
    ]
    seed_movies(app, movies)
    return movies
