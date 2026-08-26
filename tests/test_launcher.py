from pathlib import Path


def test_windows_launcher_bootstraps_and_starts_from_repo_root() -> None:
    launcher = Path(__file__).parents[1] / "WordPdfSync.bat"
    content = launcher.read_text(encoding="utf-8")

    assert 'cd /d "%~dp0"' in content
    assert 'scripts\\setup.ps1' in content
    assert 'scripts\\run.ps1' in content
    assert 'import PySide6' in content
    assert "if errorlevel 1" in content
