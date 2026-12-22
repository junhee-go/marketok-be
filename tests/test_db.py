import sqlite3

from app.db import init_db, migrations


def test_migrations_are_numbered_from_one():
    assert [n for n, _ in migrations()][:3] == [1, 2, 3]


def test_init_is_idempotent(tmp_path):
    db = tmp_path / "a.db"
    v = init_db(db)
    assert v == len(migrations())
    assert init_db(db) == v


def test_old_db_is_upgraded_without_losing_data(tmp_path):
    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        "CREATE TABLE app_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);"
        "INSERT INTO app_meta VALUES ('k', 'v');"
        "PRAGMA user_version = 1;"
    )
    conn.close()

    init_db(db)

    conn = sqlite3.connect(db)
    assert conn.execute("SELECT value FROM app_meta WHERE key='k'").fetchone() == ("v",)
    assert conn.execute("SELECT count(*) FROM posts").fetchone() == (0,)
    conn.close()
