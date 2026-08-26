from pathlib import Path

import pytest

from wordpdfsync.safety.conflicts import ConflictError, PdfConflictGuard
from wordpdfsync.safety.hashing import sha256_file


def test_conflict_guard_accepts_unchanged_pdf(tmp_path: Path):
    pdf = tmp_path / "current.pdf"
    pdf.write_bytes(b"current")
    guard = PdfConflictGuard()

    expected = guard.snapshot(pdf)
    guard.assert_unchanged(pdf, expected)

    assert expected == sha256_file(pdf)


def test_conflict_guard_rejects_changed_pdf_without_content_in_error(tmp_path: Path):
    pdf = tmp_path / "current.pdf"
    pdf.write_bytes(b"before")
    guard = PdfConflictGuard()
    expected = guard.snapshot(pdf)
    pdf.write_bytes(b"after")

    with pytest.raises(ConflictError) as raised:
        guard.assert_unchanged(pdf, expected)

    assert raised.value.expected_sha256 == expected
    assert raised.value.actual_sha256 == sha256_file(pdf)
    assert "before" not in str(raised.value)
    assert "after" not in str(raised.value)


def test_conflict_guard_rejects_missing_pdf(tmp_path: Path):
    pdf = tmp_path / "missing.pdf"

    with pytest.raises(ConflictError) as raised:
        PdfConflictGuard().assert_unchanged(pdf, "0" * 64)

    assert raised.value.actual_sha256 is None
