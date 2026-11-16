# Carters Lake Game Hub - Setup Guide

Last Updated: November 6, 2026

## 1. Purpose

This guide explains how to set up and run the Carters Lake Game Hub on a Windows computer. The Game Hub is a Python and Kivy application designed for a touchscreen kiosk. It provides a central menu for launching games, collecting visitor session information, reviewing engagement analytics, and managing the game library.

The application is designed to run locally. An internet connection is not required to launch the Hub after Python and its dependencies have been installed.

## 2. System Requirements

Before setting up the project, make sure the computer has:

- Windows 10 or Windows 11.
- Python 3.10 or newer. The setup script checks for Python 3.12, 3.13, 3.11, and 3.10, in that order.
- Git, if you are cloning the project from GitHub.
- Enough storage for the Hub, its dependencies, and the game files.
- A touchscreen display if the system will be used as a touchscreen kiosk.

The application uses Kivy for its interface. Some games may have their own system requirements, so check the requirements for each game separately.

## 3. Project Folder Structure

The main project folders are organized as follows:

```text
Carters-Lake-Game-Hub/
|
|-- Hub/
|   |-- main.py
|   |-- paths.py
|   |-- exit_overlay.py
|   |-- core/
|   |   |-- hub_config.py
|   |   |-- native_file_dialogs.py
|   |   |-- tap_feedback.py
|   |   |-- ui_common.py
|   |-- SECTIONS/
|   |   |-- welcome/
|   |   |   |-- welcome_screen.py
|   |   |   |-- start_animation.py
|   |   |-- home/
|   |   |   |-- home_screen.py
|   |   |-- game_details/
|   |   |   |-- game_details_screen.py
|   |   |   |-- game_details_effects.py
|   |   |-- admin/
|   |   |   |-- admin_screen.py
|   |   |-- settings/
|   |   |   |-- settings_screen.py
|   |   |   |-- arrange_games.py
|   |   |   |-- kiosk_controls.py
|   |   |-- analytics/
|   |   |   |-- analytics_screen.py
|   |   |   |-- analytics.py
|   |   |   |-- analytics_report.py
|   |   |-- leaderboard/
|   |   |   |-- leaderboard_screen.py
|   |   |   |-- leaderboard.py
|   |   |   |-- setup_boating_sample_scores.py
|   |   |   |-- name_boating_sample_scores.py
|   |   |-- library/
|   |   |   |-- game_loader.py
|   |   |   |-- game_management.py
|   |   |   |-- library_health.py
|   |-- assets/
|   |   |-- Default Images/
|   |-- data/              (created at runtime; not in git)
|   |   |-- reports/
|
|-- Games/
|   |-- Game Folder/
|       |-- game.json
|       |-- game files
|
|-- Documentation/
|   |-- requirements.txt
|   |-- setup.bat
|   |-- run.bat
|   |-- SETUP.md
|   |-- VERIFICATION.md
|
|-- Packaging/
|   |-- installer and deployment files
|
|-- .gitignore
```

The `Hub` folder contains the main application and its screens. The `Games` folder contains the individual game folders and their manifests. The `Documentation` folder contains setup and verification resources. The `Packaging` folder contains files used to prepare an installer and deployment package.

## 4. Downloading the Project

### Option A: Download from GitHub

1. Open the project repository on GitHub.
2. Select **Code**.
3. Select **Download ZIP**.
4. Extract the ZIP file to a location on the Windows computer.
5. Open the extracted `Carters-Lake-Game-Hub` project folder.

### Option B: Clone with Git

Open Command Prompt or PowerShell and run:

```powershell
git clone https://github.com/Nkrohmer/Carters-Lake-Game-Hub.git
cd Carters-Lake-Game-Hub
```

Make sure you are in the main project directory before continuing. The `Documentation` and `Hub` folders should be visible.

## 5. Installing Python Dependencies

The project includes a setup script that creates a virtual environment and installs the required Python packages.

