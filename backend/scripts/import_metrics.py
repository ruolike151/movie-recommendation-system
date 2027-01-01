from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings  # noqa: E402
from app.database import connect, init_db  # noqa: E402


def _validate_metric(item: Any) -> tuple[str, float, float]:
    if not isinstance(item, dict):
        raise ValueError("每条指标必须是一个对象")
    algo = item.get("algo")
    precision = item.get("precisionAt10")
    recall = item.get("recallAt10")
    if not isinstance(algo, str) or not algo.strip():
        raise ValueError("algo 必须是非空字符串")
    for name, value in (("precisionAt10", precision), ("recallAt10", recall)):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not 0 <= float(value) <= 1
        ):
            raise ValueError(f"{name} 必须是 0～1 之间的数值")
    return algo.strip(), float(precision), float(recall)


def import_model_metrics(
    metrics_file: str | Path, database_path: str | Path
) -> int:
    path = Path(metrics_file)
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        raw_metrics = data.get("metrics")
    elif isinstance(data, list):
        raw_metrics = data
    else:
        raise ValueError("指标文件格式不正确")
    if not isinstance(raw_metrics, list):
        raise ValueError("metrics 必须是数组")

    metrics = [_validate_metric(item) for item in raw_metrics]
    init_db(database_path)
    connection = connect(database_path)
    try:
        connection.executemany(
            "INSERT INTO model_metrics (algo, precision_at_10, recall_at_10) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(algo) DO UPDATE SET "
            "precision_at_10 = excluded.precision_at_10, "
            "recall_at_10 = excluded.recall_at_10",
            metrics,
        )
        connection.commit()
    finally:
        connection.close()
    return len(metrics)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="导入 B 提供的模型效果对比 JSON 到 SQLite"
    )
    parser.add_argument(
        "--file",
        required=True,
        help="包含 metrics 数组的 JSON 文件",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="SQLite 数据库路径；默认使用 APP_DB_PATH 或 backend/data/app.db",
    )
    args = parser.parse_args()
    database_path = args.db or Settings.from_env().database_path
    count = import_model_metrics(args.file, database_path)
    print(f"导入完成：模型指标 {count} 条")


if __name__ == "__main__":
    main()
