from pathlib import Path

from wordpdfsync.watcher.automation import AutoSyncCoordinator, AutoSyncTrigger
from wordpdfsync.watcher.polling import PollingWatcher


def test_automation_coordinator_debounces_word_changes(tmp_path: Path) -> None:
    word = tmp_path / "Cours.docx"
    word.write_bytes(b"one")
    clock = [0.0]
    watcher = PollingWatcher(tmp_path, clock=lambda: clock[0])
    coordinator = AutoSyncCoordinator(watcher, lambda path: 4, debounce_seconds=2)

    assert coordinator.poll(now=0.0) == ()
    word.write_bytes(b"two changed")
    clock[0] = 1.0
    assert coordinator.poll(now=1.0) == ()
    clock[0] = 2.9
    assert coordinator.poll(now=2.9) == ()
    clock[0] = 3.1
    assert coordinator.poll(now=3.1) == (AutoSyncTrigger(word.resolve(), 4),)


def test_automation_coordinator_ignores_deleted_and_unknown_rows(tmp_path: Path) -> None:
    word = tmp_path / "Cours.docx"
    word.write_bytes(b"one")
    clock = [0.0]
    watcher = PollingWatcher(tmp_path, clock=lambda: clock[0])
    coordinator = AutoSyncCoordinator(watcher, lambda path: None, debounce_seconds=0)
    coordinator.poll(now=0.0)

    word.unlink()
    clock[0] = 1.0
    assert coordinator.poll(now=1.0) == ()