From the main project directory, run:

```powershell
Documentation\setup.bat
```

The setup script checks for an available supported Python version, creates a `.venv` virtual environment in the project directory, upgrades pip, and installs the packages listed in `Documentation/requirements.txt`.

The current requirements include:

- `kivy[base]==2.3.1`
- `Pillow==10.4.0`
- `ffpyplayer==4.5.4` (plays the Details page preview videos)
- `reportlab==5.0.1`
- `pypdfium2==5.14.0`

Wait for the installation to finish. If the script reports that it cannot find a supported Python installation, install one of the supported Python versions and run the setup script again.

### Manual installation

If the setup script cannot be used, open PowerShell in the project directory and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r Documentation\requirements.txt
```

This manual example uses Python 3.12. If a different supported version is installed, replace `-3.12` with that version.

## 6. Running the Game Hub

After the dependencies have been installed, run:

```powershell
Documentation\run.bat
```

The run script starts the application using the Python interpreter inside the project's `.venv` folder.

You can also start the application manually from the main project directory:

```powershell
.\.venv\Scripts\python.exe Hub\main.py
```

The application should open to the Welcome screen. Select **Get Started** to continue to the Home screen and access the Game Library.

## 7. Adding Games to the Game Library

The Game Hub uses a folder-based library. Each game should have its own folder directly inside the configured Games directory.

A basic game folder should look similar to this:

```text
Games/
|
|-- Example Game/
    |-- game.json
    |-- ExampleGame.exe
    |-- thumbnail.png
    |-- details.png
    |-- preview.mp4 (optional looping preview video)
    |-- supporting files
