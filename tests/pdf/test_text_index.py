from fixtures.build_pdf import build_text_pdf
from wordpdfsync.domain.models import BBox, Point, Quad
from wordpdfsync.pdf.text_index import PdfTextIndexer


def test_index_returns_words_with_geometry():
    index = PdfTextIndexer().index(build_text_pdf(["Traitement initial recommande"]))
    words = index[0].words

    assert [word.text for word in words] == ["Traitement", "initial", "recommande"]
    assert all(word.bbox.width > 0 for word in words)


def test_text_for_quad_returns_overlapping_words_in_reading_order():
    index = PdfTextIndexer().index(build_text_pdf(["Traitement initial recommande"]))
    word_boxes = [word.bbox for word in index[0].words]
    quad = Quad(
        points=(
            Point(word_boxes[0].x0, word_boxes[0].y0),
            Point(word_boxes[2].x1, word_boxes[0].y0),
            Point(word_boxes[2].x1, word_boxes[2].y1),
            Point(word_boxes[0].x0, word_boxes[2].y1),
        )
    )

    assert index[0].text_for_quad(quad) == "Traitement initial recommande"


def test_pdf_quad_coordinates_are_converted_to_top_origin():
    index = PdfTextIndexer().index(build_text_pdf(["Traitement initial recommande"]))
    word = index[0].words[0]
    assert word.bbox.y0 < word.bbox.y1
    assert word.bbox.y0 > 0


def test_index_assigns_distinct_line_numbers_for_multiline_text():
    index = PdfTextIndexer().index(
        build_text_pdf(["Traitement initial", "recommande en premiere intention"])
    )

    assert index[0].words[0].line_number == 0
    assert index[0].words[-1].line_number == 1
