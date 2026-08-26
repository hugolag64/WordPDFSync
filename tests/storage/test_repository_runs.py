from pathlib import Path

import pytest

from wordpdfsync.storage import (
    AnnotationRecord,
    BackupRecord,
    ConflictRecord,
    MappingRecord,
    RunHashes,
    SyncRunStatus,
)
from wordpdfsync.storage.repository import HistoryRepository


def make_repository(tmp_path: Path) -> tuple[HistoryRepository, RunHashes, str]:
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    project = repository.create_project("Project", tmp_path / "project")
    document = repository.upsert_document(
        project.project_id, tmp_path / "source.docx", tmp_path / "source.pdf"
    )
    pair = repository.upsert_pair(project.project_id, document.document_id)
    hashes = RunHashes("a" * 64, "b" * 64, "c" * 64, "d" * 64)
    return repository, hashes, pair.pair_id


def test_run_history_preserves_hashes_status_and_outcomes(tmp_path: Path) -> None:
    repository, hashes, pair_id = make_repository(tmp_path)

    started = repository.start_run(pair_id, hashes)
    assert started.status is SyncRunStatus.STARTED
    assert started.hashes == hashes
    assert started.finished_at is None

    finished = repository.finish_run(
        started.run_id,
        SyncRunStatus.COMPLETED_WITH_WARNINGS,
        error="Une annotation nécessite une vérification",
    )
    assert finished.status is SyncRunStatus.COMPLETED_WITH_WARNINGS
    assert finished.hashes == hashes
    assert finished.finished_at is not None
    assert finished.duration_ms is not None
    assert finished.error == "Une annotation nécessite une vérification"

    repository.record_annotation(
        started.run_id,
        AnnotationRecord("annotation-1", "comment", "mapped", "Texte à vérifier", 0.91, 0.12),
    )
    repository.record_mapping(
        started.run_id,
        MappingRecord("annotation-1", 3, '[{"page": 3}]', 0.91, '{"method":"text"}'),
    )
    repository.record_backup(
        started.run_id,
        BackupRecord("backup-1", "sauvegardes\u005cancien.docx", "e" * 64, 1234, "2026-08-26T10:00:00+00:00"),
    )
    repository.record_conflict(
        started.run_id,
        ConflictRecord("conflict-1", "cours.docx", "f" * 64, "0" * 64, "kept-newer"),
    )

    listed = repository.list_runs(pair_id)
    loaded = repository.get_run(started.run_id)
    assert listed == (finished,)
    assert loaded == finished
    assert repository.connection.execute("SELECT COUNT(*) FROM annotations").fetchone()[0] == 1
    assert repository.connection.execute("SELECT COUNT(*) FROM annotation_mappings").fetchone()[0] == 1
    assert repository.connection.execute("SELECT COUNT(*) FROM backups").fetchone()[0] == 1
    assert repository.connection.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0] == 1
    repository.close()


def test_run_inputs_are_validated(tmp_path: Path) -> None:
    repository, hashes, pair_id = make_repository(tmp_path)
    with pytest.raises(ValueError):
        repository.start_run("", hashes)
    with pytest.raises(ValueError):
        repository.start_run(pair_id, RunHashes("x", "b" * 64, "c" * 64, "d" * 64))
    with pytest.raises(KeyError):
        repository.start_run("missing", hashes)
    run = repository.start_run(pair_id, hashes)
    with pytest.raises(ValueError):
        repository.finish_run(run.run_id, "Unknown")
    with pytest.raises(ValueError):
        repository.list_runs(pair_id, 0)
    with pytest.raises(KeyError):
        repository.get_run("missing")
    repository.close()
