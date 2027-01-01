from __future__ import annotations

from pydantic import BaseModel


class RegisterRequest(BaseModel):
    username: str
    password: str
    preferredGenres: list[str] | None = None


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    userId: int
    username: str
    preferredGenres: list[str]


class LoginResponse(BaseModel):
    token: str
    expiresIn: int
    user: UserOut


class MovieOut(BaseModel):
    itemId: int
    title: str
    genres: list[str]
    releaseDate: str | None


class MovieDetailOut(MovieOut):
    myRating: int | None
    isFavorited: bool


class MovieListResponse(BaseModel):
    items: list[MovieOut]
    page: int
    pageSize: int
    total: int


class RatingRequest(BaseModel):
    rating: int


class RatingOut(BaseModel):
    itemId: int
    rating: int


class FavoriteOut(BaseModel):
    itemId: int
    isFavorited: bool


class FavoriteListResponse(BaseModel):
    items: list[MovieOut]
    page: int
    pageSize: int
    total: int


class RecommendedItem(BaseModel):
    itemId: int
    title: str
    score: float
    reason: str


class RecommendationResponse(BaseModel):
    algo: str
    items: list[RecommendedItem]


class RatingBucket(BaseModel):
    rating: int
    count: int


class RatingDistributionResponse(BaseModel):
    total: int
    buckets: list[RatingBucket]


class GenrePopularityItem(BaseModel):
    genre: str
    count: int


class GenrePopularityResponse(BaseModel):
    genres: list[GenrePopularityItem]


class ModelMetric(BaseModel):
    algo: str
    precisionAt10: float
    recallAt10: float


class ModelMetricsResponse(BaseModel):
    metrics: list[ModelMetric]
