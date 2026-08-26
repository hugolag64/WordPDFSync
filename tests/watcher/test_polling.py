import os
from pathlib import Path

from wordpdfsync.watcher.models import FileChangeKind
from wordpdfsync.watcher.polling import PollingWatcher


def set_mtime(path: Path, value: int) -> None:
    os.utime(path, ns=(value, value))


def test_first_scan_establishes_baseline_without_events(tmp_path: Path):
    source = tmp_path / "cours.docx"
    source.write_bytes(b"one")
    watcher = PollingWatcher(tmp_path, clock=lambda: 10.0)

    assert watcher.scan() == ()


def test_polling_watcher_reports_created_modified_and_deleted_files(tmp_path: Path):
    source = tmp_path / "cours.docx"
    source.write_bytes(b"one")
    set_mtime(source, 100)
    watcher = PollingWatcher(tmp_path, clock=lambda: 10.0)
    watcher.scan()

    source.write_bytes(b"two")
    set_mtime(source, 200)
    created = tmp_path / "second.docx"
    created.write_bytes(b"new")
    set_mtime(created, 300)
    modified_and_created = watcher.scan()

    assert [(event.path.name, event.kind) for event in modified_and_created] == [
        ("cours.docx", FileChangeKind.MODIFIED),
        ("second.docx", FileChangeKind.CREATED),
    ]

    source.unlink()
    deleted = watcher.scan()

    assert [(event.path.name, event.kind) for event in deleted] == [
        ("cours.docx", FileChangeKind.DELETED)
    ]


def test_polling_watcher_ignores_word_temporary_files_and_other_extensions(tmp_path: Path):
    watcher = PollingWatcher(tmp_path, clock=lambda: 10.0)
    watcher.scan()
    (tmp_path / "~$cours.docx").write_bytes(b"temp")
    (tmp_path / "cours.tmp").write_bytes(b"temp")
    (tmp_path / "notes.pdf").write_bytes(b"pdf")

    assert watcher.scan() == ()
