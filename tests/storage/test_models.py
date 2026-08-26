from pathlib import Path

import pytest

from wordpdfsync.storage.models import (
    AnnotationRecord,
    BackupRecord,
    ConflictRecord,
    DocumentRecord,
    MappingRecord,
    ProjectRecord,
    RunHashes,
    SyncRunRecord,
    SyncRunStatus,
    WordPdfPairRecord,
)


def test_storage_records_are_frozen():
    project = ProjectRecord("p1", "Cours", Path("C:/Cours"), "2026-08-26T00:00:00Z")

    assert project.root_path == Path("C:/Cours")
    with pytest.raises(AttributeError):
        project.name = "changed"


def test_run_statuses_and_hash_record_are_stable():
    assert {status.value for status in SyncRunStatus} == {
        "Started",
        "Completed",
        "CompletedWithWarnings",
        "Conflict",
        "Failed",
    }
    hashes = RunHashes("a" * 64, "b" * 64, "c" * 64, "d" * 64)
    assert hashes.old_pdf_hash == "c" * 64


def test_child_records_keep_audit_fields():
    hashes = RunHashes("a" * 64, "b" * 64, "c" * 64, "d" * 64)
    annotation = AnnotationRecord("a1", "Highlight", "Migrated", "exact", 0.98, 0.20)
    mapping = MappingRecord("a1", 2, "[]", 0.98, '{"exact": 0.4}')
    backup = BackupRecord("b1", "backups/a.pdf", "e" * 64, 123, "2026-08-26T00:00:00Z")
    conflict = ConflictRecord("c1", "current.pdf", "f" * 64, "0" * 64, "Unresolved")
    document = DocumentRecord("d1", "p1", Path("cours.docx"), Path("cours.pdf"), "2026-08-26T00:00:00Z")
    pair = WordPdfPairRecord("pair1", "p1", "d1", "2026-08-26T00:00:00Z", "a" * 64, "b" * 64)
    run = SyncRunRecord("r1", "pair1", SyncRunStatus.STARTED, "2026-08-26T00:00:00Z", None, None, hashes, None)

    assert annotation.annotation_id == mapping.annotation_id == "a1"
    assert backup.sha256 == "e" * 64
    assert conflict.expected_sha256 != conflict.actual_sha256
    assert document.project_id == pair.project_id == "p1"
    assert pair.document_id == "d1"
    assert run.status is SyncRunStatus.STARTED
