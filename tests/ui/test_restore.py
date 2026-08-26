from pathlib import Path

import pytest

from wordpdfsync.safety.transactions import TransactionResult
from wordpdfsync.storage import BackupRecord, HistoryRepository, RunHashes
from wordpdfsync.sync.contracts import SyncOutcome
from wordpdfsync.ui.controller import DesktopController


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"file")
    return path


class FakeService:
    def restore(self, request, backup_path):
        return TransactionResult("Completed", str(request.pdf_path), str(backup_path))


def test_controller_restores_the_latest_available_backup(tmp_path: Path) -> None:
    word = _touch(tmp_path / "Cours.docx")
    pdf = _touch(tmp_path / "Cours.pdf")
    backup_path = _touch(tmp_path / "backup.pdf")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    project = repository.create_project("Project", tmp_path)
    document = repository.upsert_document(project.project_id, word, pdf)
    pair = repository.upsert_pair(project.project_id, document.document_id)
    run = repository.start_run(pair.pair_id, RunHashes("a" * 64, "b" * 64, "c" * 64, "d" * 64))
    repository.record_backup(run.run_id, BackupRecord("backup", str(backup_path), "e" * 64, 4, "2026-08-26T10:00:00+00:00"))
    controller = DesktopController(repository, sync_service=FakeService())
    controller.scan_project("Project", tmp_path)

    result = controller.restore_row(0)

    assert result.status == "Completed"
    repository.close()


def test_controller_reports_missing_backup(tmp_path: Path) -> None:
    _touch(tmp_path / "Cours.docx")
    _touch(tmp_path / "Cours.pdf")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    controller = DesktopController(repository, sync_service=FakeService())
    controller.scan_project("Project", tmp_path)

    with pytest.raises(ValueError, match="backup"):
        controller.restore_row(0)
    repository.close()
