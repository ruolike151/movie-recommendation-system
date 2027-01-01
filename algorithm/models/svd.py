"""SVD 矩阵分解推荐（PureSVD 思路：对原始评分矩阵做截断 SVD）。

未评分位置在矩阵中记 0；线上新用户用其评分向量做折叠（fold-in）：
``scores = V^T (V r_u)``。MovieLens 100K 留一法评估中，保持原始评分矩阵
比先去用户均值再做 SVD 的 Top-10 命中率更高，因此采用本方案。
"""

from __future__ import annotations

from typing import Iterable, List, Optional, Sequence, Tuple

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import svds


class SVDModel:
    name = "SVD"

    def __init__(self, n_factors: int = 100, seed: int = 0) -> None:
        self.n_factors = int(n_factors)
        self.seed = int(seed)
        self.vt = np.empty((0, 0), dtype=np.float32)
        self.global_mean = 0.0
        self.n_items = 0

    def fit(self, ratings: np.ndarray, n_users: int, n_items: int) -> "SVDModel":
        n_users = int(n_users)
        n_items = int(n_items)
        if not len(ratings) or n_users == 0 or n_items == 0:
            raise ValueError("训练数据为空，无法拟合 SVD")
        user_idx = ratings[:, 0].astype(int) - 1
        item_idx = ratings[:, 1].astype(int) - 1
        values = ratings[:, 2].astype(np.float64)
        global_mean = float(values.mean())

        k = min(self.n_factors, min(n_users, n_items) - 1)
        if k < 1:
            raise ValueError("用户数或物品数过小，无法做矩阵分解")
        matrix = csr_matrix((values, (user_idx, item_idx)), shape=(n_users, n_items))
        # 固定初始向量，保证每次训练结果一致
        v0 = np.random.default_rng(self.seed).standard_normal(min(n_users, n_items))
        _u, singular_values, vt = svds(matrix, k=k, v0=v0)
        order = np.argsort(-singular_values)
        self.vt = np.asarray(vt[order], dtype=np.float32)
        self.global_mean = global_mean
        self.n_items = n_items
        self.n_factors = int(k)
        return self

    @classmethod
    def from_factors(cls, vt: np.ndarray, global_mean: float = 0.0) -> "SVDModel":
        model = cls(n_factors=int(np.asarray(vt).shape[0]))
        model.vt = np.asarray(vt, dtype=np.float32)
        model.n_items = int(model.vt.shape[1])
        model.global_mean = float(global_mean)
        return model

    def score_all(self, user_ratings: Sequence[Tuple[int, int]]) -> np.ndarray:
        """对已知评分做折叠（fold-in），返回全部电影的排序分。"""
        scores = np.zeros(self.n_items, dtype=np.float64)
        if not user_ratings:
            return scores
        profile = np.zeros(self.n_items, dtype=np.float64)
        for item_id, rating in user_ratings:
            index = int(item_id) - 1
            if 0 <= index < self.n_items:
                profile[index] = float(rating)
        vt = self.vt.astype(np.float64)
        return vt.T @ (vt @ profile)

    def recommend(
        self,
        user_ratings: Sequence[Tuple[int, int]],
        size: int = 10,
        exclude: Optional[Iterable[int]] = None,
    ) -> List[Tuple[int, float]]:
        if not user_ratings or size <= 0:
            return []
        scores = self.score_all(user_ratings).copy()
        excluded = {int(item_id) for item_id, _rating in user_ratings}
        if exclude:
            excluded |= {int(item_id) for item_id in exclude}
        valid = [item_id - 1 for item_id in excluded if 1 <= item_id <= self.n_items]
        if valid:
            scores[valid] = -np.inf
        order = np.argsort(-scores, kind="stable")[: int(size)]
        return [
            (int(index) + 1, float(scores[index]))
            for index in order
            if np.isfinite(scores[index])
        ]
