$ErrorActionPreference = 'Stop'

$python = Join-Path $PSScriptRoot '..\.venv\Scripts\python.exe'
& $python -m pytest -q
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
