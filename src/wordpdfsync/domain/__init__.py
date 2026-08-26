"""Domain contracts for PDF annotation migration."""

from .models import (
    AnnotationAnchor,
    AnnotationResult,
    AnnotationSnapshot,
    AnnotationStatus,
    BBox,
    CandidateMatch,
    Point,
    Quad,
    TextCandidate,
    TextSpan,
)
from .normalization import normalize_text

__all__ = [
    "AnnotationAnchor",
    "AnnotationResult",
    "AnnotationSnapshot",
    "AnnotationStatus",
    "BBox",
    "CandidateMatch",
    "Point",
    "Quad",
    "TextCandidate",
    "TextSpan",
    "normalize_text",
]
