"""Post-write validation for migrated PDF annotations."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader

from wordpdfsync.domain.models import AnnotationResult
from .annotation_reader import PdfAnnotationReader


@dataclass(frozen=True, slots=True)
class ValidationReport:
    valid: bool
    missing_ids: tuple[str, ...] = ()
    duplicate_ids: tuple[str, ...] = ()
    mismatched_ids: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()


class PdfValidator:
    def validate(
        self,
        pdf_bytes: bytes,
        expected: tuple[AnnotationResult, ...],
    ) -> ValidationReport:
        errors: list[str] = []
        try:
            reader = PdfReader(BytesIO(pdf_bytes), strict=False)
            if len(reader.pages) == 0:
                errors.append("PDF has no pages")
            actual = PdfAnnotationReader().extract(pdf_bytes)
        except Exception as error:
            return ValidationReport(valid=False, errors=(f"PDF unreadable: {error}",))

        actual_by_id: dict[str, list] = {}
        for annotation in actual:
            actual_by_id.setdefault(annotation.annotation_id, []).append(annotation)
        expected_migrated = [result for result in expected if result.status.value == "Migrated"]
        expected_ids = {result.annotation_id for result in expected_migrated}
        missing = tuple(sorted(expected_ids - actual_by_id.keys()))
        duplicate = tuple(sorted(identifier for identifier, values in actual_by_id.items() if len(values) > 1))
        mismatched: list[str] = []
        for result in expected_migrated:
            values = actual_by_id.get(result.annotation_id, [])
            if not values:
                continue
            actual_annotation = values[0]
            if actual_annotation.subtype != result.subtype:
                mismatched.append(result.annotation_id)
            if result.source is not None:
                if result.source.color != actual_annotation.color:
                    mismatched.append(result.annotation_id)
                if result.source.opacity != actual_annotation.opacity:
                    mismatched.append(result.annotation_id)
        return ValidationReport(
            valid=not missing and not duplicate and not mismatched and not errors,
            missing_ids=missing,
            duplicate_ids=duplicate,
            mismatched_ids=tuple(sorted(set(mismatched))),
            errors=tuple(errors),
        )
