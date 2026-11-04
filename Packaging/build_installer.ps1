<#
 Builds CartersLakeHubSetup.exe (demo). Needs internet on THIS machine only.
 Steps: isolated venv -> PyInstaller (onedir) -> Inno Setup.
 Nothing is committed or changed outside Packaging\.
#>
$ErrorActionPreference = "Stop"
$pkg  = $PSScriptRoot
$venv = Join-Path $pkg ".buildenv"
$py   = Join-Path $venv "Scripts\python.exe"

# 1. build venv
if (-not (Test-Path $py)) {
    Write-Host "== Creating build venv"
    # Must be the interpreter that already has Kivy installed.
    cmd /c "python -c ""import kivy"" >nul 2>&1"
    if ($LASTEXITCODE -ne 0) { throw "Default 'python' has no Kivy. Activate the project Python first." }
    $launcher = "python"
    # Reuse the already-installed Kivy (its pinned kivy_deps are no longer on PyPI).
    & $launcher -m venv --system-site-packages $venv
}
Write-Host "== Installing build dependencies"
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet pillow pypdfium2 reportlab pyinstaller
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

# Version = Packaging\version.txt (bump by hand) + build date/time (automatic).
$version   = (Get-Content (Join-Path $pkg "version.txt") -TotalCount 1).Trim()
$now       = Get-Date
$stamp     = $now.ToString("yyyy-MM-dd HH:mm")
$stampFile = $now.ToString("yyyyMMdd-HHmm")
$env:HUB_VERSION = $version
$env:HUB_BUILD   = $stamp
Write-Host "== Version $version (updated $stamp)"

# 2. PyInstaller
Write-Host "== Running PyInstaller"
Push-Location $pkg
try {
    & $py -m PyInstaller hub.spec --noconfirm --clean `
        --distpath (Join-Path $pkg "dist") --workpath (Join-Path $pkg "build")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
} finally { Pop-Location }

# 3. Inno Setup
$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    Write-Host "Inno Setup 6 not found. Install it, then re-run:"
    Write-Host "    winget install JRSoftware.InnoSetup"
    exit 2
}
Write-Host "== Compiling installer"
Push-Location $pkg
try {
    Remove-Item (Join-Path $pkg "output\*.exe") -ErrorAction SilentlyContinue
    & $iscc "/DAppVersion=$version" "/DBuildStamp=$stamp" "/DBuildFile=$stampFile" installer.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
} finally { Pop-Location }
Write-Host "Done: $(Get-ChildItem (Join-Path $pkg 'output\*.exe') | Select-Object -First 1 -ExpandProperty FullName)"
