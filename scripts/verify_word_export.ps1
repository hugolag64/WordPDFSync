$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
Set-Location $root

& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$code = @'
from wordpdfsync import __version__
from wordpdfsync.word import (
    ComWordExporter,
    WordExportError,
    WordExportFailure,
    WordExportResult,
    wait_for_stable_file,
)

assert __version__
assert ComWordExporter is not None
assert WordExportError is not None
assert WordExportFailure.WORD_UNAVAILABLE.value == "WORD_UNAVAILABLE"
assert WordExportResult is not None
assert wait_for_stable_file is not None
print("Word COM adapter import verified; live export requires Word Desktop.")
'@

$code | & $python -
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Output 'Word export verification passed without starting Word or touching user documents.'
