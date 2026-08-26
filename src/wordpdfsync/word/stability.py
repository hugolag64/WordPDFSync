"""Checks that a Word source file is no longer being written."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .errors import WordExportError, WordExportFailure


@dataclass(frozen=True, slots=True)
class FileSnapshot:
    size: int
    mtime_ns: int


def wait_for_stable_file(
    path: Path,
    samples: int = 3,
    interval_seconds: float = 0.5,
    stat_fn: Callable[[], os.stat_result] | None = None,
    sleep_fn: Callable[[float], None] | None = None,
) -> FileSnapshot:
    if samples < 2:
        raise ValueError("samples must be at least 2")
    if not path.is_file():
        raise WordExportError(
            WordExportFailure.SOURCE_NOT_FOUND,
            "Le document Word source est introuvable.",
        )

    read_stat = stat_fn or path.stat
    sleep = sleep_fn or time.sleep
    first: FileSnapshot | None = None
    stable = True

    for index in range(samples):
        try:
            current_stat = read_stat()
        except OSError as error:
            raise WordExportError(
                WordExportFailure.SOURCE_NOT_FOUND,
                "Le document Word source n’est plus accessible.",
                error,
            ) from error
        current = FileSnapshot(current_stat.st_size, current_stat.st_mtime_ns)
        if first is None:
            first = current
        elif current != first:
            stable = False
        if index < samples - 1:
            sleep(interval_seconds)

    if not stable or first is None:
        raise WordExportError(
            WordExportFailure.SOURCE_NOT_STABLE,
            "Le document Word est encore en cours de modification.",
        )
    return first
