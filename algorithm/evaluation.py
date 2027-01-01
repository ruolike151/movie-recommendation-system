"""离线评估：按时间留出每位用户最后一条评分，计算 Precision@10 / Recall@10。"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Sequence, Tuple

import numpy as np


def leave_one_out_split(ratings: np.ndarray) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    """每位用户按时间戳留出最后 1 条评分作为测试集。

    时间戳相同则取 itemId 最大的一条（排序后取每组最后一行）。
    """
    if not len(ratings):
        raise ValueError("评分数据为空，无法划分训练/测试集")
    order = np.lexsort((ratings[:, 1], ratings[:, 3], ratings[:, 0]))
    ordered = ratings[order]
    users = ordered[:, 0]
    last_indices = np.r_[np.nonzero(np.diff(users))[0], len(ordered) - 1]
    test_mask = np.zeros(len(ordered), dtype=bool)
    test_mask[last_indices] = True
    train = ordered[~test_mask]
    test = ordered[test_mask]
    meta = {
        "protocol": "per-user leave-one-out：每位用户按 timestamp 留出最后 1 条评分作为测试集",
        "trainRatings": int(len(train)),
        "testRatings": int(len(test)),
        "evaluatedUsers": int(len(test)),
    }
    return train, test, meta


def evaluate_model(
    model: Any,
    train_ratings: np.ndarray,
    test_ratings: np.ndarray,
    n_items: int,
    k: int = 10,
) -> Dict[str, Any]:
    """对任意实现 recommend(user_ratings, size) 的模型做 Top-K 评估。"""
    train_by_user: Dict[int, List[Tuple[int, int]]] = {}
    for user_id, item_id, rating, _ts in train_ratings:
        train_by_user.setdefault(int(user_id), []).append((int(item_id), int(rating)))
    test_by_user: Dict[int, int] = {
        int(user_id): int(item_id) for user_id, item_id, _rating, _ts in test_ratings
    }
    n_users = len(test_by_user)
    if n_users == 0:
        raise ValueError("测试集为空，无法评估")
    hits = 0
    recommended_items = set()
    for user_id, test_item in test_by_user.items():
        user_train = train_by_user.get(user_id, [])
        recommendations = model.recommend(user_train, size=k)
        recommended_ids = [int(item_id) for item_id, _score in recommendations]
        if test_item in recommended_ids:
            hits += 1
        recommended_items.update(recommended_ids)
    precision = hits / (n_users * k)
    recall = hits / n_users  # 每位用户只留出 1 条，命中数 / 1 再对用户平均
    coverage = len(recommended_items) / int(n_items) if n_items else 0.0
    return {
        "algo": getattr(model, "name", type(model).__name__),
        "precisionAt10": round(float(precision), 6),
        "recallAt10": round(float(recall), 6),
        "hits": int(hits),
        "evaluatedUsers": int(n_users),
        "catalogCoverageAt10": round(float(coverage), 6),
    }
