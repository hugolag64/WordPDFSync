"""Lazy and injectable pywin32 runtime boundary."""

from __future__ import annotations

import importlib
from typing import Callable, Protocol


class ComRuntime(Protocol):
    def initialize(self) -> None:
        """Initialize COM on the current thread."""

    def create_application(self) -> object:
        """Create an isolated Word application instance."""

    def uninitialize(self) -> None:
        """Release COM for the current thread."""


class PyWin32ComRuntime:
    def __init__(self, module_loader: Callable[[str], object] = importlib.import_module) -> None:
        self._module_loader = module_loader
        self._pythoncom: object | None = None

    def initialize(self) -> None:
        pythoncom = self._module_loader("pythoncom")
        pythoncom.CoInitialize()
        self._pythoncom = pythoncom

    def create_application(self) -> object:
        client = self._module_loader("win32com.client")
        return client.DispatchEx("Word.Application")

    def uninitialize(self) -> None:
        if self._pythoncom is None:
            return
        self._pythoncom.CoUninitialize()
        self._pythoncom = None
