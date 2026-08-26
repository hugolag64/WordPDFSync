from pathlib import Path

import pytest

from wordpdfsync.storage import AnnotationRecord, RunHashes
from wordpdfsync.storage.repository import HistoryRepository


def test_transaction_rolls_back_annotation_and_mapping_together(tmp_path: Path) -> None:
    repository = HistoryRepository(tmp_path / "history.sqlite3")
    project = repository.create_project("Project", tmp_path / "project")
    document = repository.upsert_document(project.project_id, tmp_path / "source.docx", None)
    pair = repository.upsert_pair(project.project_id, document.document_id)
    run = repository.start_run(
        pair.pair_id,
        RunHashes("a" * 64, "b" * 64, "c" * 64, "d" * 64),
    )

    with pytest.raises(RuntimeError, match="simulated failure"):
        with repository._transaction() as connection:
            connection.execute(
                """
                INSERT INTO annotations(run_id, annotation_id, subtype, status, explanation)
                VALUES (?, ?, ?, ?, ?)
                """,
                (run.run_id, "annotation-1", "comment", "mapped", "temporary"),
            )
            connection.execute(
                """
                INSERT INTO annotation_mappings(
                    mapping_id, run_id, annotation_id, candidates_json, details_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                ("mapping-1", run.run_id, "annotation-1", "[]", "{}"),
            )
            raise RuntimeError("simulated failure")

    assert repository.connection.execute("SELECT COUNT(*) FROM annotations").fetchone()[0] == 0
    assert repository.connection.execute("SELECT COUNT(*) FROM annotation_mappings").fetchone()[0] == 0
    repository.close()


def test_unicode_paths_survive_repository_reopen(tmp_path: Path) -> None:
    database = tmp_path / "historique.sqlite3"
    word_path = tmp_path / "Élèves" / "数学" / "cours été.docx"
    pdf_path = tmp_path / "Élèves" / "数学" / "cours été.pdf"

    first = HistoryRepository(database)
    project = first.create_project("Français — 数学", tmp_path / "Racine élève")
    first.close()

    second = HistoryRepository(database)
    document = second.upsert_document(project.project_id, word_path, pdf_path)
    assert document.word_path == word_path
    assert document.pdf_path == pdf_path
    raw = second.connection.execute(
        "SELECT word_path, pdf_path FROM documents WHERE document_id = ?",
        (document.document_id,),
    ).fetchone()
    assert raw["word_path"] == str(word_path)
    assert raw["pdf_path"] == str(pdf_path)
    second.close()
