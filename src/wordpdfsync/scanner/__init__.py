"""Non-destructive project scanning and Word/PDF association proposals."""

from .contracts import (
    AssociationCandidate,
    AssociationStatus,
    DocumentAssociation,
    ProjectScanConfig,
    ScanResult,
)
from .scanner import ProjectScanner

__all__ = [
    "AssociationCandidate",
    "AssociationStatus",
    "DocumentAssociation",
    "ProjectScanConfig",
    "ProjectScanner",
    "ScanResult",
]
