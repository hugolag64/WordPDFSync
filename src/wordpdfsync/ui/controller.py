"""UI-independent application controller for projects and manual syncs."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from wordpdfsync.scanner import (
    AssociationStatus,
    DocumentAssociation,
    ProjectScanConfig,
    ProjectScanner,
    ScanResult,
)
from wordpdfsync.storage import BackupRecord, HistoryRepository, ProjectRecord, SyncRunStatus
from wordpdfsync.safety.transactions import TransactionResult
from wordpdfsync.sync import SyncOutcome, SyncRequest


class SyncServiceProtocol(Protocol):
    def synchronize(self, request: SyncRequest) -> SyncOutcome:
        ...


@dataclass(frozen=True, slots=True)
class DocumentRow:
    association: DocumentAssociation
    document_id: str | None
    pair_id: str | None

    @property
    def word_path(self) -> Path:
        return self.association.word_path

    @property
    def pdf_path(self) -> Path | None:
        return self.association.selected_pdf


@dataclass(frozen=True, slots=True)
class ProjectView:
    project: ProjectRecord
    result: ScanResult
    rows: tuple[DocumentRow, ...]


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    """A synchronization run together with backups available for restoration."""

    run_id: str
    status: SyncRunStatus
    started_at: str
    finished_at: str | None
    duration_ms: int | None
    error: str | None
    backups: tuple[BackupRecord, ...]


class DesktopController:
    """Coordinate UI actions without importing a graphical toolkit."""

    def __init__(
        self,
        repository: HistoryRepository,
        scanner: ProjectScanner | None = None,
        sync_service: SyncServiceProtocol | None = None,
    ) -> None:
        self.repository = repository
        self.scanner = scanner or ProjectScanner()
        self.sync_service = sync_service
        self.paused = False
        self._current_view: ProjectView | None = None

    def scan_project(
        self,
        name: str,
        root_path: Path,
        config: ProjectScanConfig | None = None,
    ) -> ProjectView:
        root = Path(root_path).expanduser().resolve()
        project = self._get_or_create_project(name, root)
        scan_config = config or ProjectScanConfig(root)
        if scan_config.root_path.expanduser().resolve() != root:
            raise ValueError("scan configuration root does not match project root")
        result = self.scanner.scan(scan_config)
        self.repository.set_setting("last_project_root", str(root))
        rows: list[DocumentRow] = []
        for association in result.associations:
            document_id: str | None = None
            pair_id: str | None = None
            if association.status is AssociationStatus.CERTAIN:
                document = self.repository.upsert_document(
                    project.project_id,
                    association.word_path,
                    association.selected_pdf,
                )
                pair = self.repository.upsert_pair(project.project_id, document.document_id)
                document_id = document.document_id
                pair_id = pair.pair_id
            rows.append(DocumentRow(association, document_id, pair_id))
        self._current_view = ProjectView(project, result, tuple(rows))
        return self._current_view

    def set_paused(self, paused: bool) -> None:
        self.paused = paused

    @property
    def current_view(self) -> ProjectView | None:
        return self._current_view

    def row_index_for_word(self, word_path: Path) -> int | None:
        if self._current_view is None:
            return None
        resolved = Path(word_path).resolve()
        for index, row in enumerate(self._current_view.rows):
            if row.word_path.resolve() == resolved:
                return index
        return None

    def syncable_row_indices(self) -> tuple[int, ...]:
        """Return rows safe for a project-wide manual synchronization."""
        if self._current_view is None:
            return ()
        return tuple(
            index
            for index, row in enumerate(self._current_view.rows)
            if row.association.status is AssociationStatus.CERTAIN
            and row.pair_id is not None
            and row.pdf_path is not None
        )

    def sync_row(self, index: int) -> SyncOutcome:
        if self.paused:
            raise RuntimeError("synchronization is paused")
        if self._current_view is None:
            raise RuntimeError("scan a project before synchronizing")
        if index < 0 or index >= len(self._current_view.rows):
            raise IndexError("document row is out of range")
        row = self._current_view.rows[index]
        if row.association.status is not AssociationStatus.CERTAIN or row.pair_id is None:
            raise ValueError("manual synchronization requires a certain association")
        if self.sync_service is None:
            raise RuntimeError("no synchronization service configured")
        request = SyncRequest(
            project_id=self._current_view.project.project_id,
            pair_id=row.pair_id,
            word_path=row.word_path,
            pdf_path=row.pdf_path,
        )
        return self.sync_service.synchronize(request)

    def resolve_row(self, index: int, candidate_index: int) -> ProjectView:
        if self._current_view is None:
            raise RuntimeError("scan a project before resolving an association")
        if index < 0 or index >= len(self._current_view.rows):
            raise IndexError("document row is out of range")
        row = self._current_view.rows[index]
        if row.association.status is not AssociationStatus.AMBIGUOUS:
            raise ValueError("only ambiguous associations can be resolved")
        if candidate_index < 0 or candidate_index >= len(row.association.candidates):
            raise IndexError("association candidate is out of range")
        candidate = row.association.candidates[candidate_index]
        if not candidate.pdf_path.is_file():
            raise ValueError("selected PDF no longer exists")
        document = self.repository.upsert_document(
            self._current_view.project.project_id,
            row.word_path,
            candidate.pdf_path,
        )
        pair = self.repository.upsert_pair(
            self._current_view.project.project_id,
            document.document_id,
        )
        association = replace(
            row.association,
            status=AssociationStatus.CERTAIN,
            selected_pdf=candidate.pdf_path,
        )
        rows = list(self._current_view.rows)
        rows[index] = DocumentRow(association, document.document_id, pair.pair_id)
        associations = list(self._current_view.result.associations)
        associations[index] = association
        result = replace(self._current_view.result, associations=tuple(associations))
        self._current_view = replace(self._current_view, result=result, rows=tuple(rows))
        return self._current_view

    def restore_row(self, index: int) -> TransactionResult:
        if self._current_view is None:
            raise RuntimeError("scan a project before restoring a backup")
        if index < 0 or index >= len(self._current_view.rows):
            raise IndexError("document row is out of range")
        row = self._current_view.rows[index]
        if row.pair_id is None or row.pdf_path is None:
            raise ValueError("a resolved Word/PDF association is required")
        if self.sync_service is None or not hasattr(self.sync_service, "restore"):
            raise RuntimeError("no restore service configured")
        backup = None
        for run in self.repository.list_runs(row.pair_id):
            backups = self.repository.list_backups(run.run_id, limit=1)
            if backups:
                backup = backups[0]
                break
        if backup is None:
            raise ValueError("no backup is available for this document")
        request = SyncRequest(
            project_id=self._current_view.project.project_id,
            pair_id=row.pair_id,
            word_path=row.word_path,
            pdf_path=row.pdf_path,
        )
        return self.sync_service.restore(request, Path(backup.path))

    def history_for_row(self, index: int, limit: int = 20) -> tuple[HistoryEntry, ...]:
        """Return persisted runs and their backups for a scanned document."""
        if self._current_view is None:
            raise RuntimeError("scan a project before reading synchronization history")
        if index < 0 or index >= len(self._current_view.rows):
            raise IndexError("document row is out of range")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer")
        pair_id = self._current_view.rows[index].pair_id
        if pair_id is None:
            return ()
        return tuple(
            HistoryEntry(
                run_id=run.run_id,
                status=run.status,
                started_at=run.started_at,
                finished_at=run.finished_at,
                duration_ms=run.duration_ms,
                error=run.error,
                backups=self.repository.list_backups(run.run_id),
            )
            for run in self.repository.list_runs(pair_id, limit=limit)
        )

    def _get_or_create_project(self, name: str, root: Path) -> ProjectRecord:
        try:
            return self.repository.get_project_by_root(root)
        except KeyError:
            return self.repository.create_project(name, root)
