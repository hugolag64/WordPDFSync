from pathlib import Path

from fixtures.build_pdf import build_text_pdf
from wordpdfsync.safety.hashing import sha256_file
from wordpdfsync.safety.transactions import atomic_replace_pdf


def _write(path: Path, content: bytes) -> Path:
    path.write_bytes(content)
    return path


def test_replace_refuses_external_change(tmp_path: Path):
    current = _write(tmp_path / "course.pdf", build_text_pdf(["old"]))
    candidate = _write(tmp_path / "course.new.pdf", build_text_pdf(["new"]))
    expected = sha256_file(current)
    current.write_bytes(b"changed-externally")

    result = atomic_replace_pdf(current, candidate, expected, tmp_path / "backups")

    assert result.status == "Conflict"
    assert current.read_bytes() == b"changed-externally"
    assert candidate.exists()


def test_replace_creates_verified_backup(tmp_path: Path):
    current = _write(tmp_path / "course.pdf", build_text_pdf(["old"]))
    candidate = _write(tmp_path / "course.new.pdf", build_text_pdf(["new"]))
    candidate_hash = sha256_file(candidate)

    result = atomic_replace_pdf(current, candidate, sha256_file(current), tmp_path / "backups")

    assert result.status == "Completed"
    assert sha256_file(current) == candidate_hash
    assert not candidate.exists()
    assert result.backup_path is not None
    assert Path(result.backup_path).exists()
    assert sha256_file(Path(result.backup_path)) == result.backup_hash


def test_replace_keeps_current_when_candidate_is_not_a_pdf(tmp_path: Path):
    current = _write(tmp_path / "course.pdf", build_text_pdf(["old"]))
    candidate = _write(tmp_path / "course.new.pdf", b"not a PDF")
    old_bytes = current.read_bytes()

    result = atomic_replace_pdf(current, candidate, sha256_file(current), tmp_path / "backups")

    assert result.status == "Failed"
    assert current.read_bytes() == old_bytes
    assert candidate.read_bytes() == b"not a PDF"
