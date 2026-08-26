"""Windows UI entry points and UI-independent controllers."""

from .controller import DesktopController, DocumentRow, HistoryEntry, ProjectView
from .qt_app import application_data_dir

__all__ = [
    "DesktopController",
    "DocumentRow",
    "HistoryEntry",
    "ProjectView",
    "application_data_dir",
]
