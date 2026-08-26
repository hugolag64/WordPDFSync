"""Immutable records stored by the history repository."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class SyncRunStatus(str, Enum):
    STARTED = "Started"
    COMPLETED = "Completed"
    COMPLETED_WITH_WARNINGS = "CompletedWithWarnings"
    CONFLICT = "Conflict"
    FAILED = "Failed"


@dataclass(frozen=True, slots=True)
class ProjectRecord:
    project_id: str
    name: str
    root_path: Path
    created_at: str


@dataclass(frozen=True, slots=True)
class DocumentRecord:
    document_id: str
    project_id: str
    word_path: Path
    pdf_path: Path | None
    updated_at: str


@dataclass(frozen=True, slots=True)
class WordPdfPairRecord:
    pair_id: str
    project_id: str
    document_id: str
    created_at: str
    baseline_word_hash: str | None
    baseline_pdf_hash: str | None


@dataclass(frozen=True, slots=True)
class RunHashes:
    old_word_hash: str
    new_word_hash: str
    old_pdf_hash: str
    new_pdf_hash: str


@dataclass(frozen=True, slots=True)
class SyncRunRecord:
    run_id: str
    pair_id: str
    status: SyncRunStatus
    started_at: str
    finished_at: str | None
    duration_ms: int | None
    hashes: RunHashes
    error: str | None


@dataclass(frozen=True, slots=True)
class AnnotationRecord:
    annotation_id: str
    subtype: str
    status: str
    explanation: str
    score: float | None
    margin: float | None


@dataclass(frozen=True, slots=True)
class MappingRecord:
    annotation_id: str
    target_page: int | None
    candidates_json: str
    score: float | None
    details_json: str


@dataclass(frozen=True, slots=True)
class BackupRecord:
    backup_id: str
    path: str
    sha256: str
    size: int
    created_at: str


@dataclass(frozen=True, slots=True)
class ConflictRecord:
    conflict_id: str
    path: str
    expected_sha256: str
    actual_sha256: str | None
    resolution: str
