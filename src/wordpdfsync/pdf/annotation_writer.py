"""Recreate supported annotations on a newly exported PDF."""

from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    RectangleObject,
    TextStringObject,
)

from wordpdfsync.domain.models import AnnotationResult, BBox, Point, Quad


_MARKUP_TYPES = {"Highlight", "Underline", "StrikeOut"}
_SUPPORTED_TYPES = _MARKUP_TYPES | {"Text"}


def _pdf_rect(bbox: BBox, page_height: float) -> RectangleObject:
    return RectangleObject((bbox.x0, page_height - bbox.y1, bbox.x1, page_height - bbox.y0))


def _pdf_quad(quad: Quad, page_height: float) -> ArrayObject:
    return ArrayObject(
        FloatObject(value)
        for point in quad.points
        for value in (point.x, page_height - point.y)
    )


def _top_bbox(quads: tuple[Quad, ...], fallback: BBox) -> BBox:
    if not quads:
        return fallback
    points = tuple(point for quad in quads for point in quad.points)
    return BBox(
        x0=min(point.x for point in points),
        y0=min(point.y for point in points),
        x1=max(point.x for point in points),
        y1=max(point.y for point in points),
    )


class AnnotationWriter:
    """Write only validated migrations and preserve source annotation properties."""

    def write(
        self,
        base_pdf: bytes,
        results: tuple[AnnotationResult, ...],
    ) -> bytes:
        reader = PdfReader(BytesIO(base_pdf), strict=False)
        writer = PdfWriter()
        writer.clone_document_from_reader(reader)
        for result in results:
            if result.status.value != "Migrated":
                continue
            if result.match is None or result.source is None:
                raise ValueError(f"migrated annotation has no source or match: {result.annotation_id}")
            if result.subtype not in _SUPPORTED_TYPES:
                raise ValueError(f"unsupported annotation subtype: {result.subtype}")
            page_number = result.match.page_number
            page = writer.pages[page_number]
            page_height = float(page.mediabox.height)
            target_quads = result.match.quads
            target_bbox = _top_bbox(target_quads, result.source.rect)
            annotation = DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Annot"),
                    NameObject("/Subtype"): NameObject(f"/{result.subtype}"),
                    NameObject("/Rect"): _pdf_rect(target_bbox, page_height),
                    NameObject("/NM"): TextStringObject(result.annotation_id),
                }
            )
            if result.subtype in _MARKUP_TYPES:
                if not target_quads:
                    raise ValueError(f"markup annotation has no target QuadPoints: {result.annotation_id}")
                annotation[NameObject("/QuadPoints")] = ArrayObject(
                    value
                    for quad in target_quads
                    for value in _pdf_quad(quad, page_height)
                )
            source = result.source
            if source.color is not None:
                annotation[NameObject("/C")] = ArrayObject(
                    FloatObject(value) for value in source.color
                )
            if source.opacity is not None:
                annotation[NameObject("/CA")] = FloatObject(source.opacity)
            for key, value in (
                ("/Contents", source.contents),
                ("/T", source.author),
                ("/M", source.modified),
                ("/Subj", source.subject),
            ):
                if value:
                    annotation[NameObject(key)] = TextStringObject(value)
            if source.flags:
                annotation[NameObject("/F")] = FloatObject(source.flags)
            writer.add_annotation(page_number, annotation)
        output = BytesIO()
        writer.write(output)
        return output.getvalue()
