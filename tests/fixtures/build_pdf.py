"""Builders for compact, deterministic PDF fixtures."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    RectangleObject,
    TextStringObject,
)
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def build_text_pdf(lines: list[str]) -> bytes:
    stream = BytesIO()
    document = canvas.Canvas(stream, pagesize=letter)
    for index, line in enumerate(lines):
        document.drawString(72, 720 - index * 22, line)
    document.save()
    return stream.getvalue()


def _quad_points(rect: tuple[float, float, float, float]) -> ArrayObject:
    x0, y0, x1, y1 = rect
    return ArrayObject(
        FloatObject(value)
        for value in (x0, y1, x1, y1, x0, y0, x1, y0)
    )


def _annotation_dictionary(spec: dict[str, Any]) -> DictionaryObject:
    subtype = str(spec["subtype"])
    rect = tuple(float(value) for value in spec["rect"])
    annotation = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Annot"),
            NameObject("/Subtype"): NameObject(f"/{subtype}"),
            NameObject("/Rect"): RectangleObject(rect),
        }
    )
    if subtype in {"Highlight", "Underline", "StrikeOut"}:
        annotation[NameObject("/QuadPoints")] = _quad_points(rect)
    if "color" in spec:
        annotation[NameObject("/C")] = ArrayObject(
            FloatObject(value) for value in spec["color"]
        )
    if "opacity" in spec:
        annotation[NameObject("/CA")] = FloatObject(spec["opacity"])
    for key, pdf_key in (
        ("contents", "/Contents"),
        ("author", "/T"),
        ("modified", "/M"),
        ("subject", "/Subj"),
        ("name", "/NM"),
    ):
        if key in spec:
            annotation[NameObject(pdf_key)] = TextStringObject(str(spec[key]))
    if "flags" in spec:
        annotation[NameObject("/F")] = FloatObject(spec["flags"])
    return annotation


def build_annotated_pdf(lines: list[str], annotations: list[dict[str, Any]]) -> bytes:
    source = PdfReader(BytesIO(build_text_pdf(lines)))
    writer = PdfWriter()
    writer.clone_document_from_reader(source)
    for spec in annotations:
        writer.add_annotation(int(spec.get("page_number", 0)), _annotation_dictionary(spec))
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def write_fixture(path: Path, content: bytes) -> Path:
    path.write_bytes(content)
    return path
