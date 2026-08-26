"""Immutable contracts for project discovery and association proposals."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class AssociationStatus(str, Enum):
    CERTAIN = "Certain"
    AMBIGUOUS = "Ambiguous"
    MISSING = "Missing"


@dataclass(frozen=True, slots=True)
class ProjectScanConfig:
    root_path: Path
    include_dirs: tuple[Path, ...] = ()
    exclude_dirs: tuple[Path, ...] = ()
    pdf_dirs: tuple[Path, ...] = ()


@dataclass(frozen=True, slots=True)
class AssociationCandidate:
    pdf_path: Path
    score: float
    reason: str

    def __post_init__(self) -> None:
        if not 0.0 <= self.score <= 1.0:
            raise ValueError("candidate score must be between 0 and 1")
        if not self.reason.strip():
            raise ValueError("candidate reason must not be empty")


@dataclass(frozen=True, slots=True)
class DocumentAssociation:
    word_path: Path
    status: AssociationStatus
    selected_pdf: Path | None
    candidates: tuple[AssociationCandidate, ...]


@dataclass(frozen=True, slots=True)
class ScanResult:
    root_path: Path
    word_files: tuple[Path, ...]
    pdf_files: tuple[Path, ...]
    associations: tuple[DocumentAssociation, ...]
