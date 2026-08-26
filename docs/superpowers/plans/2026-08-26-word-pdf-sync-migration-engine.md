# WordPdfSync Migration Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and verify the standalone local engine that migrates supported PDF annotations from an old annotated PDF to a newly exported PDF using explainable text and geometry matching.

**Architecture:** A pure domain/matching core will consume immutable PDF snapshots and return a per-annotation migration report. PDF adapters will isolate pypdf/pdfplumber/pikepdf details; the writer will create a new annotated PDF only after matching and validation succeed. File replacement will be a separate transactional boundary so the engine can be tested without Word, Acrobat, the watcher, or the UI.

**Tech Stack:** Python 3.11+, pypdf 6.x, pdfplumber 0.11.x, pikepdf 10.x, pytest, reportlab for synthetic fixtures, Poppler for optional rendered verification, and standard-library `dataclasses`, `hashlib`, `pathlib`, `tempfile`, and `shutil`.

**Spec:** `docs/superpowers/specs/2026-08-26-word-pdf-sync-design.md`

## Global Constraints

- Plateforme cible : Windows 10/11 x64.
- L’application est locale, sans serveur, sans télémétrie et sans analyse distante.
- Le Word reste la source éditable et ne doit jamais être modifié, supprimé ou écrasé.
- Aucun état ne permet la suppression silencieuse d’une annotation.
- Le PDF courant est remplacé uniquement après migration suffisamment sûre, backup vérifié et absence de conflit.
- Les temporaires applicatifs sont limités à `%LOCALAPPDATA%\\WordPdfSync\\temp`.
- Les annotations MVP sont : highlight, underline, strikeout et commentaire simple.
- Les résultats d’annotation sont `Migrated`, `NeedsReview`, `Orphaned`, `Unsupported` ou `Conflict`.
- Chaque synchronisation conserve les quatre hashes SHA-256 demandés : ancien/nouveau Word et ancien/nouveau PDF.
- Les logs ne contiennent pas les pages complètes de cours.
- Le moteur est testable indépendamment de l’UI, de Word et du watcher.

---

### Task 1: Scaffold the Python package and deterministic test harness

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `src/wordpdfsync/__init__.py`
- Create: `src/wordpdfsync/py.typed`
- Create: `tests/test_package.py`
- Create: `tests/conftest.py`
- Create: `scripts/test.ps1`

**Interfaces:**
- Produces an importable `wordpdfsync` package and a single supported test command: `python -m pytest -q`.
- Exposes package version through `wordpdfsync.__version__`.

- [ ] **Step 1: Write the failing package smoke test**

```python
from wordpdfsync import __version__


def test_package_has_version():
    assert __version__
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest tests/test_package.py -q`

Expected: collection fails because the `wordpdfsync` package and test configuration do not exist.

- [ ] **Step 3: Add the minimal package and project metadata**

Configure `pyproject.toml` with `requires-python = ">=3.11"`, runtime dependencies `pypdf>=6.10,<7`, `pdfplumber>=0.11,<1`, `pikepdf>=10.12,<11`, and development dependencies `pytest>=8,<9`, `pytest-cov>=6,<7`, and `reportlab>=4,<5`. Set the build backend to `setuptools.build_meta`, use `src` layout, and set pytest’s `pythonpath` to `src`.

