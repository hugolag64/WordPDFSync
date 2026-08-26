from pathlib import Path

import pytest

from wordpdfsync.scanner import AssociationStatus
from wordpdfsync.storage import HistoryRepository
from wordpdfsync.ui.controller import DesktopController


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"file")
    return path


def test_controller_resolves_and_persists_an_ambiguous_association(tmp_path: Path) -> None:
    word = _touch(tmp_path / "Cours.docx")
    first_pdf = _touch(tmp_path / "A" / "Cours.pdf")
    second_pdf = _touch(tmp_path / "B" / "Cours.pdf")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    controller = DesktopController(repository)
    view = controller.scan_project("Project", tmp_path)

    resolved = controller.resolve_row(0, 1)

    assert resolved.rows[0].word_path == word.resolve()
    assert resolved.rows[0].association.status is AssociationStatus.CERTAIN
    assert resolved.rows[0].pdf_path == second_pdf.resolve()
    assert resolved.rows[0].pair_id is not None
    assert repository.get_pair(resolved.rows[0].pair_id).document_id == resolved.rows[0].document_id
    assert first_pdf.resolve() in {candidate.pdf_path for candidate in view.rows[0].association.candidates}
    repository.close()


def test_controller_rejects_invalid_association_resolution(tmp_path: Path) -> None:
    _touch(tmp_path / "Cours.docx")
    _touch(tmp_path / "A" / "Cours.pdf")
    _touch(tmp_path / "B" / "Cours.pdf")
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    controller = DesktopController(repository)
    controller.scan_project("Project", tmp_path)

    with pytest.raises(IndexError):
        controller.resolve_row(0, 4)
    with pytest.raises(IndexError):
        controller.resolve_row(4, 0)
    repository.close()
