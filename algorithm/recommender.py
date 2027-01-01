"""服务层推荐编排：按用户类型选择算法，处理冷启动、推荐理由与在线资料。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from . import config
from .artifacts import load_artifacts
from .data import GENRE_SET, Dataset, Movie, load_dataset
from .models import ItemCFModel, MostPopularModel, SVDModel
from .profiles import ProfileStore
from .reasons import ReasonGenerator

VALID_SERVING_ALGOS = ("ItemCF", "SVD")
SIZE_MIN = 1
SIZE_MAX = 50


def _normalize_scores(recs: Sequence[Tuple[int, float]]) -> List[Tuple[int, float]]:
    """把原始分数线性归一化到 0～1（Top1 为 1），保留降序。"""
    if not recs:
        return []
    raw = np.asarray([float(score) for _item, score in recs], dtype=np.float64)
    highest = float(raw.max())
    lowest = float(raw.min())
    if highest - lowest < 1e-12:
        normalized = np.ones_like(raw)
    else:
        normalized = (raw - lowest) / (highest - lowest)
    return [
        (int(item_id), round(float(score), 4))
        for (item_id, _raw), score in zip(recs, normalized)
    ]


class Recommender:
    def __init__(
        self,
        *,
        movies: Dict[int, Movie],
        ml_ratings: Dict[int, List[Tuple[int, int]]],
        n_users: int,
        popular: MostPopularModel,
        itemcf: ItemCFModel,
        svd: SVDModel,
        store: ProfileStore,
        default_algo: str = "SVD",
    ) -> None:
        if default_algo not in VALID_SERVING_ALGOS:
            raise ValueError(f"不支持的默认算法：{default_algo}，可选：{', '.join(VALID_SERVING_ALGOS)}")
        self.movies = movies
        self.ml_ratings = ml_ratings
        self.n_users = int(n_users)
        self.n_items = len(movies)
        self.popular = popular
        self.itemcf = itemcf
        self.svd = svd
        self.store = store
        self.default_algo = default_algo
        self.reasons = ReasonGenerator(movies)

    @classmethod
    def load(
        cls,
        *,
        data_dir: Optional[Path] = None,
        model_dir: Optional[Path] = None,
        profile_db: Optional[Path] = None,
        default_algo: Optional[str] = None,
    ) -> "Recommender":
        dataset = load_dataset(data_dir or config.DATA_DIR)
        artifacts = load_artifacts(model_dir or config.MODEL_DIR)
        popular = MostPopularModel.from_stats(artifacts["popular_counts"], artifacts["global_mean"])
        itemcf = ItemCFModel.from_similarity(artifacts["item_similarity"], artifacts["global_mean"])
        svd = SVDModel.from_factors(artifacts["svd_vt"], artifacts["global_mean"])
        shapes = {popular.n_items, itemcf.n_items, svd.n_items, dataset.n_items}
        if len(shapes) != 1:
            raise ValueError(
                f"模型产物与数据不一致（物品数：{sorted(shapes)}），请重新运行 python -m algorithm.train"
            )
        if itemcf.similarity.shape != (dataset.n_items, dataset.n_items):
            raise ValueError("ItemCF 相似度矩阵维度与电影数量不一致，请重新训练")
        store = ProfileStore(profile_db or config.PROFILE_DB)
        return cls(
            movies=dataset.movies,
            ml_ratings=dataset.ratings_by_user(),
            n_users=dataset.n_users,
            popular=popular,
            itemcf=itemcf,
            svd=svd,
            store=store,
            default_algo=default_algo or config.DEFAULT_RECOMMEND_ALGO,
        )

    # ------------------------------------------------------------------ 推荐
    def _popular_result(self, size: int) -> Dict[str, Any]:
        recs = self.popular.recommend([], size=size)
        normalized = _normalize_scores(recs)
        items = [
            {
                "itemId": item_id,
                "title": self.movies[item_id].title,
                "score": score,
                "reason": self.reasons.popular_reason(
                    item_id, int(self.popular.counts[item_id - 1])
                ),
            }
            for item_id, score in normalized
        ]
        return {"algo": "MostPopular", "items": items}

    def _preference_result(self, preferred_genres: Sequence[str], size: int) -> Dict[str, Any]:
        preferred = list(dict.fromkeys(preferred_genres))
        pref_set = set(preferred)
        candidates = [
            item_id
            for item_id, movie in self.movies.items()
            if pref_set.intersection(movie.genres)
        ]
        candidates.sort(key=lambda item_id: (-int(self.popular.counts[item_id - 1]), item_id))
        candidates = candidates[:size]
        recs = [
            (item_id, float(self.popular.counts[item_id - 1])) for item_id in candidates
        ]
        normalized = _normalize_scores(recs)
        items = [
            {
                "itemId": item_id,
                "title": self.movies[item_id].title,
                "score": score,
                "reason": self.reasons.preference_reason(item_id, preferred),
            }
            for item_id, score in normalized
        ]
        return {"algo": "Preference", "items": items}

    def _rated_result(
        self,
        ratings: Sequence[Tuple[int, int]],
        size: int,
        preferred_genres: Sequence[str],
    ) -> Dict[str, Any]:
        if self.default_algo == "ItemCF":
            model = self.itemcf
            algo = "ItemCF"
        else:
            model = self.svd
            algo = "SVD"
        recs = model.recommend(ratings, size=size)
        normalized = _normalize_scores(recs)
        items: List[Dict[str, Any]] = []
        for item_id, score in normalized:
            if algo == "ItemCF":
                anchor = model.explain(ratings, item_id)
                if anchor is None:
                    reason = "根据你的观影偏好为你推荐"
                else:
                    anchor_item, anchor_rating = anchor
                    reason = self.reasons.itemcf_reason(item_id, anchor_item, anchor_rating)
            else:
                reason = self.reasons.svd_reason(item_id, ratings)
            items.append(
                {
                    "itemId": item_id,
                    "title": self.movies[item_id].title,
                    "score": score,
                    "reason": reason,
                }
            )
        if items:
            return {"algo": algo, "items": items}
        # 理论上不会进入（有评分时模型至少能返回候选）；兜底走偏好/热门
        if preferred_genres:
            fallback = self._preference_result(preferred_genres, size)
            if fallback["items"]:
                return fallback
        return self._popular_result(size)

    def recommend(self, user_id: int, size: int = 10) -> Dict[str, Any]:
        """主推荐入口：返回 {"algo": ..., "items": [...]}。"""
        user_id = int(user_id)
        size = int(size)
        if user_id < 1:
            raise ValueError("userId 必须为正整数")
        if not (SIZE_MIN <= size <= SIZE_MAX):
            raise ValueError(f"size 取值范围为 {SIZE_MIN}～{SIZE_MAX}")

        ratings: List[Tuple[int, int]] = []
        preferred: List[str] = []
        if 1 <= user_id <= self.n_users:
            # MovieLens 数据集用户 1～943：用数据集里的历史评分
            ratings = self.ml_ratings.get(user_id, [])
        else:
            # 注册用户（接口约定 userId >= 1000）：读取 A 同步过来的资料
            profile = self.store.get_profile(user_id)
            if profile is not None:
                preferred, ratings = profile

        if ratings:
            return self._rated_result(ratings, size, preferred)
        if preferred:
            result = self._preference_result(preferred, size)
            if result["items"]:
                return result
        return self._popular_result(size)

    # ------------------------------------------------------------ 内部同步接口
    @staticmethod
    def _validate_online_user(user_id: int) -> int:
        user_id = int(user_id)
        if user_id < 1000:
            raise ValueError("内部同步接口仅接受 userId ≥ 1000 的注册用户")
        return user_id

    @staticmethod
    def _validate_genres(preferred_genres: Optional[Iterable[str]]) -> List[str]:
        cleaned: List[str] = []
        if preferred_genres is None:
            return cleaned
        for genre in preferred_genres:
            name = str(genre)
            if name not in GENRE_SET:
                raise ValueError(f"非法偏好类型：{name}")
            if name not in cleaned:
                cleaned.append(name)
        return cleaned

    def _validate_rating(self, item_id: int, rating: int) -> Tuple[int, int]:
        item_id = int(item_id)
        if item_id not in self.movies:
            raise ValueError(f"电影不存在：{item_id}")
        if isinstance(rating, bool) or not isinstance(rating, int) or not (1 <= rating <= 5):
            raise ValueError("评分必须是 1～5 的整数")
        return item_id, int(rating)

    def sync_profile(
        self,
        user_id: int,
        preferred_genres: Sequence[str],
        ratings: Sequence[Tuple[int, int]],
    ) -> Dict[str, Any]:
        uid = self._validate_online_user(user_id)
        genres = self._validate_genres(preferred_genres)
        seen = set()
        cleaned: List[Tuple[int, int]] = []
        for item_id, rating in ratings:
            cleaned_item, cleaned_rating = self._validate_rating(item_id, rating)
            if cleaned_item in seen:
                raise ValueError(f"评分列表中电影 {cleaned_item} 重复")
            seen.add(cleaned_item)
            cleaned.append((cleaned_item, cleaned_rating))
        self.store.replace_profile(uid, genres, cleaned)
        return {"userId": uid, "preferredGenres": genres, "ratingCount": len(cleaned)}

    def sync_rating(self, user_id: int, item_id: int, rating: int) -> Dict[str, Any]:
        uid = self._validate_online_user(user_id)
        cleaned_item, cleaned_rating = self._validate_rating(item_id, rating)
        self.store.upsert_rating(uid, cleaned_item, cleaned_rating)
        return {"userId": uid, "itemId": cleaned_item, "rating": cleaned_rating}

    def sync_preferences(self, user_id: int, preferred_genres: Sequence[str]) -> Dict[str, Any]:
        uid = self._validate_online_user(user_id)
        genres = self._validate_genres(preferred_genres)
        self.store.set_preferences(uid, genres)
        return {"userId": uid, "preferredGenres": genres}

    def get_profile(self, user_id: int) -> Optional[Dict[str, Any]]:
        profile = self.store.get_profile(int(user_id))
        if profile is None:
            return None
        preferred, ratings = profile
        return {
            "userId": int(user_id),
            "preferredGenres": preferred,
            "ratings": [{"itemId": item, "rating": rating} for item, rating in ratings],
        }
