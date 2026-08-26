"""UI-independent application controller for projects and manual syncs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from wordpdfsync.scanner import (
    AssociationStatus,
    DocumentAssociation,
    ProjectScanConfig,
    ProjectScanner,
    ScanResult,
)
from wordpdfsync.storage import HistoryRepository, ProjectRecord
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

    def row_index_for_word(self, word_path: Path) -> int | None:
        if self._current_view is None:
            return None
        resolved = Path(word_path).resolve()
        for index, row in enumerate(self._current_view.rows):
            if row.word_path.resolve() == resolved:
                return index
        return None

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

    def _get_or_create_project(self, name: str, root: Path) -> ProjectRecord:
        try:
            return self.repository.get_project_by_root(root)
        except KeyError:
            return self.repository.create_project(name, root)
