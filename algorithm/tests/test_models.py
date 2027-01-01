"""模型与评估协议的单元测试（不依赖 MovieLens 文件）。"""

from __future__ import annotations

import numpy as np

from algorithm.evaluation import evaluate_model, leave_one_out_split
from algorithm.models import ItemCFModel, MostPopularModel, SVDModel


def small_ratings() -> np.ndarray:
    rows = [
        (1, 1, 5, 10),
        (1, 2, 4, 20),
        (1, 3, 1, 30),
        (2, 1, 4, 11),
        (2, 2, 5, 21),
        (2, 3, 1, 31),
        (3, 1, 1, 12),
        (3, 2, 2, 22),
        (3, 3, 5, 32),
        (4, 1, 5, 13),
        (4, 2, 4, 23),
        (4, 4, 4, 33),
        (5, 2, 5, 14),
        (5, 3, 4, 24),
        (5, 4, 5, 34),
    ]
    return np.asarray(rows, dtype=np.int64)


def test_most_popular_orders_by_count_and_excludes_rated():
    model = MostPopularModel().fit(small_ratings(), 5, 4)
    recs = model.recommend([], size=4)
    # 评分人数：item2=5, item1=4, item3=4, item4=2（并列时按 itemId 升序）
    assert [item for item, _score in recs] == [2, 1, 3, 4]
    assert recs[0][1] == 5.0
    recs_after_rating = model.recommend([(2, 5)], size=2)
    assert all(item != 2 for item, _score in recs_after_rating)


def test_itemcf_personalizes_and_excludes_rated():
    model = ItemCFModel(top_k=2).fit(small_ratings(), 5, 4)
    recs = model.recommend([(1, 5), (2, 4)], size=3)
    assert recs, "有正向评分时应返回推荐"
    assert all(item not in {1, 2} for item, _score in recs)
    scores = [score for _item, score in recs]
    assert scores == sorted(scores, reverse=True)
    # 只给了 1 星时没有正向兴趣，交由上层走兜底
    assert model.recommend([(1, 1)], size=3) == []


def test_svd_is_deterministic_and_returns_personalized_items():
    ratings = small_ratings()
    first = SVDModel(n_factors=2, seed=123).fit(ratings, 5, 4)
    second = SVDModel(n_factors=2, seed=123).fit(ratings, 5, 4)
    assert first.vt.shape == (2, 4)
    assert np.allclose(first.vt, second.vt)
    recs = first.recommend([(1, 5), (2, 4)], size=3)
    assert recs
    assert all(item not in {1, 2} for item, _score in recs)
    assert all(np.isfinite(score) for _item, score in recs)


def test_leave_one_out_split_holds_latest_rating_per_user():
    train, test, meta = leave_one_out_split(small_ratings())
    assert meta["evaluatedUsers"] == 5
    assert len(test) == 5
    assert len(train) + len(test) == 15
    held_out = {int(user): (int(item), int(timestamp)) for user, item, _r, timestamp in test}
    assert held_out == {1: (3, 30), 2: (3, 31), 3: (3, 32), 4: (4, 33), 5: (4, 34)}


def test_evaluation_metric_formulas():
    ratings = small_ratings()
    train, test, _meta = leave_one_out_split(ratings)
    model = MostPopularModel().fit(train, 5, 4)
    result = evaluate_model(model, train, test, n_items=4, k=10)
    assert result["evaluatedUsers"] == 5
    assert result["precisionAt10"] == round(result["hits"] / (5 * 10), 6)
    assert result["recallAt10"] == round(result["hits"] / 5, 6)
    assert 0.0 <= result["precisionAt10"] <= 1.0
    assert 0.0 <= result["catalogCoverageAt10"] <= 1.0
