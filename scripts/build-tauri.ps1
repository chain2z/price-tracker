# Tauri desktop installer build pipeline:
#   1. Build the React frontend (vite build).
#   2. Stage Playwright Chromium next to the spec.
#   3. PyInstaller freezes the backend + Chromium into price-tracker-backend/.
#   4. Sync that onedir into src-tauri/binaries/price-tracker-backend/.
#   5. `npm run tauri build` produces the NSIS installer under
#      src-tauri/target/release/bundle/nsis/.
#
# Run from the repo root:
#   pwsh -ExecutionPolicy Bypass -File .\scripts\build-tauri.ps1

$ErrorActionPreference = "Stop"

$RepoRoot   = Resolve-Path (Join-Path $PSScriptRoot "..")
$BackendDir = Join-Path $RepoRoot "app\backend"
$FrontendDir = Join-Path $RepoRoot "app\frontend"
$TauriDir   = Join-Path $FrontendDir "src-tauri"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$Spec       = Join-Path $BackendDir "price-tracker-backend.spec"
$StagedBrowsers = Join-Path $BackendDir "ms-playwright"
$BackendDist = Join-Path $BackendDir "dist\price-tracker-backend"
$TauriBinaryDir = Join-Path $TauriDir "binaries\price-tracker-backend"

if (-not (Test-Path $VenvPython)) { throw "Python venv not found at $VenvPython" }

Write-Host ">> building React frontend..." -ForegroundColor Cyan
npm --prefix $FrontendDir run build
if ($LASTEXITCODE -ne 0) { throw "vite build failed" }

if (-not (Test-Path $StagedBrowsers)) {
    Write-Host ">> staging Playwright Chromium..." -ForegroundColor Cyan
    $env:PLAYWRIGHT_BROWSERS_PATH = $StagedBrowsers
    & $VenvPython -m playwright install chromium
    if ($LASTEXITCODE -ne 0) { throw "playwright install failed" }
    Remove-Item Env:PLAYWRIGHT_BROWSERS_PATH
} else {
    Write-Host ">> reusing existing Playwright Chromium at $StagedBrowsers" -ForegroundColor DarkCyan
}

if (-not (Test-Path $StagedBrowsers)) { throw "Playwright did not populate $StagedBrowsers" }

Write-Host ">> running PyInstaller..." -ForegroundColor Cyan
Push-Location $BackendDir
try {
    & $VenvPython -m PyInstaller $Spec --noconfirm --clean
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
} finally {
    Pop-Location
}

if (-not (Test-Path $BackendDist)) { throw "Expected PyInstaller output at $BackendDist" }

Write-Host ">> staging backend exe for Tauri..." -ForegroundColor Cyan
if (Test-Path $TauriBinaryDir) {
    Remove-Item -Recurse -Force $TauriBinaryDir
}
New-Item -ItemType Directory -Force -Path (Split-Path $TauriBinaryDir) | Out-Null
Copy-Item -Recurse -Path $BackendDist -Destination $TauriBinaryDir

if (-not (Test-Path (Join-Path $TauriBinaryDir "price-tracker-backend.exe"))) {
    throw "price-tracker-backend.exe missing in $TauriBinaryDir after copy"
}

Write-Host ">> running tauri build..." -ForegroundColor Cyan
Push-Location $FrontendDir
try {
    # Some Windows networks block CRL/OCSP, which makes Cargo's TLS revocation
    # check fail when downloading from crates.io. This env var asks Cargo to
    # skip that check (Cargo still validates the cert chain).
    $env:CARGO_HTTP_CHECK_REVOKE = "false"
    npm run tauri -- build
    if ($LASTEXITCODE -ne 0) { throw "tauri build failed" }
} finally {
    Remove-Item Env:CARGO_HTTP_CHECK_REVOKE -ErrorAction SilentlyContinue
    Pop-Location
}

$BundleDir = Join-Path $TauriDir "target\release\bundle\nsis"
$installer = Get-ChildItem $BundleDir -Filter "*.exe" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $installer) { throw "Tauri did not produce an NSIS installer in $BundleDir" }

$size = [math]::Round($installer.Length / 1MB, 1)
Write-Host ">> installer ready: $($installer.FullName) ($size MB)" -ForegroundColor Green
