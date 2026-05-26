# Browser-mode build pipeline:
#   1. Build the React frontend (vite build).
#   2. Stage Playwright Chromium next to the spec.
#   3. Freeze the launcher + backend + frontend into a PyInstaller onedir bundle.
#   4. Wrap that bundle in an NSIS installer with a Start Menu shortcut.
#
# Run from the repo root:
#     pwsh -ExecutionPolicy Bypass -File .\scripts\build-backend.ps1

$ErrorActionPreference = "Stop"

$RepoRoot   = Resolve-Path (Join-Path $PSScriptRoot "..")
$BackendDir = Join-Path $RepoRoot "app\backend"
$FrontendDir = Join-Path $RepoRoot "app\frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$Spec       = Join-Path $BackendDir "price-tracker-backend.spec"
$StagedBrowsers = Join-Path $BackendDir "ms-playwright"
$DistDir    = Join-Path $BackendDir "dist\PriceTracker"
$IconFile   = Join-Path $RepoRoot "app\frontend\src-tauri\icons\icon.ico"

$NsisExe    = Join-Path $env:LOCALAPPDATA "tauri\NSIS\makensis.exe"
$NsisScript = Join-Path $RepoRoot "scripts\installer.nsi"
$InstallerOutDir = Join-Path $RepoRoot "dist\installer"

if (-not (Test-Path $VenvPython)) { throw "Python venv not found at $VenvPython" }
if (-not (Test-Path $NsisExe))    { throw "makensis.exe not found at $NsisExe. Run a Tauri build once to download NSIS, or install it manually." }

Write-Host ">> building React frontend..." -ForegroundColor Cyan
npm --prefix $FrontendDir run build
if ($LASTEXITCODE -ne 0) { throw "vite build failed" }

Write-Host ">> staging Playwright Chromium..." -ForegroundColor Cyan
$env:PLAYWRIGHT_BROWSERS_PATH = $StagedBrowsers
& $VenvPython -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw "playwright install failed" }
Remove-Item Env:PLAYWRIGHT_BROWSERS_PATH

if (-not (Test-Path $StagedBrowsers)) { throw "Playwright did not populate $StagedBrowsers" }

Write-Host ">> running PyInstaller..." -ForegroundColor Cyan
Push-Location $BackendDir
try {
    & $VenvPython -m PyInstaller $Spec --noconfirm --clean
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
} finally {
    Pop-Location
}

if (-not (Test-Path $DistDir)) { throw "Expected PyInstaller output at $DistDir" }

Write-Host ">> packaging NSIS installer..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $InstallerOutDir | Out-Null

$nsisArgs = @(
    "/V2",
    "/DSOURCE_DIR=$DistDir",
    "/DOUTPUT_DIR=$InstallerOutDir"
)
if (Test-Path $IconFile) { $nsisArgs += "/DICON_FILE=$IconFile" }
$nsisArgs += $NsisScript

& $NsisExe @nsisArgs
if ($LASTEXITCODE -ne 0) { throw "makensis failed" }

$installer = Get-ChildItem $InstallerOutDir -Filter "PriceTracker_*-setup.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $installer) { throw "Installer was not produced in $InstallerOutDir" }

$size = [math]::Round($installer.Length / 1MB, 1)
Write-Host ">> installer ready: $($installer.FullName) ($size MB)" -ForegroundColor Green
