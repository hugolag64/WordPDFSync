from fixtures.build_pdf import build_text_pdf
from wordpdfsync.domain.models import AnnotationResult, AnnotationSnapshot, AnnotationStatus, BBox, CandidateMatch, Point, Quad
from wordpdfsync.pdf.validator import PdfValidator


def test_validator_rejects_missing_migrated_annotation():
    source = AnnotationSnapshot(
        annotation_id="wps-test-1",
        subtype="Highlight",
        page_number=0,
        rect=BBox(72, 100, 200, 115),
        quads=(Quad((Point(72, 100), Point(200, 100), Point(72, 115), Point(200, 115))),),
    )
    result = AnnotationResult(
        annotation_id=source.annotation_id,
        subtype=source.subtype,
        status=AnnotationStatus.MIGRATED,
        match=CandidateMatch("page-0-words-0-2", 0, source.quads, 0.98),
        source=source,
    )

    report = PdfValidator().validate(build_text_pdf(["Traitement"]), (result,))

    assert report.valid is False
    assert report.missing_ids == ("wps-test-1",)
