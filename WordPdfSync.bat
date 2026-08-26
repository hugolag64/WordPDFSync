@echo off
setlocal
cd /d "%~dp0"

set "needs_setup="
if not exist ".venv\Scripts\python.exe" set "needs_setup=1"
if not defined needs_setup (
    ".venv\Scripts\python.exe" -c "import PySide6" >nul 2>&1
    if errorlevel 1 set "needs_setup=1"
)

if defined needs_setup (
    echo Environnement Python absent. Installation en cours...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup.ps1"
    if errorlevel 1 (
        echo Echec de l'installation de l'environnement.
        pause
        exit /b 1
    )
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run.ps1"
if errorlevel 1 (
    echo WordPdfSync s'est arrete avec une erreur.
    pause
    exit /b 1
)

endlocal
