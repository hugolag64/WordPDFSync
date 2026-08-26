from pathlib import Path

from wordpdfsync.word.contracts import WordExportResult
from wordpdfsync.word.errors import WordExportError, WordExportFailure


def test_export_failure_has_stable_code_and_safe_message():
    error = WordExportError(
        WordExportFailure.WORD_UNAVAILABLE,
        "Microsoft Word est indisponible.",
    )

    assert error.failure is WordExportFailure.WORD_UNAVAILABLE
    assert "page complète" not in str(error)
    assert "WORD_UNAVAILABLE" in str(error)


def test_export_result_is_immutable_and_keeps_paths():
    result = WordExportResult(Path("source.docx"), Path("output.pdf"), 12, 34, 56)

    assert result.output_pdf == Path("output.pdf")
    assert result.output_size == 34

    try:
        result.output_size = 99
    except AttributeError:
        pass
    else:
        raise AssertionError("WordExportResult must be frozen")
