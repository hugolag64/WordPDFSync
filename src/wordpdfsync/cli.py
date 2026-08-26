"""Command-line entry point for the standalone migration engine."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .migration.engine import MigrationEngine


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Migrer les annotations d’un PDF vers une nouvelle exportation")
    subparsers = parser.add_subparsers(dest="command", required=True)
    migrate = subparsers.add_parser("migrate")
    migrate.add_argument("old_pdf", type=Path)
    migrate.add_argument("new_pdf", type=Path)
    migrate.add_argument("--output", type=Path, required=True)
    migrate.add_argument("--report", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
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
