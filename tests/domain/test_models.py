import pytest

from wordpdfsync.domain.models import AnnotationStatus, Point, Quad


def test_quad_requires_exactly_four_points():
    with pytest.raises(ValueError, match="four points"):
        Quad(points=(Point(0, 0), Point(1, 0), Point(1, 1)))


def test_annotation_status_values_are_stable_for_reports():
    assert AnnotationStatus.MIGRATED.value == "Migrated"
    assert AnnotationStatus.NEEDS_REVIEW.value == "NeedsReview"
    assert AnnotationStatus.ORPHANED.value == "Orphaned"
