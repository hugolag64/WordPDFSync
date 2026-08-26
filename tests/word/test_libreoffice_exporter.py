from pathlib import Path
import subprocess

import pytest

from tests.fixtures.build_pdf import build_text_pdf
from wordpdfsync.word import FallbackWordExporter, LibreOfficeExporter
from wordpdfsync.word.contracts import WordExportResult
from wordpdfsync.word.errors import WordExportError, WordExportFailure


def test_libreoffice_export_uses_headless_pdf_filter_and_exact_output(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    source.write_bytes(b"docx")
    output = tmp_path / "custom-name.pdf"

    def runner(command, **kwargs):
        workspace = Path(command[command.index("--outdir") + 1])
        (workspace / "document.pdf").write_bytes(build_text_pdf(["LibreOffice"]))
        assert workspace.parent == tmp_path / "controlled-temp"
        macro_config = workspace / "profile" / "registrymodifications.xcu"
        assert "MacroSecurityLevel" in macro_config.read_text(encoding="utf-8")
        assert "DisableMacrosExecution" in macro_config.read_text(encoding="utf-8")
        assert command[1:2] == ("--headless",)
        assert "pdf:writer_pdf_Export" in command
        assert kwargs["check"] is False
        return subprocess.CompletedProcess(command, 0, "", "")

    result = LibreOfficeExporter(
        binary=tmp_path / "soffice.exe",
        runner=runner,
        stability_samples=2,
        stability_interval_seconds=0,
        temp_root=tmp_path / "controlled-temp",
    )
    result.binary.touch()

    exported = result.export(source, output)

    assert exported.output_pdf == output
    assert exported.engine == "libreoffice"
    assert output.is_file()
    assert exported.output_size > 0


def test_libreoffice_missing_binary_is_explicit(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    source.write_bytes(b"docx")

    with pytest.raises(WordExportError) as raised:
        LibreOfficeExporter(
            binary=tmp_path / "missing-soffice.exe",
            stability_samples=2,
            stability_interval_seconds=0,
        ).export(source, tmp_path / "output.pdf")

    assert raised.value.failure is WordExportFailure.WORD_UNAVAILABLE


def test_fallback_keeps_word_as_primary_engine(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    output = tmp_path / "output.pdf"
    source.write_bytes(b"docx")
    calls: list[str] = []

    class Primary:
        def export(self, source_docx, output_pdf):
            calls.append("word")
            raise WordExportError(WordExportFailure.WORD_UNAVAILABLE, "Word absent")

    class Fallback:
        def export(self, source_docx, output_pdf):
            calls.append("libreoffice")
            Path(output_pdf).write_bytes(b"pdf")
            return WordExportResult(source_docx, output_pdf, 4, 8, 1)

    FallbackWordExporter(Primary(), Fallback()).export(source, output)

    assert calls == ["word", "libreoffice"]


def test_fallback_removes_partial_primary_output_before_retry(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    output = tmp_path / "output.pdf"
    source.write_bytes(b"docx")

    class Primary:
        def export(self, source_docx, output_pdf):
            Path(output_pdf).write_bytes(b"partial")
            raise WordExportError(WordExportFailure.WORD_UNAVAILABLE, "Word absent")

    class Fallback:
        def export(self, source_docx, output_pdf):
            assert not Path(output_pdf).exists()
            Path(output_pdf).write_bytes(b"pdf")
            return WordExportResult(source_docx, output_pdf, 4, 8, 1, "libreoffice")

    result = FallbackWordExporter(Primary(), Fallback()).export(source, output)

    assert result.engine == "libreoffice"
