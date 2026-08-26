import importlib.util
from pathlib import Path

import pytest

from wordpdfsync.ui.qt_app import application_data_dir, main


def test_application_data_dir_uses_local_appdata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", r"C:\LocalAppData")
    assert application_data_dir() == Path(r"C:\LocalAppData\WordPdfSync")


@pytest.mark.skipif(importlib.util.find_spec("PySide6") is not None, reason="PySide6 is installed")
def test_gui_reports_missing_optional_dependency(capsys: pytest.CaptureFixture[str]) -> None:
    assert main() == 1
    assert "PySide6 est requis" in capsys.readouterr().err
