"""推荐服务与在线同步接口的集成测试（需要 MovieLens 100K 数据或已训练产物）。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from algorithm import config
from algorithm.artifacts import BUNDLE_NAME, save_artifacts
from algorithm.data import load_dataset
from algorithm.profiles import ProfileStore
from algorithm.recommender import Recommender
from algorithm.service import create_app
from algorithm.train import fit_models


@pytest.fixture(scope="session")
def dataset():
    if not (config.DATA_DIR / "u.data").exists():
        pytest.skip("MovieLens 100K 数据未下载，跳过服务集成测试")
    return load_dataset(config.DATA_DIR)


@pytest.fixture(scope="session")
def recommender(dataset, tmp_path_factory):
    if not (config.MODEL_DIR / BUNDLE_NAME).exists():
        popular, itemcf, svd = fit_models(
            dataset.ratings,
            dataset.n_users,
            dataset.n_items,
            factors=config.SVD_FACTORS,
            seed=config.RANDOM_SEED,
        )
        save_artifacts(
            config.MODEL_DIR,
            popular=popular,
            itemcf=itemcf,
            svd=svd,
            metadata={"generatedBy": "pytest"},
        )
    runtime_dir = tmp_path_factory.mktemp("algorithm_runtime")
    return Recommender.load(profile_db=runtime_dir / "profiles.sqlite3")


@pytest.fixture(scope="session")
def client(recommender):
    app = create_app(recommender=recommender)
    with TestClient(app) as test_client:
        yield test_client


def assert_item_shape(items):
    for item in items:
        assert set(item.keys()) == {"itemId", "title", "score", "reason"}
        assert isinstance(item["itemId"], int)
        assert isinstance(item["title"], str) and item["title"].strip()
        assert isinstance(item["score"], (int, float)) and 0.0 <= item["score"] <= 1.0
        assert isinstance(item["reason"], str) and item["reason"].strip()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "UP"}


def test_recommend_known_movielens_user(client, dataset):
    response = client.get("/recommend", params={"userId": 1, "size": 10})
    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {"algo", "items"}
    assert payload["algo"] in {"ItemCF", "SVD"}
    items = payload["items"]
    assert len(items) == 10
    assert_item_shape(items)
    ids = [item["itemId"] for item in items]
    assert len(ids) == len(set(ids))
    scores = [item["score"] for item in items]
    assert scores == sorted(scores, reverse=True)
    rated_by_user_1 = {
        int(item_id)
        for user_id, item_id, _rating, _timestamp in dataset.ratings
        if int(user_id) == 1
    }
    assert not set(ids).intersection(rated_by_user_1)


def test_recommend_default_algo_matches_config(client, recommender):
    response = client.get("/recommend", params={"userId": 1, "size": 10})
    assert response.status_code == 200
    assert response.json()["algo"] == recommender.default_algo
    assert recommender.default_algo == config.DEFAULT_RECOMMEND_ALGO


@pytest.mark.parametrize(
    "params",
    [
        {"userId": 1, "size": 0},
        {"userId": 1, "size": 51},
        {"userId": 0, "size": 10},
    ],
)
def test_recommend_rejects_invalid_arguments(client, params):
    response = client.get("/recommend", params=params)
    assert response.status_code == 400


def test_unknown_online_user_gets_popular_fallback(client):
    response = client.get("/recommend", params={"userId": 2101, "size": 10})
    assert response.status_code == 200
    payload = response.json()
    assert payload["algo"] == "MostPopular"
    assert len(payload["items"]) == 10
    assert_item_shape(payload["items"])


def test_preference_cold_start_and_preferences_update(client, dataset):
    user_id = 2102
    response = client.put(
        f"/internal/users/{user_id}/profile",
        json={"preferredGenres": ["Sci-Fi", "Animation"], "ratings": []},
    )
    assert response.status_code == 200
    assert response.json()["ratingCount"] == 0
    payload = client.get("/recommend", params={"userId": user_id, "size": 10}).json()
    assert payload["algo"] == "Preference"
    assert len(payload["items"]) == 10
    assert_item_shape(payload["items"])
    for item in payload["items"]:
        genres = set(dataset.movies[item["itemId"]].genres)
        assert genres.intersection({"Sci-Fi", "Animation"})
        assert "偏好" in item["reason"]

    response = client.put(
        f"/internal/users/{user_id}/preferences", json={"preferredGenres": ["Romance"]}
    )
    assert response.status_code == 200
    payload = client.get("/recommend", params={"userId": user_id, "size": 10}).json()
    assert payload["algo"] == "Preference"
    for item in payload["items"]:
        assert "Romance" in dataset.movies[item["itemId"]].genres

    response = client.put(
        f"/internal/users/{user_id}/preferences", json={"preferredGenres": []}
    )
    assert response.status_code == 200
    payload = client.get("/recommend", params={"userId": user_id, "size": 10}).json()
    assert payload["algo"] == "MostPopular"


def test_online_rating_updates_recommendations(client):
    user_id = 2103
    response = client.put(
        f"/internal/users/{user_id}/ratings/318", json={"rating": 5}
    )
    assert response.status_code == 200
    first = client.get("/recommend", params={"userId": user_id, "size": 10}).json()
    assert first["algo"] in {"ItemCF", "SVD"}
    assert_item_shape(first["items"])
    first_ids = [item["itemId"] for item in first["items"]]
    assert 318 not in first_ids

    # 给当前推荐第一名打 1 星：下一次推荐必须不再包含它，且推荐结果发生变化
    top_item = first_ids[0]
    response = client.put(
        f"/internal/users/{user_id}/ratings/{top_item}", json={"rating": 1}
    )
    assert response.status_code == 200
    second = client.get("/recommend", params={"userId": user_id, "size": 10}).json()
    second_ids = [item["itemId"] for item in second["items"]]
    assert len(second["items"]) == 10
    assert top_item not in second_ids
    assert second_ids != first_ids
    assert_item_shape(second["items"])


def test_full_profile_replace_upsert_and_persistence(client, recommender):
    user_id = 2104
    profile = {
        "preferredGenres": ["Action", "Comedy"],
        "ratings": [{"itemId": 1, "rating": 4}, {"itemId": 2, "rating": 5}],
    }
    response = client.put(f"/internal/users/{user_id}/profile", json=profile)
    assert response.status_code == 200
    assert response.json() == {
        "userId": user_id,
        "preferredGenres": ["Action", "Comedy"],
        "ratingCount": 2,
    }
    # 全量替换幂等
    response = client.put(f"/internal/users/{user_id}/profile", json=profile)
    assert response.status_code == 200
    saved = client.get(f"/internal/users/{user_id}/profile").json()
    assert saved["ratings"] == [
        {"itemId": 1, "rating": 4},
        {"itemId": 2, "rating": 5},
    ]
    # 单条增量评分覆盖原评分
    response = client.put(
        f"/internal/users/{user_id}/ratings/1", json={"rating": 3}
    )
    assert response.status_code == 200
    saved = client.get(f"/internal/users/{user_id}/profile").json()
    assert saved["ratings"] == [
        {"itemId": 1, "rating": 3},
        {"itemId": 2, "rating": 5},
    ]
    # 重新打开数据库仍能读到，验证持久化
    reopened = ProfileStore(recommender.store.db_path)
    assert reopened.get_profile(user_id) == (["Action", "Comedy"], [(1, 3), (2, 5)])


def test_profile_without_ratings_or_preferences_falls_back_to_popular(client):
    user_id = 2105
    response = client.put(
        f"/internal/users/{user_id}/profile",
        json={"preferredGenres": [], "ratings": []},
    )
    assert response.status_code == 200
    payload = client.get("/recommend", params={"userId": user_id, "size": 10}).json()
    assert payload["algo"] == "MostPopular"
    assert len(payload["items"]) == 10


def test_sync_validation_errors(client):
    # 不允许通过内部同步接口覆盖 MovieLens 数据集用户（1～943）
    response = client.put(
        "/internal/users/1/profile", json={"preferredGenres": [], "ratings": []}
    )
    assert response.status_code == 400
    # 非法类型 unknown
    response = client.put(
        "/internal/users/2106/profile",
        json={"preferredGenres": ["unknown"], "ratings": []},
    )
    assert response.status_code == 400
    # 评分越界
    response = client.put(
        "/internal/users/2106/ratings/318", json={"rating": 0}
    )
    assert response.status_code == 400
    # 电影不存在
    response = client.put(
        "/internal/users/2106/ratings/999999", json={"rating": 5}
    )
    assert response.status_code == 400
    # 未同步资料的用户查询返回 404
    assert client.get("/internal/users/2200/profile").status_code == 404


def test_itemcf_serving_path(tmp_path):
    model = Recommender.load(default_algo="ItemCF", profile_db=tmp_path / "profiles.sqlite3")
    payload = model.recommend(user_id=1, size=10)
    assert payload["algo"] == "ItemCF"
    assert len(payload["items"]) == 10
    assert_item_shape(payload["items"])
    for item in payload["items"]:
        # ItemCF 的理由必须带一部已评分电影
        assert "《" in item["reason"] and "》" in item["reason"]
