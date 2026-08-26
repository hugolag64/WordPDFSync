# Word COM PDF Export Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or **superpowers:executing-plans** to implement this plan task-by-task. Steps use checkbox syntax.

**Goal:** Add a testable Windows Word COM adapter that exports a stable Word document to a verified temporary PDF without modifying the source document.

**Architecture:** The word package separates public contracts, file stability, COM runtime loading and Word automation. ComWordExporter receives an injectable ComRuntime, so production lazily uses pywin32 while tests use deterministic fake COM objects on any platform. The adapter returns a verified PDF or a structured WordExportError; it does not perform migration, replacement, watching or UI orchestration.

**Tech Stack:** Python 3.11+, standard-library pathlib/dataclasses/enum/protocols/time/typing, pypdf 6.x, pytest 8.x, and optional Windows COM through pywin32.

**Spec:** docs/superpowers/specs/2026-08-26-word-com-export-design.md

## Global Constraints

- Plateforme cible : Windows 10/11 x64 avec Microsoft Word Desktop.
- L’application reste locale, sans serveur, sans télémétrie et sans upload.
- Le document Word est toujours ouvert en lecture seule et n’est jamais modifié, supprimé ou écrasé.
- Aucune macro Word ne doit être exécutée par l’automatisation.
- Le PDF de sortie est un chemin temporaire distinct du PDF courant et doit être relu avec pypdf avant succès.
- Le runtime COM réel est importé paresseusement ; les tests ne dépendent pas de Windows ni de Word.
- Les messages d’erreur ne contiennent pas le texte complet du document ni ses pages.
- Les tests doivent être exécutables avec .venv\Scripts\python.exe -m pytest -q.

---

### Task 1: Define Word export contracts and structured failures

**Files:**
- Create: src/wordpdfsync/word/__init__.py
- Create: src/wordpdfsync/word/contracts.py
- Create: src/wordpdfsync/word/errors.py
- Test: tests/word/test_contracts.py

**Interfaces:**
- WordExportFailure is a string enum with SOURCE_NOT_FOUND, SOURCE_NOT_STABLE, WORD_UNAVAILABLE, DOCUMENT_OPEN_FAILED, EXPORT_FAILED, OUTPUT_MISSING, OUTPUT_INVALID and OUTPUT_EXISTS.
- Frozen WordExportResult fields are source_docx: Path, output_pdf: Path, source_size: int, output_size: int and duration_ms: int.
- WordExportError accepts failure: WordExportFailure, user_message: str and cause: Exception | None.
- WordExporter is a protocol with export(source_docx: Path, output_pdf: Path) -> WordExportResult.

- [ ] Step 1: Write failing tests constructing WordExportError and proving the code/message are safe, plus a test proving WordExportResult is frozen.
- [ ] Step 2: Run .venv\Scripts\python.exe -m pytest tests/word/test_contracts.py -q and verify collection fails because the word package is absent.
- [ ] Step 3: Implement the enum, frozen result, exception and protocol with no COM dependency.
- [ ] Step 4: Run the focused tests and expect 2 passed.
- [ ] Step 5: Commit with:

~~~powershell
git add src/wordpdfsync/word tests/word/test_contracts.py
git commit -m "feat: define Word export contracts"
~~~

### Task 2: Implement deterministic source-file stability checks

**Files:**
- Create: src/wordpdfsync/word/stability.py
- Test: tests/word/test_stability.py

**Interfaces:**
- Frozen FileSnapshot fields are size: int and mtime_ns: int.
- wait_for_stable_file(path: Path, samples: int = 3, interval_seconds: float = 0.5, stat_fn: Callable[[], os.stat_result] | None = None, sleep_fn: Callable[[float], None] | None = None) -> FileSnapshot.
- Missing paths raise WordExportError with SOURCE_NOT_FOUND; non-converging observations raise SOURCE_NOT_STABLE.

- [ ] Step 1: Write tests injecting three equal os.stat_result values and changing observations; assert the success snapshot and failure enum.
- [ ] Step 2: Run .venv\Scripts\python.exe -m pytest tests/word/test_stability.py -q and verify the missing-module failure.
- [ ] Step 3: Implement the loop, require samples >= 2, compare only st_size and st_mtime_ns, sleep between observations, and return the final FileSnapshot.
- [ ] Step 4: Run the stability and contract tests; expect all focused tests to pass.
- [ ] Step 5: Commit with:

~~~powershell
git add src/wordpdfsync/word/stability.py tests/word/test_stability.py
git commit -m "feat: detect stable Word source files"
~~~

### Task 3: Add the lazy pywin32 COM runtime

**Files:**
- Create: src/wordpdfsync/word/com_runtime.py
- Test: tests/word/test_com_runtime.py

**Interfaces:**
- ComRuntime protocol methods: initialize() -> None, create_application() -> object and uninitialize() -> None.
- PyWin32ComRuntime accepts an injectable module_loader and defaults to importlib.import_module.
- The real runtime imports pythoncom and win32com.client only inside methods.

- [ ] Step 1: Write a test with fake pythoncom and win32com.client modules; assert CoInitialize, DispatchEx("Word.Application") and CoUninitialize order.
- [ ] Step 2: Run .venv\Scripts\python.exe -m pytest tests/word/test_com_runtime.py -q and verify the runtime module is missing.
- [ ] Step 3: Implement lazy loading, stored pythoncom state, exact DispatchEx target and uninitialization.
- [ ] Step 4: Run the focused runtime test; expect 1 passed.
- [ ] Step 5: Commit with:

