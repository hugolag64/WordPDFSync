"""Stable, user-safe errors for the Word export boundary."""

from __future__ import annotations

from enum import Enum


class WordExportFailure(str, Enum):
    SOURCE_NOT_FOUND = "SOURCE_NOT_FOUND"
    SOURCE_NOT_STABLE = "SOURCE_NOT_STABLE"
    WORD_UNAVAILABLE = "WORD_UNAVAILABLE"
    DOCUMENT_OPEN_FAILED = "DOCUMENT_OPEN_FAILED"
    EXPORT_FAILED = "EXPORT_FAILED"
    OUTPUT_MISSING = "OUTPUT_MISSING"
    OUTPUT_INVALID = "OUTPUT_INVALID"
    OUTPUT_EXISTS = "OUTPUT_EXISTS"


class WordExportError(RuntimeError):
    def __init__(
        self,
        failure: WordExportFailure,
        user_message: str,
        cause: Exception | None = None,
    ) -> None:
        self.failure = failure
        self.user_message = user_message
        self.cause = cause
        super().__init__(f"{failure.value}: {user_message}")
