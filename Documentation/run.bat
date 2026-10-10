@echo off
REM Starts the Game Hub using the project's .venv.
REM This file lives in Documentation\, so go up one level to the repo root.
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
    echo No .venv found. Run Documentation\setup.bat first.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" Hub\main.py
