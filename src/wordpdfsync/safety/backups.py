"""Rollback through the same transaction guarantees as forward updates."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import shutil

from .hashing import sha256_file
from .transactions import TransactionResult, atomic_replace_pdf


def restore_backup(
    backup: Path,
    current: Path,
    expected_current_hash: str,
    backup_dir: Path,
) -> TransactionResult:
    if not backup.exists():
        return TransactionResult("Failed", str(current), str(backup), error="backup does not exist")
    candidate_dir = backup_dir
    candidate_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    candidate = candidate_dir / f".rollback-candidate-{stamp}.pdf"
    shutil.copy2(backup, candidate)
    try:
        return atomic_replace_pdf(current, candidate, expected_current_hash, backup_dir)
    finally:
        if candidate.exists():
            candidate.unlink()
