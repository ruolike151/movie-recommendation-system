"""热门推荐：按评分人数排序，作为兜底与不个性化基线。"""

from __future__ import annotations

from typing import Iterable, List, Optional, Sequence, Tuple

import numpy as np


class MostPopularModel:
    name = "MostPopular"

    def __init__(self) -> None:
        self.counts = np.empty(0, dtype=np.int64)
        self.n_items = 0
        self.global_mean = 0.0

    def fit(self, ratings: np.ndarray, n_users: int, n_items: int) -> "MostPopularModel":
        self.n_items = int(n_items)
        if len(ratings):
            items = ratings[:, 1].astype(int)
            counts = np.bincount(items, minlength=self.n_items + 1)[1 : self.n_items + 1]
            self.global_mean = float(ratings[:, 2].mean())
        else:
            counts = np.zeros(self.n_items, dtype=np.int64)
            self.global_mean = 0.0
        self.counts = counts.astype(np.int64)
        return self

    @classmethod
    def from_stats(cls, counts: Sequence[int], global_mean: float = 0.0) -> "MostPopularModel":
        model = cls()
        model.counts = np.asarray(counts, dtype=np.int64)
        model.n_items = int(len(model.counts))
        model.global_mean = float(global_mean)
        return model

    def score_all(self, user_ratings: Optional[Iterable[Tuple[int, float]]] = None) -> np.ndarray:
        return self.counts.astype(np.float64)

    def recommend(
        self,
        user_ratings: Sequence[Tuple[int, int]],
        size: int = 10,
        exclude: Optional[Iterable[int]] = None,
    ) -> List[Tuple[int, float]]:
        """返回按评分人数降序的 (itemId, 评分人数)。"""
        scores = self.counts.astype(np.float64)
        excluded = {int(item_id) for item_id, _rating in user_ratings}
        if exclude:
            excluded |= {int(item_id) for item_id in exclude}
        if excluded:
            valid = [item_id - 1 for item_id in excluded if 1 <= item_id <= self.n_items]
            if valid:
                scores[valid] = -np.inf
        if size <= 0:
            return []
        order = np.argsort(-scores, kind="stable")[: int(size)]
        return [
            (int(index) + 1, float(scores[index]))
            for index in order
            if np.isfinite(scores[index]) and scores[index] > 0
        ]
