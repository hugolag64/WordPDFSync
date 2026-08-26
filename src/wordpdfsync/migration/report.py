"""Serializable reports emitted by the pure migration engine."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from wordpdfsync.domain.models import AnnotationResult
from wordpdfsync.pdf.validator import ValidationReport


@dataclass(frozen=True, slots=True)
class MigrationReport:
    status: str
    results: tuple[AnnotationResult, ...]
    output_pdf: bytes | None
    duration_ms: int
    errors: tuple[str, ...] = ()
    validation: ValidationReport | None = None

    @property
    def unaccounted_annotation_ids(self) -> tuple[str, ...]:
        return ()

    def to_dict(self) -> dict[str, Any]:
        annotations = []
        for result in self.results:
            score = result.match.score if result.match is not None else None
            annotations.append(
                {
                    "id": result.annotation_id,
                    "subtype": result.subtype,
                    "status": result.status.value,
                    "score": score,
                    "candidate_count": len(result.candidates),
                    "explanation": result.explanation,
                }
            )
        validation = None
        if self.validation is not None:
            validation = {
                "valid": self.validation.valid,
                "missing_ids": list(self.validation.missing_ids),
                "duplicate_ids": list(self.validation.duplicate_ids),
                "mismatched_ids": list(self.validation.mismatched_ids),
                "errors": list(self.validation.errors),
            }
        return {
            "status": self.status,
            "duration_ms": self.duration_ms,
            "annotation_count": len(self.results),
            "annotations": annotations,
            "errors": list(self.errors),
            "validation": validation,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)
