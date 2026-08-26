"""SQLite repository for local Word/PDF synchronization history."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import os
import sqlite3
import threading
from typing import Iterator
from uuid import uuid4

from .models import (
    AnnotationRecord,
    BackupRecord,
    ConflictRecord,
    DocumentRecord,
    MappingRecord,
    ProjectRecord,
    RunHashes,
    SyncRunRecord,
    SyncRunStatus,
    WordPdfPairRecord,
)
from .schema import migrate


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _path_text(value: Path | str, label: str) -> str:
    text = os.fspath(value)
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"{label} must not be empty")
    return text


def _required_id(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must not be empty")
    return value


def _hash_text(value: str, label: str) -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError(f"{label} must be a 64-character SHA-256 hash")
    return value


def _status(value: str | SyncRunStatus) -> SyncRunStatus:
    try:
        return value if isinstance(value, SyncRunStatus) else SyncRunStatus(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"unknown sync run status: {value!r}") from error


def _json_text(value: str, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a JSON string")
    try:
        json.loads(value)
    except json.JSONDecodeError as error:
        raise ValueError(f"{label} must contain valid JSON") from error
    return value


def _run_from_row(row: sqlite3.Row) -> SyncRunRecord:
    return SyncRunRecord(
        run_id=row["run_id"],
        pair_id=row["pair_id"],
        status=SyncRunStatus(row["status"]),
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        duration_ms=row["duration_ms"],
        hashes=RunHashes(
            old_word_hash=row["old_word_hash"],
            new_word_hash=row["new_word_hash"],
            old_pdf_hash=row["old_pdf_hash"],
            new_pdf_hash=row["new_pdf_hash"],
        ),
        error=row["error"],
    )


def _pair_from_row(row: sqlite3.Row) -> WordPdfPairRecord:
    return WordPdfPairRecord(
        pair_id=row["pair_id"],
        project_id=row["project_id"],
        document_id=row["document_id"],
        created_at=row["created_at"],
        baseline_word_hash=row["baseline_word_hash"],
        baseline_pdf_hash=row["baseline_pdf_hash"],
    )


def _project_from_row(row: sqlite3.Row) -> ProjectRecord:
    return ProjectRecord(
        project_id=row["project_id"],
        name=row["name"],
        root_path=Path(row["root_path"]),
        created_at=row["created_at"],
    )


def _backup_from_row(row: sqlite3.Row) -> BackupRecord:
    return BackupRecord(
        backup_id=row["backup_id"],
        path=row["path"],
        sha256=row["sha256"],
        size=row["size"],
        created_at=row["created_at"],
    )


class HistoryRepository:
    """Persist synchronization metadata in a local SQLite database."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        if not str(self.db_path).strip():
            raise ValueError("db_path must not be empty")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        migrate(self._connection)

    @property
    def connection(self) -> sqlite3.Connection:
        """Expose the connection for diagnostics and controlled integrations."""

        return self._connection

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def __enter__(self) -> HistoryRepository:
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._connection
                self._connection.commit()
            except BaseException:
                self._connection.rollback()
                raise

    def create_project(self, name: str, root_path: Path | str) -> ProjectRecord:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name must not be empty")
        root_text = _path_text(root_path, "root_path")
        project = ProjectRecord(uuid4().hex, name, Path(root_text), _utc_now())
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT INTO projects(project_id, name, root_path, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (project.project_id, project.name, root_text, project.created_at),
            )
        return project

    def get_project(self, project_id: str) -> ProjectRecord:
        project_id = _required_id(project_id, "project_id")
        row = self._connection.execute(
            "SELECT * FROM projects WHERE project_id = ?", (project_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"unknown project: {project_id}")
        return _project_from_row(row)

    def get_project_by_root(self, root_path: Path | str) -> ProjectRecord:
        root_text = _path_text(root_path, "root_path")
        row = self._connection.execute(
            "SELECT * FROM projects WHERE root_path = ?", (root_text,)
        ).fetchone()
        if row is None:
            raise KeyError(f"unknown project root: {root_text}")
        return _project_from_row(row)

    def list_projects(self) -> tuple[ProjectRecord, ...]:
        rows = self._connection.execute(
            "SELECT * FROM projects ORDER BY created_at, project_id"
        ).fetchall()
        return tuple(_project_from_row(row) for row in rows)

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        """Read a local preference without exposing SQLite rows to callers."""
        if not isinstance(key, str) or not key.strip():
            raise ValueError("key must not be empty")
        row = self._connection.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return default if row is None else row["value"]

    def set_setting(self, key: str, value: str) -> None:
        """Persist a local preference atomically."""
        if not isinstance(key, str) or not key.strip():
            raise ValueError("key must not be empty")
        if not isinstance(value, str):
            raise ValueError("value must be a string")
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT INTO settings(key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    def upsert_document(
        self,
        project_id: str,
        word_path: Path | str,
        pdf_path: Path | str | None,
    ) -> DocumentRecord:
        project_id = _required_id(project_id, "project_id")
        word_text = _path_text(word_path, "word_path")
        pdf_text = None if pdf_path is None else _path_text(pdf_path, "pdf_path")
        now = _utc_now()

        with self._transaction() as connection:
            project = connection.execute(
                "SELECT 1 FROM projects WHERE project_id = ?", (project_id,)
            ).fetchone()
            if project is None:
                raise KeyError(f"unknown project: {project_id}")

            row = connection.execute(
                """
                SELECT document_id FROM documents
                WHERE project_id = ? AND word_path = ?
                """,
                (project_id, word_text),
            ).fetchone()
            document_id = row["document_id"] if row else uuid4().hex
            connection.execute(
                """
                INSERT INTO documents(document_id, project_id, word_path, pdf_path, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(project_id, word_path) DO UPDATE SET
                    pdf_path = excluded.pdf_path,
                    updated_at = excluded.updated_at
                """,
                (document_id, project_id, word_text, pdf_text, now),
            )

        return DocumentRecord(
            document_id=document_id,
            project_id=project_id,
            word_path=Path(word_text),
            pdf_path=None if pdf_text is None else Path(pdf_text),
            updated_at=now,
        )

    def upsert_pair(
        self,
        project_id: str,
        document_id: str,
        *,
        baseline_word_hash: str | None = None,
        baseline_pdf_hash: str | None = None,
    ) -> WordPdfPairRecord:
        project_id = _required_id(project_id, "project_id")
        document_id = _required_id(document_id, "document_id")
        now = _utc_now()

        with self._transaction() as connection:
            project = connection.execute(
                "SELECT 1 FROM projects WHERE project_id = ?", (project_id,)
            ).fetchone()
            if project is None:
                raise KeyError(f"unknown project: {project_id}")

            document = connection.execute(
                """
                SELECT 1 FROM documents
                WHERE document_id = ? AND project_id = ?
                """,
                (document_id, project_id),
            ).fetchone()
            if document is None:
                raise KeyError(f"unknown document for project: {document_id}")

            row = connection.execute(
                """
                SELECT pair_id, created_at FROM word_pdf_pairs
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()
            pair_id = row["pair_id"] if row else uuid4().hex
            created_at = row["created_at"] if row else now
            connection.execute(
                """
                INSERT INTO word_pdf_pairs(
                    pair_id, project_id, document_id, created_at,
                    baseline_word_hash, baseline_pdf_hash
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(document_id) DO UPDATE SET
                    project_id = excluded.project_id,
                    baseline_word_hash = excluded.baseline_word_hash,
                    baseline_pdf_hash = excluded.baseline_pdf_hash
                """,
                (
                    pair_id,
                    project_id,
                    document_id,
                    created_at,
                    baseline_word_hash,
                    baseline_pdf_hash,
                ),
            )

        return WordPdfPairRecord(
            pair_id=pair_id,
            project_id=project_id,
            document_id=document_id,
            created_at=created_at,
            baseline_word_hash=baseline_word_hash,
            baseline_pdf_hash=baseline_pdf_hash,
        )

    def get_pair(self, pair_id: str) -> WordPdfPairRecord:
        pair_id = _required_id(pair_id, "pair_id")
        row = self._connection.execute(
            "SELECT * FROM word_pdf_pairs WHERE pair_id = ?", (pair_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"unknown pair: {pair_id}")
        return _pair_from_row(row)

    def update_pair_baseline(
        self,
        pair_id: str,
        word_hash: str,
        pdf_hash: str,
    ) -> WordPdfPairRecord:
        pair_id = _required_id(pair_id, "pair_id")
        word_hash = _hash_text(word_hash, "word_hash")
        pdf_hash = _hash_text(pdf_hash, "pdf_hash")
        with self._transaction() as connection:
            connection.execute(
                """
                UPDATE word_pdf_pairs
                SET baseline_word_hash = ?, baseline_pdf_hash = ?
                WHERE pair_id = ?
                """,
                (word_hash, pdf_hash, pair_id),
            )
            row = connection.execute(
                "SELECT * FROM word_pdf_pairs WHERE pair_id = ?", (pair_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"unknown pair: {pair_id}")
        return _pair_from_row(row)

    def start_run(self, pair_id: str, hashes: RunHashes) -> SyncRunRecord:
        pair_id = _required_id(pair_id, "pair_id")
        if not isinstance(hashes, RunHashes):
            raise ValueError("hashes must be a RunHashes record")
        hash_values = (
            _hash_text(hashes.old_word_hash, "old_word_hash"),
            _hash_text(hashes.new_word_hash, "new_word_hash"),
            _hash_text(hashes.old_pdf_hash, "old_pdf_hash"),
            _hash_text(hashes.new_pdf_hash, "new_pdf_hash"),
        )
        started_at = _utc_now()
        run = SyncRunRecord(
            run_id=uuid4().hex,
            pair_id=pair_id,
            status=SyncRunStatus.STARTED,
            started_at=started_at,
            finished_at=None,
            duration_ms=None,
            hashes=hashes,
            error=None,
        )
        with self._transaction() as connection:
            if connection.execute(
                "SELECT 1 FROM word_pdf_pairs WHERE pair_id = ?", (pair_id,)
            ).fetchone() is None:
                raise KeyError(f"unknown pair: {pair_id}")
            connection.execute(
                """
                INSERT INTO sync_runs(
                    run_id, pair_id, status, started_at, finished_at, duration_ms,
                    old_word_hash, new_word_hash, old_pdf_hash, new_pdf_hash, error
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.pair_id,
                    run.status.value,
                    run.started_at,
                    run.finished_at,
                    run.duration_ms,
                    *hash_values,
                    run.error,
                ),
            )
        return run

    def finish_run(
        self,
        run_id: str,
        status: str | SyncRunStatus,
        error: str | None = None,
    ) -> SyncRunRecord:
        run_id = _required_id(run_id, "run_id")
        final_status = _status(status)
        if error is not None and not isinstance(error, str):
            raise ValueError("error must be a string or None")
        finished_at = _utc_now()

        with self._transaction() as connection:
            row = connection.execute(
                "SELECT * FROM sync_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"unknown run: {run_id}")
            started_at = datetime.fromisoformat(row["started_at"])
            finished = datetime.fromisoformat(finished_at)
            duration_ms = max(0, int((finished - started_at).total_seconds() * 1000))
            connection.execute(
                """
                UPDATE sync_runs
                SET status = ?, finished_at = ?, duration_ms = ?, error = ?
                WHERE run_id = ?
                """,
                (final_status.value, finished_at, duration_ms, error, run_id),
            )
            updated = connection.execute(
                "SELECT * FROM sync_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        return _run_from_row(updated)

    def get_run(self, run_id: str) -> SyncRunRecord:
        run_id = _required_id(run_id, "run_id")
        row = self._connection.execute(
            "SELECT * FROM sync_runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"unknown run: {run_id}")
        return _run_from_row(row)

    def list_runs(self, pair_id: str, limit: int = 50) -> tuple[SyncRunRecord, ...]:
        pair_id = _required_id(pair_id, "pair_id")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer")
        rows = self._connection.execute(
            """
            SELECT * FROM sync_runs
            WHERE pair_id = ?
            ORDER BY started_at DESC
            LIMIT ?
            """,
            (pair_id, limit),
        ).fetchall()
        return tuple(_run_from_row(row) for row in rows)

    def _require_run(self, connection: sqlite3.Connection, run_id: str) -> str:
        run_id = _required_id(run_id, "run_id")
        if connection.execute(
            "SELECT 1 FROM sync_runs WHERE run_id = ?", (run_id,)
        ).fetchone() is None:
            raise KeyError(f"unknown run: {run_id}")
        return run_id

    def record_annotation(self, run_id: str, annotation: AnnotationRecord) -> None:
        if not isinstance(annotation, AnnotationRecord):
            raise ValueError("annotation must be an AnnotationRecord")
        annotation_id = _required_id(annotation.annotation_id, "annotation_id")
        with self._transaction() as connection:
            run_id = self._require_run(connection, run_id)
            connection.execute(
                """
                INSERT INTO annotations(
                    run_id, annotation_id, subtype, status, explanation, score, margin
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    annotation_id,
                    annotation.subtype,
                    annotation.status,
                    annotation.explanation,
                    annotation.score,
                    annotation.margin,
                ),
            )

    def record_mapping(self, run_id: str, mapping: MappingRecord) -> None:
        if not isinstance(mapping, MappingRecord):
            raise ValueError("mapping must be a MappingRecord")
        annotation_id = _required_id(mapping.annotation_id, "annotation_id")
        candidates_json = _json_text(mapping.candidates_json, "candidates_json")
        details_json = _json_text(mapping.details_json, "details_json")
        with self._transaction() as connection:
            run_id = self._require_run(connection, run_id)
            if connection.execute(
                """
                SELECT 1 FROM annotations
                WHERE run_id = ? AND annotation_id = ?
                """,
                (run_id, annotation_id),
            ).fetchone() is None:
                raise KeyError(f"unknown annotation: {annotation_id}")
            connection.execute(
                """
                INSERT INTO annotation_mappings(
                    mapping_id, run_id, annotation_id, target_page,
                    candidates_json, score, details_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uuid4().hex,
                    run_id,
                    annotation_id,
                    mapping.target_page,
                    candidates_json,
                    mapping.score,
                    details_json,
                ),
            )

    def record_backup(self, run_id: str, backup: BackupRecord) -> None:
        if not isinstance(backup, BackupRecord):
            raise ValueError("backup must be a BackupRecord")
        backup_id = _required_id(backup.backup_id, "backup_id")
        path = _path_text(backup.path, "backup.path")
        sha256 = _hash_text(backup.sha256, "backup.sha256")
        if backup.size < 0:
            raise ValueError("backup.size must not be negative")
        with self._transaction() as connection:
            run_id = self._require_run(connection, run_id)
            connection.execute(
                """
                INSERT INTO backups(backup_id, run_id, path, sha256, size, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (backup_id, run_id, path, sha256, backup.size, backup.created_at),
            )

    def list_backups(self, run_id: str, limit: int = 50) -> tuple[BackupRecord, ...]:
        run_id = _required_id(run_id, "run_id")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer")
        rows = self._connection.execute(
            """
            SELECT * FROM backups
            WHERE run_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (run_id, limit),
        ).fetchall()
        return tuple(_backup_from_row(row) for row in rows)

    def record_conflict(self, run_id: str, conflict: ConflictRecord) -> None:
        if not isinstance(conflict, ConflictRecord):
            raise ValueError("conflict must be a ConflictRecord")
        conflict_id = _required_id(conflict.conflict_id, "conflict_id")
        path = _path_text(conflict.path, "conflict.path")
        expected_sha256 = _hash_text(conflict.expected_sha256, "expected_sha256")
        actual_sha256 = (
            None
            if conflict.actual_sha256 is None
            else _hash_text(conflict.actual_sha256, "actual_sha256")
        )
        if not isinstance(conflict.resolution, str) or not conflict.resolution.strip():
            raise ValueError("conflict.resolution must not be empty")
        with self._transaction() as connection:
            run_id = self._require_run(connection, run_id)
            connection.execute(
                """
                INSERT INTO conflicts(
                    conflict_id, run_id, path, expected_sha256, actual_sha256, resolution
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    conflict_id,
                    run_id,
                    path,
                    expected_sha256,
                    actual_sha256,
                    conflict.resolution,
                ),
            )