Set `wordpdfsync.__version__ = "0.1.0"`. Ignore `.venv/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `build/`, `dist/`, `*.log`, `*.sqlite3`, `*.db`, `tmp/`, and user backup directories.

- [ ] **Step 4: Run the test and verify it passes**

Run: `python -m pytest tests/test_package.py -q`

Expected: `1 passed`.

- [ ] **Step 5: Commit the scaffold**

```bash
git add pyproject.toml .gitignore src/wordpdfsync tests scripts/test.ps1
git commit -m "build: scaffold WordPdfSync migration package"
```

### Task 2: Capture the PDF library capability decision

**Files:**
- Create: `docs/technical-decisions/pdf-library.md`
- Create: `tools/pdf_capability_probe.py`
- Create: `tests/test_pdf_capability_probe.py`

**Interfaces:**
- `tools/pdf_capability_probe.py` exposes `run_probe() -> dict[str, object]` and prints JSON when executed as a script.
- The probe creates PDFs in `io.BytesIO`, so it does not alter user files.
- The report records installed versions, annotation read/write capability, QuadPoints round-trip, color, opacity, comments, `/NM`, `/AP` presence, and whether high-level underline/strikeout builders exist.

- [ ] **Step 1: Write probe assertions for the currently verified pypdf behavior**

```python
def test_pypdf_probe_round_trips_quadpoints_and_properties():
    result = run_probe()

    assert result["pypdf"]["highlight_quadpoints_roundtrip"] is True
    assert result["pypdf"]["custom_color_roundtrip"] is True
    assert result["pypdf"]["opacity_roundtrip"] is True
    assert result["pypdf"]["contents_roundtrip"] is True
    assert result["pypdf"]["underline_builder"] is False
    assert result["pypdf"]["strikeout_builder"] is False
```

- [ ] **Step 2: Run the probe test to verify the capability report is missing**

Run: `python -m pytest tests/test_pdf_capability_probe.py -q`

Expected: collection fails because `tools.pdf_capability_probe` is not implemented.

- [ ] **Step 3: Implement the in-memory probe**

Generate a one-page ReportLab PDF, add a highlight through pypdf’s public builder, add underline and strikeout through raw annotation dictionaries, attach `/C`, `/CA`, `/Contents`, `/T`, `/NM`, and then reopen the bytes with `PdfReader`. Inspect the current installed modules with `importlib.util.find_spec`; do not install a dependency from the probe.

- [ ] **Step 4: Write the technical decision document from measured results**

Document the three backends, their responsibilities, licensing implications, known limitations, the exact probe output, and the rule that all unsupported types are reported rather than silently approximated. Include links to the official pypdf, pikepdf and PyMuPDF documentation and state that PyMuPDF remains an optional adapter until its AGPL/commercial licensing choice is explicit.

- [ ] **Step 5: Run the probe and commit the decision**

Run: `python tools/pdf_capability_probe.py` and `python -m pytest tests/test_pdf_capability_probe.py -q`

Expected: JSON reports the measured capabilities and all tests pass.

```bash
git add docs/technical-decisions/pdf-library.md tools/pdf_capability_probe.py tests/test_pdf_capability_probe.py
git commit -m "docs: record PDF library capability decision"
```

### Task 3: Define immutable domain models and text normalization

**Files:**
- Create: `src/wordpdfsync/domain/models.py`
- Create: `src/wordpdfsync/domain/normalization.py`
- Create: `src/wordpdfsync/domain/__init__.py`
- Create: `tests/domain/test_normalization.py`
- Create: `tests/domain/test_models.py`

**Interfaces:**
- `normalize_text(value: str) -> str` performs Unicode normalization, whitespace normalization, and conservative punctuation normalization without removing Greek letters, accents, arrows, units, or medical symbols.
- `AnnotationStatus` is a string enum with `Migrated`, `NeedsReview`, `Orphaned`, `Unsupported`, and `Conflict`.
- `Quad` stores four `(x, y)` points in PDF coordinates; `TextSpan` stores page, text, bbox, line/block/word indices; `AnnotationSnapshot` stores immutable old-PDF properties; `CandidateMatch` stores target page, quads, score, margin and score details; `AnnotationResult` stores one final status and candidates.

- [ ] **Step 1: Write normalization and model tests**

```python
def test_normalization_preserves_medical_symbols_and_accents():
    assert normalize_text("β-bloquant   : 5 mg/m² → efficacité") == "β-bloquant : 5 mg/m² → efficacité"


