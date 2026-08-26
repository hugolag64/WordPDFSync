import sqlite3
from pathlib import Path

from wordpdfsync.storage.schema import SCHEMA_VERSION, migrate


def table_names(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
    ).fetchall()
    return {row[0] for row in rows}


def test_new_database_is_migrated_to_schema_v1(tmp_path: Path):
    connection = sqlite3.connect(tmp_path / "history.sqlite3")

    migrate(connection)

    assert SCHEMA_VERSION == 1
    assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
    assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert {
        "projects",
        "documents",
        "word_pdf_pairs",
        "sync_runs",
        "annotations",
        "annotation_mappings",
        "backups",
        "conflicts",
        "settings",
    }.issubset(table_names(connection))


def test_migration_is_idempotent(tmp_path: Path):
    connection = sqlite3.connect(tmp_path / "history.sqlite3")

    migrate(connection)
    migrate(connection)

    assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
