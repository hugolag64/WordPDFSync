$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
Set-Location $root
$env:PYTHONPATH = Join-Path $root 'src'

& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$code = @'
from wordpdfsync.safety import ConflictError, PdfConflictGuard
from wordpdfsync.watcher import FileChangeKind, PollingWatcher, WatchEvent, is_ignored_word_file
from wordpdfsync.watcher.debounce import DebounceQueue

assert FileChangeKind.MODIFIED.value == "Modified"
assert PollingWatcher is not None
assert DebounceQueue is not None
assert WatchEvent is not None
assert is_ignored_word_file is not None
assert PdfConflictGuard is not None
assert ConflictError is not None
print("Watcher and conflict guard imports verified without starting Word.")
'@

$code | & $python -
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Output 'Watcher verification passed without touching user documents.'