def test_normalization_is_casefolded_but_not_symbol_stripped():
    assert normalize_text("Échographie α") == "échographie α"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/domain -q`

Expected: import errors for `wordpdfsync.domain`.

- [ ] **Step 3: Implement the dataclasses and normalization**

Use frozen dataclasses for snapshots and results. Represent scores as `float` in `[0.0, 1.0]`, preserve the component breakdown as `dict[str, float]`, and reject invalid QuadPoints lengths with `ValueError`. Normalize with `unicodedata.normalize("NFKC", value)`, casefolding, and a regex that collapses whitespace only.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python -m pytest tests/domain -q`

Expected: all domain tests pass.

- [ ] **Step 5: Commit the domain contract**

```bash
git add src/wordpdfsync/domain tests/domain
git commit -m "feat: add migration domain models and normalization"
```

### Task 4: Implement PDF text indexing and annotation extraction

**Files:**
- Create: `src/wordpdfsync/pdf/text_index.py`
- Create: `src/wordpdfsync/pdf/annotation_reader.py`
- Create: `src/wordpdfsync/pdf/backend.py`
- Create: `src/wordpdfsync/pdf/__init__.py`
- Create: `tests/pdf/test_text_index.py`
- Create: `tests/pdf/test_annotation_reader.py`
- Create: `tests/fixtures/build_pdf.py`

**Interfaces:**
- `PdfTextIndexer.index(pdf_bytes: bytes) -> tuple[PageTextIndex, ...]` uses pdfplumber words and stores page dimensions, blocks, words, normalized text and bounding boxes.
- `PageTextIndex.text_for_quad(quad: Quad) -> str` returns text whose word boxes overlap the quad.
- `PdfAnnotationReader.extract(pdf_bytes: bytes) -> tuple[AnnotationSnapshot, ...]` reads `/Annots` without discarding unknown keys.
- `build_text_pdf(lines: list[str]) -> bytes` and `build_annotated_pdf(lines: list[str], annotations: list[dict]) -> bytes` create small deterministic fixtures in memory or a pytest temporary directory.
- `write_fixture(path: Path, content: bytes) -> Path` writes only to a caller-provided pytest temporary path and returns that path.

- [ ] **Step 1: Write tests for words, multilines and raw annotation properties**

```python
def test_index_returns_words_with_geometry(sample_pdf):
    index = PdfTextIndexer().index(sample_pdf)
    words = index[0].words
    assert [word.text for word in words] == ["Traitement", "initial", "recommandé"]
    assert all(word.bbox.width > 0 for word in words)


def test_reader_preserves_quadpoints_color_opacity_and_contents(annotated_pdf):
    annotations = PdfAnnotationReader().extract(annotated_pdf)
    highlight = annotations[0]
    assert highlight.subtype == "Highlight"
    assert len(highlight.quads) == 1
    assert highlight.color == (0.1, 0.2, 0.9)
    assert highlight.opacity == 0.42
    assert highlight.contents == "Commentaire"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/pdf -q`

Expected: import errors for the indexer, reader and fixture builder.

- [ ] **Step 3: Implement the text index**

Use `pdfplumber.open(io.BytesIO(pdf_bytes))`, read `page.extract_words(keep_blank_chars=False, use_text_flow=False)`, and map each word’s `x0`, `top`, `x1`, `bottom` into a common immutable bbox representation. Keep page-local order and line/block metadata. Convert PDF bottom-origin QuadPoints to pdfplumber’s top-origin values in one named helper and test it separately.

- [ ] **Step 4: Implement the annotation reader**

Use pypdf’s `PdfReader` and inspect each page `/Annots`. Extract `/Subtype`, `/Rect`, `/QuadPoints`, `/C`, `/CA`, `/Contents`, `/T`, `/M`, `/NM`, `/Subj`, `/F`, `/IRT`, `/Popup`, and `/AP` references when present. Store a serialized raw dictionary snapshot for diagnostics, but never log page text or full stream contents.

- [ ] **Step 5: Run the tests and commit**

Run: `python -m pytest tests/pdf -q`

Expected: all text-index and annotation-reader tests pass.

```bash
git add src/wordpdfsync/pdf tests/pdf tests/fixtures
git commit -m "feat: index PDF text and extract annotation snapshots"
```

### Task 5: Build anchors and the explainable candidate matcher

