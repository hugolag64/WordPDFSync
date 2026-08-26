import pytest

from fixtures.build_pdf import build_text_pdf
from wordpdfsync.domain.models import (
    AnnotationResult,
    AnnotationSnapshot,
    AnnotationStatus,
    BBox,
    CandidateMatch,
    Point,
    Quad,
)
from wordpdfsync.pdf.annotation_reader import PdfAnnotationReader
from wordpdfsync.pdf.annotation_writer import AnnotationWriter


def _quad(x0: float, y0: float, x1: float, y1: float) -> Quad:
    return Quad((Point(x0, y0), Point(x1, y0), Point(x0, y1), Point(x1, y1)))


def _result(subtype: str = "Highlight") -> AnnotationResult:
    source = AnnotationSnapshot(
        annotation_id="wps-test-1",
        subtype=subtype,
        page_number=0,
        rect=BBox(72, 100, 245, 130),
        quads=(_quad(72, 100, 245, 115), _quad(72, 122, 180, 137)),
        color=(0.1, 0.2, 0.9),
        opacity=0.42,
        contents="Commentaire",
        author="WordPdfSync",
    )
    match = CandidateMatch(
        candidate_id="page-0-words-0-5",
        page_number=0,
        quads=source.quads,
        score=0.98,
    )
    return AnnotationResult(
        annotation_id=source.annotation_id,
        subtype=source.subtype,
        status=AnnotationStatus.MIGRATED,
        match=match,
        source=source,
    )


def test_writer_recreates_multiline_highlight_and_properties():
    output = AnnotationWriter().write(
        build_text_pdf(["Traitement initial recommande", "Deuxieme ligne"]),
        (_result(),),
    )

    annotations = PdfAnnotationReader().extract(output)
    actual = annotations[0]
    assert actual.subtype == "Highlight"
    assert len(actual.quads) == 2
    assert actual.color == (0.1, 0.2, 0.9)
    assert actual.opacity == 0.42
    assert actual.contents == "Commentaire"
    assert actual.author == "WordPdfSync"
    assert actual.quads[0].points[0].x == pytest.approx(72)
    assert actual.quads[0].points[0].y == pytest.approx(100)
    assert actual.quads[0].points[2].x == pytest.approx(72)
    assert actual.quads[0].points[2].y == pytest.approx(115)


def test_writer_supports_underline_and_strikeout_raw_subtypes():
    results = (_result("Underline"), _result("StrikeOut"))
    output = AnnotationWriter().write(build_text_pdf(["Traitement initial recommande"]), results)

    assert [annotation.subtype for annotation in PdfAnnotationReader().extract(output)] == [
        "Underline",
        "StrikeOut",
    ]
