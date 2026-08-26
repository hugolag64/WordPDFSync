from fixtures.build_pdf import build_annotated_pdf
from wordpdfsync.pdf.annotation_reader import PdfAnnotationReader


def test_reader_preserves_quadpoints_color_opacity_and_contents():
    pdf = build_annotated_pdf(
        ["Traitement initial recommande"],
        [
            {
                "subtype": "Highlight",
                "rect": (72, 690, 245, 708),
                "color": (0.1, 0.2, 0.9),
                "opacity": 0.42,
                "contents": "Commentaire",
                "author": "WordPdfSync",
                "name": "wps-test-1",
            }
        ],
    )

    annotations = PdfAnnotationReader().extract(pdf)

    assert len(annotations) == 1
    highlight = annotations[0]
    assert highlight.subtype == "Highlight"
    assert len(highlight.quads) == 1
    assert highlight.color == (0.1, 0.2, 0.9)
    assert highlight.opacity == 0.42
    assert highlight.contents == "Commentaire"
    assert highlight.author == "WordPdfSync"
    assert highlight.annotation_id == "wps-test-1"


def test_reader_handles_simple_text_note_without_quadpoints():
    pdf = build_annotated_pdf(
        ["Traitement initial recommande"],
        [{"subtype": "Text", "rect": (300, 650, 340, 690), "contents": "Note"}],
    )

    annotation = PdfAnnotationReader().extract(pdf)[0]

    assert annotation.subtype == "Text"
    assert annotation.quads == ()
    assert annotation.contents == "Note"