**Files:**
- Create: `src/wordpdfsync/migration/anchors.py`
- Create: `src/wordpdfsync/migration/scoring.py`
- Create: `src/wordpdfsync/migration/matcher.py`
- Create: `src/wordpdfsync/migration/__init__.py`
- Create: `tests/migration/test_anchors.py`
- Create: `tests/migration/test_matcher.py`

**Interfaces:**
- `build_anchor(annotation: AnnotationSnapshot, old_index: tuple[PageTextIndex, ...], context_words: int = 12) -> AnnotationAnchor` derives exact text, normalized text, previous/next context, nearby heading and image/drawing hint.
- `AnnotationMatcher.match(anchor: AnnotationAnchor, new_index: tuple[PageTextIndex, ...]) -> tuple[CandidateMatch, ...]` returns candidates sorted by descending score.
- `ConfidenceScorer.score(anchor: AnnotationAnchor, candidate: TextCandidate) -> CandidateMatch` returns a normalized score plus named components.
- Initial thresholds are `auto_threshold=0.90`, `review_threshold=0.70`, and `minimum_margin=0.10`, configurable through `MatcherConfig`.

- [ ] **Step 1: Write tests for the required matching cases**

```python
def test_insertion_before_annotation_is_found_by_text(old_and_new_indexes):
    old_index, new_index, annotation = old_and_new_indexes("insert-before")
    anchor = build_anchor(annotation, old_index)
    candidates = AnnotationMatcher().match(anchor, new_index)
    assert candidates[0].score >= 0.90
    assert candidates[0].page_number == 1


def test_deleted_text_is_orphaned(old_and_new_indexes):
    old_index, new_index, annotation = old_and_new_indexes("deleted")
    anchor = build_anchor(annotation, old_index)
    assert AnnotationMatcher().classify(anchor, new_index).status == AnnotationStatus.ORPHANED


def test_duplicate_with_equal_context_requires_review(old_and_new_indexes):
    old_index, new_index, annotation = old_and_new_indexes("ambiguous-duplicate")
    anchor = build_anchor(annotation, old_index)
    result = AnnotationMatcher().classify(anchor, new_index)
    assert result.status == AnnotationStatus.NEEDS_REVIEW
    assert len(result.candidates) >= 2
```

- [ ] **Step 2: Run the matcher tests to verify they fail**

Run: `python -m pytest tests/migration/test_anchors.py tests/migration/test_matcher.py -q`

Expected: import errors for anchor and matcher modules.

- [ ] **Step 3: Implement anchor construction**

Resolve words overlapping each old QuadPoints quad, preserve their original order, and build context windows from the page index. Store both exact text and normalized text. Detect a nearby heading conservatively from a larger font or a short standalone line when that metadata exists; otherwise leave the heading empty and award no heading points.

- [ ] **Step 4: Implement candidate generation and scoring**

Generate exact normalized substring candidates first, then token-sequence and `difflib.SequenceMatcher` candidates. Score exact text, previous context, next context, heading, and position as separate components. Use page/position only as secondary signals. Keep the top candidates until the score gap and ambiguity policy can be evaluated.

- [ ] **Step 5: Implement classification and verify all matcher tests pass**

Return `Migrated` only when the top score is at least `0.90` and exceeds the second score by at least `0.10`. Return `NeedsReview` for plausible but ambiguous candidates at or above `0.70`; return `Orphaned` otherwise. Include a human-readable explanation such as `texte exact +40, contexte suivant +20` in the result.

Run: `python -m pytest tests/migration/test_anchors.py tests/migration/test_matcher.py -q`

Expected: all matcher tests pass.

- [ ] **Step 6: Commit the matcher**

```bash
git add src/wordpdfsync/migration tests/migration
git commit -m "feat: add explainable annotation matching"
```

### Task 6: Recreate supported annotations and validate the output PDF

**Files:**
- Create: `src/wordpdfsync/pdf/annotation_writer.py`
- Create: `src/wordpdfsync/pdf/validator.py`
- Create: `tests/pdf/test_annotation_writer.py`
- Create: `tests/pdf/test_validator.py`

