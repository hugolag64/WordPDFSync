import pytest

from fixtures.build_pdf import build_annotated_pdf, build_text_pdf
from wordpdfsync.migration.engine import MigrationEngine


def _annotated(lines: list[str], subtype: str = "Highlight") -> bytes:
    return build_annotated_pdf(
        lines,
        [{"subtype": subtype, "rect": (72, 690, 300, 712), "name": f"{subtype}-1"}],
    )


@pytest.mark.parametrize("case", ["identical", "append-end", "insert-start", "deleted-text", "unsupported-ink"])
def test_regression_case_has_no_silent_annotation_loss(case):
    old = _annotated(["Introduction", "Traitement initial recommande"])
    if case == "identical":
        new = build_text_pdf(["Introduction", "Traitement initial recommande"])
    elif case == "append-end":
        new = build_text_pdf(["Introduction", "Traitement initial recommande", "Conclusion"])
    elif case == "insert-start":
        new = build_text_pdf(["Nouveau paragraphe", "Introduction", "Traitement initial recommande"])
    elif case == "deleted-text":
        new = build_text_pdf(["Introduction", "Conclusion"])
    else:
        old = _annotated(["Introduction", "Traitement initial recommande"], subtype="Ink")
        new = build_text_pdf(["Introduction", "Traitement initial recommande"])

    report = MigrationEngine().migrate(old, new)

    assert report.unaccounted_annotation_ids == ()
    assert report.status in {"Completed", "CompletedWithWarnings"}
