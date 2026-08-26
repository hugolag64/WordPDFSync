"""Versioned SQLite schema for local synchronization history."""

from __future__ import annotations

import sqlite3


SCHEMA_VERSION = 1

_TABLE_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS projects (
        project_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        root_path TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS documents (
        document_id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
        word_path TEXT NOT NULL,
        pdf_path TEXT,
        updated_at TEXT NOT NULL,
        UNIQUE(project_id, word_path)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS word_pdf_pairs (
        pair_id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
        document_id TEXT NOT NULL UNIQUE REFERENCES documents(document_id) ON DELETE CASCADE,
        created_at TEXT NOT NULL,
        baseline_word_hash TEXT,
        baseline_pdf_hash TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sync_runs (
        run_id TEXT PRIMARY KEY,
        pair_id TEXT NOT NULL REFERENCES word_pdf_pairs(pair_id) ON DELETE CASCADE,
        status TEXT NOT NULL,
        started_at TEXT NOT NULL,
        finished_at TEXT,
        duration_ms INTEGER,
        old_word_hash TEXT NOT NULL,
        new_word_hash TEXT NOT NULL,
        old_pdf_hash TEXT NOT NULL,
        new_pdf_hash TEXT NOT NULL,
        error TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS annotations (
        run_id TEXT NOT NULL REFERENCES sync_runs(run_id) ON DELETE CASCADE,
        annotation_id TEXT NOT NULL,
        subtype TEXT NOT NULL,
        status TEXT NOT NULL,
        explanation TEXT NOT NULL,
        score REAL,
        margin REAL,
        PRIMARY KEY(run_id, annotation_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS annotation_mappings (
        mapping_id TEXT PRIMARY KEY,
        run_id TEXT NOT NULL,
        annotation_id TEXT NOT NULL,
        target_page INTEGER,
        candidates_json TEXT NOT NULL,
        score REAL,
        details_json TEXT NOT NULL,
        FOREIGN KEY(run_id, annotation_id)
            REFERENCES annotations(run_id, annotation_id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS backups (
        backup_id TEXT PRIMARY KEY,
        run_id TEXT NOT NULL REFERENCES sync_runs(run_id) ON DELETE CASCADE,
        path TEXT NOT NULL,
        sha256 TEXT NOT NULL,
        size INTEGER NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS conflicts (
        conflict_id TEXT PRIMARY KEY,
        run_id TEXT NOT NULL REFERENCES sync_runs(run_id) ON DELETE CASCADE,
        path TEXT NOT NULL,
        expected_sha256 TEXT NOT NULL,
        actual_sha256 TEXT,
        resolution TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
)

_INDEX_STATEMENTS = (
    "CREATE INDEX IF NOT EXISTS idx_documents_project ON documents(project_id)",
    "CREATE INDEX IF NOT EXISTS idx_runs_pair_started ON sync_runs(pair_id, started_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_runs_status ON sync_runs(status)",
    "CREATE INDEX IF NOT EXISTS idx_annotations_run ON annotations(run_id)",
    "CREATE INDEX IF NOT EXISTS idx_backups_run ON backups(run_id)",
    "CREATE INDEX IF NOT EXISTS idx_conflicts_run ON conflicts(run_id)",
)


def migrate(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
    current_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
    if current_version > SCHEMA_VERSION:
        raise RuntimeError(
            f"Database schema {current_version} is newer than supported {SCHEMA_VERSION}"
        )
    if current_version == SCHEMA_VERSION:
        return

    with connection:
        for statement in _TABLE_STATEMENTS:
            connection.execute(statement)
        for statement in _INDEX_STATEMENTS:
            connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
