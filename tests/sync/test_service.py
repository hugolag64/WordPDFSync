from pathlib import Path

from fixtures.build_pdf import build_annotated_pdf, build_text_pdf
from wordpdfsync.safety.hashing import sha256_file
from wordpdfsync.storage import HistoryRepository, SyncRunStatus
from wordpdfsync.sync.contracts import SyncRequest
from wordpdfsync.sync.service import SyncService
from wordpdfsync.word.contracts import WordExportResult


class FakeExporter:
    def __init__(self, payload: bytes, on_export=None):
        self.payload = payload
        self.on_export = on_export

    def export(self, source_docx: Path, output_pdf: Path) -> WordExportResult:
        output_pdf.write_bytes(self.payload)
        if self.on_export is not None:
            self.on_export()
        return WordExportResult(source_docx, output_pdf, source_docx.stat().st_size, len(self.payload), 1)


def _request(tmp_path: Path, with_pdf: bool = True) -> tuple[HistoryRepository, SyncRequest, Path]:
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    project = repository.create_project("Médecine", tmp_path / "Cours")
    word_path = tmp_path / "Cours" / "Cardiologie.docx"
    pdf_path = tmp_path / "Cours" / "Cardiologie.pdf"
    word_path.parent.mkdir()
    word_path.write_bytes(b"word source")
    if with_pdf:
        pdf_path.write_bytes(
            build_annotated_pdf(
                ["Introduction", "Traitement initial recommande"],
                [
                    {
                        "subtype": "Highlight",
                        "rect": (72, 690, 300, 712),
                        "color": (0.1, 0.2, 0.9),
                        "opacity": 0.42,
                        "name": "sync-1",
                    }
                ],
            )
        )
    document = repository.upsert_document(project.project_id, word_path, pdf_path)
    pair = repository.upsert_pair(project.project_id, document.document_id)
    return repository, SyncRequest(project.project_id, pair.pair_id, word_path, pdf_path), pdf_path


def test_service_exports_migrates_replaces_and_records_backup(tmp_path: Path) -> None:
    repository, request, pdf_path = _request(tmp_path)
    exporter = FakeExporter(
        build_text_pdf(["Nouveau paragraphe", "Introduction", "Traitement initial recommande"])
    )
    outcome = SyncService(repository, exporter, tmp_path / "backups").synchronize(request)

    assert outcome.status is SyncRunStatus.COMPLETED
    assert outcome.export_engine == "word-com"
    assert outcome.run_id is not None
    assert outcome.report is not None and outcome.report.results[0].status.value == "Migrated"
    assert outcome.replacement is not None and outcome.replacement.status == "Completed"
    assert outcome.replacement.backup_path is not None
    assert Path(outcome.replacement.backup_path).exists()
    assert sha256_file(pdf_path) == outcome.replacement.new_hash
    assert repository.get_pair(request.pair_id).baseline_pdf_hash == outcome.replacement.new_hash
    assert repository.list_runs(request.pair_id)[0].status is SyncRunStatus.COMPLETED
    repository.close()


def test_service_creates_first_pdf_without_overwriting_new_file(tmp_path: Path) -> None:
    repository, request, pdf_path = _request(tmp_path, with_pdf=False)
    outcome = SyncService(
        repository,
        FakeExporter(build_text_pdf(["Premier cours"])),
        tmp_path / "backups",
    ).synchronize(request)

    assert outcome.status is SyncRunStatus.COMPLETED
    assert pdf_path.is_file()
    assert outcome.replacement is not None
    assert outcome.replacement.backup_path is None
    repository.close()


def test_service_stops_on_pdf_conflict_and_records_it(tmp_path: Path) -> None:
    repository, request, pdf_path = _request(tmp_path)
    external_pdf = build_text_pdf(["Modification externe"])
    exporter = FakeExporter(
        build_text_pdf(["Introduction", "Traitement initial recommande"]),
        on_export=lambda: pdf_path.write_bytes(external_pdf),
    )

    outcome = SyncService(repository, exporter, tmp_path / "backups").synchronize(request)

    assert outcome.status is SyncRunStatus.CONFLICT
    assert outcome.replacement is not None and outcome.replacement.status == "Conflict"
    assert pdf_path.read_bytes() == external_pdf
    assert repository.list_runs(request.pair_id)[0].status is SyncRunStatus.CONFLICT
    conflict = repository.connection.execute(
        "SELECT expected_sha256, actual_sha256 FROM conflicts"
    ).fetchone()
    assert conflict["expected_sha256"] != conflict["actual_sha256"]
    repository.close()


def test_service_keeps_current_pdf_when_migration_fails(tmp_path: Path) -> None:
    repository, request, pdf_path = _request(tmp_path)
    original = pdf_path.read_bytes()
    outcome = SyncService(
        repository,
        FakeExporter(b"not a PDF"),
        tmp_path / "backups",
    ).synchronize(request)

    assert outcome.status is SyncRunStatus.FAILED
    assert pdf_path.read_bytes() == original
    assert repository.list_runs(request.pair_id)[0].status is SyncRunStatus.FAILED
    repository.close()


def test_service_updates_baseline_after_warningful_replacement(tmp_path: Path) -> None:
    repository, request, pdf_path = _request(tmp_path)
    new_pdf = build_text_pdf(["Introduction", "Conclusion"])
    outcome = SyncService(repository, FakeExporter(new_pdf), tmp_path / "backups").synchronize(request)

    assert outcome.status is SyncRunStatus.COMPLETED_WITH_WARNINGS
    assert outcome.replacement is not None and outcome.replacement.status == "Completed"
    assert repository.get_pair(request.pair_id).baseline_pdf_hash == sha256_file(pdf_path)
    repository.close()
