# Carters Lake Game Hub

Carters Lake Game Hub is a Python/Kivy launcher being developed for an offline touchscreen kiosk. Visitors can browse installed games, view game information, and launch a game. Rangers/Admins can review anonymous usage information through a separate administrative menu.

Current documentation update: October 6, 2026.

## 1. Project Overview

The current Hub includes a two-column scrolling Game Library, a reusable Game Details page, external game launching and monitoring, automatic return to the library, and local CSV analytics.

The Ranger/Admin area contains a menu, an analytics dashboard, and a placeholder Settings page. Authentication and working game-management controls are still planned.

### Running the Current Development Copy

The project uses Python, Kivy, and a virtual environment named `.venv` in the repository root. To set up a fresh clone, run `Documentation\setup.bat` once, then start the Hub with `Documentation\run.bat`. See `Documentation/SETUP.md` for the manual steps.

To run it by hand, open a terminal in the repository root and run:

```powershell
.\.venv\Scripts\python.exe Hub\main.py
```

The current game-launching workflow uses Windows executables. Game builds are not stored in git. Only each game's `game.json` and images are, so the executables and supporting files must be installed locally in `Games/` (see `Documentation/SETUP.md`).

## 2. Project Folder Structure

```text
Carters-Lake-Game-Hub/
├── Hub/
│   ├── main.py
│   ├── game_loader.py
│   ├── analytics.py
│   ├── Screens/
│   │   ├── home_screen.py
│   │   ├── game_details_screen.py
│   │   ├── admin_menu_screen.py
│   │   ├── analytics_screen.py
│   │   └── settings_screen.py
│   └── data/                  (created at runtime, not in git)
│       └── analytics.csv
├── Games/
│   └── each game's folder: complete build, game.json, and images
├── Documentation/
│   ├── SETUP.md
│   ├── TECHNICAL_DOCUMENTATION.md
│   ├── analytics.csv          (sample file)
│   ├── requirements.txt
│   ├── setup.bat
│   └── run.bat
└── .venv/                     (created by setup.bat, not in git)
```

Only each game's `game.json` and images are stored in git. The executables and supporting files in `Games/` are ignored because they are large. The live `Hub/data/analytics.csv` is also ignored, and `Documentation/analytics.csv` is a sample showing the format.

## 3. main.py

### Purpose

Starts `CartersLakeApp` and creates the Kivy `ScreenManager`.

### Screen Management

| Name | Class | Purpose |
| --- | --- | --- |
| `home` | `HomeScreen` | Game Library |
| `details` | `GameDetailsScreen` | Selected game information and launch |
| `admin` | `AdminMenuScreen` | Ranger/Admin menu |
| `analytics` | `AnalyticsScreen` | Usage dashboard and session controls |
| `settings` | `SettingsScreen` | Future management controls |

### How It Works

All five screens are registered at startup. The starting screen is `home`.

```text
home → details → external game → game closes → home
home → admin → analytics → Back → admin
             → settings  → Back → admin
admin → Back to Game Library → home
```

## 4. game_loader.py

### Purpose and Automatic Game Detection

`load_games()` scans folders directly inside `Games/` (in the repository root, next to `Hub/`) and reads each game's `game.json`. Valid games are returned to the Home screen.

### game.json Files and Validation

`name`, `executable`, and `thumbnail` are required and must not be empty. `description` and `details_image` are optional.

Folders without manifests, broken JSON, missing required fields, and missing executables are skipped with terminal messages. Other valid games continue loading. A missing thumbnail image uses the Home screen's `No Thumbnail` fallback.

### How It Works

The loader adds the game folder and image paths to the returned information. If no separate Details image is specified, it uses the thumbnail path. Restart the Hub after adding a game to rebuild the cards.

## 5. home_screen.py

### Purpose, Game Library, and Dynamic Game Cards

Creates the visitor Game Library. Each valid game receives a thumbnail or fallback label and a named button. Cards use two columns and vertical scrolling.

### Ranger/Admin Access

`Ranger / Admin` opens the Admin Menu. This development version does not require a password.

### How It Works

Selecting a game passes its information to `details_screen.show_game(game_info)` and opens `details`. The same Details page is reused for every game.

## 6. game_details_screen.py

### Purpose and Displaying Game Information

Shows the selected game's title, description, image, Back button, Play button, and a leaderboard placeholder. Individual games currently manage their own scores.

### Launching Games

Checks the executable and starts it with `subprocess.Popen([executable_path], cwd=game_folder)`. Running from the game's folder allows it to find supporting files. Keep complete Unity builds together.

