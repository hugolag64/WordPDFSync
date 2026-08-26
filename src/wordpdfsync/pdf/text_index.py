"""Text extraction with a stable, top-origin coordinate convention."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import pdfplumber

from wordpdfsync.domain.models import BBox, Quad, TextSpan


@dataclass(frozen=True, slots=True)
class PageTextIndex:
    page_number: int
    width: float
    height: float
    words: tuple[TextSpan, ...]

    def text_for_quad(self, quad: Quad) -> str:
        selected = [word for word in self.words if word.bbox.overlaps(quad.bbox)]
        selected.sort(key=lambda word: (word.line_number, word.word_number, word.bbox.x0))
        return " ".join(word.text for word in selected)

    def text_for_quads(self, quads: tuple[Quad, ...]) -> str:
        selected: dict[tuple[int, int, int], TextSpan] = {}
        for quad in quads:
            for word in self.words:
                if word.bbox.overlaps(quad.bbox):
                    key = (word.block_number, word.line_number, word.word_number)
                    selected[key] = word
        values = sorted(selected.values(), key=lambda word: (
            word.line_number,
            word.word_number,
            word.bbox.y0,
            word.bbox.x0,
        ))
        return " ".join(word.text for word in values)


class PdfTextIndexer:
    """Build page-local word indexes from a PDF byte stream."""

    def index(self, pdf_bytes: bytes) -> tuple[PageTextIndex, ...]:
        pages: list[PageTextIndex] = []
        with pdfplumber.open(BytesIO(pdf_bytes)) as document:
            for page_number, page in enumerate(document.pages):
                words = []
                for fallback_word_number, word in enumerate(page.extract_words()):
                    words.append(
                        TextSpan(
                            page_number=page_number,
                            text=str(word["text"]),
                            bbox=BBox(
                                x0=float(word["x0"]),
                                y0=float(word["top"]),
                                x1=float(word["x1"]),
                                y1=float(word["bottom"]),
                            ),
                            block_number=int(word.get("block_number", 0)),
                            line_number=int(word.get("line_number", 0)),
                            word_number=int(word.get("word_number", fallback_word_number)),
                        )
                    )
                pages.append(
                    PageTextIndex(
                        page_number=page_number,
                        width=float(page.width),
                        height=float(page.height),
                        words=tuple(words),
                    )
                )
        return tuple(pages)
