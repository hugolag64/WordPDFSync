from pathlib import Path

import pytest

from wordpdfsync.watcher.filters import is_ignored_word_file
from wordpdfsync.watcher.models import FileChangeKind, FileState, WatchEvent


def test_file_change_kind_and_watch_event_are_stable_and_frozen():
    event = WatchEvent(Path("cours.docx"), FileChangeKind.MODIFIED, 12.5)

    assert FileChangeKind.CREATED.value == "Created"
    assert event.path == Path("cours.docx")
    with pytest.raises(AttributeError):
        event.timestamp = 20.0


def test_word_temporary_files_are_ignored_case_insensitively():
    assert is_ignored_word_file(Path("~$Cours.docx"))
    assert is_ignored_word_file(Path("cours.TMP"))
    assert is_ignored_word_file(Path("cours.asd"))
    assert not is_ignored_word_file(Path("cours.docx"))
    assert not is_ignored_word_file(Path("notes.pdf"))


def test_file_state_keeps_metadata():
    state = FileState(Path("cours.docx"), size=10, mtime_ns=42)

    assert state.path == Path("cours.docx")
    assert state.size == 10
    assert state.mtime_ns == 42
