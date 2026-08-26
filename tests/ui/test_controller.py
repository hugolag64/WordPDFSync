from pathlib import Path

import pytest

from wordpdfsync.scanner import AssociationStatus
from wordpdfsync.storage import HistoryRepository, SyncRunStatus
from wordpdfsync.sync.contracts import SyncOutcome
from wordpdfsync.ui.controller import DesktopController


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"file")
    return path


class FakeSyncService:
    def __init__(self) -> None:
        self.requests = []

    def synchronize(self, request):
        self.requests.append(request)
        return SyncOutcome(SyncRunStatus.COMPLETED, request, run_id="run-1")


def test_controller_scans_and_persists_certain_associations(tmp_path: Path) -> None:
    word = _touch(tmp_path / "Cardio" / "Cours.docx")
    pdf = _touch(tmp_path / "Cardio" / "Cours.pdf")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    sync = FakeSyncService()
    controller = DesktopController(repository, sync_service=sync)

    view = controller.scan_project("Médecine", tmp_path)

    assert view.project.name == "Médecine"
    assert view.result.associations[0].status is AssociationStatus.CERTAIN
    assert view.rows[0].word_path == word.resolve()
    assert view.rows[0].pdf_path == pdf.resolve()
    assert view.rows[0].pair_id is not None
    assert repository.get_pair(view.rows[0].pair_id).document_id == view.rows[0].document_id
    repository.close()


def test_controller_pause_and_manual_sync_use_same_service(tmp_path: Path) -> None:
    _touch(tmp_path / "Cours.docx")
    _touch(tmp_path / "Cours.pdf")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    sync = FakeSyncService()
    controller = DesktopController(repository, sync_service=sync)
    view = controller.scan_project("Project", tmp_path)

    controller.set_paused(True)
    with pytest.raises(RuntimeError, match="paused"):
        controller.sync_row(0)
    controller.set_paused(False)
    outcome = controller.sync_row(0)

    assert outcome.status is SyncRunStatus.COMPLETED
    assert sync.requests[0].word_path == view.rows[0].word_path
    repository.close()


def test_controller_does_not_sync_ambiguous_rows(tmp_path: Path) -> None:
    _touch(tmp_path / "Cours.docx")
    _touch(tmp_path / "A" / "Cours.pdf")
    _touch(tmp_path / "B" / "Cours.pdf")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    controller = DesktopController(repository, sync_service=FakeSyncService())

    view = controller.scan_project("Project", tmp_path)

    assert view.rows[0].association.status is AssociationStatus.AMBIGUOUS
    with pytest.raises(ValueError, match="association"):
        controller.sync_row(0)
    repository.close()


def test_controller_project_sync_excludes_unresolved_rows(tmp_path: Path) -> None:
    _touch(tmp_path / "Sure.docx")
    _touch(tmp_path / "Sure.pdf")
    _touch(tmp_path / "Ambigu.docx")
    _touch(tmp_path / "A" / "Ambigu.pdf")
    _touch(tmp_path / "B" / "Ambigu.pdf")
    _touch(tmp_path / "SansPdf.docx")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    controller = DesktopController(repository, sync_service=FakeSyncService())

    view = controller.scan_project("Project", tmp_path)

    certain_index = next(
        index for index, row in enumerate(view.rows) if row.word_path.name == "Sure.docx"
    )
    assert controller.syncable_row_indices() == (certain_index,)
    repository.close()
