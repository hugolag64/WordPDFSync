"""Hash guard used immediately before replacing the active PDF."""

from __future__ import annotations

from pathlib import Path

from .hashing import sha256_file


class ConflictError(RuntimeError):
    def __init__(
        self,
        pdf_path: Path,
        expected_sha256: str,
        actual_sha256: str | None,
        cause: Exception | None = None,
    ) -> None:
        self.pdf_path = pdf_path
        self.expected_sha256 = expected_sha256
        self.actual_sha256 = actual_sha256
        self.cause = cause
        detail = "absent ou illisible" if actual_sha256 is None else "modifié"
        super().__init__(f"Conflit PDF ({detail}) : {pdf_path.name}")


class PdfConflictGuard:
    def snapshot(self, pdf_path: Path) -> str:
        try:
            return sha256_file(pdf_path)
        except OSError as error:
            raise ConflictError(pdf_path, "", None, error) from error

    def assert_unchanged(self, pdf_path: Path, expected_sha256: str) -> None:
        try:
            actual_sha256 = sha256_file(pdf_path)
        except OSError as error:
            raise ConflictError(pdf_path, expected_sha256, None, error) from error
        if actual_sha256 != expected_sha256:
            raise ConflictError(pdf_path, expected_sha256, actual_sha256)
