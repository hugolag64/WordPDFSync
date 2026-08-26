"""Pure, byte-oriented orchestration of PDF annotation migration."""

from __future__ import annotations

from time import perf_counter

from wordpdfsync.domain.models import AnnotationResult, AnnotationStatus
from wordpdfsync.pdf.annotation_reader import PdfAnnotationReader
from wordpdfsync.pdf.annotation_writer import AnnotationWriter
from wordpdfsync.pdf.text_index import PdfTextIndexer
from wordpdfsync.pdf.validator import PdfValidator
from .anchors import build_anchor
from .matcher import AnnotationMatcher
from .report import MigrationReport


_SUPPORTED_TYPES = {"Highlight", "Underline", "StrikeOut", "Text"}


class MigrationEngine:
    def __init__(self, matcher: AnnotationMatcher | None = None) -> None:
        self.reader = PdfAnnotationReader()
        self.indexer = PdfTextIndexer()
        self.matcher = matcher or AnnotationMatcher()
        self.writer = AnnotationWriter()
        self.validator = PdfValidator()

    def migrate(self, old_pdf: bytes, new_pdf: bytes) -> MigrationReport:
        started = perf_counter()
        try:
            old_annotations = self.reader.extract(old_pdf)
            old_index = self.indexer.index(old_pdf)
            new_index = self.indexer.index(new_pdf)
        except Exception as error:
            return MigrationReport(
                status="Failed",
                results=(),
                output_pdf=None,
                duration_ms=self._duration(started),
                errors=(f"PDF analysis failed: {error}",),
            )

        results: list[AnnotationResult] = []
        for annotation in old_annotations:
            if annotation.subtype not in _SUPPORTED_TYPES:
                results.append(
                    AnnotationResult(
                        annotation_id=annotation.annotation_id,
                        subtype=annotation.subtype,
                        status=AnnotationStatus.UNSUPPORTED,
                        explanation=f"Type d’annotation non supporté dans le MVP : {annotation.subtype}",
                        source=annotation,
                    )
                )
                continue
            try:
                anchor = build_anchor(annotation, old_index)
                result = self.matcher.classify(anchor, new_index)
                results.append(
                    AnnotationResult(
                        annotation_id=result.annotation_id,
                        subtype=result.subtype,
                        status=result.status,
                        match=result.match,
                        candidates=result.candidates,
                        explanation=result.explanation,
                        source=annotation,
                    )
                )
            except Exception as error:
                results.append(
                    AnnotationResult(
                        annotation_id=annotation.annotation_id,
                        subtype=annotation.subtype,
                        status=AnnotationStatus.NEEDS_REVIEW,
                        explanation=f"Ancre impossible à construire : {error}",
                        source=annotation,
                    )
                )

        result_tuple = tuple(results)
        try:
            output_pdf = self.writer.write(new_pdf, result_tuple)
            validation = self.validator.validate(output_pdf, result_tuple)
        except Exception as error:
            return MigrationReport(
                status="Failed",
                results=result_tuple,
                output_pdf=None,
                duration_ms=self._duration(started),
                errors=(f"Migration output failed: {error}",),
            )

        if not validation.valid:
            return MigrationReport(
                status="Failed",
                results=result_tuple,
                output_pdf=None,
                duration_ms=self._duration(started),
                errors=validation.errors or ("Output PDF validation failed",),
                validation=validation,
            )
        has_warnings = any(result.status != AnnotationStatus.MIGRATED for result in result_tuple)
        return MigrationReport(
            status="CompletedWithWarnings" if has_warnings else "Completed",
            results=result_tuple,
            output_pdf=output_pdf,
            duration_ms=self._duration(started),
            validation=validation,
        )

    @staticmethod
    def _duration(started: float) -> int:
        return int((perf_counter() - started) * 1000)
