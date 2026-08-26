from pathlib import Path

import pytest

from wordpdfsync.storage import HistoryRepository


def test_repository_persists_settings_across_reopen(tmp_path: Path) -> None:
    database = tmp_path / "history.sqlite3"
    repository = HistoryRepository(database)
    repository.set_setting("last_project_root", str(tmp_path / "Cours"))
    repository.close()

    reopened = HistoryRepository(database)
    assert reopened.get_setting("last_project_root") == str(tmp_path / "Cours")
    assert reopened.get_setting("missing", "fallback") == "fallback"
    reopened.close()


def test_repository_validates_settings(tmp_path: Path) -> None:
    repository = HistoryRepository(tmp_path / "history.sqlite3")

    with pytest.raises(ValueError):
        repository.get_setting("")
    with pytest.raises(ValueError):
        repository.set_setting("", "value")
    with pytest.raises(ValueError):
        repository.set_setting("key", 123)  # type: ignore[arg-type]
    repository.close()
