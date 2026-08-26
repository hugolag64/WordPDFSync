"""Optional PySide6 desktop application for WordPdfSync."""

from __future__ import annotations

import os
from pathlib import Path
import sys


def application_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "WordPdfSync"


def main() -> int:
    try:
        from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal
        from PySide6.QtGui import QAction, QFont
        from PySide6.QtWidgets import (
            QApplication,
            QFileDialog,
            QCheckBox,
            QDialog,
            QDialogButtonBox,
            QHBoxLayout,
            QHeaderView,
            QInputDialog,
            QLabel,
            QLineEdit,
            QMainWindow,
            QMenu,
            QMessageBox,
            QPushButton,
            QStyle,
            QSystemTrayIcon,
            QTableWidget,
            QTableWidgetItem,
            QVBoxLayout,
            QWidget,
        )
    except ImportError as error:
        print(
            "PySide6 est requis pour l’interface. Installez : "
            "python -m pip install -e \".[windows-ui]\". "
            f"Détail de l’import : {error}",
            file=sys.stderr,
        )
        return 1

    from wordpdfsync.storage import HistoryRepository
    from wordpdfsync.sync import SyncOutcome, SyncService
    from wordpdfsync.ui.controller import DesktopController
    from wordpdfsync.ui.startup import set_startup_enabled, startup_enabled
    from wordpdfsync.watcher import AutoSyncCoordinator, PollingWatcher
    from wordpdfsync.word import ComWordExporter, FallbackWordExporter, LibreOfficeExporter

    class WorkerSignals(QObject):
        finished = Signal(object)
        failed = Signal(str)

    class SyncWorker(QRunnable):
        def __init__(self, controller: DesktopController, index: int, automatic: bool = False) -> None:
            super().__init__()
            self.controller = controller
            self.index = index
            self.automatic = automatic
            self.signals = WorkerSignals()

        def run(self) -> None:
            try:
                self.signals.finished.emit(self.controller.sync_row(self.index))
            except Exception as error:  # pragma: no cover - executed by Qt thread
                self.signals.failed.emit(str(error))

    class MainWindow(QMainWindow):
        def __init__(
            self,
            controller: DesktopController,
            repository: HistoryRepository,
            keep_in_tray: bool,
        ) -> None:
            super().__init__()
            self.controller = controller
            self.repository = repository
            self.keep_in_tray = keep_in_tray
            self.quit_requested = False
            self._workers: set[SyncWorker] = set()
            self._active_rows: set[int] = set()
            self._auto_coordinator = None
            self._auto_timer = QTimer(self)
            self._auto_timer.setInterval(500)
            self._auto_timer.timeout.connect(self._poll_auto)
            self.setWindowTitle("WordPdfSync")
            self.resize(1100, 680)
            self._build_ui()
            self._restore_last_project()

        def _build_ui(self) -> None:
            root = QWidget()
            self.setCentralWidget(root)
            layout = QVBoxLayout(root)
            layout.setContentsMargins(28, 24, 28, 24)
            layout.setSpacing(16)

            title = QLabel("WordPdfSync")
            title.setFont(QFont("Segoe UI", 22, QFont.Weight.DemiBold))
            subtitle = QLabel("Conservez vos annotations PDF pendant vos modifications Word.")
            subtitle.setObjectName("subtitle")
            layout.addWidget(title)
            layout.addWidget(subtitle)

            toolbar = QHBoxLayout()
            self.root_input = QLineEdit()
            self.root_input.setPlaceholderText("Dossier de projet, par exemple G:\\Mon Drive\\Médecine")
            self.root_input.setAccessibleName("Dossier du projet")
            choose = QPushButton("Choisir…")
            choose.clicked.connect(self._choose_root)
            scan = QPushButton("Analyser")
            scan.setObjectName("primary")
            scan.clicked.connect(self._scan)
            self.pause = QPushButton("Mettre en pause")
            self.pause.setCheckable(True)
            self.pause.clicked.connect(self._toggle_pause)
            self.auto_watch = QCheckBox("Surveillance automatique")
            self.auto_watch.setEnabled(False)
            self.auto_watch.setAccessibleName("Surveillance automatique")
            self.auto_watch.toggled.connect(self._toggle_auto)
            toolbar.addWidget(self.root_input, 1)
            toolbar.addWidget(choose)
            toolbar.addWidget(scan)
            toolbar.addWidget(self.pause)
            toolbar.addWidget(self.auto_watch)
            layout.addLayout(toolbar)

            self.summary = QLabel("Choisissez un dossier pour commencer.")
            self.summary.setObjectName("summary")
            layout.addWidget(self.summary)

            self.table = QTableWidget(0, 5)
            self.table.setHorizontalHeaderLabels(["État", "Document Word", "PDF associé", "Candidats", "Identifiant"])
            self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.table.setAlternatingRowColors(True)
            self.table.horizontalHeader().setStretchLastSection(True)
            self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            layout.addWidget(self.table, 1)

            actions = QHBoxLayout()
            self.sync_button = QPushButton("Mettre à jour la sélection")
            self.sync_button.setObjectName("primary")
            self.sync_button.clicked.connect(self._sync_selected)
            actions.addWidget(self.sync_button)
            project_sync_button = QPushButton("Mettre à jour tout le projet")
            project_sync_button.clicked.connect(self._sync_project)
            actions.addWidget(project_sync_button)
            history_button = QPushButton("Historique et backups")
            history_button.clicked.connect(self._show_history)
            actions.addWidget(history_button)
            resolve_button = QPushButton("Associer un candidat")
            resolve_button.clicked.connect(self._resolve_selected)
            actions.addWidget(resolve_button)
            restore_button = QPushButton("Restaurer le dernier backup")
            restore_button.clicked.connect(self._restore_selected)
            actions.addWidget(restore_button)
            actions.addStretch(1)
            layout.addLayout(actions)
            self.setStyleSheet(
                """
                QWidget { background: #f5f7fb; color: #172033; font-family: 'Segoe UI'; font-size: 10pt; }
                QLabel#subtitle { color: #5b6578; }
                QLabel#summary { background: #e9eef7; border-radius: 8px; padding: 10px; color: #34405a; }
                QLineEdit, QTableWidget { background: white; border: 1px solid #cbd3e1; border-radius: 6px; padding: 6px; }
                QPushButton { background: white; border: 1px solid #b7c1d3; border-radius: 6px; padding: 8px 14px; }
                QPushButton:hover { border-color: #3b6eea; }
                QPushButton#primary { background: #2858d6; color: white; border-color: #2858d6; font-weight: 600; }
                QPushButton#primary:hover { background: #1f48b7; }
                QHeaderView::section { background: #e9eef7; padding: 8px; border: 0; font-weight: 600; }
                """
            )

        def _choose_root(self) -> None:
            selected = QFileDialog.getExistingDirectory(self, "Choisir le dossier du projet")
            if selected:
                self.root_input.setText(selected)

        def _restore_last_project(self) -> None:
            last_root = self.repository.get_setting("last_project_root")
            if last_root is None:
                return
            root = Path(last_root)
            if not root.is_dir():
                self.summary.setText("Le dernier projet n’est plus accessible ; choisissez un autre dossier.")
                self.root_input.setText(last_root)
                return
            self.root_input.setText(last_root)
            self._scan()

        def _scan(self) -> None:
            root = Path(self.root_input.text().strip())
            if not root.is_dir():
                QMessageBox.warning(self, "Dossier invalide", "Choisissez un dossier de projet existant.")
                return
            try:
                view = self.controller.scan_project(root.name or "Projet", root)
            except Exception as error:
                QMessageBox.critical(self, "Analyse impossible", str(error))
                return
            self._auto_timer.stop()
            self._auto_coordinator = AutoSyncCoordinator(
                PollingWatcher(root),
                self.controller.row_index_for_word,
                debounce_seconds=2.0,
            )
            self.auto_watch.blockSignals(True)
            self.auto_watch.setChecked(False)
            self.auto_watch.setEnabled(True)
            self.auto_watch.blockSignals(False)
            self.table.setRowCount(0)
            for index, row in enumerate(view.rows):
                self.table.insertRow(index)
                self.table.setItem(index, 0, QTableWidgetItem(row.association.status.value))
                self.table.setItem(index, 1, QTableWidgetItem(str(row.word_path)))
                self.table.setItem(index, 2, QTableWidgetItem(str(row.pdf_path or "—")))
                self.table.setItem(index, 3, QTableWidgetItem(str(len(row.association.candidates))))
                self.table.setItem(index, 4, QTableWidgetItem(row.pair_id or "À associer"))
            counts = {status: 0 for status in ("Certain", "Ambiguous", "Missing")}
            for row in view.rows:
                counts[row.association.status.value] += 1
            self.summary.setText(
                f"{len(view.rows)} Word détectés · {counts['Certain']} associations sûres · "
                f"{counts['Ambiguous']} à vérifier · {counts['Missing']} sans PDF"
            )

        def _toggle_pause(self, checked: bool) -> None:
            self.controller.set_paused(checked)
            self.pause.setText("Reprendre" if checked else "Mettre en pause")

        def _toggle_auto(self, checked: bool) -> None:
            if checked and self._auto_coordinator is not None:
                self._auto_timer.start()
            else:
                self._auto_timer.stop()

        def _poll_auto(self) -> None:
            if self.controller.paused or self._auto_coordinator is None:
                return
            for trigger in self._auto_coordinator.poll():
                if trigger.row_index not in self._active_rows:
                    self._start_sync(trigger.row_index, automatic=True)

        def _sync_selected(self) -> None:
            row = self.table.currentRow()
            if row < 0:
                QMessageBox.information(self, "Aucun document", "Sélectionnez un document Word.")
                return
            self._start_sync(row)

        def _sync_project(self) -> None:
            row_indices = self.controller.syncable_row_indices()
            if not row_indices:
                QMessageBox.information(
                    self,
                    "Aucun document synchronisable",
                    "Aucune association Word/PDF sûre n’est disponible.",
                )
                return
            for row_index in row_indices:
                self._start_sync(row_index)

        def _show_history(self) -> None:
            row_index = self.table.currentRow()
            if row_index < 0:
                QMessageBox.information(self, "Aucun document", "Sélectionnez un document Word.")
                return
            try:
                history = self.controller.history_for_row(row_index)
            except Exception as error:
                QMessageBox.warning(self, "Historique indisponible", str(error))
                return

            dialog = QDialog(self)
            dialog.setWindowTitle("Historique des synchronisations")
            dialog.resize(900, 420)
            dialog_layout = QVBoxLayout(dialog)
            table = QTableWidget(len(history), 5, dialog)
            table.setHorizontalHeaderLabels(["État", "Début", "Durée", "Backups", "Erreur"])
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setAlternatingRowColors(True)
            table.horizontalHeader().setStretchLastSection(True)
            table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            for row, entry in enumerate(history):
                table.setItem(row, 0, QTableWidgetItem(entry.status.value))
                table.setItem(row, 1, QTableWidgetItem(entry.started_at))
                duration = "—" if entry.duration_ms is None else f"{entry.duration_ms} ms"
                table.setItem(row, 2, QTableWidgetItem(duration))
                backup_text = "\n".join(backup.path for backup in entry.backups) or "—"
                table.setItem(row, 3, QTableWidgetItem(backup_text))
                table.setItem(row, 4, QTableWidgetItem(entry.error or "—"))
            if not history:
                table.setEnabled(False)
            dialog_layout.addWidget(table, 1)
            close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            close.rejected.connect(dialog.reject)
            close.accepted.connect(dialog.accept)
            dialog_layout.addWidget(close)
            dialog.exec()

        def _resolve_selected(self) -> None:
            row_index = self.table.currentRow()
            view = self.controller.current_view
            if row_index < 0 or view is None:
                QMessageBox.information(self, "Aucun document", "Sélectionnez un document Word.")
                return
            association = view.rows[row_index].association
            if association.status.value != "Ambiguous":
                QMessageBox.information(
                    self,
                    "Association déjà déterminée",
                    "Cette ligne ne contient pas plusieurs candidats à départager.",
                )
                return
            choices = [str(candidate.pdf_path) for candidate in association.candidates]
            selected, accepted = QInputDialog.getItem(
                self,
                "Choisir le PDF associé",
                "Candidats :",
                choices,
                0,
                False,
            )
            if not accepted:
                return
            try:
                updated = self.controller.resolve_row(row_index, choices.index(selected))
            except Exception as error:
                QMessageBox.critical(self, "Association impossible", str(error))
                return
            resolved = updated.rows[row_index]
            self.table.item(row_index, 0).setText(resolved.association.status.value)
            self.table.item(row_index, 2).setText(str(resolved.pdf_path or "—"))
            self.table.item(row_index, 4).setText(resolved.pair_id or "À associer")
            self.summary.setText("Association mémorisée ; le document est maintenant synchronisable.")

        def _restore_selected(self) -> None:
            row = self.table.currentRow()
            if row < 0:
                QMessageBox.information(self, "Aucun document", "Sélectionnez un document Word.")
                return
            try:
                result = self.controller.restore_row(row)
            except Exception as error:
                QMessageBox.warning(self, "Restauration impossible", str(error))
                return
            if result.status == "Completed":
                self.summary.setText("Le dernier backup a été restauré ; l’état précédent a été sauvegardé.")
                QMessageBox.information(self, "Restauration terminée", "Le PDF précédent a été restauré en sécurité.")
            else:
                QMessageBox.warning(self, "Restauration non appliquée", result.error or result.status)

        def _start_sync(self, row: int, automatic: bool = False) -> None:
            if row in self._active_rows:
                return
            self._active_rows.add(row)
            self.sync_button.setEnabled(False)
            worker = SyncWorker(self.controller, row, automatic=automatic)
            self._workers.add(worker)
            worker.signals.finished.connect(lambda outcome, w=worker: self._sync_finished(w, outcome))
            worker.signals.failed.connect(lambda error, w=worker: self._sync_failed(w, error))
            QThreadPool.globalInstance().start(worker)

        def _sync_finished(self, worker: SyncWorker, outcome: SyncOutcome) -> None:
            self._workers.discard(worker)
            self._active_rows.discard(worker.index)
            self.sync_button.setEnabled(not self._active_rows)
            engine_labels = {"word-com": "Word COM", "libreoffice": "LibreOffice"}
            engine = engine_labels.get(outcome.export_engine, outcome.export_engine)
            engine_suffix = f" — moteur : {engine}" if engine else ""
            self.summary.setText(f"Synchronisation : {outcome.status.value}{engine_suffix}")
            if worker.automatic:
                return
            if outcome.status.value in {"Conflict", "Failed"}:
                QMessageBox.warning(self, "Synchronisation non appliquée", outcome.error or outcome.status.value)
            elif outcome.status.value == "CompletedWithWarnings":
                QMessageBox.information(self, "PDF mis à jour", "Le PDF est à jour, mais certaines annotations sont à vérifier.")
            else:
                QMessageBox.information(self, "PDF mis à jour", "Le PDF et ses annotations ont été mis à jour.")

        def _sync_failed(self, worker: SyncWorker, error: str) -> None:
            self._workers.discard(worker)
            self._active_rows.discard(worker.index)
            self.sync_button.setEnabled(not self._active_rows)
            if worker.automatic:
                self.summary.setText(f"Synchronisation automatique : échec — {error}")
                return
            QMessageBox.critical(self, "Erreur", error)

        def closeEvent(self, event) -> None:  # pragma: no cover - Qt callback
            if self.keep_in_tray and not self.quit_requested:
                self.hide()
                event.ignore()
            else:
                event.accept()

    app = QApplication(sys.argv)
    app.setApplicationName("WordPdfSync")
    tray_available = QSystemTrayIcon.isSystemTrayAvailable()
    app.setQuitOnLastWindowClosed(not tray_available)
    data_dir = application_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    repository = HistoryRepository(data_dir / "history.sqlite3")
    service = SyncService(
        repository,
        FallbackWordExporter(
            ComWordExporter(),
            LibreOfficeExporter(temp_root=data_dir / "temp"),
        ),
        data_dir / "backups",
        temp_root=data_dir / "temp",
    )
    window = MainWindow(
        DesktopController(repository, sync_service=service),
        repository,
        keep_in_tray=tray_available,
    )

    tray = None
    if tray_available:
        tray = QSystemTrayIcon(window)
        tray.setIcon(app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
        tray.setToolTip("WordPdfSync")
        menu = QMenu()
        show_action = QAction("Ouvrir WordPdfSync", menu)
        show_action.triggered.connect(window.show)
        menu.addAction(show_action)
        pause_action = QAction("Mettre en pause", menu)
        pause_action.setCheckable(True)
        pause_action.toggled.connect(window.controller.set_paused)
        pause_action.toggled.connect(
            lambda paused: window.pause.setText("Reprendre" if paused else "Mettre en pause")
        )
        menu.addAction(pause_action)
        menu.addSeparator()
        startup_action = QAction("Démarrer avec Windows", menu)
        startup_action.setCheckable(True)
        startup_action.setChecked(startup_enabled())

        def toggle_startup(enabled: bool) -> None:
            try:
                set_startup_enabled(enabled)
            except Exception as error:
                startup_action.blockSignals(True)
                startup_action.setChecked(not enabled)
                startup_action.blockSignals(False)
                QMessageBox.warning(window, "Démarrage Windows", str(error))

        startup_action.toggled.connect(toggle_startup)
        menu.addAction(startup_action)
        menu.addSeparator()
        quit_action = QAction("Quitter", menu)

        def quit_application() -> None:
            window.quit_requested = True
            app.quit()

        quit_action.triggered.connect(quit_application)
        menu.addAction(quit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda reason: window.show() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        tray.show()

    app.aboutToQuit.connect(repository.close)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
