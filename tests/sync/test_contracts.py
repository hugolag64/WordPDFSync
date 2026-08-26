from pathlib import Path

import pytest

from wordpdfsync.storage import SyncRunStatus
from wordpdfsync.sync.contracts import SyncOutcome, SyncRequest


def test_sync_request_and_outcome_are_immutable() -> None:
    request = SyncRequest(
        project_id="project-1",
        pair_id="pair-1",
        word_path=Path("cours.docx"),
        pdf_path=Path("cours.pdf"),
    )
    outcome = SyncOutcome(status=SyncRunStatus.COMPLETED, request=request)

    assert outcome.successful is True
    with pytest.raises(AttributeError):
        request.pair_id = "other"  # type: ignore[misc]
    with pytest.raises(AttributeError):
        outcome.status = SyncRunStatus.FAILED  # type: ignore[misc]


def test_warning_and_failure_are_not_successful() -> None:
    request = SyncRequest("project", "pair", Path("a.docx"), Path("a.pdf"))
    assert not SyncOutcome(SyncRunStatus.COMPLETED_WITH_WARNINGS, request).successful
    assert not SyncOutcome(SyncRunStatus.CONFLICT, request).successful
    assert not SyncOutcome(SyncRunStatus.FAILED, request, error="échec").successful


def test_outcome_serialization_is_small_and_machine_readable() -> None:
    request = SyncRequest("project", "pair", Path("cours.docx"), Path("cours.pdf"))
    payload = SyncOutcome(SyncRunStatus.FAILED, request, error="échec").to_dict()

    assert payload == {
        "status": "Failed",
        "project_id": "project",
        "pair_id": "pair",
        "word_path": "cours.docx",
        "pdf_path": "cours.pdf",
        "run_id": None,
        "error": "échec",
        "export_engine": None,
        "report": None,
        "replacement": None,
    }
