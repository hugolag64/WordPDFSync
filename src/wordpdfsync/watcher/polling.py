"""Portable polling watcher for Word source files."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from .filters import is_ignored_word_file
from .models import FileChangeKind, FileState, WatchEvent


class PollingWatcher:
    def __init__(
        self,
        root: Path,
        extension: str = ".docx",
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._root = root
        self._extension = extension.casefold()
        self._clock = clock or time.monotonic
        self._known: dict[Path, FileState] = {}
        self._initialized = False

    def scan(self) -> tuple[WatchEvent, ...]:
        current = self._read_current_state()
        if not self._initialized:
            self._known = current
            self._initialized = True
            return ()

        timestamp = self._clock()
        events: list[WatchEvent] = []
        for path in sorted(current):
            previous = self._known.get(path)
            if previous is None:
                kind = FileChangeKind.CREATED
            elif previous != current[path]:
                kind = FileChangeKind.MODIFIED
            else:
                continue
            events.append(WatchEvent(path, kind, timestamp))

        for path in sorted(set(self._known) - set(current)):
            events.append(WatchEvent(path, FileChangeKind.DELETED, timestamp))

        self._known = current
        return tuple(sorted(events, key=lambda event: event.path))

    def _read_current_state(self) -> dict[Path, FileState]:
        if not self._root.is_dir():
            return {}
        current: dict[Path, FileState] = {}
        for path in self._root.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.casefold() != self._extension:
                continue
            if is_ignored_word_file(path):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            current[path] = FileState(path, stat.st_size, stat.st_mtime_ns)
        return current
