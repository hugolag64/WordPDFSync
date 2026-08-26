"""Debounced bridge from polling events to synchronization row triggers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

from .debounce import DebounceQueue
from .models import FileChangeKind, WatchEvent


class WatcherProtocol(Protocol):
    def scan(self) -> tuple[WatchEvent, ...]:
        ...


@dataclass(frozen=True, slots=True)
class AutoSyncTrigger:
    word_path: Path
    row_index: int


class AutoSyncCoordinator:
    """Turn stable modified Word paths into UI/controller row triggers."""

    def __init__(
        self,
        watcher: WatcherProtocol,
        row_index_for_path: Callable[[Path], int | None],
        debounce_seconds: float = 2.0,
    ) -> None:
        self.watcher = watcher
        self.row_index_for_path = row_index_for_path
        self.queue = DebounceQueue(debounce_seconds)

    def poll(self, now: float | None = None) -> tuple[AutoSyncTrigger, ...]:
        for event in self.watcher.scan():
            if event.kind is FileChangeKind.MODIFIED:
                self.queue.push(event)
        triggers: list[AutoSyncTrigger] = []
        for event in self.queue.ready(now):
            row_index = self.row_index_for_path(event.path)
            if row_index is not None:
                triggers.append(AutoSyncTrigger(event.path, row_index))
        return tuple(triggers)
