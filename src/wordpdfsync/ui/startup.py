"""Opt-in Windows startup registration for the desktop application."""

from __future__ import annotations

from pathlib import Path
import sys


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "WordPdfSync"


def build_startup_command(executable: Path, *, python: bool) -> str:
    quoted = f'"{Path(executable).resolve()}"'
    return f"{quoted} -m wordpdfsync.ui.qt_app" if python else quoted


def default_startup_command() -> str:
    executable = Path(sys.executable)
    python = executable.name.casefold() in {"python.exe", "pythonw.exe"}
    return build_startup_command(executable, python=python)


def startup_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, RUN_VALUE)
    except FileNotFoundError:
        return False
    return True


def set_startup_enabled(enabled: bool, command: str | None = None) -> None:
    if sys.platform != "win32":
        raise RuntimeError("Windows startup is only available on Windows")
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, command or default_startup_command())
        else:
            try:
                winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass
