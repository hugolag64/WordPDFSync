from pathlib import Path

from fixtures.build_pdf import build_text_pdf
from wordpdfsync.storage import HistoryRepository
from wordpdfsync.sync import SyncRequest, SyncService


class UnusedExporter:
    def export(self, source_docx: Path, output_pdf: Path):
        raise AssertionError("restore must not export Word")


def test_restore_uses_hash_guard_and_backs_up_current_pdf(tmp_path: Path) -> None:
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    project = repository.create_project("Project", tmp_path / "project")
    word_path = tmp_path / "project" / "cours.docx"
    pdf_path = tmp_path / "project" / "cours.pdf"
    word_path.parent.mkdir()
    word_path.write_bytes(b"word")
    pdf_path.write_bytes(build_text_pdf(["current"]))
    document = repository.upsert_document(project.project_id, word_path, pdf_path)
    pair = repository.upsert_pair(project.project_id, document.document_id)
    backup = tmp_path / "backup.pdf"
    original = build_text_pdf(["previous"])
    backup.write_bytes(original)

    result = SyncService(
        repository,
        UnusedExporter(),
        tmp_path / "backups",
    ).restore(
        SyncRequest(project.project_id, pair.pair_id, word_path, pdf_path),
        backup,
    )

    assert result.status == "Completed"
    assert pdf_path.read_bytes() == original
    assert result.backup_path is not None
    assert Path(result.backup_path).exists()
    repository.close()
