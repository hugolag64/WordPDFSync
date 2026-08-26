from pathlib import Path


def test_word_export_guide_names_safety_and_setup():
    text = Path("docs/word-com-export.md").read_text(encoding="utf-8")

    for term in (
        "lecture seule",
        "macro",
        "ExportAsFixedFormat",
        "pywin32",
        "Word absent",
        "PDF invalide",
    ):
        assert term in text


def test_windows_extra_is_declared():
    text = Path("pyproject.toml").read_text(encoding="utf-8")

    assert "windows" in text
    assert "pywin32" in text
