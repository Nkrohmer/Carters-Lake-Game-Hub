<#
 Builds CartersLakeHubSetup.exe (demo). Needs internet on THIS machine only.
 Steps: isolated venv -> PyInstaller (onedir) -> Inno Setup.
 Nothing is committed or changed outside Packaging\.
 Tool output goes to Packaging\build_logs\*.log; the console shows one status
 line per step. On a failure the last lines of that log are printed.
#>
$ErrorActionPreference = "Stop"
$pkg    = $PSScriptRoot
$venv   = Join-Path $pkg ".buildenv"
$py     = Join-Path $venv "Scripts\python.exe"
$logDir = Join-Path $pkg "build_logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$total  = 5
$stepNo = 0

# Runs one tool quietly: spinner + elapsed time while it works, "OK"/"FAILED" after.
function Invoke-Step([string]$Label, [string]$Exe, [string]$ArgLine, [string]$LogName) {
    $script:stepNo++
    $prefix = "[{0}/{1}] {2}" -f $script:stepNo, $total, $Label
    $out = Join-Path $logDir "$LogName.log"
    $err = Join-Path $logDir "$LogName.err.tmp"
    $sw  = [Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $Exe -ArgumentList $ArgLine -NoNewWindow -PassThru `
         -WorkingDirectory $pkg -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $p.Handle   # keeps the handle so ExitCode is readable after exit
    $spin = '|', '/', '-', '\'
    $live = -not [Console]::IsOutputRedirected
    $i = 0
    while (-not $p.HasExited) {
        if ($live) {
            Write-Host ("`r{0} {1} {2,4}s" -f $prefix, $spin[$i % 4], [int]$sw.Elapsed.TotalSeconds) -NoNewline
        }
        $i++
        Start-Sleep -Milliseconds 200
    }
    $p.WaitForExit()
    $code = $p.ExitCode
    if (Test-Path $err) { Get-Content $err | Add-Content $out; Remove-Item $err -Force }
    if ($code -ne 0) {
        Write-Host ("`r{0}  FAILED ({1}s)          " -f $prefix, [int]$sw.Elapsed.TotalSeconds) -ForegroundColor Red
        Write-Host "---- last lines of $out ----" -ForegroundColor Red
        Get-Content $out -Tail 25 | ForEach-Object { Write-Host $_ }
        throw "$Label failed (exit code $code). Full log: $out"
    }
    Write-Host ("`r{0}  OK ({1}s)          " -f $prefix, [int]$sw.Elapsed.TotalSeconds) -ForegroundColor Green
}

# Version = Packaging\version.txt (bump by hand) + build date/time (automatic).
$version   = (Get-Content (Join-Path $pkg "version.txt") -TotalCount 1).Trim()
$now       = Get-Date
$stamp     = $now.ToString("yyyy-MM-dd HH:mm")
$stampFile = $now.ToString("yyyyMMdd-HHmm")
$env:HUB_VERSION = $version
$env:HUB_BUILD   = $stamp
Write-Host "Building Carters Lake Game Hub installer  v$version (updated $stamp)" -ForegroundColor Cyan

# 1. build venv
# A leftover build env that can't import Kivy (made from a different Python, or
# on another machine) is useless: throw it away and rebuild it.
if (Test-Path $py) {
    cmd /c "`"`"$py`" -c `"import kivy`" >nul 2>&1`""
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Existing build environment cannot import Kivy - recreating it." -ForegroundColor Yellow
        Remove-Item -Recurse -Force $venv
    }
}
# Folder holding the Kivy the Hub runs with (the active project venv, if any).
$env:KIVY_NO_CONSOLELOG = "1"
$hostPrefix = "$(& python -c "import sys; print(sys.prefix)" | Select-Object -Last 1)".Trim()
$hostSite   = "$(& python -c "import kivy,os; print(os.path.dirname(os.path.dirname(kivy.__file__)))" | Select-Object -Last 1)".Trim()
$env:HUB_HOST_PREFIX = $hostPrefix
if (-not (Test-Path $py)) {
    # Must be the interpreter that already has Kivy installed.
    cmd /c "python -c ""import kivy"" >nul 2>&1"
    if ($LASTEXITCODE -ne 0) { throw "Default 'python' has no Kivy. Activate the project Python first." }
    # --system-site-packages only exposes the BASE Python, not an active project
    # venv, so also point the build env at the folder where Kivy really lives.
    Invoke-Step "Creating build environment" "python" "-m venv --system-site-packages `"$venv`"" "1_venv"
    Set-Content -Path (Join-Path $venv "Lib\site-packages\hub_host.pth") -Value $hostSite -Encoding ascii
} else {
    $stepNo++
    Write-Host ("[{0}/{1}] Creating build environment  already exists" -f $stepNo, $total)
}

# 2. build tools
Invoke-Step "Installing build tools" $py "-m pip install --quiet --upgrade pip pillow pypdfium2 reportlab ffpyplayer==4.5.4 pyinstaller" "2_pip"

# 3. PyInstaller
Invoke-Step "Packaging Hub.exe (PyInstaller)" $py "-m PyInstaller hub.spec --noconfirm --clean --log-level WARN --distpath `"$(Join-Path $pkg 'dist')`" --workpath `"$(Join-Path $pkg 'build')`"" "3_pyinstaller"

# 4. Inno Setup
$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    Write-Host "Inno Setup 6 not found. Install it, then re-run:" -ForegroundColor Red
    Write-Host "    winget install JRSoftware.InnoSetup"
    exit 2
}
Remove-Item (Join-Path $pkg "output\*.exe") -ErrorAction SilentlyContinue
Invoke-Step "Building installer (Inno Setup)" $iscc "/Q /DAppVersion=$version `"/DBuildStamp=$stamp`" /DBuildFile=$stampFile installer.iss" "4_inno"

# 5. result
$stepNo++
$exe = Get-ChildItem (Join-Path $pkg 'output\*.exe') | Select-Object -First 1
Write-Host ("[{0}/{1}] Done" -f $stepNo, $total) -ForegroundColor Green
Write-Host ("Installer: {0}  ({1:N1} MB)" -f $exe.FullName, ($exe.Length / 1MB))
Write-Host "Logs: $logDir"
