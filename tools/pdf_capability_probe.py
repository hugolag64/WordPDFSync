"""Measure the PDF capabilities used by the migration engine without disk I/O."""

from __future__ import annotations

from io import BytesIO
import importlib.util
import json
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Highlight, Text
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    RectangleObject,
    TextStringObject,
)
from reportlab.pdfgen import canvas


def _base_pdf() -> bytes:
    stream = BytesIO()
    document = canvas.Canvas(stream, pagesize=(612, 792))
    document.drawString(72, 700, "Traitement initial recommande")
    document.save()
    return stream.getvalue()


def _quad_points(rect: tuple[float, float, float, float]) -> ArrayObject:
    x0, y0, x1, y1 = rect
    return ArrayObject(
        FloatObject(value)
        for value in (x0, y1, x1, y1, x0, y0, x1, y0)
    )


def _markup(subtype: str, rect: tuple[float, float, float, float]) -> DictionaryObject:
    annotation = DictionaryObject()
    annotation[NameObject("/Type")] = NameObject("/Annot")
    annotation[NameObject("/Subtype")] = NameObject(f"/{subtype}")
    annotation[NameObject("/Rect")] = RectangleObject(rect)
    annotation[NameObject("/QuadPoints")] = _quad_points(rect)
    annotation[NameObject("/C")] = ArrayObject(
        FloatObject(value) for value in (0.1, 0.2, 0.9)
    )
    annotation[NameObject("/CA")] = FloatObject(0.42)
    annotation[NameObject("/Contents")] = TextStringObject("Commentaire")
    annotation[NameObject("/T")] = TextStringObject("WordPdfSync")
    annotation[NameObject("/NM")] = TextStringObject(f"probe-{subtype}")
    return annotation


def _annotated_pdf() -> bytes:
    rect = (72.0, 690.0, 245.0, 708.0)
    source = PdfReader(BytesIO(_base_pdf()))
    writer = PdfWriter()
    writer.clone_document_from_reader(source)
    highlight = Highlight(rect=rect, quad_points=_quad_points(rect), highlight_color="#1a33e6")
    highlight[NameObject("/CA")] = FloatObject(0.42)
    highlight[NameObject("/Contents")] = TextStringObject("Commentaire")
    highlight[NameObject("/T")] = TextStringObject("WordPdfSync")
    highlight[NameObject("/NM")] = TextStringObject("probe-Highlight")
    writer.add_annotation(0, annotation=highlight)
    writer.add_annotation(0, annotation=_markup("Underline", rect))
    writer.add_annotation(0, annotation=_markup("StrikeOut", rect))
    writer.add_annotation(0, annotation=Text(text="Note", rect=(300, 650, 340, 690)))
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def _pypdf_probe() -> dict[str, Any]:
    result = PdfReader(BytesIO(_annotated_pdf()))
    objects = [ref.get_object() for ref in result.pages[0]["/Annots"]]
    highlight_object = next(obj for obj in objects if obj["/Subtype"] == "/Highlight")

    import pypdf.annotations as annotation_module

    return {
        "version": getattr(__import__("pypdf"), "__version__", "unknown"),
        "annotation_count": len(objects),
        "highlight_quadpoints_roundtrip": len(highlight_object["/QuadPoints"]) == 8,
        "custom_color_roundtrip": all(
            abs(float(actual) - expected) < 0.00001
            for actual, expected in zip(highlight_object["/C"], (0x1A / 255, 0x33 / 255, 0xE6 / 255))
        ),
        "opacity_roundtrip": float(highlight_object["/CA"]) == 0.42,
        "contents_roundtrip": str(highlight_object["/Contents"]) == "Commentaire",
        "nm_roundtrip": str(highlight_object["/NM"]) == "probe-Highlight",
        "appearance_stream_present": "/AP" in highlight_object,
        "underline_builder": hasattr(annotation_module, "Underline"),
        "strikeout_builder": hasattr(annotation_module, "StrikeOut"),
    }


def _pikepdf_probe() -> dict[str, Any]:
    if importlib.util.find_spec("pikepdf") is None:
        return {"available": False}

    import pikepdf

    source = pikepdf.Pdf.open(BytesIO(_annotated_pdf()))
    has_annots_key = "/Annots" in source.pages[0]
    output = BytesIO()
    source.save(output)
    reopened = pikepdf.Pdf.open(BytesIO(output.getvalue()))
    return {
        "available": True,
        "version": getattr(pikepdf, "__version__", "unknown"),
        "annotation_object_access": has_annots_key,
        "safe_bytes_save_roundtrip": len(output.getvalue()) > 0 and len(reopened.pages) == 1,
    }


def run_probe() -> dict[str, Any]:
    """Return JSON-compatible measured capabilities for the installed backends."""

    return {
        "pypdf": _pypdf_probe(),
        "pikepdf": _pikepdf_probe(),
        "pymupdf": {"available": importlib.util.find_spec("fitz") is not None},
        "pdfplumber": {"available": importlib.util.find_spec("pdfplumber") is not None},
    }


if __name__ == "__main__":
    print(json.dumps(run_probe(), indent=2, sort_keys=True))
