"""Public contracts for Word-to-PDF export."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class WordExportResult:
    source_docx: Path
    output_pdf: Path
    source_size: int
    output_size: int
    duration_ms: int
    engine: str = "word-com"


class WordExporter(Protocol):
    def export(self, source_docx: Path, output_pdf: Path) -> WordExportResult:
        """Export a Word document to a verified PDF path."""
