"""Manual synchronization workflow built from the validated local components."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from wordpdfsync.domain.models import AnnotationResult
from wordpdfsync.migration.engine import MigrationEngine
from wordpdfsync.migration.report import MigrationReport
from wordpdfsync.pdf.validator import PdfValidator, ValidationReport
from wordpdfsync.safety.conflicts import PdfConflictGuard
from wordpdfsync.safety.hashing import sha256_file
from wordpdfsync.safety.transactions import TransactionResult, atomic_replace_pdf
from wordpdfsync.safety.backups import restore_backup as restore_pdf_backup
from wordpdfsync.storage import (
    AnnotationRecord,
    BackupRecord,
    ConflictRecord,
    HistoryRepository,
    MappingRecord,
    RunHashes,
    SyncRunStatus,
)
from wordpdfsync.word.contracts import WordExporter
from wordpdfsync.word.errors import WordExportError

from .contracts import SyncOutcome, SyncRequest


_EMPTY_FILE_HASH = "0" * 64


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _bytes_hash(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def _report_without_source(new_pdf: bytes, started: float) -> MigrationReport:
    validation = PdfValidator().validate(new_pdf, ())
    if not validation.valid:
        return MigrationReport(
            status="Failed",
            results=(),
            output_pdf=None,
            duration_ms=int((perf_counter() - started) * 1000),
            errors=validation.errors or ("New PDF validation failed",),
            validation=validation,
        )
    return MigrationReport(
        status="Completed",
        results=(),
        output_pdf=new_pdf,
        duration_ms=int((perf_counter() - started) * 1000),
        validation=validation,
    )


class SyncService:
    """Run one safe Word-to-PDF synchronization without UI or watcher concerns."""

    def __init__(
        self,
        repository: HistoryRepository,
        exporter: WordExporter,
        backup_dir: Path,
        migration_engine: MigrationEngine | None = None,
        conflict_guard: PdfConflictGuard | None = None,
        temp_root: Path | None = None,
    ) -> None:
        self.repository = repository
        self.exporter = exporter
        self.backup_dir = Path(backup_dir)
        self.migration_engine = migration_engine or MigrationEngine()
        self.conflict_guard = conflict_guard or PdfConflictGuard()
        self.temp_root = None if temp_root is None else Path(temp_root)

    def synchronize(self, request: SyncRequest) -> SyncOutcome:
        started = perf_counter()
        run_id: str | None = None
        finished = False
        report: MigrationReport | None = None
        replacement: TransactionResult | None = None
        export_engine: str | None = None
        try:
            pair = self.repository.get_pair(request.pair_id)
            if pair.project_id != request.project_id:
                raise ValueError("the pair does not belong to the requested project")

            word_hash_before = sha256_file(request.word_path)
            current_exists = request.pdf_path.is_file()
            expected_pdf_hash = (
                self.conflict_guard.snapshot(request.pdf_path) if current_exists else _EMPTY_FILE_HASH
            )
            old_pdf = request.pdf_path.read_bytes() if current_exists else None
            old_word_hash = pair.baseline_word_hash or word_hash_before

            temp_parent = self.temp_root or request.pdf_path.parent / ".pdfsync-temp"
            temp_parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(prefix="sync-", dir=str(temp_parent)) as temp_dir:
                export_path = Path(temp_dir) / "word-export.pdf"
                export_result = self.exporter.export(request.word_path, export_path)
                export_engine = getattr(export_result, "engine", None)
                word_hash_after = sha256_file(request.word_path)
                if word_hash_after != word_hash_before:
                    raise RuntimeError("Le document Word a changé pendant l’export.")
                new_pdf = export_path.read_bytes()
                new_pdf_hash = _bytes_hash(new_pdf)

                run = self.repository.start_run(
                    request.pair_id,
                    hashes=self._run_hashes(
                        old_word_hash,
                        word_hash_after,
                        expected_pdf_hash,
                        new_pdf_hash,
                    ),
                )
                run_id = run.run_id
                migration_started = perf_counter()
                report = (
                    self.migration_engine.migrate(old_pdf, new_pdf)
                    if old_pdf is not None
                    else _report_without_source(new_pdf, migration_started)
                )
                self._record_report(run_id, report)

                if report.output_pdf is None:
                    finished_run = self.repository.finish_run(
                        run_id, SyncRunStatus.FAILED, self._report_error(report)
                    )
                    finished = True
                    return SyncOutcome(
                        status=finished_run.status,
                        request=request,
                        run_id=run_id,
                        report=report,
                        error=finished_run.error,
                        export_engine=export_engine,
                    )

                candidate = Path(temp_dir) / "migration-candidate.pdf"
                candidate.write_bytes(report.output_pdf)
                if current_exists:
                    replacement = atomic_replace_pdf(
                        request.pdf_path,
                        candidate,
                        expected_pdf_hash,
                        self.backup_dir,
                    )
                else:
                    replacement = self._install_first_pdf(
                        request.pdf_path, candidate, expected_pdf_hash
                    )
                status = self._status_for(report, replacement)
                self._record_replacement(run_id, request, replacement, expected_pdf_hash)
                finished_run = self.repository.finish_run(
                    run_id,
                    status,
                    replacement.error if status in {SyncRunStatus.FAILED, SyncRunStatus.CONFLICT} else None,
                )
                finished = True
                if status in {
                    SyncRunStatus.COMPLETED,
                    SyncRunStatus.COMPLETED_WITH_WARNINGS,
                }:
                    self.repository.update_pair_baseline(
                        request.pair_id, word_hash_after, replacement.new_hash or new_pdf_hash
                    )
                return SyncOutcome(
                    status=finished_run.status,
                    request=request,
                    run_id=run_id,
                    report=report,
                    replacement=replacement,
                    error=finished_run.error,
                    export_engine=export_engine,
                )
        except Exception as error:
            user_error = error.user_message if isinstance(error, WordExportError) else str(error)
            if run_id is not None and not finished:
                try:
                    self.repository.finish_run(run_id, SyncRunStatus.FAILED, user_error)
                except Exception:
                    pass
            return SyncOutcome(
                status=SyncRunStatus.FAILED,
                request=request,
                run_id=run_id,
                report=report,
                replacement=replacement,
                error=user_error,
                export_engine=export_engine,
            )

    def restore(self, request: SyncRequest, backup_path: Path) -> TransactionResult:
        """Restore a selected backup only if the current PDF is still unchanged."""

        try:
            pair = self.repository.get_pair(request.pair_id)
            if pair.project_id != request.project_id:
                raise ValueError("the pair does not belong to the requested project")
            expected_current_hash = self.conflict_guard.snapshot(request.pdf_path)
            return restore_pdf_backup(
                Path(backup_path),
                request.pdf_path,
                expected_current_hash,
                self.backup_dir,
            )
        except Exception as error:
            return TransactionResult(
                "Failed",
                str(request.pdf_path),
                str(backup_path),
                error=str(error),
            )

    @staticmethod
    def _run_hashes(old_word: str, new_word: str, old_pdf: str, new_pdf: str) -> RunHashes:
        return RunHashes(old_word, new_word, old_pdf, new_pdf)

    @staticmethod
    def _report_error(report: MigrationReport) -> str:
        return report.errors[0] if report.errors else "La migration du PDF a échoué."

    @staticmethod
    def _status_for(
        report: MigrationReport, replacement: TransactionResult
    ) -> SyncRunStatus:
        if replacement.status == "Conflict":
            return SyncRunStatus.CONFLICT
        if replacement.status != "Completed" or report.status == "Failed":
            return SyncRunStatus.FAILED
        if report.status == "CompletedWithWarnings":
            return SyncRunStatus.COMPLETED_WITH_WARNINGS
        return SyncRunStatus.COMPLETED

    def _record_report(self, run_id: str, report: MigrationReport) -> None:
        for result in report.results:
            score = result.match.score if result.match is not None else None
            margin = self._score_margin(result)
            self.repository.record_annotation(
                run_id,
                AnnotationRecord(
                    annotation_id=result.annotation_id,
                    subtype=result.subtype,
                    status=result.status.value,
                    explanation=result.explanation,
                    score=score,
                    margin=margin,
                ),
            )
            candidates = [
                {
                    "candidate_id": candidate.candidate_id,
                    "page_number": candidate.page_number,
                    "score": candidate.score,
                }
                for candidate in result.candidates
            ]
            details = dict(result.match.score_details) if result.match is not None else {}
            self.repository.record_mapping(
                run_id,
                MappingRecord(
                    annotation_id=result.annotation_id,
                    target_page=result.match.page_number if result.match is not None else None,
                    candidates_json=json.dumps(candidates, ensure_ascii=False, sort_keys=True),
                    score=score,
                    details_json=json.dumps(details, ensure_ascii=False, sort_keys=True),
                ),
            )

    @staticmethod
    def _score_margin(result: AnnotationResult) -> float | None:
        if result.match is None or len(result.candidates) < 2:
            return None
        scores = sorted((candidate.score for candidate in result.candidates), reverse=True)
        return scores[0] - scores[1]

    def _record_replacement(
        self,
        run_id: str,
        request: SyncRequest,
        replacement: TransactionResult,
        expected_pdf_hash: str,
    ) -> None:
        if replacement.backup_path is not None:
            backup_path = Path(replacement.backup_path)
            self.repository.record_backup(
                run_id,
                BackupRecord(
                    backup_id=backup_path.name,
                    path=str(backup_path),
                    sha256=replacement.backup_hash or sha256_file(backup_path),
                    size=backup_path.stat().st_size,
                    created_at=_utc_now(),
                ),
            )
        if replacement.status == "Conflict":
            self.repository.record_conflict(
                run_id,
                ConflictRecord(
                    conflict_id=f"{run_id}-conflict",
                    path=str(request.pdf_path),
                    expected_sha256=expected_pdf_hash,
                    actual_sha256=replacement.old_hash,
                    resolution="unresolved",
                ),
            )

    @staticmethod
    def _install_first_pdf(
        current: Path, candidate: Path, expected_hash: str
    ) -> TransactionResult:
        current = current.resolve()
        candidate = candidate.resolve()
        if current.exists():
            actual = sha256_file(current)
            return TransactionResult(
                "Conflict",
                str(current),
                str(candidate),
                old_hash=actual,
                error="un nouveau PDF est apparu pendant la synchronisation",
            )
        try:
            current.parent.mkdir(parents=True, exist_ok=True)
            os.link(candidate, current)
            candidate.unlink()
            return TransactionResult(
                "Completed",
                str(current),
                str(candidate),
                new_hash=sha256_file(current),
            )
        except FileExistsError:
            actual = sha256_file(current) if current.exists() else None
            return TransactionResult(
                "Conflict",
                str(current),
                str(candidate),
                old_hash=actual,
                error="un nouveau PDF est apparu pendant la synchronisation",
            )
        except Exception as error:
            return TransactionResult(
                "Failed", str(current), str(candidate), error=f"création du PDF échouée: {error}"
            )
