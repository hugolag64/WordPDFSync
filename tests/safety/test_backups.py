from pathlib import Path

from fixtures.build_pdf import build_text_pdf
from wordpdfsync.safety.backups import restore_backup
from wordpdfsync.safety.hashing import sha256_file


def test_restore_backup_saves_current_version_first(tmp_path: Path):
    current = tmp_path / "course.pdf"
    backup = tmp_path / "saved.pdf"
    current.write_bytes(build_text_pdf(["current"]))
    backup.write_bytes(build_text_pdf(["saved backup"]))
    current_hash = sha256_file(current)

    result = restore_backup(backup, current, current_hash, tmp_path / "rollback-backups")

    assert result.status == "Completed"
    assert sha256_file(current) == sha256_file(backup)
    assert result.backup_path is not None
    assert Path(result.backup_path).exists()
