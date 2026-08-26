$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
Set-Location $root

& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python tools\pdf_capability_probe.py | Out-Null
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$required = @(
    'Word', 'PDF', 'annotations', 'backup', 'rollback',
    'NeedsReview', 'Orphaned', 'no cloud upload'
)
$readme = Get-Content -Raw (Join-Path $root 'README.md')
foreach ($term in $required) {
    if ($readme -notmatch [regex]::Escape($term)) {
        throw "Missing README term: $term"
    }
}

$sandbox = Join-Path $root ("tmp\pdfs\verify-" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $sandbox | Out-Null

@'
import sys
from pathlib import Path
sys.path.insert(0, 'tests')
from fixtures.build_pdf import build_annotated_pdf, build_text_pdf
root = Path(sys.argv[1])
old = build_annotated_pdf(
    ['Introduction', 'Traitement initial recommande'],
    [{'subtype': 'Highlight', 'rect': (72, 690, 300, 712), 'color': (0.1, 0.2, 0.9), 'opacity': 0.42, 'name': 'verify-1'}],
)
new = build_text_pdf(['Nouveau paragraphe', 'Introduction', 'Traitement initial recommande'])
(root / 'old.pdf').write_bytes(old)
(root / 'new.pdf').write_bytes(new)
'@ | & $python - $sandbox
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python -m wordpdfsync.cli migrate (Join-Path $sandbox 'old.pdf') (Join-Path $sandbox 'new.pdf') --output (Join-Path $sandbox 'migrated.pdf') --report (Join-Path $sandbox 'report.json') | Out-Null
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python -c "from pypdf import PdfReader; r=PdfReader(r'$sandbox\migrated.pdf'); assert len(r.pages) > 0; assert len(r.pages[0].get('/Annots', [])) == 1"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Output "Migration verification passed in $sandbox"