**Interfaces:**
- `AnnotationWriter.write(base_pdf: bytes, results: tuple[AnnotationResult, ...]) -> bytes` returns a new PDF and writes only `Migrated` annotations.
- Each `AnnotationResult` carries its `source: AnnotationSnapshot | None` so the writer can preserve source properties without hidden global state.
- `AnnotationWriter` supports `Highlight`, `Underline`, `StrikeOut`, and simple `Text` comments.
- `PdfValidator.validate(pdf_bytes: bytes, expected: tuple[AnnotationResult, ...]) -> ValidationReport` reopens the output, counts annotations by internal ID, checks critical fields and reports unsupported or unresolved results.

- [ ] **Step 1: Write round-trip tests for all four MVP types**

```python
def test_writer_recreates_multiline_highlight_with_one_quad_per_line(annotated_fixture):
    result = migrated_result_for(annotated_fixture, subtype="Highlight", lines=2)
    output = AnnotationWriter().write(annotated_fixture.base_pdf, (result,))
    actual = PdfAnnotationReader().extract(output)
    assert len(actual[0].quads) == 2
    assert actual[0].color == annotated_fixture.color
    assert actual[0].opacity == annotated_fixture.opacity


def test_validator_rejects_missing_migrated_annotation(plain_pdf):
    report = PdfValidator().validate(plain_pdf, (migrated_result_without_output(),))
    assert report.valid is False
    assert report.missing_ids == ("wps-test-1",)
```

- [ ] **Step 2: Run the writer tests to verify they fail**

Run: `python -m pytest tests/pdf/test_annotation_writer.py tests/pdf/test_validator.py -q`

Expected: import errors for writer and validator.

- [ ] **Step 3: Implement QuadPoints and raw annotation dictionaries**

Create one PDF annotation per migrated result using the target page’s QuadPoints. Preserve the old `/C`, `/CA`, `/Contents`, `/T`, `/M`, `/NM`, `/Subj` and flags when valid. Build underline and strikeout with `/Subtype`, `/Rect`, `/QuadPoints`, `/C`, and `/P`; do not depend on nonexistent high-level pypdf classes. Preserve a simple comment’s content and parent relationship when it is representable.

- [ ] **Step 4: Implement output validation**

Reopen bytes with pypdf, inspect every `/Annots`, match by `/NM`, verify subtype, QuadPoints count, color, opacity and content, and ensure every old annotation has an explicit status. Validate that the PDF has at least one page and that pypdf can read every page. Never mark a result migrated merely because writing completed.

- [ ] **Step 5: Run tests, optionally render with Poppler, and commit**

Run: `python -m pytest tests/pdf -q`

Expected: all PDF writer/validator tests pass. For each fixture, write only under `tmp/pdfs/`, run `pdftoppm -png`, and inspect that highlights align with the selected text.

```bash
git add src/wordpdfsync/pdf tests/pdf
git commit -m "feat: recreate and validate MVP PDF annotations"
```

### Task 7: Assemble the pure migration engine and JSON report

**Files:**
- Create: `src/wordpdfsync/migration/engine.py`
- Create: `src/wordpdfsync/migration/report.py`
- Create: `src/wordpdfsync/cli.py`
- Create: `tests/migration/test_engine.py`
- Create: `tests/migration/test_regression_cases.py`
- Create: `fixtures/regressions/README.md`

**Interfaces:**
- `MigrationEngine.migrate(old_pdf: bytes, new_pdf: bytes) -> MigrationReport` runs extraction, indexing, anchoring, matching, writing and validation without touching disk.
- `MigrationReport.to_json() -> str` serializes counts, duration, status, per-annotation score details and validation errors without full page text.
- CLI command: `python -m wordpdfsync.cli migrate OLD.pdf NEW.pdf --output OUTPUT.pdf --report REPORT.json`.

- [ ] **Step 1: Write end-to-end tests for the pure-engine regression scenarios**

