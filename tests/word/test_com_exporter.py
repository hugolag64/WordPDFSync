from pathlib import Path

import pytest

from tests.fixtures.build_pdf import build_text_pdf
from wordpdfsync.word.com_exporter import ComWordExporter
from wordpdfsync.word.errors import WordExportError, WordExportFailure


class FakeDocument:
    def __init__(self, output: Path, calls: list[object], payload: bytes | None = None):
        self.output = output
        self.calls = calls
        self.payload = payload if payload is not None else build_text_pdf(["Word export"])

    def ExportAsFixedFormat(self, **kwargs):
        self.calls.append(("export", kwargs))
        self.output.write_bytes(self.payload)

    def Close(self, **kwargs):
        self.calls.append(("close-document", kwargs))


class FakeDocuments:
    def __init__(self, document: FakeDocument):
        self.document = document

    def Open(self, **kwargs):
        self.document.calls.append(("open", kwargs))
        return self.document


class FakeApplication:
    def __init__(self, document: FakeDocument, calls: list[object]):
        self.Documents = FakeDocuments(document)
        self.calls = calls

    def Quit(self, **kwargs):
        self.calls.append(("quit", kwargs))


class FakeRuntime:
    def __init__(self, application: FakeApplication | None):
        self.application = application
        self.calls: list[str] = []

    def initialize(self):
        self.calls.append("initialize")

    def create_application(self):
        self.calls.append("create-application")
        return self.application

    def uninitialize(self):
        self.calls.append("uninitialize")


def test_export_configures_word_read_only_and_closes_everything(tmp_path: Path):
    source = tmp_path / "source.docx"
    source.write_bytes(b"docx")
    output = tmp_path / "export.pdf"
    calls: list[object] = []
    document = FakeDocument(output, calls)
    application = FakeApplication(document, calls)
    runtime = FakeRuntime(application)

    result = ComWordExporter(
        runtime, stability_samples=2, stability_interval_seconds=0
    ).export(source, output)

    assert result.output_size > 0
    assert application.Visible is False
    assert application.DisplayAlerts == 0
    assert application.ScreenUpdating is False
    assert application.AutomationSecurity == 3
    assert calls[-2][0] == "close-document"
    assert calls[-1][0] == "quit"
    open_call = next(call for call in calls if call[0] == "open")
    assert open_call[1]["ReadOnly"] is True
    assert open_call[1]["AddToRecentFiles"] is False
    assert runtime.calls == ["initialize", "create-application", "uninitialize"]


def test_missing_word_is_mapped_to_word_unavailable(tmp_path: Path):
    source = tmp_path / "source.docx"
    source.write_bytes(b"docx")
    output = tmp_path / "export.pdf"

    class UnavailableRuntime(FakeRuntime):
        def initialize(self):
            raise ImportError("win32com is not installed")

    with pytest.raises(WordExportError) as raised:
        ComWordExporter(UnavailableRuntime(None)).export(source, output)

    assert raised.value.failure is WordExportFailure.WORD_UNAVAILABLE


def test_invalid_export_is_mapped_to_output_invalid(tmp_path: Path):
    source = tmp_path / "source.docx"
    source.write_bytes(b"docx")
    output = tmp_path / "export.pdf"
    calls: list[object] = []
    runtime = FakeRuntime(
        FakeApplication(FakeDocument(output, calls, payload=b"not a PDF"), calls)
    )

    with pytest.raises(WordExportError) as raised:
        ComWordExporter(runtime, stability_samples=2, stability_interval_seconds=0).export(
            source, output
        )

    assert raised.value.failure is WordExportFailure.OUTPUT_INVALID
    assert calls[-2][0] == "close-document"
    assert calls[-1][0] == "quit"


def test_existing_output_is_rejected_without_starting_word(tmp_path: Path):
    source = tmp_path / "source.docx"
    source.write_bytes(b"docx")
    output = tmp_path / "export.pdf"
    output.write_bytes(b"existing")
    runtime = FakeRuntime(None)

    with pytest.raises(WordExportError) as raised:
        ComWordExporter(runtime).export(source, output)

    assert raised.value.failure is WordExportFailure.OUTPUT_EXISTS
    assert runtime.calls == []
