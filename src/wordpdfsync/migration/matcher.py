"""Generate and classify text candidates for annotation migration."""

from __future__ import annotations

from dataclasses import dataclass

from wordpdfsync.domain.models import (
    AnnotationAnchor,
    AnnotationResult,
    AnnotationStatus,
    BBox,
    CandidateMatch,
    Point,
    Quad,
    TextCandidate,
)
from wordpdfsync.domain.normalization import normalize_text
from wordpdfsync.pdf.text_index import PageTextIndex
from .scoring import ConfidenceScorer, _similarity


@dataclass(frozen=True, slots=True)
class MatcherConfig:
    auto_threshold: float = 0.90
    review_threshold: float = 0.70
    minimum_margin: float = 0.10
    max_window_delta: int = 3
    minimum_similarity: float = 0.45


def _quad_for_words(words) -> tuple[Quad, ...]:
    if not words:
        return ()
    groups: list[list] = []
    for word in words:
        if not groups or word.line_number != groups[-1][-1].line_number:
            groups.append([word])
        else:
            groups[-1].append(word)
    quads = []
    for group in groups:
        bbox = BBox(
            x0=min(word.bbox.x0 for word in group),
            y0=min(word.bbox.y0 for word in group),
            x1=max(word.bbox.x1 for word in group),
            y1=max(word.bbox.y1 for word in group),
        )
        quads.append(
            Quad(
                points=(
                    Point(bbox.x0, bbox.y0),
                    Point(bbox.x1, bbox.y0),
                    Point(bbox.x1, bbox.y1),
                    Point(bbox.x0, bbox.y1),
                )
            )
        )
    return tuple(quads)


class AnnotationMatcher:
    def __init__(self, config: MatcherConfig | None = None) -> None:
        self.config = config or MatcherConfig()
        self.scorer = ConfidenceScorer()

    def _candidates(
        self,
        anchor: AnnotationAnchor,
        new_index: tuple[PageTextIndex, ...],
    ) -> list[TextCandidate]:
        anchor_words = max(1, len(anchor.normalized_text.split()))
        candidates: list[TextCandidate] = []
        for page in new_index:
            words = page.words
            for start in range(len(words)):
                min_end = start + 1
                max_end = min(len(words), start + anchor_words + self.config.max_window_delta)
                for end in range(min_end, max_end + 1):
                    window = words[start:end]
                    text = " ".join(word.text for word in window)
                    normalized = normalize_text(text)
                    similarity = _similarity(anchor.normalized_text, normalized)
                    if similarity < self.config.minimum_similarity:
                        continue
                    previous = " ".join(word.text for word in words[max(0, start - 12):start])
                    following = " ".join(word.text for word in words[end:end + 12])
                    candidates.append(
                        TextCandidate(
                            candidate_id=f"page-{page.page_number}-words-{start}-{end}",
                            page_number=page.page_number,
                            text=text,
                            normalized_text=normalized,
                            quads=_quad_for_words(window),
                            previous_context=previous,
                            next_context=following,
                        )
                    )
        return candidates

    def match(
        self,
        anchor: AnnotationAnchor,
        new_index: tuple[PageTextIndex, ...],
    ) -> tuple[CandidateMatch, ...]:
        scored = [self.scorer.score(anchor, candidate) for candidate in self._candidates(anchor, new_index)]
        scored.sort(key=lambda candidate: (-candidate.score, candidate.candidate_id))
        return tuple(scored)

    def classify(
        self,
        anchor: AnnotationAnchor,
        new_index: tuple[PageTextIndex, ...],
    ) -> AnnotationResult:
        candidates = self.match(anchor, new_index)
        if not candidates:
            return AnnotationResult(
                annotation_id=anchor.annotation_id,
                subtype=anchor.subtype,
                status=AnnotationStatus.ORPHANED,
                explanation="Aucune candidate textuelle suffisamment proche n’a été trouvée.",
            )

        best = candidates[0]
        second_score = candidates[1].score if len(candidates) > 1 else 0.0
        margin = best.score - second_score
        if best.score >= self.config.auto_threshold and margin >= self.config.minimum_margin:
            status = AnnotationStatus.MIGRATED
        elif best.score >= self.config.review_threshold:
            status = AnnotationStatus.NEEDS_REVIEW
        else:
            status = AnnotationStatus.ORPHANED
        explanation = f"{best.explanation}; marge={margin:.0%}; statut={status.value}"
        return AnnotationResult(
            annotation_id=anchor.annotation_id,
            subtype=anchor.subtype,
            status=status,
            match=best if status == AnnotationStatus.MIGRATED else None,
            candidates=candidates[:5],
            explanation=explanation,
        )
