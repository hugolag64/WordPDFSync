"""Immutable data structures shared by the migration engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class BBox:
    x0: float
    y0: float
    x1: float
    y1: float

    def __post_init__(self) -> None:
        if self.x1 < self.x0 or self.y1 < self.y0:
            raise ValueError("bbox coordinates must be ordered")

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    def overlaps(self, other: "BBox", minimum_ratio: float = 0.0) -> bool:
        intersection_width = max(0.0, min(self.x1, other.x1) - max(self.x0, other.x0))
        intersection_height = max(0.0, min(self.y1, other.y1) - max(self.y0, other.y0))
        intersection_area = intersection_width * intersection_height
        if minimum_ratio <= 0:
            return intersection_area > 0
        area = self.width * self.height
        return area > 0 and intersection_area / area >= minimum_ratio

    @classmethod
    def from_points(cls, points: tuple[Point, ...]) -> "BBox":
        if not points:
            raise ValueError("at least one point is required")
        return cls(
            x0=min(point.x for point in points),
            y0=min(point.y for point in points),
            x1=max(point.x for point in points),
            y1=max(point.y for point in points),
        )


@dataclass(frozen=True, slots=True)
class Quad:
    points: tuple[Point, ...]

    def __post_init__(self) -> None:
        if len(self.points) != 4:
            raise ValueError("a Quad requires exactly four points")

    @property
    def bbox(self) -> BBox:
        return BBox.from_points(self.points)


class AnnotationStatus(str, Enum):
    MIGRATED = "Migrated"
    NEEDS_REVIEW = "NeedsReview"
    ORPHANED = "Orphaned"
    UNSUPPORTED = "Unsupported"
    CONFLICT = "Conflict"


@dataclass(frozen=True, slots=True)
class TextSpan:
    page_number: int
    text: str
    bbox: BBox
    block_number: int = 0
    line_number: int = 0
    word_number: int = 0


@dataclass(frozen=True, slots=True)
class AnnotationSnapshot:
    annotation_id: str
    subtype: str
    page_number: int
    rect: BBox
    quads: tuple[Quad, ...] = ()
    color: tuple[float, ...] | None = None
    opacity: float | None = None
    contents: str = ""
    author: str = ""
    modified: str = ""
    subject: str = ""
    flags: int = 0
    in_reply_to: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class AnnotationAnchor:
    annotation_id: str
    subtype: str
    page_number: int
    quads: tuple[Quad, ...]
    exact_text: str
    normalized_text: str
    previous_context: str = ""
    next_context: str = ""
    heading: str = ""
    image_hint: str = ""


@dataclass(frozen=True, slots=True)
class TextCandidate:
    candidate_id: str
    page_number: int
    text: str
    normalized_text: str
    quads: tuple[Quad, ...]
    previous_context: str = ""
    next_context: str = ""
    heading: str = ""


@dataclass(frozen=True, slots=True)
class CandidateMatch:
    candidate_id: str
    page_number: int
    quads: tuple[Quad, ...]
    score: float
    score_details: Mapping[str, float] = field(default_factory=dict)
    explanation: str = ""


@dataclass(frozen=True, slots=True)
class AnnotationResult:
    annotation_id: str
    subtype: str
    status: AnnotationStatus
    match: CandidateMatch | None = None
    candidates: tuple[CandidateMatch, ...] = ()
    explanation: str = ""
    source: AnnotationSnapshot | None = None