~~~powershell
git add src/wordpdfsync/word/com_runtime.py tests/word/test_com_runtime.py
git commit -m "feat: isolate lazy Word COM runtime"
~~~

### Task 4: Implement ComWordExporter and PDF validation

**Files:**
- Create: src/wordpdfsync/word/com_exporter.py
- Test: tests/word/test_com_exporter.py

**Interfaces:**
- ComWordExporter(runtime: ComRuntime | None = None, stability_samples: int = 3, stability_interval_seconds: float = 0.5) implements WordExporter.
- export(source_docx: Path, output_pdf: Path) -> WordExportResult rejects missing source and existing output, waits for stability, creates isolated Word, exports PDF and validates it with pypdf.

- [ ] Step 1: Write fake-COM tests. The fake document writes build_text_pdf(["Word export"]) in ExportAsFixedFormat. Assert Visible=False, DisplayAlerts=0, ScreenUpdating=False, AutomationSecurity=3, Open ReadOnly=True and AddToRecentFiles=False, then Close(SaveChanges=0) and Quit(SaveChanges=0). Add missing Word, invalid PDF and existing-output tests.
- [ ] Step 2: Run .venv\Scripts\python.exe -m pytest tests/word/test_com_exporter.py -q and verify the missing-module failure.
- [ ] Step 3: Configure Word safety properties. Open with FileName, ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False, Revert=False and NoEncodingDialog=True. Call ExportAsFixedFormat with ExportFormat=17, OpenAfterExport=False, OptimizeFor=0, Range=0, Item=0, CreateBookmarks=0, DocStructureTags=True, BitmapMissingFonts=True and UseISO19005_1=False. Always close the document, quit the application and uninitialize COM in nested finally blocks.
- [ ] Step 4: Map ImportError to WORD_UNAVAILABLE, open failures to DOCUMENT_OPEN_FAILED, export failures to EXPORT_FAILED, and missing/malformed output to OUTPUT_MISSING or OUTPUT_INVALID. Validate a non-empty PDF with at least one page.
- [ ] Step 5: Run .venv\Scripts\python.exe -m pytest tests/word -q; expect all Word tests to pass without pywin32 or Word.
- [ ] Step 6: Commit with:

~~~powershell
git add src/wordpdfsync/word/com_exporter.py tests/word/test_com_exporter.py
git commit -m "feat: export verified PDFs through Word COM"
~~~

### Task 5: Publish the package contract and setup documentation

**Files:**
- Modify: pyproject.toml
- Modify: README.md
- Create: docs/word-com-export.md
- Modify: src/wordpdfsync/word/__init__.py
- Test: tests/word/test_documentation.py

**Interfaces:**
- wordpdfsync.word exports ComWordExporter, WordExportError, WordExportFailure, WordExportResult and wait_for_stable_file.
- pyproject.toml declares windows = ["pywin32>=306; platform_system == 'Windows'"] as an optional extra.

- [ ] Step 1: Write tests asserting docs/word-com-export.md contains lecture seule, macro, ExportAsFixedFormat, pywin32, Word absent and PDF invalide, and pyproject.toml contains the Windows extra and pywin32.
- [ ] Step 2: Run .venv\Scripts\python.exe -m pytest tests/word/test_documentation.py -q and verify the expected failure.
- [ ] Step 3: Add the optional dependency, public exports and guide covering pip install -e ".[dev,windows]", Word prerequisites, COM safety settings, stability parameters, failure codes, temporary-output invocation and the need for Word Desktop.
- [ ] Step 4: Run .venv\Scripts\python.exe -m pytest -q; expect the existing migration-engine tests and all Word tests to pass.
- [ ] Step 5: Commit with:

~~~powershell
git add pyproject.toml README.md docs/word-com-export.md src/wordpdfsync/word/__init__.py tests/word/test_documentation.py
git commit -m "docs: document Word COM export setup and safety"
~~~

### Task 6: Verify and publish the branch

**Files:**
- Create: scripts/verify_word_export.ps1

- [ ] Step 1: Add a Windows verification script that runs pytest, imports ComWordExporter without instantiating Word, confirms the pure package remains importable and prints that live export requires Word Desktop. It must not create or modify a user document.
- [ ] Step 2: Run:

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
pwsh -File scripts\verify_migration.ps1
pwsh -File scripts\verify_word_export.ps1
git diff --check
git status --short --branch
~~~

Expected: all tests pass, both scripts exit 0 and the worktree is clean except for intentional commits.

- [ ] Step 3: Commit with:

~~~powershell
git add scripts/verify_word_export.ps1
git commit -m "test: add Word export verification script"
~~~

- [ ] Step 4: Push with git push -u origin feat/word-com-export.
- [ ] Step 5: Report compare URL https://github.com/hugolag64/WordPDFSync/compare/master...feat/word-com-export and do not merge automatically.

## Acceptance Criteria

1. A stable .docx can be exported through a fake COM runtime and the produced PDF is reopened successfully.
2. Word is invisible, silent, non-updating and macro-disabled.
3. The document is opened read-only and never saved.
4. The document, application and COM runtime are cleaned up on success or failure.
5. Missing/unstable input, unavailable Word, COM failures and invalid output map to explicit error codes.
6. pywin32 remains optional and importing wordpdfsync works without Word on CI.
7. Existing migration-engine tests remain green.