```

The executable and any files it needs should remain together in the game folder. For games built with an engine such as Unity, include the full build output and supporting folders. Do not copy only the executable if the game depends on additional data files or libraries.

### Game manifest

Each game folder needs a `game.json` file. A basic example is:

```json
{
    "name": "Example Game",
    "executable": "ExampleGame.exe",
    "description": "A short description of the game.",
    "thumbnail": "thumbnail.png",
    "details_image": "details.png",
    "hidden": false,
    "order": 1
}
```

The required fields are:

- `name`: The name displayed in the Game Hub.
- `executable`: The game executable, using a relative path from the game folder.

Optional fields include:

- `description`: A short description shown with the game.
- `thumbnail`: The image used for the game card.
- `details_image`: The larger image used on the game details screen. If it is not provided, the thumbnail can be used as a fallback. It is not shown when a valid `details_video` exists.
- `details_video`: A short `.mp4` that loops (muted) on the game details screen, for example `"preview.mp4"`. If the file is missing or cannot play, the details image is used instead. Use H.264 with the `yuv420p` pixel format, about 5-10 seconds at 720p. Add this field by hand; the Ranger artwork picker does not select videos.
- `launch_args`: A list of command-line arguments passed to the game when it starts, for example `["-monitor", "1"]` for a Unity game that opens on the wrong monitor, or `["-popupwindow", "-screen-width", "{screen_width}", "-screen-height", "{screen_height}"]` for a borderless full-screen Unity window. `{screen_width}` and `{screen_height}` are replaced with the primary monitor's size.
- `hidden`: Hides the game from the normal Game Library when set to `true`.
- `order`: Helps determine the game's display order.
- `needsExitOverlay`: Enables the Hub's exit overlay behavior when supported by the game.

Use valid JSON syntax. File names and paths must match the actual files in the game folder. The executable path should be relative to that folder; absolute paths and paths that escape the game folder are not supported.

After adding a game, open the Hub's Settings and use the Game Library management options to refresh or review the library. The Library Health screen can help identify missing manifests, executable files, or invalid paths.

## 8. Configuring the Games Directory

The Hub normally looks for its game folders in the project's `Games` directory. The Games directory can also be changed through the application's settings.

The selected directory is saved in:

```text
Hub/data/hub_settings.json
```

If the game library appears empty, check that the configured directory exists and that each game folder is placed directly inside it. Also check that each game folder contains a valid `game.json` manifest.

## 9. Visitor Sessions and Analytics

Before launching a game, visitors are prompted to select a visitor category:

- Child
- Adult

Visitors also enter a three-letter display code. The code is normalized to uppercase. The current form does not collect an exact age.

Session information is stored locally in:

```text
Hub/data/analytics.csv
```

The CSV keeps a record of the game, visitor category, display code, session start and end times, and session duration. The `Age` field remains in the CSV format for compatibility with older records, but new sessions do not collect an age value.

The session duration measures how long the launched game process runs. It should not automatically be treated as verified active gameplay time or proof that a game was completed.

The Analytics screen provides an overview of visitor engagement, detailed session information, filters, and PDF report options. Authorized users can also remove individual session records or clear the analytics data through the application.

## 10. Ranger Control Center

The Ranger login provides access to administrative features. From the Home screen, an authorized Ranger can open the Ranger Control Center.

Depending on the screen, the administrative features include:

- A quick overview of session totals and game engagement.
- Access to the Analytics dashboard and reports.
- Game Library management.
- Library Health checks.
- Leaderboard settings.
- Application settings and exit controls.

Keep administrative credentials private. Do not commit passwords, local lockout files, visitor analytics, leaderboard records, or other runtime data to a public repository.

## 11. Leaderboard Integration

Leaderboard support is optional. A game can launch and contribute session analytics without supporting automatic leaderboard results.

For a game to provide leaderboard results, its folder can include a `leaderboard.json` configuration file. The game must also write a result JSON file before its process exits.

The Hub provides these environment variables to a launched game:

```text
GAME_HUB_SESSION_ID
GAME_HUB_GAME_ID
GAME_HUB_RESULT_PATH
```

The game can use these values to associate its result with the current Hub session and write the result to the expected location.

The leaderboard configuration supports metrics such as:

- `score`, where a higher value is better.
- `completion_time_seconds`, where a lower value is better.

Leaderboard results are stored locally under:

```text
Hub/data/leaderboards/
```

Refer to the project's leaderboard configuration examples and `Documentation/VERIFICATION.md` for the implementation details. A game that does not implement this integration will still launch normally, but the Hub will not automatically receive its score or completion result.

## 12. Troubleshooting

### The setup script cannot find Python

- Confirm that Python 3.10 or newer is installed.
- Make sure the Python installation is available to the terminal.
- Close and reopen Command Prompt or PowerShell after installing Python.
- Run `Documentation\setup.bat` again.

### The application reports a missing module

Run the setup script again:

```powershell
Documentation\setup.bat
```

If needed, install the requirements manually using the commands in Section 5. Make sure you are using the project's `.venv` interpreter rather than a different Python installation.

### The Game Library is empty

- Confirm that the Games directory exists.
- Check the selected Games directory in Settings.
- Confirm that each game is in its own folder directly inside the Games directory.
- Check that each game folder contains a valid `game.json`.
- Use Library Health to review missing or invalid files.

### A game does not launch

- Confirm that the executable listed in `game.json` exists.
- Check that the executable path is relative to the game folder.
- Make sure all supporting files and folders from the game's build are present.
- Confirm that the game can run on the computer outside of the Hub.
- Review Library Health for manifest or path issues.

### Analytics or leaderboard data is missing

- Check that the Hub has permission to write to its local `Hub/data` directory.
- Confirm that the game process was launched through the Hub.
- Remember that automatic leaderboard results require game-specific integration. Session analytics and leaderboard results are separate features.

## 13. Verification and Deployment Notes

Use `Documentation/VERIFICATION.md` for the more detailed technical verification notes and implementation checks.

The setup steps in this guide cover running the application from its Python source. They do not by themselves confirm that a packaged installer, automatic kiosk startup, touchscreen behavior, or every individual game has been fully tested on the final deployment computer. Validate those items on the target kiosk before putting it into public use.
