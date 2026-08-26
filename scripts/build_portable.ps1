$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
$pyinstaller = Join-Path $root '.venv\Scripts\pyinstaller.exe'
if (-not (Test-Path $python) -or -not (Test-Path $pyinstaller)) {
    throw "Build tools not found. Run .\scripts\setup.ps1 and install the [build] extra."
}
Set-Location $root

& $pyinstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onedir `
    --name WordPdfSync `
    --paths src `
    --collect-all PySide6 `
    --collect-all pikepdf `
    src\wordpdfsync\ui\qt_app.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Output "Portable build created at $root\dist\WordPdfSync\WordPdfSync.exe"
