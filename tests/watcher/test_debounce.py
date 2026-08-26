from pathlib import Path

from wordpdfsync.watcher.debounce import DebounceQueue
from wordpdfsync.watcher.models import FileChangeKind, WatchEvent


def event(name: str, kind: FileChangeKind, timestamp: float) -> WatchEvent:
    return WatchEvent(Path(name), kind, timestamp)


def test_debounce_collapses_events_for_one_path_until_quiet():
    queue = DebounceQueue(delay_seconds=2.0)
    queue.push(event("cours.docx", FileChangeKind.CREATED, 10.0))
    queue.push(event("cours.docx", FileChangeKind.MODIFIED, 11.0))

    assert queue.ready(now=12.9) == ()
    assert queue.ready(now=13.0) == (event("cours.docx", FileChangeKind.MODIFIED, 11.0),)
    assert queue.ready(now=20.0) == ()


def test_debounce_retains_independent_paths_in_sorted_order():
    queue = DebounceQueue(delay_seconds=1.0)
    queue.push(event("z.docx", FileChangeKind.MODIFIED, 4.0))
    queue.push(event("a.docx", FileChangeKind.MODIFIED, 4.0))

    assert queue.ready(now=5.0) == (
        event("a.docx", FileChangeKind.MODIFIED, 4.0),
        event("z.docx", FileChangeKind.MODIFIED, 4.0),
    )
