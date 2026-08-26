from pathlib import Path

from wordpdfsync.domain.models import AnnotationResult, AnnotationStatus
from wordpdfsync.migration.html_report import render_html, write_html
from wordpdfsync.migration.report import MigrationReport


def test_html_report_contains_summary_and_escapes_explanations() -> None:
    report = MigrationReport(
        status="CompletedWithWarnings",
        results=(
            AnnotationResult(
                annotation_id="a-1",
                subtype="Highlight",
                status=AnnotationStatus.NEEDS_REVIEW,
                explanation="Candidat <à vérifier> & conserver l’original",
            ),
        ),
        output_pdf=b"unused",
        duration_ms=12,
    )

    html = render_html(report)

    assert "CompletedWithWarnings" in html
    assert ">1</strong> annotation" in html
    assert "NeedsReview" in html
    assert "&lt;à vérifier&gt; &amp; conserver" in html
    assert "unused" not in html


def test_html_report_can_be_written_with_utf8(tmp_path: Path) -> None:
    report = MigrationReport("Completed", (), None, 4)
    destination = write_html(tmp_path / "report.html", report)

    assert destination.exists()
    assert "WordPdfSync" in destination.read_text(encoding="utf-8")
