from __future__ import annotations

import json
import re
import sqlite3

from fastapi import APIRouter, Depends

from app.config import Settings
from app.constants import GENRES
from app.deps import get_current_user, get_db, get_settings
from app.errors import AppError
from app.schemas import LoginRequest, LoginResponse, RegisterRequest, UserOut
from app.security import create_access_token, hash_password, verify_password
from app.serializers import user_public
from app.services import algo_sync

router = APIRouter(prefix="/api/auth", tags=["auth"])

USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,20}$")


def _normalize_username(raw: str) -> str:
    return raw.strip().lower()


def _validate_username(username: str) -> None:
    if not USERNAME_PATTERN.fullmatch(username):
        raise AppError(
            400,
            "INVALID_ARGUMENT",
            "用户名需为 3～20 个字符，只能包含字母、数字和下划线",
        )


def _validate_password(password: str) -> None:
    if not 6 <= len(password) <= 64:
        raise AppError(400, "INVALID_ARGUMENT", "密码长度需为 6～64 个字符")


def _validate_genres(raw_genres: list[str] | None) -> list[str]:
    genres: list[str] = []
    for genre in raw_genres or []:
        if genre not in GENRES:
            raise AppError(400, "INVALID_ARGUMENT", "偏好类型不合法")
        if genre not in genres:
            genres.append(genre)
    return genres


@router.post("/register", response_model=UserOut, status_code=201)
def register(
    payload: RegisterRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    username = _normalize_username(payload.username)
    _validate_username(username)
    _validate_password(payload.password)
    genres = _validate_genres(payload.preferredGenres)

    existing = db.execute(
        "SELECT 1 FROM users WHERE username = ?", (username,)
    ).fetchone()
    if existing is not None:
        raise AppError(409, "USERNAME_TAKEN", "用户名已被占用")

    try:
        cursor = db.execute(
            "INSERT INTO users (username, password_hash, preferred_genres) "
            "VALUES (?, ?, ?)",
            (username, hash_password(payload.password), json.dumps(genres)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise AppError(409, "USERNAME_TAKEN", "用户名已被占用") from None

    row = db.execute(
        "SELECT user_id, username, preferred_genres FROM users WHERE user_id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    algo_sync.sync_profile_from_db(db, settings, cursor.lastrowid)
    return user_public(row)


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    username = _normalize_username(payload.username)
    row = db.execute(
        "SELECT user_id, username, password_hash, preferred_genres "
        "FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    if row is None or not verify_password(payload.password, row["password_hash"]):
        raise AppError(401, "INVALID_CREDENTIALS", "用户名或密码错误")

    token = create_access_token(
        row["user_id"], settings.secret_key, settings.token_ttl_seconds
    )
    return {
        "token": token,
        "expiresIn": settings.token_ttl_seconds,
        "user": user_public(row),
    }


@router.get("/me", response_model=UserOut)
def me(user: dict = Depends(get_current_user)) -> dict:
    return user
