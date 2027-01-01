"""基于物品的协同过滤（ItemCF）。

相似度：对原始评分矩阵做物品间余弦相似度，保留每个物品相似度最高的 top-K 邻居。
用户侧：把评分 >= 3 的电影视为正向兴趣（隐式反馈向量），预测分数为
``相似度 @ 用户兴趣向量``。这种实现方式在 MovieLens 100K 的留一法评估中
显著优于去均值版本，也便于用“因为你喜欢《X》”解释推荐。
"""

from __future__ import annotations

from typing import Iterable, List, Optional, Sequence, Tuple

import numpy as np


class ItemCFModel:
    name = "ItemCF"

    def __init__(self, top_k: int = 50) -> None:
        self.top_k = int(top_k)
        self.similarity = np.empty((0, 0), dtype=np.float64)
        self.n_items = 0

    def fit(self, ratings: np.ndarray, n_users: int, n_items: int) -> "ItemCFModel":
        n_users = int(n_users)
        n_items = int(n_items)
        matrix = np.zeros((n_users, n_items), dtype=np.float64)
        if len(ratings):
            user_idx = ratings[:, 0].astype(int) - 1
            item_idx = ratings[:, 1].astype(int) - 1
            matrix[user_idx, item_idx] = ratings[:, 2].astype(float)

        # 物品间余弦相似度：sim(i, j) = sum_u r_ui * r_uj / (||r_i|| * ||r_j||)
        norms = np.sqrt((matrix * matrix).sum(axis=0))
        denominator = np.outer(norms, norms)
        similarity = np.zeros((n_items, n_items), dtype=np.float64)
        np.divide(matrix.T @ matrix, denominator, out=similarity, where=denominator > 0)
        np.fill_diagonal(similarity, 0.0)
        np.clip(similarity, 0.0, 1.0, out=similarity)

        # 只保留每个物品最强的 top-K 邻居（对称化），降低长尾噪声
        k = min(self.top_k, n_items - 1) if self.top_k > 0 else 0
        if 0 < k < n_items - 1:
            top_idx = np.argpartition(-similarity, k, axis=1)[:, :k]
            rows = np.arange(n_items)[:, None]
            top = np.zeros_like(similarity)
            top[rows, top_idx] = similarity[rows, top_idx]
            similarity = np.maximum(top, top.T)

        self.similarity = similarity
        self.n_items = n_items
        return self

    @classmethod
    def from_similarity(cls, similarity: np.ndarray, global_mean: float = 0.0) -> "ItemCFModel":
        # global_mean 参数仅为兼容产物加载签名，本模型评分不依赖全局均值
        model = cls()
        model.similarity = np.asarray(similarity, dtype=np.float64)
        model.n_items = int(model.similarity.shape[0])
        return model

    @staticmethod
    def _liked_items(user_ratings: Sequence[Tuple[int, int]]) -> List[int]:
        """评分 >= 3 视为正向兴趣；1～2 星不贡献正向分数。"""
        return [int(item_id) for item_id, rating in user_ratings if int(rating) >= 3]

    def score_all(self, user_ratings: Sequence[Tuple[int, int]]) -> np.ndarray:
        profile = np.zeros(self.n_items, dtype=np.float64)
        for item_id in self._liked_items(user_ratings):
            index = item_id - 1
            if 0 <= index < self.n_items:
                profile[index] = 1.0
        if not profile.any():
            return np.zeros(self.n_items, dtype=np.float64)
        return self.similarity @ profile

    def recommend(
        self,
        user_ratings: Sequence[Tuple[int, int]],
        size: int = 10,
        exclude: Optional[Iterable[int]] = None,
    ) -> List[Tuple[int, float]]:
        if not user_ratings or size <= 0:
            return []
        if not self._liked_items(user_ratings):
            # 用户只给了 1～2 星，没有正向兴趣可依据，交给上层走兜底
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

    def explain(
        self, user_ratings: Sequence[Tuple[int, int]], item_id: int
    ) -> Optional[Tuple[int, int]]:
        """推荐理由依据：找出与目标电影最相似、用户评分 >= 3 的已评电影。

        返回 (已评电影 itemId, 评分)；找不到合适依据时返回 None。
        """
        if not user_ratings:
            return None
        target = int(item_id) - 1
        if not (0 <= target < self.n_items):
            return None
        best: Optional[Tuple[float, int, int]] = None
        for rated_item, rating in user_ratings:
            index = int(rated_item) - 1
            if index < 0 or index >= self.n_items or index == target:
                continue
            if rating < 3:
                continue
            similarity = float(self.similarity[target, index])
            if similarity <= 0:
                continue
            if best is None or similarity > best[0]:
                best = (similarity, int(rated_item), int(rating))
        if best is not None:
            return best[1], best[2]
        # 没有正相关的高分邻居时，退化为用户评分最高的一部电影
        rated = [(int(rating), int(item)) for item, rating in user_ratings if int(item) != int(item_id)]
        if rated:
            rating, item = max(rated, key=lambda pair: (pair[0], -pair[1]))
            return item, rating
        return None
