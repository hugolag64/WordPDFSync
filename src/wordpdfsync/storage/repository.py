"""SQLite repository for local Word/PDF synchronization history."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import os
import sqlite3
from typing import Iterator
from uuid import uuid4

from .models import DocumentRecord, ProjectRecord, WordPdfPairRecord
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


class HistoryRepository:
    """Persist synchronization metadata in a local SQLite database."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        if not str(self.db_path).strip():
            raise ValueError("db_path must not be empty")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(self.db_path))
        self._connection.row_factory = sqlite3.Row
        migrate(self._connection)

    @property
    def connection(self) -> sqlite3.Connection:
        """Expose the connection for diagnostics and controlled integrations."""

        return self._connection

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> HistoryRepository:
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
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
