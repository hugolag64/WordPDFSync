"""Read-only Word COM export with post-export PDF validation."""

from __future__ import annotations

from pathlib import Path
from time import perf_counter

from pypdf import PdfReader

from .com_runtime import ComRuntime, PyWin32ComRuntime
from .contracts import WordExportResult
from .errors import WordExportError, WordExportFailure
from .stability import wait_for_stable_file


class ComWordExporter:
    def __init__(
        self,
        runtime: ComRuntime | None = None,
        stability_samples: int = 3,
        stability_interval_seconds: float = 0.5,
    ) -> None:
        self._runtime = runtime or PyWin32ComRuntime()
        self._stability_samples = stability_samples
        self._stability_interval_seconds = stability_interval_seconds

    def export(self, source_docx: Path, output_pdf: Path) -> WordExportResult:
        started = perf_counter()
        if not source_docx.is_file():
            raise WordExportError(
                WordExportFailure.SOURCE_NOT_FOUND,
                "Le document Word source est introuvable.",
            )
        if output_pdf.exists():
            raise WordExportError(
                WordExportFailure.OUTPUT_EXISTS,
                "Le fichier PDF temporaire existe déjà.",
            )

        source_snapshot = wait_for_stable_file(
            source_docx,
            samples=self._stability_samples,
            interval_seconds=self._stability_interval_seconds,
        )

        application: object | None = None
        document: object | None = None
        initialized = False
        try:
            try:
                self._runtime.initialize()
                initialized = True
                application = self._runtime.create_application()
            except ImportError as error:
                raise WordExportError(
                    WordExportFailure.WORD_UNAVAILABLE,
                    "Microsoft Word ou le composant COM est indisponible.",
                    error,
                ) from error
            except Exception as error:
                raise WordExportError(
                    WordExportFailure.WORD_UNAVAILABLE,
                    "Microsoft Word n’a pas pu être démarré.",
                    error,
                ) from error

            try:
                self._configure_application(application)
                document = application.Documents.Open(
                    FileName=str(source_docx),
                    ConfirmConversions=False,
                    ReadOnly=True,
                    AddToRecentFiles=False,
                    Revert=False,
                    NoEncodingDialog=True,
                )
            except Exception as error:
                raise WordExportError(
                    WordExportFailure.DOCUMENT_OPEN_FAILED,
                    "Le document Word n’a pas pu être ouvert en lecture seule.",
                    error,
                ) from error

            try:
                document.ExportAsFixedFormat(
                    OutputFileName=str(output_pdf),
                    ExportFormat=17,
                    OpenAfterExport=False,
                    OptimizeFor=0,
                    Range=0,
                    Item=0,
                    CreateBookmarks=0,
                    DocStructureTags=True,
                    BitmapMissingFonts=True,
                    UseISO19005_1=False,
                )
            except Exception as error:
                raise WordExportError(
                    WordExportFailure.EXPORT_FAILED,
                    "L’export PDF depuis Word a échoué.",
                    error,
                ) from error

            output_size = self._validate_output(output_pdf)
            return WordExportResult(
                source_docx=source_docx,
                output_pdf=output_pdf,
                source_size=source_snapshot.size,
                output_size=output_size,
                duration_ms=int((perf_counter() - started) * 1000),
            )
        finally:
            self._close_document(document)
            self._quit_application(application)
            if initialized:
                self._uninitialize_runtime()

    @staticmethod
    def _configure_application(application: object) -> None:
        application.Visible = False
        application.DisplayAlerts = 0
        application.ScreenUpdating = False
        application.AutomationSecurity = 3

    @staticmethod
    def _validate_output(output_pdf: Path) -> int:
        if not output_pdf.is_file():
            raise WordExportError(
                WordExportFailure.OUTPUT_MISSING,
                "Word n’a pas produit le PDF temporaire attendu.",
            )
        try:
            output_size = output_pdf.stat().st_size
            if output_size == 0:
                raise ValueError("empty PDF")
            reader = PdfReader(str(output_pdf))
            if len(reader.pages) == 0:
                raise ValueError("PDF has no pages")
        except WordExportError:
            raise
        except Exception as error:
            raise WordExportError(
                WordExportFailure.OUTPUT_INVALID,
                "Le PDF produit par Word est invalide ou illisible.",
                error,
            ) from error
        return output_size

    @staticmethod
    def _close_document(document: object | None) -> None:
        if document is None:
            return
        try:
            document.Close(SaveChanges=0)
        except Exception:
            pass

    @staticmethod
    def _quit_application(application: object | None) -> None:
        if application is None:
            return
        try:
            application.Quit(SaveChanges=0)
        except Exception:
            pass

    def _uninitialize_runtime(self) -> None:
        try:
            self._runtime.uninitialize()
        except Exception:
            pass
