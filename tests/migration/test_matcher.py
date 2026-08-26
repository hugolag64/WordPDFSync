from wordpdfsync.domain.models import (
    AnnotationSnapshot,
    AnnotationStatus,
    BBox,
    Point,
    Quad,
    TextSpan,
)
from wordpdfsync.migration.anchors import build_anchor
from wordpdfsync.migration.matcher import AnnotationMatcher
from wordpdfsync.pdf.text_index import PageTextIndex


def _page(page_number: int, lines: list[list[str]]) -> PageTextIndex:
    words = []
    word_number = 0
    for line_number, line in enumerate(lines):
        for index, text in enumerate(line):
            words.append(
                TextSpan(
                    page_number=page_number,
                    text=text,
                    bbox=BBox(index * 60, 100 + line_number * 22, index * 60 + 50, 115 + line_number * 22),
                    line_number=line_number,
                    word_number=word_number,
                )
            )
            word_number += 1
    return PageTextIndex(page_number=page_number, width=612, height=792, words=tuple(words))


def _annotation(page_number: int = 0) -> AnnotationSnapshot:
    return AnnotationSnapshot(
        annotation_id="a1",
        subtype="Highlight",
        page_number=page_number,
        rect=BBox(60, 100, 230, 115),
        quads=(
            Quad((Point(60, 100), Point(230, 100), Point(230, 115), Point(60, 115))),
        ),
    )


def test_insertion_before_annotation_is_found_by_text():
    old = (_page(0, [["Introduction", "Traitement", "initial", "recommande"]]),)
    new = (
        _page(0, [["Nouveau", "paragraphe"], ["Introduction"]]),
        _page(1, [["Traitement", "initial", "recommande"]]),
    )
    anchor = build_anchor(_annotation(), old)
    candidates = AnnotationMatcher().match(anchor, new)

    assert candidates[0].score >= 0.90
    assert candidates[0].page_number == 1


def test_deleted_text_is_orphaned():
    old = (_page(0, [["Introduction", "Traitement", "initial", "recommande"]]),)
    new = (_page(0, [["Introduction", "Conclusion"]]),)
    anchor = build_anchor(_annotation(), old)

    result = AnnotationMatcher().classify(anchor, new)

    assert result.status == AnnotationStatus.ORPHANED


def test_duplicate_with_equal_context_requires_review():
    old = (_page(0, [["Avant", "Traitement", "initial", "Apres"]]),)
    new = (_page(0, [["Avant", "Traitement", "initial", "Apres", "Avant", "Traitement", "initial", "Apres"]]),)
    anchor = build_anchor(_annotation(), old, context_words=1)

    result = AnnotationMatcher().classify(anchor, new)

    assert result.status == AnnotationStatus.NEEDS_REVIEW
    assert len(result.candidates) >= 2
