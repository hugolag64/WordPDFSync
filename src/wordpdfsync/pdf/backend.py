"""Protocols describing the PDF seams used by the migration engine."""

from __future__ import annotations

from typing import Protocol

from wordpdfsync.domain.models import AnnotationSnapshot


class AnnotationReader(Protocol):
    def extract(self, pdf_bytes: bytes) -> tuple[AnnotationSnapshot, ...]: ...
