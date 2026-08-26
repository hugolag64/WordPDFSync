from pathlib import Path
from types import SimpleNamespace

import pytest

from wordpdfsync.word.errors import WordExportError, WordExportFailure
from wordpdfsync.word.stability import wait_for_stable_file


def stat_result(size: int, mtime_ns: int):
    return SimpleNamespace(st_size=size, st_mtime_ns=mtime_ns)


def test_wait_for_stable_file_accepts_equal_samples(tmp_path: Path):
    source = tmp_path / "source.docx"
    source.write_bytes(b"word")
    observations = iter(
        [stat_result(4, 10), stat_result(4, 10), stat_result(4, 10)]
    )

    snapshot = wait_for_stable_file(
        source,
        samples=3,
        stat_fn=lambda: next(observations),
        sleep_fn=lambda _: None,
    )

    assert snapshot.size == 4
    assert snapshot.mtime_ns == 10


def test_wait_for_stable_file_reports_changing_source(tmp_path: Path):
    source = tmp_path / "source.docx"
    source.write_bytes(b"word")
    observations = iter(
        [stat_result(4, 10), stat_result(5, 11), stat_result(6, 12)]
    )

    with pytest.raises(WordExportError) as raised:
        wait_for_stable_file(
            source,
            samples=3,
            stat_fn=lambda: next(observations),
            sleep_fn=lambda _: None,
        )

    assert raised.value.failure is WordExportFailure.SOURCE_NOT_STABLE
