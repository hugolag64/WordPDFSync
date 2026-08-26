"""Deterministic, non-destructive recursive project scanner."""

from __future__ import annotations

from difflib import SequenceMatcher
from pathlib import Path
import unicodedata

from wordpdfsync.watcher.filters import is_ignored_word_file

from .contracts import (
    AssociationCandidate,
    AssociationStatus,
    DocumentAssociation,
    ProjectScanConfig,
    ScanResult,
)


def _inside(path: Path, directory: Path) -> bool:
    try:
        path.relative_to(directory)
    except ValueError:
        return False
    return True


def _normalized_stem(path: Path) -> str:
    value = unicodedata.normalize("NFKC", path.stem).casefold()
    return "".join(character for character in value if character.isalnum())


class ProjectScanner:
    """Discover supported files and produce explainable association proposals."""

    def scan(self, config: ProjectScanConfig) -> ScanResult:
        root = config.root_path.expanduser().resolve()
        if not root.is_dir():
            raise ValueError(f"project root does not exist: {root}")
        includes = self._resolve_directories(root, config.include_dirs)
        excludes = self._resolve_directories(root, config.exclude_dirs)
        pdf_dirs = self._resolve_directories(root, config.pdf_dirs)

        files = sorted(path.resolve() for path in root.rglob("*") if path.is_file())
        files = [path for path in files if self._allowed(path.parent, includes, excludes)]
        words = tuple(
            path for path in files
            if path.suffix.casefold() == ".docx" and not is_ignored_word_file(path)
        )
        pdfs = tuple(path for path in files if path.suffix.casefold() == ".pdf")
        associations = tuple(
            self._associate(word, pdfs, pdf_dirs) for word in words
        )
        return ScanResult(root, words, pdfs, associations)

    @staticmethod
    def _resolve_directories(root: Path, directories: tuple[Path, ...]) -> tuple[Path, ...]:
        resolved: list[Path] = []
        for directory in directories:
            path = directory if directory.is_absolute() else root / directory
            resolved.append(path.resolve())
        return tuple(resolved)

    @staticmethod
    def _allowed(
        directory: Path, includes: tuple[Path, ...], excludes: tuple[Path, ...]
    ) -> bool:
        if any(_inside(directory, excluded) for excluded in excludes):
            return False
        return not includes or any(_inside(directory, included) for included in includes)

    @staticmethod
    def _associate(
        word: Path, pdfs: tuple[Path, ...], pdf_dirs: tuple[Path, ...]
    ) -> DocumentAssociation:
        word_key = _normalized_stem(word)
        candidates: list[AssociationCandidate] = []
        for pdf in pdfs:
            pdf_key = _normalized_stem(pdf)
            if pdf_key == word_key and pdf.parent == word.parent:
                candidates.append(AssociationCandidate(pdf, 1.0, "same-name-same-directory"))
            elif pdf_key == word_key and any(_inside(pdf.parent, directory) for directory in pdf_dirs):
                candidates.append(AssociationCandidate(pdf, 0.95, "configured-pdf-directory"))
            elif pdf_key == word_key:
                candidates.append(AssociationCandidate(pdf, 0.85, "recursive-same-name"))
            else:
                ratio = SequenceMatcher(None, word_key, pdf_key).ratio()
                if ratio >= 0.78:
                    candidates.append(AssociationCandidate(pdf, 0.55 + ratio * 0.30, "similar-name"))

        ordered = tuple(sorted(candidates, key=lambda item: (-item.score, str(item.pdf_path).casefold())))
        if not ordered:
            return DocumentAssociation(word, AssociationStatus.MISSING, None, ())
        if len(ordered) > 1 and ordered[0].score - ordered[1].score < 0.05:
            return DocumentAssociation(word, AssociationStatus.AMBIGUOUS, None, ordered)
        if ordered[0].score < 0.80:
            return DocumentAssociation(word, AssociationStatus.AMBIGUOUS, None, ordered)
        return DocumentAssociation(word, AssociationStatus.CERTAIN, ordered[0].pdf_path, ordered)
