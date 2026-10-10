@echo off
REM Creates the .venv and installs dependencies. Run once after cloning.
REM This file lives in Documentation\, so go up one level to the repo root.
cd /d "%~dp0.."

set PYCMD=
for %%V in (3.12 3.13 3.11 3.10) do (
    if not defined PYCMD (
        py -%%V --version >nul 2>&1 && set PYCMD=py -%%V
    )
)

if not defined PYCMD (
    echo Could not find Python 3.10 - 3.13.
    echo Install Python 3.12 from python.org, then run this again.
    pause
    exit /b 1
)

echo Using: %PYCMD%

if not exist ".venv\Scripts\python.exe" (
    %PYCMD% -m venv .venv
    if errorlevel 1 goto fail
)

".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail

".venv\Scripts\python.exe" -m pip install -r Documentation\requirements.txt
if errorlevel 1 goto fail

echo.
echo Setup complete. Start the Hub with Documentation\run.bat
pause
exit /b 0

:fail
echo.
echo Setup failed. See the messages above.
pause
exit /b 1
