from pathlib import Path

from wordpdfsync.ui.startup import build_startup_command


def test_startup_command_quotes_python_module() -> None:
    command = build_startup_command(Path(r"C:\Program Files\WordPdfSync\python.exe"), python=True)
    assert command == '"C:\\Program Files\\WordPdfSync\\python.exe" -m wordpdfsync.ui.qt_app'


def test_startup_command_quotes_packaged_executable() -> None:
    command = build_startup_command(Path(r"C:\Program Files\WordPdfSync\WordPdfSync.exe"), python=False)
    assert command == '"C:\\Program Files\\WordPdfSync\\WordPdfSync.exe"'
