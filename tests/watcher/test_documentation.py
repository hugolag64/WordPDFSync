from pathlib import Path


def test_watcher_guide_documents_debounce_and_conflicts():
    text = Path("docs/watcher-conflicts.md").read_text(encoding="utf-8")

    for term in (
        "polling",
        "debounce",
        "fichiers temporaires Word",
        "SHA-256",
        "ConflictError",
    ):
        assert term in text
