from pathlib import Path

import pytest

from wordpdfsync.storage import HistoryRepository


def test_pair_baseline_can_be_read_and_updated(tmp_path: Path) -> None:
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    project = repository.create_project("Project", tmp_path / "project")
    document = repository.upsert_document(project.project_id, tmp_path / "cours.docx", tmp_path / "cours.pdf")
    pair = repository.upsert_pair(project.project_id, document.document_id)

    assert repository.get_pair(pair.pair_id) == pair
    updated = repository.update_pair_baseline(pair.pair_id, "a" * 64, "b" * 64)

    assert updated.pair_id == pair.pair_id
    assert updated.baseline_word_hash == "a" * 64
    assert updated.baseline_pdf_hash == "b" * 64
    assert repository.get_pair(pair.pair_id) == updated
    repository.close()


def test_pair_baseline_validates_identity_and_hashes(tmp_path: Path) -> None:
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    with pytest.raises(KeyError):
        repository.get_pair("missing")
    with pytest.raises(ValueError):
        repository.update_pair_baseline("pair", "short", "b" * 64)
    repository.close()
