# One-time local setup on Windows (PowerShell). Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File AMY-Deployment\scripts\windows\setup.ps1
# Requires: Python 3.12+ (py launcher) and Node.js 22+.
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")

Write-Host "== Backend" -ForegroundColor Cyan
Set-Location (Join-Path $Root "AMY-backend")
if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements\dev.txt
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created AMY-backend\.env from the template (MOCK_MODE=true). Add keys there, never in Git."
}

Write-Host "== Frontend" -ForegroundColor Cyan
Set-Location (Join-Path $Root "AMY-frontend")
npm ci

Write-Host "Setup complete. Start with AMY-Deployment\scripts\windows\start_amy.bat" -ForegroundColor Green
