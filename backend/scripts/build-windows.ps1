# Сборка backend для Windows (PyInstaller). Запускать в PowerShell на Windows.
$ErrorActionPreference = "Stop"
$BackendRoot = Split-Path -Parent $PSScriptRoot
Set-Location $BackendRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    python -m venv .venv
    .\.venv\Scripts\pip install --upgrade pip
    .\.venv\Scripts\pip install -r requirements.txt pyinstaller
}

.\.venv\Scripts\pip install -r requirements.txt pyinstaller
.\.venv\Scripts\pyinstaller ai-lab-backend.spec --noconfirm --clean

Write-Host "Backend собран: $BackendRoot\dist\ai-lab-backend\ai-lab-backend.exe"
