from pathlib import Path

import pytest

from wordpdfsync.storage.repository import HistoryRepository


def test_project_and_pair_upsert_preserves_unicode_paths_and_identity(tmp_path: Path) -> None:
    database = tmp_path / "history.sqlite3"
    word_path = tmp_path / "Cours été" / "Leçon №1.docx"
    pdf_path = tmp_path / "Cours été" / "Leçon №1.pdf"

    repository = HistoryRepository(database)
    project = repository.create_project("Cours été", tmp_path / "Racine élève")
    document = repository.upsert_document(project.project_id, word_path, pdf_path)
    pair = repository.upsert_pair(
        project.project_id,
        document.document_id,
        baseline_word_hash="a" * 64,
        baseline_pdf_hash="b" * 64,
    )

    same_document = repository.upsert_document(project.project_id, word_path, pdf_path)
    same_pair = repository.upsert_pair(
        project.project_id,
        document.document_id,
        baseline_word_hash="c" * 64,
        baseline_pdf_hash="d" * 64,
    )
    repository.close()

    assert same_document.document_id == document.document_id
    assert same_document.word_path == word_path
    assert same_document.pdf_path == pdf_path
    assert same_pair.pair_id == pair.pair_id
    assert same_pair.project_id == project.project_id
    assert same_pair.document_id == document.document_id
    assert same_pair.baseline_word_hash == "c" * 64
    assert same_pair.baseline_pdf_hash == "d" * 64

    reopened = HistoryRepository(database)
    persisted = reopened.upsert_document(project.project_id, word_path, pdf_path)
    assert persisted.word_path == word_path
    assert persisted.pdf_path == pdf_path
    reopened.close()


def test_project_document_and_pair_inputs_are_validated(tmp_path: Path) -> None:
    repository = HistoryRepository(tmp_path / "history.sqlite3")

    with pytest.raises(ValueError):
        repository.create_project("", tmp_path / "root")
    with pytest.raises(ValueError):
        repository.create_project("name", Path(" "))
    with pytest.raises(KeyError):
        repository.upsert_document("missing", tmp_path / "file.docx", None)

    project = repository.create_project("Project", tmp_path / "project")
    document = repository.upsert_document(project.project_id, tmp_path / "file.docx", None)
    with pytest.raises(KeyError):
        repository.upsert_pair("missing", document.document_id)
    with pytest.raises(KeyError):
        repository.upsert_pair(project.project_id, "missing")
    repository.close()
