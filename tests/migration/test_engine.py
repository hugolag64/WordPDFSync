import json

from fixtures.build_pdf import build_annotated_pdf, build_text_pdf
from wordpdfsync.domain.models import AnnotationStatus
from wordpdfsync.migration.engine import MigrationEngine


def _old_pdf() -> bytes:
    return build_annotated_pdf(
        ["Introduction", "Traitement initial recommande"],
        [
            {
                "subtype": "Highlight",
                "rect": (72, 690, 300, 712),
                "color": (0.1, 0.2, 0.9),
                "opacity": 0.42,
                "contents": "A retenir",
                "author": "Etudiant",
                "name": "wps-test-1",
            }
        ],
    )


def test_engine_migrates_identical_pdf_and_validates_output():
    report = MigrationEngine().migrate(
        _old_pdf(), build_text_pdf(["Introduction", "Traitement initial recommande"])
    )

    assert report.status == "Completed"
    assert report.output_pdf is not None
    assert report.results[0].status == AnnotationStatus.MIGRATED
    assert report.validation is not None and report.validation.valid is True


def test_engine_migrates_annotation_after_text_inserted_before_it():
    report = MigrationEngine().migrate(
        _old_pdf(),
        build_text_pdf(["Nouveau paragraphe", "Introduction", "Traitement initial recommande"]),
    )

    assert report.status == "Completed"
    assert report.results[0].status == AnnotationStatus.MIGRATED
    assert report.results[0].match is not None


def test_engine_reports_deleted_text_as_warning_without_silent_loss():
    report = MigrationEngine().migrate(_old_pdf(), build_text_pdf(["Introduction", "Conclusion"]))

    assert report.status == "CompletedWithWarnings"
    assert report.results[0].status == AnnotationStatus.ORPHANED
    assert report.unaccounted_annotation_ids == ()


def test_report_json_contains_scores_but_not_full_page_text():
    report = MigrationEngine().migrate(
        _old_pdf(), build_text_pdf(["Introduction", "Traitement initial recommande"])
    )
    payload = json.loads(report.to_json())

    assert payload["status"] == "Completed"
    assert payload["annotations"][0]["score"] >= 0.90
    assert "Traitement initial recommande" not in report.to_json()
