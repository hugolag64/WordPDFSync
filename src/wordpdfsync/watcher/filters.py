"""Filters for files that must not trigger Word synchronization."""

from __future__ import annotations

from pathlib import Path


_IGNORED_EXTENSIONS = {".tmp", ".asd", ".wbk", ".bak"}


def is_ignored_word_file(path: Path) -> bool:
    name = path.name.casefold()
    return name.startswith("~$") or path.suffix.casefold() in _IGNORED_EXTENSIONS
