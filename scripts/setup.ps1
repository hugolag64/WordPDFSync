$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$venv = Join-Path $root '.venv'
$python = Join-Path $venv 'Scripts\python.exe'
Set-Location $root

if (-not (Test-Path $python)) {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($null -eq $launcher) {
        throw "Python launcher 'py' not found. Install Python 3.11+ first."
    }
    & $launcher.Source -3 -m venv $venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m pip install -e ".[dev,windows-ui]"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Output 'WordPdfSync development environment is ready.'
