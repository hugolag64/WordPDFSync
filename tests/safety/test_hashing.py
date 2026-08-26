from pathlib import Path

from wordpdfsync.safety.hashing import sha256_file


def test_sha256_file_returns_known_digest(tmp_path: Path):
    target = tmp_path / "sample.bin"
    target.write_bytes(b"abc")

    assert sha256_file(target) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
