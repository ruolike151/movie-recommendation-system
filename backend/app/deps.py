from __future__ import annotations

import sqlite3
from collections.abc import Iterator

from fastapi import Depends, Header, Request

from app.config import Settings
from app.database import connect
from app.errors import AppError
from app.security import decode_access_token
from app.serializers import user_public


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    connection = connect(request.app.state.settings.database_path)
    try:
        yield connection
    finally:
        connection.close()


def _bearer_token(authorization: str | None) -> str | None:
    if authorization is None:
        return None
    scheme, separator, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not token.strip():
        raise AppError(
            401, "UNAUTHENTICATED", "登录状态无效或已过期，请重新登录"
        )
    return token.strip()


def get_optional_user(
    authorization: str | None = Header(default=None),
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict | None:
    token = _bearer_token(authorization)
    if token is None:
        return None
    user_id = decode_access_token(token, settings.secret_key)
    if user_id is None:
        raise AppError(
            401, "UNAUTHENTICATED", "登录状态无效或已过期，请重新登录"
        )
    row = db.execute(
        "SELECT user_id, username, preferred_genres FROM users "
        "WHERE user_id = ? AND password_hash IS NOT NULL",
        (user_id,),
    ).fetchone()
    if row is None:
        raise AppError(
            401, "UNAUTHENTICATED", "登录状态无效或已过期，请重新登录"
        )
    return user_public(row)


def get_current_user(
    user: dict | None = Depends(get_optional_user),
) -> dict:
    if user is None:
        raise AppError(401, "UNAUTHENTICATED", "请先登录")
    return user
