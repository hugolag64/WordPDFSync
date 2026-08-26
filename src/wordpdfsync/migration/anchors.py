"""Build stable text anchors from annotation geometry and an old PDF index."""

from __future__ import annotations

from wordpdfsync.domain.models import (
    AnnotationAnchor,
    AnnotationSnapshot,
)
from wordpdfsync.domain.normalization import normalize_text
from wordpdfsync.pdf.text_index import PageTextIndex


def _selected_indices(annotation: AnnotationSnapshot, page: PageTextIndex) -> list[int]:
    selected = []
    for index, word in enumerate(page.words):
        if annotation.quads:
            overlaps = any(word.bbox.overlaps(quad.bbox) for quad in annotation.quads)
        else:
            overlaps = word.bbox.overlaps(annotation.rect)
        if overlaps:
            selected.append(index)
    return selected


def build_anchor(
    annotation: AnnotationSnapshot,
    old_index: tuple[PageTextIndex, ...],
    context_words: int = 12,
) -> AnnotationAnchor:
    """Derive annotated text and neighboring context from the old PDF."""

    if annotation.page_number < 0 or annotation.page_number >= len(old_index):
        raise ValueError(f"annotation page is outside the old index: {annotation.page_number}")
    page = old_index[annotation.page_number]
    selected = _selected_indices(annotation, page)
    if selected:
        first, last = min(selected), max(selected)
        words = [page.words[index].text for index in selected]
        exact_text = " ".join(words)
        previous = page.words[max(0, first - context_words):first]
        following = page.words[last + 1:last + 1 + context_words]
        previous_context = " ".join(word.text for word in previous)
        next_context = " ".join(word.text for word in following)
    else:
        exact_text = annotation.contents
        previous_context = ""
        next_context = ""

    return AnnotationAnchor(
        annotation_id=annotation.annotation_id,
        subtype=annotation.subtype,
        page_number=annotation.page_number,
        quads=annotation.quads,
        exact_text=exact_text,
        normalized_text=normalize_text(exact_text),
        previous_context=previous_context,
        next_context=next_context,
    )
