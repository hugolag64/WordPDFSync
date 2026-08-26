from pathlib import Path

from wordpdfsync.storage import BackupRecord, HistoryRepository, RunHashes


def test_repository_lists_backups_for_a_run(tmp_path: Path) -> None:
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    project = repository.create_project("Project", tmp_path / "project")
    document = repository.upsert_document(project.project_id, tmp_path / "cours.docx", None)
    pair = repository.upsert_pair(project.project_id, document.document_id)
    run = repository.start_run(pair.pair_id, RunHashes("a" * 64, "b" * 64, "c" * 64, "d" * 64))
    backup = BackupRecord("backup", "backup.pdf", "e" * 64, 12, "2026-08-26T10:00:00+00:00")

    repository.record_backup(run.run_id, backup)

    assert repository.list_backups(run.run_id) == (backup,)
    repository.close()
