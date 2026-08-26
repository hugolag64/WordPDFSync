"""Deterministic local file-watching components."""

from .filters import is_ignored_word_file
from .debounce import DebounceQueue
from .polling import PollingWatcher
from .models import FileChangeKind, FileState, WatchEvent
from .automation import AutoSyncCoordinator, AutoSyncTrigger

__all__ = [
    "FileChangeKind",
    "FileState",
    "DebounceQueue",
    "PollingWatcher",
    "WatchEvent",
    "AutoSyncCoordinator",
    "AutoSyncTrigger",
    "is_ignored_word_file",
]
