# Setup

Windows, Python 3.10 - 3.13 (3.12 recommended).

## Quick start

1. Clone the repo.
2. Double-click `Documentation\setup.bat` (one time). It creates `.venv` in the
   repo root and installs the packages from `Documentation\requirements.txt`.
3. Add the game builds (see below).
4. Double-click `Documentation\run.bat` to start the Hub.

## Manual setup

From the repo root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r Documentation\requirements.txt
python Hub\main.py
```

If PowerShell blocks `Activate.ps1`, either run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or skip activating
and run `.\.venv\Scripts\python.exe Hub\main.py`.

## IDE

Point the IDE's Python interpreter at `.venv\Scripts\python.exe`.
VS Code usually offers this automatically when it detects `.venv`.

## Game builds

Game builds are large and are **not stored in git**. Git only keeps each game's
`game.json` and image files (`.jpg`, `.jpeg`, `.png`, `.gif`), so after cloning
you already have the `Games/<GameName>/` folders with their manifests and
thumbnails. Copy the rest of each build (the `.exe`, `_Data` folder, DLLs) into
the matching folder. See `TECHNICAL_DOCUMENTATION.md` in this folder for the
`game.json` format.

Get the current builds from the shared Google Drive folder:
<https://drive.google.com/drive/folders/1EejDVMCvE0DYb4gnRuQwxdvI99TPQlLJ?usp=sharing>

## Notes

- `.venv/` is local to each machine and is not committed.
- Session analytics are written to `Hub/data/analytics.csv` at runtime and are
  not committed.
