"""MovieLens 100K 数据读取、清洗与基础统计。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from .config import DATA_DIR

# u.item 中 19 个类型列去掉 unknown 后的 18 个官方类型（顺序与接口文档第 6 节一致）
GENRES: List[str] = [
    "Action",
    "Adventure",
    "Animation",
    "Children's",
    "Comedy",
    "Crime",
    "Documentary",
    "Drama",
    "Fantasy",
    "Film-Noir",
    "Horror",
    "Musical",
    "Mystery",
    "Romance",
    "Sci-Fi",
    "Thriller",
    "War",
    "Western",
]
GENRE_SET = frozenset(GENRES)


@dataclass(frozen=True)
class Movie:
    item_id: int
    title: str
    release_date: Optional[str]
    genres: Tuple[str, ...]


@dataclass
class Dataset:
    ratings: np.ndarray  # int64，形状 (N, 4)：userId, itemId, rating, timestamp
    movies: Dict[int, Movie]
    cleaning: Dict[str, int] = field(default_factory=dict)
    source_dir: str = ""

    @property
    def n_users(self) -> int:
        return int(self.ratings[:, 0].max()) if len(self.ratings) else 0

    @property
    def n_items(self) -> int:
        return max(self.movies) if self.movies else 0

    def ratings_by_user(self) -> Dict[int, List[Tuple[int, int]]]:
        """返回 {userId: [(itemId, rating), ...]}，用于在线打分时折叠用户向量。"""
        grouped: Dict[int, List[Tuple[int, int]]] = {}
        for user_id, item_id, rating, _ts in self.ratings:
            grouped.setdefault(int(user_id), []).append((int(item_id), int(rating)))
        return grouped


def read_ratings(path: Path) -> np.ndarray:
    """读取 u.data（制表符分隔：user id | item id | rating | timestamp）。"""
    rows: List[Tuple[int, int, int, int]] = []
    with open(path, "r", encoding="latin-1") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) < 4:
                parts = line.split()
            if len(parts) < 4:
                continue
            try:
                user_id, item_id, rating, timestamp = (int(x) for x in parts[:4])
            except ValueError:
                continue
            rows.append((user_id, item_id, rating, timestamp))
    return np.asarray(rows, dtype=np.int64).reshape(-1, 4)


def read_movies(path: Path) -> Dict[int, Movie]:
    """读取 u.item（竖线分隔），解析英文原片名与类型。"""
    movies: Dict[int, Movie] = {}
    with open(path, "r", encoding="latin-1") as fh:
        for line in fh:
            line = line.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("|")
            if len(parts) < 24:
                continue
            try:
                item_id = int(parts[0])
            except ValueError:
                continue
            # parts[5] 是 unknown，parts[6:24] 依次对应 GENRES 中的 18 个类型
            flags = parts[6:24]
            genres = tuple(g for g, flag in zip(GENRES, flags) if flag.strip() == "1")
            release_date = parts[2].strip() or None
            movies[item_id] = Movie(
                item_id=item_id,
                title=parts[1].strip(),
                release_date=release_date,
                genres=genres,
            )
    return movies


def clean_ratings(
    ratings: np.ndarray, movies: Dict[int, Movie]
) -> Tuple[np.ndarray, Dict[str, int]]:
    """做简单清洗：非法评分/未知电影丢弃；同一用户同一电影只保留最新一条。"""
    raw_total = int(len(ratings))
    invalid = 0
    duplicates = 0
    latest: Dict[Tuple[int, int], Tuple[int, int, int, int]] = {}
    for row in ratings:
        user_id, item_id, rating, timestamp = (int(x) for x in row)
        if user_id < 1 or item_id not in movies or not (1 <= rating <= 5):
            invalid += 1
            continue
        key = (user_id, item_id)
        previous = latest.get(key)
        if previous is not None:
            duplicates += 1
            if timestamp < previous[3]:
                continue
        latest[key] = (user_id, item_id, rating, timestamp)

    cleaned = np.asarray(list(latest.values()), dtype=np.int64).reshape(-1, 4)
    if len(cleaned):
        cleaned = cleaned[np.lexsort((cleaned[:, 3], cleaned[:, 1], cleaned[:, 0]))]
    stats = {
        "raw": raw_total,
        "cleaned": int(len(cleaned)),
        "invalid": invalid,
        "duplicates": duplicates,
    }
    return cleaned, stats


def load_dataset(data_dir: Optional[Path] = None) -> Dataset:
    """加载并清洗 MovieLens 100K。"""
    directory = Path(data_dir) if data_dir is not None else Path(DATA_DIR)
    ratings_path = directory / "u.data"
    items_path = directory / "u.item"
    if not ratings_path.exists() or not items_path.exists():
        raise FileNotFoundError(
            f"未找到 MovieLens 100K 数据（{directory}）。"
            "请先运行：python algorithm/scripts/download_data.py"
        )
    movies = read_movies(items_path)
    raw = read_ratings(ratings_path)
    cleaned, stats = clean_ratings(raw, movies)
    return Dataset(ratings=cleaned, movies=movies, cleaning=stats, source_dir=str(directory))


def to_dense_matrix(ratings: np.ndarray, n_users: int, n_items: int) -> np.ndarray:
    """把评分记录转换为稠密用户-物品矩阵（未评分位置为 0）。"""
    matrix = np.zeros((int(n_users), int(n_items)), dtype=np.float64)
    if len(ratings):
        user_idx = ratings[:, 0].astype(int) - 1
        item_idx = ratings[:, 1].astype(int) - 1
        matrix[user_idx, item_idx] = ratings[:, 2].astype(float)
    return matrix
