"""Hash-checked, backup-first replacement of PDF files."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import os
import shutil
import threading

from pypdf import PdfReader

from .hashing import sha256_file


@dataclass(frozen=True, slots=True)
class TransactionResult:
    status: str
    current_path: str
    candidate_path: str
    backup_path: str | None = None
    old_hash: str | None = None
    new_hash: str | None = None
    backup_hash: str | None = None
    error: str | None = None


_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(path: Path) -> threading.Lock:
    key = str(path.resolve()).casefold()
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


def _valid_pdf(path: Path) -> None:
    reader = PdfReader(str(path), strict=False)
    if len(reader.pages) == 0:
        raise ValueError("PDF has no pages")


def _verified_backup(current: Path, backup_dir: Path, old_hash: str) -> tuple[Path, str]:
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = backup_dir / f"{current.stem}-{stamp}-{old_hash[:12]}.pdf"
    shutil.copy2(current, backup)
    backup_hash = sha256_file(backup)
    if backup_hash != old_hash:
        raise IOError("backup hash differs from current PDF hash")
    return backup, backup_hash


def atomic_replace_pdf(
    current: Path,
    candidate: Path,
    expected_current_hash: str,
    backup_dir: Path,
) -> TransactionResult:
    """Replace current with candidate only after validation and verified backup."""

    current = current.resolve()
    candidate = candidate.resolve()
    if current == candidate:
        return TransactionResult("Failed", str(current), str(candidate), error="current and candidate are identical")
    lock = _lock_for(current)
    with lock:
        try:
            old_hash = sha256_file(current)
        except OSError as error:
            return TransactionResult("Failed", str(current), str(candidate), error=str(error))
        if old_hash != expected_current_hash:
            return TransactionResult(
                "Conflict", str(current), str(candidate), old_hash=old_hash,
                error="current PDF changed since snapshot",
            )
        try:
            _valid_pdf(candidate)
            if sha256_file(current) != expected_current_hash:
                return TransactionResult(
                    "Conflict", str(current), str(candidate), old_hash=old_hash,
                    error="current PDF changed during validation",
                )
            backup, backup_hash = _verified_backup(current, backup_dir, old_hash)
            os.replace(candidate, current)
            _valid_pdf(current)
            new_hash = sha256_file(current)
            return TransactionResult(
                "Completed", str(current), str(candidate), str(backup),
                old_hash, new_hash, backup_hash,
            )
        except Exception as error:
            backup_path = locals().get("backup")
            if backup_path is not None and Path(backup_path).exists():
                try:
                    shutil.copy2(backup_path, current)
                except OSError:
                    pass
            return TransactionResult(
                "Failed", str(current), str(candidate),
                str(backup_path) if backup_path is not None else None,
                old_hash=old_hash,
                error=f"replacement failed: {error}",
            )
