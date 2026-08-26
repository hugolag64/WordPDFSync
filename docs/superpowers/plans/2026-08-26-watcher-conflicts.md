# Watcher and Conflict Detection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or **superpowers:executing-plans** to implement this plan task-by-task. Steps use checkbox syntax.

**Goal:** Add deterministic local folder watching, Word temporary-file filtering, event debouncing and PDF conflict detection.

**Architecture:** The watcher scans file metadata and emits immutable events; a debounce queue collapses noisy saves by path; a conflict guard reuses the existing SHA-256 helper immediately before replacement. No component starts Word, writes PDFs, touches SQLite or depends on Qt.

**Tech Stack:** Python 3.11+, pathlib, dataclasses, enum, time, typing, existing wordpdfsync.safety.hashing, pytest.

**Spec:** docs/superpowers/specs/2026-08-26-watcher-conflicts-design.md

## Global Constraints

- Plateforme cible : Windows 10/11 x64.
- L’application reste locale, sans serveur, sans télémétrie et sans upload.
- Le premier scan ne déclenche aucun traitement.
- Les fichiers Word temporaires commençant par ~$ et les extensions .tmp, .asd, .wbk et .bak sont ignorés.
- Les événements sont immuables, triés et testables sans événements OS réels.
- Un conflit PDF ne doit jamais écraser le PDF courant.
- Les tests utilisent uniquement tmp_path.

---

### Task 1: Define watcher models and Word temporary-file filtering

**Files:**
- Create: src/wordpdfsync/watcher/__init__.py
- Create: src/wordpdfsync/watcher/models.py
- Create: src/wordpdfsync/watcher/filters.py
- Test: tests/watcher/test_models.py

**Interfaces:**
- FileChangeKind is a string enum with CREATED, MODIFIED and DELETED.
- Frozen FileState fields: path: Path, size: int, mtime_ns: int.
- Frozen WatchEvent fields: path: Path, kind: FileChangeKind, timestamp: float.
- is_ignored_word_file(path: Path) -> bool ignores the specified Word temporary names and extensions case-insensitively.

- [ ] Step 1: Write tests for enum values, frozen events and ignored/non-ignored names.
- [ ] Step 2: Run .venv\Scripts\python.exe -m pytest tests/watcher/test_models.py -q and verify collection fails because watcher is absent.
- [ ] Step 3: Implement models and the pure filename filter.
- [ ] Step 4: Run focused tests and expect all to pass.
- [ ] Step 5: Commit with git add src/wordpdfsync/watcher tests/watcher/test_models.py and git commit -m "feat: define watcher events and filters".

### Task 2: Implement the deterministic polling watcher

**Files:**
- Create: src/wordpdfsync/watcher/polling.py
- Test: tests/watcher/test_polling.py

**Interfaces:**
- PollingWatcher(root: Path, extension: str = ".docx", clock: Callable[[], float] | None = None) exposes scan() -> tuple[WatchEvent, ...].
- It recursively scans root, compares FileState values, ignores filtered files, emits no events on the first scan, and emits Created/Modified/Deleted on later scans sorted by path.

- [ ] Step 1: Write tests for first-scan baseline, changed size/mtime, new file, deleted file and ignored ~$ file.
- [ ] Step 2: Run the focused tests and verify the missing polling module failure.
- [ ] Step 3: Implement a pathlib.rglob scan using only files with the configured extension, storing a private dict of FileState.
- [ ] Step 4: Run watcher model and polling tests; expect all to pass.
- [ ] Step 5: Commit with git add src/wordpdfsync/watcher/polling.py tests/watcher/test_polling.py and git commit -m "feat: add deterministic polling watcher".

### Task 3: Implement the debounce queue

**Files:**
- Create: src/wordpdfsync/watcher/debounce.py
- Test: tests/watcher/test_debounce.py

**Interfaces:**
- DebounceQueue(delay_seconds: float) exposes push(event: WatchEvent) -> None and ready(now: float | None = None) -> tuple[WatchEvent, ...].
- The latest event per path replaces earlier events; a path is ready only after delay_seconds of silence; output is sorted by path.

- [ ] Step 1: Write tests for collapsing three events for one path, retaining independent paths and withholding events before the deadline.
- [ ] Step 2: Run focused tests and verify the missing debounce module failure.
- [ ] Step 3: Implement deadline tracking with monotonic timestamps supplied by the event or ready(now).
- [ ] Step 4: Run all watcher tests; expect all to pass.
- [ ] Step 5: Commit with git add src/wordpdfsync/watcher/debounce.py tests/watcher/test_debounce.py and git commit -m "feat: debounce watcher events".

### Task 4: Add the PDF conflict guard

**Files:**
- Create: src/wordpdfsync/safety/conflicts.py
- Modify: src/wordpdfsync/safety/__init__.py
- Test: tests/safety/test_conflicts.py

**Interfaces:**
- PdfConflictGuard.snapshot(pdf_path: Path) -> str returns the existing SHA-256 file hash.
- PdfConflictGuard.assert_unchanged(pdf_path: Path, expected_sha256: str) -> None raises ConflictError if the file is absent, unreadable or has a different hash.
- ConflictError exposes pdf_path: Path, expected_sha256: str and actual_sha256: str | None, and its message contains no PDF content.

- [ ] Step 1: Write tests for matching hash, changed bytes, missing file and safe error text.
- [ ] Step 2: Run focused conflict tests and verify the missing module failure.
- [ ] Step 3: Implement the guard by calling the existing sha256_file helper and translating OSError/hash mismatch into ConflictError.
- [ ] Step 4: Run safety plus watcher tests; expect all to pass.
- [ ] Step 5: Commit with git add src/wordpdfsync/safety/conflicts.py src/wordpdfsync/safety/__init__.py tests/safety/test_conflicts.py and git commit -m "feat: guard PDF replacement against conflicts".

### Task 5: Document and verify the watcher milestone

**Files:**
- Create: docs/watcher-conflicts.md
- Create: scripts/verify_watcher.ps1
- Modify: README.md
- Test: tests/watcher/test_documentation.py

- [ ] Step 1: Write tests asserting the guide documents polling, debounce, Word temporary files, SHA-256 and ConflictError.
- [ ] Step 2: Run the documentation tests and verify they fail before the guide exists.
- [ ] Step 3: Add the guide, README link/summary and a PowerShell verification script that runs pytest, imports PollingWatcher/DebounceQueue/PdfConflictGuard and never starts Word.
- [ ] Step 4: Run the full suite, verify_migration.ps1, verify_word_export.ps1, verify_watcher.ps1 and git diff --check.
- [ ] Step 5: Commit with git add docs/watcher-conflicts.md scripts/verify_watcher.ps1 README.md tests/watcher/test_documentation.py and git commit -m "docs: document watcher and conflict handling".

## Acceptance Criteria

1. First scan is quiet and later changes are emitted deterministically.
2. Word temporary files never trigger a watcher event.
3. Debounce collapses noisy saves without delaying unrelated paths.
4. PDF hash changes raise ConflictError before replacement.
5. All existing migration and Word export tests remain green.
6. The new verification script passes without Word Desktop.
