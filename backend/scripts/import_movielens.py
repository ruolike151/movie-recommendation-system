from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings  # noqa: E402
from app.constants import ML_GENRE_COLUMNS  # noqa: E402
from app.database import connect, init_db  # noqa: E402

MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}


def clean_title(raw_title: str) -> str:
    title = re.sub(r"\s*\(\d{4}\)\s*$", "", raw_title.strip()).strip()
    match = re.match(r"^(.*),\s*(The|A|An)$", title, flags=re.IGNORECASE)
    if match:
        title = f"{match.group(2)} {match.group(1)}".strip()
    return title


def parse_release_date(raw_date: str) -> str | None:
    value = raw_date.strip()
    if not value:
        return None
    parts = value.split("-")
    if len(parts) != 3:
        return None
    day_text, month_text, year_text = parts
    month = MONTHS.get(month_text.title())
    if month is None:
        return None
    try:
        parsed = datetime(int(year_text), month, int(day_text))
    except ValueError:
        return None
    return parsed.strftime("%Y-%m-%d")


def _timestamp_to_iso(timestamp: str) -> str:
    try:
        return datetime.fromtimestamp(
            int(timestamp), tz=timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, OverflowError, OSError):
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def import_movielens(
    ml_dir: str | Path, database_path: str | Path
) -> dict[str, int]:
    ml_path = Path(ml_dir)
    items_path = ml_path / "u.item"
    ratings_path = ml_path / "u.data"
    if not items_path.is_file():
        raise FileNotFoundError(f"找不到 MovieLens 电影文件: {items_path}")
    if not ratings_path.is_file():
        raise FileNotFoundError(f"找不到 MovieLens 评分文件: {ratings_path}")

    init_db(database_path)
    connection = connect(database_path)
    try:
        movie_count = 0
        with items_path.open("r", encoding="latin-1") as handle:
            for line in handle:
                if not line.strip():
                    continue
                parts = line.rstrip("\n").split("|")
                if len(parts) < 24:
                    continue
                item_id = int(parts[0])
                title = clean_title(parts[1])
                release_date = parse_release_date(parts[2])
                flags = parts[5:24]
                genres = [
                    genre
                    for genre, flag in zip(ML_GENRE_COLUMNS, flags)
                    if flag == "1" and genre != "unknown"
                ]
                connection.execute(
                    "INSERT INTO movies (item_id, title, genres, release_date) "
                    "VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(item_id) DO UPDATE SET "
                    "title = excluded.title, genres = excluded.genres, "
                    "release_date = excluded.release_date",
                    (
                        item_id,
                        title,
                        json.dumps(genres, ensure_ascii=False),
                        release_date,
                    ),
                )
                movie_count += 1

        rating_rows: list[tuple[int, int, int, str]] = []
        user_ids: set[int] = set()
        with ratings_path.open("r", encoding="latin-1") as handle:
            for line in handle:
                if not line.strip():
                    continue
                fields = line.rstrip("\n").split("\t")
                if len(fields) < 4:
                    continue
                user_id = int(fields[0])
                item_id = int(fields[1])
                rating = int(fields[2])
                if not 1 <= rating <= 5:
                    continue
                rating_rows.append(
                    (user_id, item_id, rating, _timestamp_to_iso(fields[3]))
                )
                user_ids.add(user_id)

        for user_id in sorted(user_ids):
            connection.execute(
                "INSERT OR IGNORE INTO users "
                "(user_id, username, password_hash, preferred_genres) "
                "VALUES (?, ?, NULL, '[]')",
                (user_id, f"dataset_{user_id}"),
            )

        connection.executemany(
            "INSERT INTO ratings (user_id, item_id, rating, updated_at) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id, item_id) DO UPDATE SET "
            "rating = excluded.rating, updated_at = excluded.updated_at",
            rating_rows,
        )
        connection.commit()
    finally:
        connection.close()

    return {
        "movies": movie_count,
        "users": len(user_ids),
        "ratings": len(rating_rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="导入 MovieLens 100K 的电影与评分到 SQLite"
    )
    parser.add_argument(
        "--ml-dir",
        required=True,
        help="解压后的 ml-100k 目录（包含 u.item 和 u.data）",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="SQLite 数据库路径；默认使用 APP_DB_PATH 或 backend/data/app.db",
    )
    args = parser.parse_args()
    database_path = args.db or Settings.from_env().database_path
    result = import_movielens(args.ml_dir, database_path)
    print(
        f"导入完成：电影 {result['movies']} 部，"
        f"数据集用户 {result['users']} 个，评分 {result['ratings']} 条"
    )


if __name__ == "__main__":
    main()
