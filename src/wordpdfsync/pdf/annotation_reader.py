"""Read annotation dictionaries while retaining their important raw fields."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from pypdf import PdfReader

from wordpdfsync.domain.models import AnnotationSnapshot, BBox, Point, Quad


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _color(value: Any) -> tuple[float, ...] | None:
    if value is None:
        return None
    return tuple(float(component) for component in value)


def _rect(value: Any, page_height: float) -> BBox:
    x0, y0, x1, y1 = (float(component) for component in value)
    return BBox(x0=x0, y0=page_height - y1, x1=x1, y1=page_height - y0)


def _quads(value: Any, page_height: float) -> tuple[Quad, ...]:
    if value is None:
        return ()
    numbers = [float(component) for component in value]
    if len(numbers) % 8 != 0:
        raise ValueError("QuadPoints must contain groups of eight coordinates")
    result = []
    for offset in range(0, len(numbers), 8):
        points = tuple(
            Point(x=numbers[offset + index], y=page_height - numbers[offset + index + 1])
            for index in range(0, 8, 2)
        )
        result.append(Quad(points=points))
    return tuple(result)


def _reply_id(value: Any) -> str | None:
    if value is None:
        return None
    resolved = value.get_object() if hasattr(value, "get_object") else value
    return _text(resolved.get("/NM")) or None


class PdfAnnotationReader:
    """Extract annotations from all pages using top-origin domain coordinates."""

    def extract(self, pdf_bytes: bytes) -> tuple[AnnotationSnapshot, ...]:
        reader = PdfReader(BytesIO(pdf_bytes), strict=False)
        annotations: list[AnnotationSnapshot] = []
        for page_number, page in enumerate(reader.pages):
            page_height = float(page.mediabox.height)
            for annotation_number, reference in enumerate(page.get("/Annots", [])):
                obj = reference.get_object()
                subtype = _text(obj.get("/Subtype")).lstrip("/")
                annotation_id = _text(obj.get("/NM")) or (
                    f"page-{page_number}-annotation-{annotation_number}"
                )
                rect_value = obj.get("/Rect", (0, 0, 0, 0))
                annotations.append(
                    AnnotationSnapshot(
                        annotation_id=annotation_id,
                        subtype=subtype,
                        page_number=page_number,
                        rect=_rect(rect_value, page_height),
                        quads=_quads(obj.get("/QuadPoints"), page_height),
                        color=_color(obj.get("/C")),
                        opacity=float(obj["/CA"]) if "/CA" in obj else None,
                        contents=_text(obj.get("/Contents")),
                        author=_text(obj.get("/T")),
                        modified=_text(obj.get("/M")),
                        subject=_text(obj.get("/Subj")),
                        flags=int(obj.get("/F", 0)),
                        in_reply_to=_reply_id(obj.get("/IRT")),
                        raw=dict(obj.items()),
                    )
                )
        return tuple(annotations)
