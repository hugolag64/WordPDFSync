# SQLite History Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or **superpowers:executing-plans** to implement this plan task-by-task. Steps use checkbox syntax.

**Goal:** Add a versioned local SQLite history repository for projects, Word/PDF pairs, sync runs, annotation mappings, backups and conflicts.

**Architecture:** A storage package owns schema migration, immutable records and parameterized repository operations. SQLite is the only persistence dependency; domain, PDF, Word and watcher packages remain unaware of SQL. The repository exposes narrow methods for the future orchestration service and makes run state/hash history auditable.

**Tech Stack:** Python 3.11+, sqlite3, pathlib, dataclasses, enum, json, uuid, datetime, pytest.

**Spec:** docs/superpowers/specs/2026-08-26-sqlite-history-design.md

## Global Constraints

- Base de données locale SQLite, sans serveur ni upload.
- Migrations versionnées et exécutées dans une transaction.
- Quatre hashes SHA-256 par run : ancien/nouveau Word et ancien/nouveau PDF.
- Chemins Unicode préservés tels quels.
- SQL paramétré, foreign_keys=ON et rollback sur exception.
- Aucun texte complet de cours ou contenu PDF dans les logs.

---

### Task 1: Define immutable storage records and statuses

**Files:**
- Create: src/wordpdfsync/storage/__init__.py
- Create: src/wordpdfsync/storage/models.py
- Test: tests/storage/test_models.py

- [ ] Step 1: Write tests for frozen ProjectRecord, DocumentRecord, RunHashes, SyncRunRecord, AnnotationRecord, MappingRecord, BackupRecord and ConflictRecord, plus known run statuses.
- [ ] Step 2: Run .venv\Scripts\python.exe -m pytest tests/storage/test_models.py -q and verify collection fails because storage is absent.
- [ ] Step 3: Implement slots/frozen dataclasses and SyncRunStatus values Started, Completed, CompletedWithWarnings, Conflict and Failed.
- [ ] Step 4: Run focused tests and expect all to pass.
- [ ] Step 5: Commit with git add src/wordpdfsync/storage tests/storage/test_models.py and git commit -m "feat: define SQLite history records".

### Task 2: Create and migrate the SQLite schema

**Files:**
- Create: src/wordpdfsync/storage/schema.py
- Test: tests/storage/test_schema.py

- [ ] Step 1: Write tests for a new database at user_version 1, required table names, foreign_keys=ON and idempotent reopen/migrate.
- [ ] Step 2: Run focused schema tests and verify the missing schema module failure.
- [ ] Step 3: Implement SCHEMA_VERSION=1 and migrate(connection) with one transaction creating all nine tables, indexes and a user_version update.
- [ ] Step 4: Run schema tests twice against the same path and expect both runs to pass.
- [ ] Step 5: Commit with git add src/wordpdfsync/storage/schema.py tests/storage/test_schema.py and git commit -m "feat: add versioned SQLite schema".

### Task 3: Implement project, document and pair repository operations

**Files:**
- Create: src/wordpdfsync/storage/repository.py
- Test: tests/storage/test_repository_pairs.py

- [ ] Step 1: Write tests creating a Unicode project, upserting a Word/PDF pair twice, and asserting one stable pair with preserved paths.
- [ ] Step 2: Run focused repository tests and verify the missing repository failure.
- [ ] Step 3: Implement HistoryRepository initialization, connection setup, create_project, upsert_document and upsert_pair using parameterized SQL and explicit commits.
- [ ] Step 4: Add validation for empty names/paths and nonexistent project IDs with ValueError/KeyError.
- [ ] Step 5: Run focused tests and commit with git add src/wordpdfsync/storage/repository.py tests/storage/test_repository_pairs.py and git commit -m "feat: persist Word PDF pairs".

### Task 4: Implement sync-run hashes and history records

**Files:**
- Modify: src/wordpdfsync/storage/repository.py
- Test: tests/storage/test_repository_runs.py

- [ ] Step 1: Write tests starting a run with four 64-character hashes, finishing it as CompletedWithWarnings, listing it and persisting annotation/mapping/backup/conflict rows.
- [ ] Step 2: Run focused tests and verify the new methods are absent or failing.
- [ ] Step 3: Implement start_run, finish_run, record_annotation, record_mapping, record_backup, record_conflict, list_runs and get_run with transaction boundaries.
- [ ] Step 4: Validate known statuses, non-empty identifiers, positive limits and exact hash lengths; use JSON serialization for score details/candidates.
- [ ] Step 5: Run storage tests and commit with git add src/wordpdfsync/storage/repository.py tests/storage/test_repository_runs.py and git commit -m "feat: persist sync runs and outcomes".

### Task 5: Verify rollback, Unicode and documentation

**Files:**
- Modify: src/wordpdfsync/storage/repository.py
- Create: docs/sqlite-history.md
- Modify: README.md
- Test: tests/storage/test_repository_safety.py

- [ ] Step 1: Write tests that force an exception inside a transaction and assert no partial mapping rows remain; add Unicode path and reopen tests.
- [ ] Step 2: Run focused tests and verify the failure before transaction hardening.
- [ ] Step 3: Add a repository transaction context manager that rolls back on any exception, and document the schema, retention and no-cloud boundary.
- [ ] Step 4: Run the full suite; expect all existing tests and storage tests to pass.
- [ ] Step 5: Commit with git add src/wordpdfsync/storage/repository.py docs/sqlite-history.md README.md tests/storage/test_repository_safety.py and git commit -m "docs: document SQLite history and rollback".

### Task 6: Final verification and publication

**Files:**
- Create: scripts/verify_storage.ps1

- [ ] Step 1: Add a script that runs pytest, creates a temporary SQLite database under tmp, migrates it twice, and imports HistoryRepository without Word or UI.
- [ ] Step 2: Run .venv\Scripts\python.exe -m pytest -q, the three existing verification scripts, verify_storage.ps1 and git diff --check.
- [ ] Step 3: Commit the script with git add scripts/verify_storage.ps1 and git commit -m "test: add SQLite storage verification".
- [ ] Step 4: Push with git push -u origin feat/sqlite-history.
- [ ] Step 5: Report the branch and compare URL without merging automatically.

## Acceptance Criteria

1. Database schema v1 migrates idempotently and enforces foreign keys.
2. Projects, documents and Word/PDF pairs survive reopen with Unicode paths.
3. Runs preserve four hashes and final status/error.
4. Annotation mappings, backups and conflicts are linked to runs.
5. Failed transactions leave no partial rows.
6. Full existing suite remains green.
