"""Immutable contracts shared by manual, watcher and UI entry points."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from wordpdfsync.migration.report import MigrationReport
from wordpdfsync.safety.transactions import TransactionResult
from wordpdfsync.storage.models import SyncRunStatus


@dataclass(frozen=True, slots=True)
class SyncRequest:
    project_id: str
    pair_id: str
    word_path: Path
    pdf_path: Path

    def __post_init__(self) -> None:
        if not self.project_id.strip():
            raise ValueError("project_id must not be empty")
        if not self.pair_id.strip():
            raise ValueError("pair_id must not be empty")


@dataclass(frozen=True, slots=True)
class SyncOutcome:
    status: SyncRunStatus
    request: SyncRequest
    run_id: str | None = None
    report: MigrationReport | None = None
    replacement: TransactionResult | None = None
    error: str | None = None
    export_engine: str | None = None

    @property
    def successful(self) -> bool:
        return self.status is SyncRunStatus.COMPLETED

    def to_dict(self) -> dict[str, Any]:
        replacement = None
        if self.replacement is not None:
            replacement = {
                "status": self.replacement.status,
                "current_path": self.replacement.current_path,
                "candidate_path": self.replacement.candidate_path,
                "backup_path": self.replacement.backup_path,
                "old_hash": self.replacement.old_hash,
                "new_hash": self.replacement.new_hash,
                "backup_hash": self.replacement.backup_hash,
                "error": self.replacement.error,
            }
        return {
            "status": self.status.value,
            "project_id": self.request.project_id,
            "pair_id": self.request.pair_id,
            "word_path": str(self.request.word_path),
            "pdf_path": str(self.request.pdf_path),
            "run_id": self.run_id,
            "error": self.error,
            "export_engine": self.export_engine,
            "report": None if self.report is None else self.report.to_dict(),
            "replacement": replacement,
        }