```python
@pytest.mark.parametrize("case", [
    "identical", "append-end", "insert-start", "insert-pages-middle",
    "duplicate-context", "ambiguous-duplicate", "deleted-text",
    "image-moved", "image-deleted", "corrupt-new-pdf",
])
def test_regression_case_has_no_silent_annotation_loss(case, regression_case):
    report = MigrationEngine().migrate(regression_case.old_pdf, regression_case.new_pdf)
    assert report.unaccounted_annotation_ids == ()
    assert report.status in {"Completed", "CompletedWithWarnings", "Conflict", "Failed"}
```

- [ ] **Step 2: Run the end-to-end tests to verify they fail**

Run: `python -m pytest tests/migration/test_engine.py tests/migration/test_regression_cases.py -q`

Expected: import errors for `MigrationEngine` and missing regression fixtures.

- [ ] **Step 3: Implement orchestration with immutable stage results**

Run stages in the fixed order `ExtractingAnnotations`, `IndexingNewPdf`, `Matching`, `Validating`. If the new PDF cannot be parsed, return `Failed` with the old PDF untouched. If matching produces review/orphan/unsupported results, produce a report and allow the caller to decide whether replacement is permitted.

- [ ] **Step 4: Add the CLI and regression fixture manifest**

The CLI must refuse to overwrite the input old PDF, write output to a distinct path, return exit code `0` only for a valid migration, return exit code `2` for warnings, and return exit code `1` for failure or conflict. `fixtures/regressions/README.md` documents each `old.pdf`, `new.pdf`, and `expected_annotations.json` fixture.

- [ ] **Step 5: Run the full migration suite and commit**

Run: `python -m pytest -q`

Expected: all unit and end-to-end tests pass, and the CLI produces a report with every old annotation accounted for.

```bash
git add src/wordpdfsync/migration src/wordpdfsync/cli.py tests/migration fixtures/regressions
git commit -m "feat: assemble standalone PDF migration engine"
```

### Task 8: Add transactional filesystem replacement, hashes and rollback primitives

**Files:**
- Create: `src/wordpdfsync/safety/hashing.py`
- Create: `src/wordpdfsync/safety/transactions.py`
- Create: `src/wordpdfsync/safety/backups.py`
- Create: `src/wordpdfsync/safety/__init__.py`
- Create: `tests/safety/test_hashing.py`
- Create: `tests/safety/test_transactions.py`
- Create: `tests/safety/test_backups.py`

**Interfaces:**
- `sha256_file(path: Path) -> str` returns a lowercase 64-character SHA-256 digest.
- `atomic_replace_pdf(current: Path, candidate: Path, expected_current_hash: str, backup_dir: Path) -> TransactionResult` refuses replacement when the current hash differs, copies a verified backup, replaces on the same volume, and reopens the result.
- `restore_backup(backup: Path, current: Path, expected_current_hash: str, backup_dir: Path) -> TransactionResult` backs up the current version before rollback.
- `TransactionResult` records status, old/new/backup hashes and paths.

- [ ] **Step 1: Write safety tests**

```python
from fixtures.build_pdf import build_text_pdf, write_fixture


def test_replace_refuses_external_change(tmp_path):
    current = write_fixture(tmp_path / "course.pdf", build_text_pdf(["old"]))
    candidate = write_fixture(tmp_path / "course.new.pdf", build_text_pdf(["new"]))
    expected = sha256_file(current)
    current.write_bytes(b"changed-externally")
    result = atomic_replace_pdf(current, candidate, expected, tmp_path / "backups")
    assert result.status == "Conflict"
    assert current.read_bytes() == b"changed-externally"


def test_replace_creates_verified_backup(tmp_path):
    current = write_fixture(tmp_path / "course.pdf", build_text_pdf(["old"]))
    candidate = write_fixture(tmp_path / "course.new.pdf", build_text_pdf(["new"]))
    result = atomic_replace_pdf(current, candidate, sha256_file(current), tmp_path / "backups")
    assert result.status == "Completed"
    assert current.read_bytes() == b"new"
    assert Path(result.backup_path).read_bytes() == b"old"
```

