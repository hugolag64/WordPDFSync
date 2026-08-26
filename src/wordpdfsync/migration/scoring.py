"""Explainable candidate scoring for annotation anchors."""

from __future__ import annotations

from difflib import SequenceMatcher

from wordpdfsync.domain.models import AnnotationAnchor, CandidateMatch, TextCandidate
from wordpdfsync.domain.normalization import normalize_text


def _similarity(left: str, right: str) -> float:
    left_normalized = normalize_text(left)
    right_normalized = normalize_text(right)
    if not left_normalized or not right_normalized:
        return 0.0
    if left_normalized == right_normalized:
        return 1.0
    return SequenceMatcher(None, left_normalized, right_normalized).ratio()


class ConfidenceScorer:
    """Score a candidate while retaining component values for the UI report."""

    def score(self, anchor: AnnotationAnchor, candidate: TextCandidate) -> CandidateMatch:
        exact = _similarity(anchor.normalized_text, candidate.normalized_text)
        previous = _similarity(anchor.previous_context, candidate.previous_context)
        following = _similarity(anchor.next_context, candidate.next_context)
        heading = (
            1.0
            if anchor.heading and normalize_text(anchor.heading) == normalize_text(candidate.heading)
            else 0.0
        )
        position = 1.0 if anchor.page_number == candidate.page_number else 0.0

        if exact == 1.0:
            score = min(1.0, 0.90 + previous * 0.05 + following * 0.04 + heading * 0.01)
        else:
            score = min(1.0, exact * 0.60 + previous * 0.17 + following * 0.17 + heading * 0.04)

        details = {
            "exact_text": exact,
            "previous_context": previous,
            "next_context": following,
            "heading": heading,
            "position_secondary": position,
        }
        explanation = (
            f"texte={exact:.0%}, contexte précédent={previous:.0%}, "
            f"contexte suivant={following:.0%}, heading={heading:.0%}, "
            f"position secondaire={position:.0%}"
        )
        return CandidateMatch(
            candidate_id=candidate.candidate_id,
            page_number=candidate.page_number,
            quads=candidate.quads,
            score=score,
            score_details=details,
            explanation=explanation,
        )
