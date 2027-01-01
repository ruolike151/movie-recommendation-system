from __future__ import annotations

import json
import sqlite3

import pytest

from app.database import init_db
from scripts.import_metrics import import_model_metrics


def _write_metrics(path, metrics):
    path.write_text(json.dumps({"metrics": metrics}), encoding="utf-8")


def test_import_model_metrics_upserts_rows(tmp_path):
    db_path = tmp_path / "app.db"
    init_db(db_path)
    metrics_path = tmp_path / "metrics.json"
    _write_metrics(
        metrics_path,
        [
            {"algo": "SVD", "precisionAt10": 0.105, "recallAt10": 0.056},
            {"algo": "ItemCF", "precisionAt10": 0.095, "recallAt10": 0.048},
        ],
    )

    imported = import_model_metrics(metrics_path, db_path)

    assert imported == 2
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute(
            "SELECT algo, precision_at_10, recall_at_10 FROM model_metrics "
            "ORDER BY algo"
        ).fetchall()
    finally:
        connection.close()
    assert rows == [
        ("ItemCF", 0.095, 0.048),
        ("SVD", 0.105, 0.056),
    ]

    _write_metrics(
        metrics_path,
        [{"algo": "SVD", "precisionAt10": 0.11, "recallAt10": 0.06}],
    )
    assert import_model_metrics(metrics_path, db_path) == 1
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute(
            "SELECT algo, precision_at_10, recall_at_10 FROM model_metrics "
            "ORDER BY algo"
        ).fetchall()
    finally:
        connection.close()
    assert rows == [
        ("ItemCF", 0.095, 0.048),
        ("SVD", 0.11, 0.06),
    ]


@pytest.mark.parametrize(
    "metrics",
    [
        [{"algo": "SVD", "precisionAt10": 1.5, "recallAt10": 0.05}],
        [{"algo": "SVD", "precisionAt10": "bad", "recallAt10": 0.05}],
        [{"algo": "", "precisionAt10": 0.1, "recallAt10": 0.05}],
    ],
)
def test_import_model_metrics_rejects_invalid_values(tmp_path, metrics):
    db_path = tmp_path / "app.db"
    init_db(db_path)
    metrics_path = tmp_path / "metrics.json"
    _write_metrics(metrics_path, metrics)

    with pytest.raises(ValueError):
        import_model_metrics(metrics_path, db_path)
