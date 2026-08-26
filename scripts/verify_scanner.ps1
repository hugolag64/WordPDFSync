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

$sandbox = Join-Path $root ("tmp\scanner\verify-" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $sandbox | Out-Null

$code = @'
import sys
from pathlib import Path

from wordpdfsync.scanner import AssociationStatus, ProjectScanConfig, ProjectScanner

root = Path(sys.argv[1])
folder = root / "Cours \u00e9t\u00e9"
folder.mkdir(parents=True)
(folder / "Cardiologie.docx").write_bytes(b"word")
(folder / "Cardiologie.pdf").write_bytes(b"pdf")
(folder / "~$Cardiologie.docx").write_bytes(b"temporary")
result = ProjectScanner().scan(ProjectScanConfig(root))
assert len(result.word_files) == 1
assert result.associations[0].status is AssociationStatus.CERTAIN
assert result.associations[0].selected_pdf.name == "Cardiologie.pdf"
print("Project scanner verification passed.")
'@

$code | & $python - $sandbox
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Output 'Project scanner verification passed without modifying user documents.'
