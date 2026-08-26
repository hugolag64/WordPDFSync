from pathlib import Path

from wordpdfsync.scanner import AssociationStatus, ProjectScanConfig, ProjectScanner


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"placeholder")
    return path


def test_scan_associates_same_name_in_same_directory(tmp_path: Path) -> None:
    word = _touch(tmp_path / "Cardio" / "Cours.docx")
    pdf = _touch(tmp_path / "Cardio" / "Cours.pdf")
    _touch(tmp_path / "Cardio" / "~$Cours.docx")

    result = ProjectScanner().scan(ProjectScanConfig(tmp_path))

    assert result.word_files == (word.resolve(),)
    assert result.pdf_files == (pdf.resolve(),)
    association = result.associations[0]
    assert association.status is AssociationStatus.CERTAIN
    assert association.selected_pdf == pdf.resolve()
    assert association.candidates[0].reason == "same-name-same-directory"


def test_scan_uses_configured_pdf_directory_and_preserves_unicode(tmp_path: Path) -> None:
    word = _touch(tmp_path / "Cours été" / "Leçon №1.docx")
    pdf = _touch(tmp_path / "Cours été" / "PDF" / "Leçon №1.pdf")

    result = ProjectScanner().scan(
        ProjectScanConfig(tmp_path, pdf_dirs=(Path("Cours été") / "PDF",))
    )

    association = result.associations[0]
    assert association.word_path == word.resolve()
    assert association.status is AssociationStatus.CERTAIN
    assert association.selected_pdf == pdf.resolve()


def test_scan_marks_duplicate_candidates_ambiguous_and_missing_pdf(tmp_path: Path) -> None:
    ambiguous_word = _touch(tmp_path / "A" / "Cours.docx")
    _touch(tmp_path / "A" / "PDF" / "Cours.pdf")
    _touch(tmp_path / "B" / "Cours.pdf")
    missing_word = _touch(tmp_path / "C" / "Sans PDF.docx")

    result = ProjectScanner().scan(ProjectScanConfig(tmp_path))
    by_word = {association.word_path: association for association in result.associations}

    assert by_word[ambiguous_word.resolve()].status is AssociationStatus.AMBIGUOUS
    assert len(by_word[ambiguous_word.resolve()].candidates) == 2
    assert by_word[missing_word.resolve()].status is AssociationStatus.MISSING
    assert by_word[missing_word.resolve()].selected_pdf is None


def test_scan_applies_include_and_exclude_directories(tmp_path: Path) -> None:
    included_word = _touch(tmp_path / "included" / "Cours.docx")
    excluded_word = _touch(tmp_path / "included" / "archives" / "Old.docx")
    outside_word = _touch(tmp_path / "outside" / "Other.docx")

    result = ProjectScanner().scan(
        ProjectScanConfig(tmp_path, include_dirs=(Path("included"),), exclude_dirs=(Path("included/archives"),))
    )

    assert result.word_files == (included_word.resolve(),)
    assert excluded_word.resolve() not in result.word_files
    assert outside_word.resolve() not in result.word_files
