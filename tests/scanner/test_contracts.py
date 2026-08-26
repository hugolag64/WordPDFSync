from pathlib import Path

import pytest

from wordpdfsync.scanner.contracts import (
    AssociationCandidate,
    AssociationStatus,
    DocumentAssociation,
    ProjectScanConfig,
)


def test_scanner_contracts_are_immutable() -> None:
    config = ProjectScanConfig(Path("cours"), exclude_dirs=(Path("archives"),))
    candidate = AssociationCandidate(Path("cours/a.pdf"), 1.0, "same-directory")
    association = DocumentAssociation(
        Path("cours/a.docx"), AssociationStatus.CERTAIN, candidate.pdf_path, (candidate,)
    )

    assert config.root_path == Path("cours")
    assert association.selected_pdf == candidate.pdf_path
    with pytest.raises(AttributeError):
        association.status = AssociationStatus.MISSING  # type: ignore[misc]


def test_candidate_score_must_be_between_zero_and_one() -> None:
    with pytest.raises(ValueError):
        AssociationCandidate(Path("a.pdf"), 1.1, "invalid")
