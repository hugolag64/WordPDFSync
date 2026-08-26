"""Command-line entry point for the standalone migration engine."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .migration.engine import MigrationEngine
from .migration.html_report import write_html
from .storage import HistoryRepository, SyncRunStatus
from .sync import SyncRequest, SyncService
from .word import ComWordExporter, FallbackWordExporter, LibreOfficeExporter


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Migrer les annotations d’un PDF vers une nouvelle exportation")
    subparsers = parser.add_subparsers(dest="command", required=True)
    migrate = subparsers.add_parser("migrate")
    migrate.add_argument("old_pdf", type=Path)
    migrate.add_argument("new_pdf", type=Path)
    migrate.add_argument("--output", type=Path, required=True)
    migrate.add_argument("--report", type=Path, required=True)
    sync = subparsers.add_parser("sync", help="Mettre à jour une paire Word/PDF associée")
    sync.add_argument("--database", type=Path, required=True)
    sync.add_argument("--project-id", required=True)
    sync.add_argument("--pair-id", required=True)
    sync.add_argument("--word", type=Path, required=True)
    sync.add_argument("--pdf", type=Path, required=True)
    sync.add_argument("--backup-dir", type=Path, required=True)
    sync.add_argument("--report-html", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "sync":
        try:
            with HistoryRepository(args.database) as history:
                outcome = SyncService(
                    history,
                    FallbackWordExporter(
                        ComWordExporter(),
                        LibreOfficeExporter(temp_root=args.backup_dir.parent / "temp"),
                    ),
                    args.backup_dir,
                ).synchronize(
                    SyncRequest(
                        project_id=args.project_id,
                        pair_id=args.pair_id,
                        word_path=args.word,
                        pdf_path=args.pdf,
                    )
                )
        except OSError as error:
            print(f"Erreur de fichier : {error}", file=sys.stderr)
            return 1
        if args.report_html is not None and outcome.report is not None:
            try:
                write_html(args.report_html, outcome.report)
            except OSError as error:
                print(f"Erreur d’écriture du rapport HTML : {error}", file=sys.stderr)
                return 1
        print(json.dumps(outcome.to_dict(), ensure_ascii=False, indent=2, sort_keys=True))
        if outcome.status is SyncRunStatus.COMPLETED:
            return 0
        if outcome.status is SyncRunStatus.COMPLETED_WITH_WARNINGS:
            return 2
        if outcome.status is SyncRunStatus.CONFLICT:
            return 3
        return 1

    old_pdf = args.old_pdf.resolve()
    output = args.output.resolve()
    if old_pdf == output:
        print("Refus : le PDF de sortie doit être différent du PDF source.", file=sys.stderr)
        return 1
    try:
        report = MigrationEngine().migrate(args.old_pdf.read_bytes(), args.new_pdf.read_bytes())
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report.to_json(), encoding="utf-8")
        if report.output_pdf is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(report.output_pdf)
    except OSError as error:
        print(f"Erreur de fichier : {error}", file=sys.stderr)
        return 1
    print(report.to_json())
    if report.status == "Completed":
        return 0
    if report.status == "CompletedWithWarnings":
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
