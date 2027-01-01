"""推荐理由生成：所有理由均为中文可读文本且非空。"""

from __future__ import annotations

from typing import Dict, Iterable, List, Sequence, Tuple

from .data import Movie

GENRE_CN: Dict[str, str] = {
    "Action": "动作",
    "Adventure": "冒险",
    "Animation": "动画",
    "Children's": "儿童",
    "Comedy": "喜剧",
    "Crime": "犯罪",
    "Documentary": "纪录片",
    "Drama": "剧情",
    "Fantasy": "奇幻",
    "Film-Noir": "黑色电影",
    "Horror": "恐怖",
    "Musical": "歌舞",
    "Mystery": "悬疑",
    "Romance": "爱情",
    "Sci-Fi": "科幻",
    "Thriller": "惊悚",
    "War": "战争",
    "Western": "西部",
}


def genre_cn(genre: str) -> str:
    return GENRE_CN.get(genre, genre)


class ReasonGenerator:
    def __init__(self, movies: Dict[int, Movie]) -> None:
        self.movies = movies

    def title(self, item_id: int) -> str:
        movie = self.movies.get(int(item_id))
        return movie.title if movie else f"电影{item_id}"

    def itemcf_reason(self, item_id: int, anchor_item: int, anchor_rating: int) -> str:
        title = self.title(anchor_item)
        if anchor_rating >= 4:
            return f"因为你喜欢《{title}》"
        if anchor_rating == 3:
            return f"根据你对《{title}》的评分"
        return f"参考你对《{title}》的评分"

    def svd_reason(self, item_id: int, user_ratings: Sequence[Tuple[int, int]]) -> str:
        movie = self.movies.get(int(item_id))
        item_genres = set(movie.genres) if movie else set()
        usable = [
            (int(rated), int(rating))
            for rated, rating in user_ratings
            if int(rated) in self.movies
        ]
        if not usable:
            return "根据你的观影口味，为你推荐这部影片"
        sharing = [
            (rating, rated, self.movies[rated].genres)
            for rated, rating in usable
            if item_genres.intersection(self.movies[rated].genres)
        ]
        if sharing:
            # 优先同一类型中你评分最高的电影
            rating, anchor, anchor_genres = max(sharing, key=lambda row: (row[0], -row[1]))
            shared = [g for g in anchor_genres if g in item_genres]
            anchor_title = self.movies[anchor].title
            if rating >= 4:
                prefix = f"因为你喜欢《{anchor_title}》"
            elif rating == 3:
                prefix = f"根据你对《{anchor_title}》的评分"
            else:
                prefix = f"参考你对《{anchor_title}》的评分"
            return f"{prefix}，推荐同类{genre_cn(shared[0])}片"
        # 没有同类型交集时，仅按最高评分电影给出理由
        rating, anchor, _genres = max(
            [(rating, rated, self.movies[rated].genres) for rated, rating in usable],
            key=lambda row: (row[0], -row[1]),
        )
        anchor_title = self.movies[anchor].title
        if rating >= 4:
            return f"因为你喜欢《{anchor_title}》，为你推荐这部影片"
        return f"根据你对《{anchor_title}》的评分，为你推荐这部影片"

    def preference_reason(self, item_id: int, preferred_genres: Iterable[str]) -> str:
        movie = self.movies.get(int(item_id))
        preferred = set(preferred_genres)
        matched: List[str] = []
        if movie:
            matched = [g for g in movie.genres if g in preferred]
        if matched:
            names = "、".join(genre_cn(g) for g in matched)
            return f"符合你选择的偏好类型：{names}"
        return "符合你选择的偏好类型"

    def popular_reason(self, item_id: int, rating_count: int) -> str:
        movie = self.movies.get(int(item_id))
        prefix = "热门之选"
        if movie and movie.genres:
            prefix = f"热门{genre_cn(movie.genres[0])}片"
        if rating_count > 0:
            return f"{prefix}，已有 {int(rating_count)} 人评分"
        return prefix
