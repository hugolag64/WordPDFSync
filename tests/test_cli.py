from pathlib import Path

from wordpdfsync.cli import _parser


def test_cli_accepts_manual_sync_arguments() -> None:
    args = _parser().parse_args(
        [
            "sync",
            "--database",
            "history.sqlite3",
            "--project-id",
            "project",
            "--pair-id",
            "pair",
            "--word",
            "cours.docx",
            "--pdf",
            "cours.pdf",
            "--backup-dir",
            "backups",
        ]
    )

    assert args.command == "sync"
    assert args.database == Path("history.sqlite3")
    assert args.word == Path("cours.docx")
