$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
$pyinstaller = Join-Path $root '.venv\Scripts\pyinstaller.exe'
if (-not (Test-Path $python) -or -not (Test-Path $pyinstaller)) {
    throw "Build tools not found. Run .\scripts\setup.ps1 and install the [build] extra."
}
Set-Location $root

$originalPath = $env:PATH
$systemDirectory = [Environment]::SystemDirectory.TrimEnd('\')
$cleanPath = @(
    $env:PATH -split ';' |
    Where-Object {
        $entry = $_.Trim().TrimEnd('\')
        $entry -and (
            -not (Test-Path (Join-Path $entry 'icuuc.dll')) -or
            $entry -ieq $systemDirectory
        )
    }
) -join ';'
$env:PATH = $cleanPath
try {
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
    $buildExitCode = $LASTEXITCODE
}
finally {
    $env:PATH = $originalPath
}
if ($buildExitCode -ne 0) { exit $buildExitCode }

Write-Output "Portable build created at $root\dist\WordPdfSync\WordPdfSync.exe"