### Monitoring Running Games and Automatic Hub Return

A background thread waits for the launched process to finish. When it ends, the Hub saves the session and schedules an interface update through Kivy's `Clock`. The Hub window is shown and raised, and the screen returns to `home`.

### Analytics Integration

The start time is captured just before launch. The end time is recorded when the monitored process finishes. Duration is their difference in whole seconds. This measures process runtime, rather than game completion or active play.

## 7. analytics.py

### Purpose and CSV Storage

Stores anonymous usage locally in `Hub/data/analytics.csv`. The data folder is created when needed, and the first save creates headings when the CSV is absent.

```csv
Session ID,Game Name,Start Time,End Time,Duration Seconds
```

### Session Tracking

Each saved session receives a unique UUID. Timestamps use local `YYYY-MM-DD HH:MM:SS` values. No visitor name is required.

### How It Works

- `save_game_session()` appends a completed session.
- `load_sessions()` reads session dictionaries.
- `delete_session(session_id)` removes matching session records.
- `clear_all_sessions()` removes every record and retains the CSV headings.
- `write_sessions()` rewrites retained rows after deletion.

Older four-column CSV files are not automatically migrated. Back up and migrate them to the five-column format with unique IDs, or deliberately reset them before recording new data with this version.

## 8. admin_menu_screen.py

### Purpose and How It Works

Provides `ANALYTICS`, `GAME HUB SETTINGS`, and `Back to Game Library` navigation. The `admin` screen is now this menu.

## 9. analytics_screen.py

### Purpose and Reading Analytics

Displays the Ranger Analytics dashboard. This file replaces the former `admin_screen.py`; its class must be named `AnalyticsScreen` to match the import in `main.py`.

Entering the screen or pressing Refresh rereads the CSV. Back returns to `admin`.

### Analytics Calculations

Summary cards show total sessions, most played game, and average duration. The Game Usage graph shows play counts as horizontal bars. The Individual Play Sessions list shows date, game, start time, duration, and a Delete button, with newest sessions first.

### Automatic Filters

Game, Start Date, End Date, and Duration dropdowns update the cards, graph, and list as soon as a selection changes.

Both date limits apply to the session's **start date**, inclusively. Date choices come from saved sessions. Duration choices are All Durations, Under 1 Minute (less than 60 seconds), 1–5 Minutes (60–300 seconds), and Over 5 Minutes (more than 300 seconds).

Clear Filters restores the unfiltered view. The current reload shows all sessions even if old filter labels remain selected; Clear Filters resets those labels too.

### Session Controls

Delete asks for confirmation and removes the selected session by ID. Clear All Session Data asks for confirmation and removes every saved session, including those hidden by filters. Both reload the dashboard afterward. Clear Filters only changes the view and does not remove records.

## 10. settings_screen.py

### Purpose and Current State

Provides the future home for Game Management and Kiosk Controls. The Manage Games button is currently disabled, and the kiosk section contains a placeholder note. No actual game-management or kiosk-setting changes are available yet. Back returns to `admin`.

## 11. Adding a New Game

1. Create a game folder inside `Games/`.
2. Copy the complete build and all supporting files into it.
3. Add a valid `game.json` and the game images. These two are committed to git. The build itself is not.
4. Match manifest filenames to installed files.
5. Restart the Hub.
6. Check the card, Details page, launch, game exit, automatic return, and saved session.

## 12. game.json Format

```json
{
    "name": "New Game",
    "description": "Short description of the game.",
    "executable": "NewGame.exe",
    "thumbnail": "thumbnail.jpg",
    "details_image": "details_image.jpg"
}
```

Name, executable, and thumbnail are required. Description and Details image are optional. File paths are resolved from the game's folder. Use double quotes and valid JSON without a trailing comma.

## 13. Future Development

- Ranger/Admin authentication before the Admin Menu.
- Actual game management, including enabling and disabling games.
- Working kiosk controls, automatic startup, fullscreen behavior, and controlled exit.
- Final styling, accessibility, and touchscreen testing.
- Testing all game builds, exit paths, and automatic window return.
- Analytics migration, reload/filter consistency, and stronger error handling.
- Possible export, additional analytics, and final leaderboard decisions.
- Packaging, deployment, and student/sponsor handoff.

The current source contains the documented features, but final kiosk testing and deployment remain unfinished. See `Documentation/TECHNICAL_DOCUMENTATION.md` for the fuller explanation of each component and maintenance notes.
