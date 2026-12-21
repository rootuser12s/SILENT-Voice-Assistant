# scripts/build_windows_installer.ps1 — Repeatable PowerShell Build Pipeline for SILENT V2
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host " SILENT V2 — Standalone Windows EXE + Inno Setup Installer Pipeline" -ForegroundColor Cyan
Write-Host "============================================================================" -ForegroundColor Cyan

Write-Host "[1/5] Running Pre-Build Security & Asset Verification Gate..." -ForegroundColor Yellow
python scripts/verify_build_readiness.py --clean

Write-Host "[2/5] Installing Python dependencies & PyInstaller..." -ForegroundColor Yellow
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

Write-Host "[3/5] Compiling optimized Python bytecode (optimize=2)..." -ForegroundColor Yellow
python scripts/compile_protected_build.py

Write-Host "[4/5] Running PyInstaller with SILENT-V2.spec..." -ForegroundColor Yellow
python -m PyInstaller --noconfirm --clean SILENT-V2.spec

Write-Host "[5/5] Compiling Inno Setup Installer (SILENT-V2-Setup.exe)..." -ForegroundColor Yellow
$isccCandidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles}\Inno Setup 6\ISCC.exe",
    "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe"
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($iscc) {
    & $iscc "installer\SILENT-V2-Installer.iss"
    $hash = (Get-FileHash "dist\SILENT-V2-Setup.exe" -Algorithm SHA256).Hash
    Write-Host "SUCCESS: dist\SILENT-V2-Setup.exe created (SHA256: $hash)" -ForegroundColor Green
} else {
    Write-Host "NOTE: Inno Setup 6 (ISCC.exe) not found. Standalone app built at dist\SILENT-V2\SILENT-V2.exe" -ForegroundColor Yellow
}
