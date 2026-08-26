from wordpdfsync.domain.models import AnnotationSnapshot, BBox, Point, Quad, TextSpan
from wordpdfsync.migration.anchors import build_anchor
from wordpdfsync.pdf.text_index import PageTextIndex


def _index(words: list[str]) -> PageTextIndex:
    spans = tuple(
        TextSpan(
            page_number=0,
            text=text,
            bbox=BBox(index * 60, 100, index * 60 + 50, 115),
            word_number=index,
        )
        for index, text in enumerate(words)
    )
    return PageTextIndex(page_number=0, width=612, height=792, words=spans)


def test_anchor_contains_text_and_context_window():
    page = _index(["Contexte", "avant", "Traitement", "initial", "recommande", "Contexte", "apres"])
    annotation = AnnotationSnapshot(
        annotation_id="a1",
        subtype="Highlight",
        page_number=0,
        rect=BBox(60, 100, 230, 115),
        quads=(
            Quad(
                (
                    Point(60, 100), Point(230, 100),
                    Point(60, 115), Point(230, 115),
                )
            ),
        ),
    )

    anchor = build_anchor(annotation, (page,), context_words=2)

    assert anchor.exact_text == "avant Traitement initial"
    assert anchor.normalized_text == "avant traitement initial"
    assert anchor.previous_context == "Contexte"
    assert anchor.next_context == "recommande Contexte"
