"""Optional LibreOffice DOCX-to-PDF fallback with the same safety contract."""

from __future__ import annotations

from pathlib import Path
import os
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Callable, Sequence

from pypdf import PdfReader

from .contracts import WordExportResult
from .errors import WordExportError, WordExportFailure
from .stability import wait_for_stable_file


Runner = Callable[..., subprocess.CompletedProcess[str]]

_MACRO_SECURITY = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
  <item oor:path="/org.openoffice.Office.Common/Security/Scripting">
    <prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>
    <prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop>
  </item>
</oor:items>
"""


def find_libreoffice() -> Path | None:
    """Find a local LibreOffice executable without starting it."""
    configured = os.environ.get("LIBREOFFICE_PATH")
    candidates: list[Path] = []
    if configured:
        candidates.append(Path(configured))
    for name in ("soffice.exe", "soffice"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)")):
        if base:
            candidates.append(Path(base) / "LibreOffice" / "program" / "soffice.exe")
    return next((candidate for candidate in candidates if candidate.is_file()), None)


class LibreOfficeExporter:
    """Export through LibreOffice's documented headless conversion command."""

    def __init__(
        self,
        binary: Path | str | None = None,
        runner: Runner = subprocess.run,
        timeout_seconds: float = 120.0,
        stability_samples: int = 3,
        stability_interval_seconds: float = 0.5,
        temp_root: Path | str | None = None,
    ) -> None:
        self.binary = None if binary is None else Path(binary)
        self.runner = runner
        self.timeout_seconds = timeout_seconds
        self.stability_samples = stability_samples
        self.stability_interval_seconds = stability_interval_seconds
        self.temp_root = None if temp_root is None else Path(temp_root)

    def export(self, source_docx: Path, output_pdf: Path) -> WordExportResult:
        started = perf_counter()
        source_docx = Path(source_docx)
        output_pdf = Path(output_pdf)
        if output_pdf.exists():
            raise WordExportError(
                WordExportFailure.OUTPUT_EXISTS,
                "Le fichier PDF temporaire existe déjà.",
            )
        source_snapshot = wait_for_stable_file(
            source_docx,
            samples=self.stability_samples,
            interval_seconds=self.stability_interval_seconds,
        )
        binary = self.binary or find_libreoffice()
        if binary is None:
            raise WordExportError(
                WordExportFailure.WORD_UNAVAILABLE,
                "LibreOffice est indisponible sur cet ordinateur.",
            )

        temp_root = self.temp_root or self._default_temp_root()
        if temp_root is not None:
            try:
                temp_root.mkdir(parents=True, exist_ok=True)
            except OSError as error:
                raise WordExportError(
                    WordExportFailure.EXPORT_FAILED,
                    "Le dossier temporaire de LibreOffice n’est pas accessible.",
                    error,
                ) from error
        try:
            temporary_directory = TemporaryDirectory(
                prefix="wordpdfsync-libreoffice-",
                dir=None if temp_root is None else str(temp_root),
            )
        except OSError as error:
            raise WordExportError(
                WordExportFailure.EXPORT_FAILED,
                "Le dossier temporaire de LibreOffice n’a pas pu être créé.",
                error,
            ) from error
        with temporary_directory as workspace:
            workspace_path = Path(workspace)
            input_path = workspace_path / "document.docx"
            produced_pdf = workspace_path / "document.pdf"
            profile_path = workspace_path / "profile"
            try:
                profile_path.mkdir()
                (profile_path / "registrymodifications.xcu").write_text(
                    _MACRO_SECURITY,
                    encoding="utf-8",
                )
                shutil.copy2(source_docx, input_path)
            except OSError as error:
                raise WordExportError(
                    WordExportFailure.EXPORT_FAILED,
                    "Le document n’a pas pu être préparé pour LibreOffice.",
                    error,
                ) from error
            command: Sequence[str] = (
                str(binary),
                "--headless",
                "--nologo",
                "--nodefault",
                "--norestore",
                "--nolockcheck",
                "--nofirststartwizard",
                f"-env:UserInstallation={workspace_path.joinpath('profile').as_uri()}",
                "--convert-to",
                "pdf:writer_pdf_Export",
                "--outdir",
                str(workspace_path),
                str(input_path),
            )
            try:
                result = self.runner(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired as error:
                raise WordExportError(
                    WordExportFailure.EXPORT_FAILED,
                    "L’export LibreOffice a dépassé le délai autorisé.",
                    error,
                ) from error
            except OSError as error:
                raise WordExportError(
                    WordExportFailure.WORD_UNAVAILABLE,
                    "LibreOffice n’a pas pu être démarré.",
                    error,
                ) from error
            if result.returncode != 0:
                raise WordExportError(
                    WordExportFailure.EXPORT_FAILED,
                    "L’export PDF via LibreOffice a échoué.",
                )
            if not produced_pdf.is_file():
                raise WordExportError(
                    WordExportFailure.OUTPUT_MISSING,
                    "LibreOffice n’a pas produit le PDF temporaire attendu.",
                )
            try:
                output_pdf.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(produced_pdf, output_pdf)
            except OSError as error:
                raise WordExportError(
                    WordExportFailure.EXPORT_FAILED,
                    "Le PDF LibreOffice n’a pas pu être copié vers sa sortie.",
                    error,
                ) from error

        try:
            output_size = output_pdf.stat().st_size
            if output_size == 0 or len(PdfReader(str(output_pdf)).pages) == 0:
                raise ValueError("empty PDF")
        except Exception as error:
            if isinstance(error, WordExportError):
                raise
            raise WordExportError(
                WordExportFailure.OUTPUT_INVALID,
                "Le PDF produit par LibreOffice est invalide ou illisible.",
                error,
            ) from error
        return WordExportResult(
            source_docx,
            output_pdf,
            source_snapshot.size,
            output_size,
            int((perf_counter() - started) * 1000),
            "libreoffice",
        )

    @staticmethod
    def _default_temp_root() -> Path | None:
        local_app_data = os.environ.get("LOCALAPPDATA")
        if not local_app_data:
            return None
        return Path(local_app_data) / "WordPdfSync" / "temp"
