$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($null -eq $pythonCommand) {
        throw "Python not found. Create .venv or put python on PATH."
    }
    $python = $pythonCommand.Source
}
Set-Location $root
$env:PYTHONPATH = Join-Path $root 'src'

& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$sandbox = Join-Path $root ("tmp\storage\verify-" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $sandbox | Out-Null

$code = @'
import sys
from pathlib import Path

from wordpdfsync.storage import HistoryRepository, RunHashes, SyncRunStatus

root = Path(sys.argv[1])
database = root / "history.sqlite3"
with HistoryRepository(database) as history:
    project = history.create_project("Vérification", root / "cours été")
    document = history.upsert_document(
        project.project_id,
        root / "cours été" / "leçon №1.docx",
        root / "cours été" / "leçon №1.pdf",
    )
    pair = history.upsert_pair(project.project_id, document.document_id)
    run = history.start_run(
        pair.pair_id,
        RunHashes("a" * 64, "b" * 64, "c" * 64, "d" * 64),
    )
    finished = history.finish_run(run.run_id, SyncRunStatus.COMPLETED)
    assert finished.status is SyncRunStatus.COMPLETED
    assert len(history.list_runs(pair.pair_id)) == 1

with HistoryRepository(database) as reopened:
    assert int(reopened.connection.execute("PRAGMA user_version").fetchone()[0]) == 1
    assert len(reopened.list_runs(pair.pair_id)) == 1

print(f"SQLite storage verification passed in {database}")
'@

$code | & $python - $sandbox
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Output 'SQLite storage verification passed without Word, UI or network access.'
