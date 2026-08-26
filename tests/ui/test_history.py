from datetime import datetime, timezone
from pathlib import Path

import pytest

from wordpdfsync.storage import BackupRecord, HistoryRepository, RunHashes, SyncRunStatus
from wordpdfsync.ui.controller import DesktopController


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"file")
    return path


def test_controller_reads_persisted_history_and_backups(tmp_path: Path) -> None:
    _touch(tmp_path / "Cours.docx")
    _touch(tmp_path / "Cours.pdf")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    controller = DesktopController(repository)
    view = controller.scan_project("Project", tmp_path)
    pair_id = view.rows[0].pair_id
    assert pair_id is not None

    run = repository.start_run(
        pair_id,
        RunHashes("a" * 64, "b" * 64, "c" * 64, "d" * 64),
    )
    repository.record_backup(
        run.run_id,
        BackupRecord(
            backup_id="backup-1",
            path=str(tmp_path / "backups" / "Cours.pdf.bak"),
            sha256="a" * 64,
            size=4,
            created_at=datetime.now(timezone.utc).isoformat(),
        ),
    )
    repository.finish_run(run.run_id, SyncRunStatus.COMPLETED)

    history = controller.history_for_row(0)

    assert len(history) == 1
    assert history[0].run_id == run.run_id
    assert history[0].status is SyncRunStatus.COMPLETED
    assert history[0].backups[0].backup_id == "backup-1"
    repository.close()


def test_history_requires_a_scanned_row(tmp_path: Path) -> None:
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    controller = DesktopController(repository)

    with pytest.raises(RuntimeError, match="scan a project"):
        controller.history_for_row(0)
    repository.close()