- [ ] **Step 2: Run safety tests to verify they fail**

Run: `python -m pytest tests/safety -q`

Expected: import errors for hashing and transaction modules.

- [ ] **Step 3: Implement hash and backup primitives**

Read files in binary chunks, create backups in a controlled directory, flush and close the backup before verifying its hash, and use unique filenames containing timestamp plus original hash prefix. Never use a workspace-root recursive delete or an unresolved glob for cleanup.

- [ ] **Step 4: Implement conflict-checked atomic replacement**

Take the expected hash immediately before replacement, compare it again after acquiring the operation lock, create and verify the backup, move the candidate into the same directory with `os.replace`, then hash and reopen the result. On any failure, leave the current file in place and preserve candidate and backup for diagnosis.

- [ ] **Step 5: Run safety tests and commit**

Run: `python -m pytest tests/safety -q`

Expected: all safety tests pass, including candidate corruption and rollback cases.

```bash
git add src/wordpdfsync/safety tests/safety
git commit -m "feat: add hash-checked PDF replacement and rollback primitives"
```

### Task 9: Finalize the migration-engine milestone documentation and verification

**Files:**
- Modify: `README.md`
- Create: `docs/migration-engine.md`
- Modify: `scripts/test.ps1`
- Create: `scripts/verify_migration.ps1`

**Interfaces:**
- `README.md` explains local setup, the standalone migration CLI, supported annotation types, safety guarantees and known limitations.
- `scripts/verify_migration.ps1` runs the full suite, builds the synthetic fixtures, runs the CLI, validates the JSON report and checks that no test writes outside `tmp/pdfs/`.

- [ ] **Step 1: Write documentation verification checks**

```powershell
$required = @(
  'Word', 'PDF', 'annotations', 'backup', 'rollback',
  'NeedsReview', 'Orphaned', 'no cloud upload'
)
$readme = Get-Content -Raw 'README.md'
foreach ($term in $required) {
  if ($readme -notmatch [regex]::Escape($term)) { throw "Missing README term: $term" }
}
```

- [ ] **Step 2: Run the verification script before documentation changes**

Run: `pwsh -File scripts/verify_migration.ps1`

Expected: it fails because the README, milestone guide and verification steps are not complete.

- [ ] **Step 3: Write user and developer documentation**

Document the exact CLI invocation, output/report semantics, supported and unsupported types, score interpretation, recovery behavior, and the fact that this milestone does not yet automate Word export or filesystem watching.

- [ ] **Step 4: Run final verification**

Run: `python -m pytest -q` and `pwsh -File scripts/verify_migration.ps1`

Expected: all tests pass, the synthetic demonstration produces a readable PDF, every old annotation has an explicit result, and the verification script exits `0`.

- [ ] **Step 5: Commit the milestone**

```bash
git add README.md docs/migration-engine.md scripts/test.ps1 scripts/verify_migration.ps1
git commit -m "docs: document and verify migration engine milestone"
```

## Milestone acceptance criteria

The migration-engine sub-project is complete only when all of the following are true:

1. The identical-PDF case preserves every supported annotation.
2. Text inserted before an annotation and pages inserted in the middle still migrate the following annotations.
3. Deleted text becomes `Orphaned` or `NeedsReview`, never silently disappears.
4. Duplicate text with ambiguous context becomes `NeedsReview`.
5. Highlights use one QuadPoints group per line and preserve custom color and opacity in the round trip.
6. Underline, strikeout and simple comments are recreated and validated.
7. Corrupt output, failed export input, external PDF changes and candidate replacement races leave the active PDF intact.
8. Every migration produces explainable per-annotation scores and a JSON report.
9. The full test suite passes on Windows with the bundled Poppler runtime available.
10. The repository contains no user course files, generated backups, build output or logs.

After this milestone passes, create separate implementation plans for Word COM export, watcher/conflict detection, SQLite/history, PySide6/tray, and Windows packaging. Each subsequent plan must consume this engine through its public interfaces and must not move matching logic into UI or COM code.
