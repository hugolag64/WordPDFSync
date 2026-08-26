"""Collapse repeated file events until each path is quiet."""

from __future__ import annotations

import time
from pathlib import Path

from .models import WatchEvent


class DebounceQueue:
    def __init__(self, delay_seconds: float) -> None:
        if delay_seconds < 0:
            raise ValueError("delay_seconds must be non-negative")
        self._delay_seconds = delay_seconds
        self._events: dict[Path, WatchEvent] = {}

    def push(self, event: WatchEvent) -> None:
        self._events[event.path] = event

    def ready(self, now: float | None = None) -> tuple[WatchEvent, ...]:
        current_time = time.monotonic() if now is None else now
        ready_paths = [
            path
            for path, event in self._events.items()
            if current_time - event.timestamp >= self._delay_seconds
        ]
        events = tuple(
            sorted((self._events.pop(path) for path in ready_paths), key=lambda item: item.path)
        )
        return events
