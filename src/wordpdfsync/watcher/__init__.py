"""Deterministic local file-watching components."""

from .filters import is_ignored_word_file
from .debounce import DebounceQueue
from .polling import PollingWatcher
from .models import FileChangeKind, FileState, WatchEvent

__all__ = [
    "FileChangeKind",
    "FileState",
    "DebounceQueue",
    "PollingWatcher",
    "WatchEvent",
    "is_ignored_word_file",
]
