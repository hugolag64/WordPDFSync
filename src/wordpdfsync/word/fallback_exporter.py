"""Word-first exporter that optionally falls back to LibreOffice."""

from __future__ import annotations

from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .contracts import WordExportResult, WordExporter
from .errors import WordExportError, WordExportFailure


class FallbackWordExporter:
    """Use the primary exporter first and fall back only for engine failures."""

    def __init__(self, primary: WordExporter, fallback: WordExporter) -> None:
        self.primary = primary
        self.fallback = fallback

    def export(self, source_docx: Path, output_pdf: Path) -> WordExportResult:
        output_pdf = Path(output_pdf)
        if output_pdf.exists():
            raise WordExportError(
                WordExportFailure.OUTPUT_EXISTS,
                "Le fichier PDF temporaire existe déjà.",
            )
        try:
            output_pdf.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise WordExportError(
                WordExportFailure.EXPORT_FAILED,
                "Le dossier de sortie PDF n’est pas accessible.",
                error,
            ) from error

        try:
            temporary_directory = TemporaryDirectory(
                prefix="wordpdfsync-engines-",
                dir=str(output_pdf.parent),
            )
        except OSError as error:
            raise WordExportError(
                WordExportFailure.EXPORT_FAILED,
                "Le dossier temporaire des moteurs n’a pas pu être créé.",
                error,
            ) from error
        with temporary_directory as temp_dir:
            candidate = Path(temp_dir) / output_pdf.name
            result = self._try_export(source_docx, candidate, self.primary)
            if result is None:
                fallback_candidate = candidate.with_name("fallback-" + candidate.name)
                result = self._try_export(source_docx, fallback_candidate, self.fallback)
            candidate = Path(result.output_pdf)
            try:
                os.link(candidate, output_pdf)
            except FileExistsError as error:
                raise WordExportError(
                    WordExportFailure.OUTPUT_EXISTS,
                    "Un autre processus a créé le PDF de sortie pendant l’export.",
                    error,
                ) from error
            except OSError as error:
                raise WordExportError(
                    WordExportFailure.EXPORT_FAILED,
                    "Le PDF exporté n’a pas pu être publié en sécurité.",
                    error,
                ) from error
            return replace(result, output_pdf=output_pdf)

    def _try_export(
        self,
        source_docx: Path,
        candidate: Path,
        exporter: WordExporter,
    ) -> WordExportResult | None:
        try:
            result = exporter.export(source_docx, candidate)
            if not candidate.is_file():
                raise WordExportError(
                    WordExportFailure.OUTPUT_MISSING,
                    "Le moteur d’export n’a pas produit le PDF temporaire attendu.",
                )
            return result
        except WordExportError as primary_error:
            if primary_error.failure in {
                WordExportFailure.SOURCE_NOT_FOUND,
                WordExportFailure.SOURCE_NOT_STABLE,
                WordExportFailure.OUTPUT_EXISTS,
            }:
                raise
            if exporter is self.primary:
                return None
            raise WordExportError(
                primary_error.failure,
                "Word COM a échoué ; le fallback LibreOffice a aussi échoué.",
                primary_error,
            ) from primary_error
