"""Immutable contracts shared by manual, watcher and UI entry points."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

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

    @property
    def successful(self) -> bool:
        return self.status is SyncRunStatus.COMPLETED
