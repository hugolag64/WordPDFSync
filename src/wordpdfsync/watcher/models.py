"""Immutable watcher value objects."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class FileChangeKind(str, Enum):
    CREATED = "Created"
    MODIFIED = "Modified"
    DELETED = "Deleted"


@dataclass(frozen=True, slots=True)
class FileState:
    path: Path
    size: int
    mtime_ns: int


@dataclass(frozen=True, slots=True)
class WatchEvent:
    path: Path
    kind: FileChangeKind
    timestamp: float
