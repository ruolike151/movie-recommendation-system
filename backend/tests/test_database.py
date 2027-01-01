from __future__ import annotations

from app.database import connect, init_db


def test_connect_uses_in_memory_temp_store(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)

    connection = connect(db_path)
    try:
        temp_store = connection.execute("PRAGMA temp_store").fetchone()[0]
    finally:
        connection.close()

    assert temp_store == 2
