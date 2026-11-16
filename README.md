# Carters Lake Game Hub

Carters Lake Game Hub is a Python/Kivy application being developed for an offline Windows touchscreen kiosk. Visitors can browse the available games, view game information, enter basic visitor information, and launch games. Rangers can access a separate administrative area to review visitor engagement, manage the game library, check game health, and manage leaderboard settings and results.

**Current documentation update: November 6, 2026.**

## 1. Project Overview

The current Hub includes a Welcome screen, a dynamic Game Library, reusable Game Details pages, external game launching and monitoring, visitor information collection, session tracking, and local analytics storage.

The Ranger Control Center provides access to the Visitor Engagement dashboard, Game Hub Settings, Library Health, game management, and leaderboard settings. Rangers can also generate PDF analytics reports and manage recorded sessions.

### Running the Current Development Copy

The project uses Python, Kivy, and a virtual environment named `.venv` in the repository root. To set up a fresh clone on Windows, run `Documentation\setup.bat` once. After setup finishes, start the Hub using `Documentation\run.bat`.

See `Documentation/requirements.txt` for the required Python packages.

To run the application manually, open a terminal in the repository root and run:

```powershell
.\.venv\Scripts\python.exe Hub\main.py
```

The current game-launching workflow is designed for Windows game executables. Game builds are generally not stored in Git because they can be large. The game folders may contain tracked manifests and images, while the executable and supporting build files must be installed locally in the configured Games directory.

## 2. Project Folder Structure

```text
Carters-Lake-Game-Hub/
├── Hub/
│   ├── main.py
│   ├── paths.py
│   ├── exit_overlay.py
│   ├── core/
│   │   ├── hub_config.py
│   │   ├── native_file_dialogs.py
│   │   ├── tap_feedback.py
│   │   └── ui_common.py
│   ├── SECTIONS/
│   │   ├── welcome/
│   │   │   ├── welcome_screen.py
│   │   │   └── start_animation.py
│   │   ├── home/
│   │   │   └── home_screen.py
│   │   ├── game_details/
│   │   │   ├── game_details_screen.py
│   │   │   └── game_details_effects.py
│   │   ├── admin/
│   │   │   └── admin_screen.py
│   │   ├── settings/
│   │   │   ├── settings_screen.py
│   │   │   ├── arrange_games.py
│   │   │   └── kiosk_controls.py
│   │   ├── analytics/
│   │   │   ├── analytics_screen.py
│   │   │   ├── analytics.py
│   │   │   └── analytics_report.py
│   │   ├── leaderboard/
│   │   │   ├── leaderboard_screen.py
│   │   │   ├── leaderboard.py
│   │   │   ├── setup_boating_sample_scores.py
│   │   │   └── name_boating_sample_scores.py
│   │   └── library/
│   │       ├── game_loader.py
│   │       ├── game_management.py
│   │       └── library_health.py
│   ├── assets/
│   │   └── Default Images/    (shared replacement artwork for games)
│   └── data/                  (local runtime data; not in git)
│       ├── analytics.csv
│       ├── leaderboards/
│       └── reports/           (generated PDF reports)
├── Games/
│   └── each game's folder/
│       ├── game.json
│       ├── leaderboard.json   (optional)
│       ├── game executable and supporting files
│       └── images
├── Documentation/
│   ├── SETUP.md
│   ├── VERIFICATION.md
│   ├── requirements.txt
│   ├── setup.bat
│   └── run.bat
├── Packaging/
│   ├── INSTRUCTIONS.txt
│   ├── build_installer.bat
│   ├── build_installer.ps1
│   ├── installer.iss
│   └── other packaging files
└── .venv/                     (created during setup; not in git)
```

The `Hub/` folder contains the main application and its screens, supporting modules, images, and local runtime information. Its Python code is organized like this:

| Location | What it holds |
| --- | --- |
| `Hub/main.py` | Application entry point; registers every screen |
| `Hub/paths.py` | The one place that defines where `data/` (including `data/reports/`), `assets/` (including `assets/Default Images/`), `Games/` and the password file live. Keep it at the Hub root. |
| `Hub/exit_overlay.py` | Separate helper process for the on-screen game exit button. The installer and `hub.spec` expect it at the Hub root. |
| `Hub/core/` | Code shared by every section: configuration and password handling (`hub_config.py`), native file dialogs, tap feedback, and the shared Ranger look (`ui_common.py`) |
| `Hub/SECTIONS/<section>/` | One folder per part of the Hub. Each folder holds that section's screen (`<section>_screen.py`) plus its own logic, so everything for analytics, the leaderboard, game launching and so on is in one place |

Sections: `welcome`, `home`, `game_details` (game launch flow), `admin`, `settings` (library management popups), `analytics` (dashboard, session data and PDF reports), `leaderboard` (score storage, rankings and the leaderboard settings popup) and `library` (game detection, manifest edits and library health; no screen of its own).

Imports use the full path, for example `from SECTIONS.analytics.analytics import load_sessions` or `from core.hub_config import get_games_directory`. Never build file locations from `__file__`; import them from `paths.py` so moving a file cannot break data or asset paths.

The `Games/` folder contains the game folders that the Hub scans for valid `game.json` manifests. Large game builds and supporting files are generally excluded from Git.

The `Hub/data/` folder stores locally generated analytics, Ranger lockout information, settings, and leaderboard results. Generated PDF reports go in `Hub/data/reports/`. Everything under `Hub/data/` is created by use of the Hub on that machine, so it is listed in `.gitignore` and is not tracked by Git; each machine keeps its own copy and pulls never overwrite it. The `Hub/assets/Default Images/` folder holds the shared replacement artwork that Rangers can pick for games; it is tracked and ships with the installer.

The `Documentation/` folder contains setup information, dependency requirements, and technical verification notes. `VERIFICATION.md` provides additional implementation details for developers.

## 3. main.py

### Purpose

Starts `CartersLakeApp`, configures the Windows application window, installs touchscreen tap feedback, and creates the Kivy `ScreenManager`.

### Screen Management

| Name | Class | Purpose |
| --- | --- | --- |
| `welcome` | `WelcomeScreen` | Initial Welcome and Get Started screen |
| `home` | `HomeScreen` | Visitor Game Library and Ranger login access |
| `details` | `GameDetailsScreen` | Selected game information, visitor form, and launch |
| `admin` | `AdminMenuScreen` | Ranger Control Center |
| `analytics` | `AnalyticsScreen` | Visitor Engagement dashboard and reporting |
| `settings` | `SettingsScreen` | Game Library, Library Health, and leaderboard settings |

### How It Works

All six screens are registered when the application starts. The starting screen is `welcome`.

```text
welcome → home → details → visitor form → external game → home

home → Ranger login → admin
                       ├── analytics → Back → admin
                       └── settings  → Back → admin

admin → Close Launcher
```

The Welcome screen is the first page visitors see. Selecting Get Started opens the Game Library. Ranger access is handled separately through the Home screen's administrative login.

When changing screen classes or filenames, update the imports and screen registration in `main.py` as well.

## 4. game_loader.py

**Location:** `Hub/SECTIONS/library/game_loader.py`

### Purpose and Automatic Game Detection

`load_games()` scans the folders directly inside the currently configured Games directory and reads each folder's `game.json` file.

The default Games directory is the project's `Games/` folder. Rangers can select a different Games directory through the application settings.

### game.json Files and Validation

A valid game manifest must contain a nonempty `name` and a valid relative `executable` path. The `description` field is optional, but when included it must contain text.

The loader also reads the thumbnail, the optional details image, and the optional details video. If a details image is not provided, the thumbnail can be used as the fallback. If a details video is provided and the file exists, the Details page plays it instead of showing the details image; otherwise the image is used.

Folders with invalid manifests, unsafe file paths, or missing required information are not loaded as normal visitor games. A missing executable prevents the game from appearing in the normal Game Library, but Ranger tools can still display the entry so it can be checked or repaired.

### How It Works

The loader adds information such as the game folder, installation status, and resolved image paths while loading each game. These generated paths are used by the application and should not be saved back into `game.json`.

Game folders must stay directly inside the selected Games directory. The loader does not recursively search every folder for executables.

The `hidden` setting controls whether a game appears in the visitor Game Library. The `order` setting controls its position when a valid nonnegative number is provided. Games without a valid order use folder-name sorting as a fallback.

After adding or changing a game, use the available Refresh Games control or reload the application to update the visitor library.

## 5. home_screen.py

**Location:** `Hub/SECTIONS/home/home_screen.py`

### Purpose, Game Library, and Dynamic Game Cards

Creates the visitor Game Library. Valid games are displayed using their names and available thumbnail images. The library uses a scrolling card layout so additional games can be added without creating a separate screen for every game.

The screen also provides access to the Ranger login.

### Ranger/Admin Access

Rangers can open the administrative login from the Home screen. The login checks the locally stored Ranger password before opening the Ranger Control Center.

Failed login attempts are tracked locally. Repeated incorrect attempts can temporarily lock access.

### How It Works

Selecting a game passes its loaded information to the reusable Game Details screen. The same Details page is used for every game, rather than creating a new screen for each installed game.

Returning to the Home screen also ends the current in-memory Ranger display session.

## 6. game_details_screen.py

**Location:** `Hub/SECTIONS/game_details/game_details_screen.py` (effects: `game_details_effects.py` in the same folder)

### Purpose and Displaying Game Information

Displays the selected game's name, description, artwork, visitor information form, Play button, and leaderboard area when leaderboard functionality is configured.

The visitor form requires two pieces of information:

- **Visitor Type:** Child or Adult.
- **Player Code:** Exactly three letters, converted to uppercase.

The three-letter code is used as a display tag in session and leaderboard information. It is not a unique account or verified identity. Multiple visitors may use the same code.

The current form does not collect an exact age. The legacy `Age` field remains in the analytics CSV to preserve older records.

### Launching Games

The Hub checks the selected executable and launches it using Python's `subprocess` functionality.

The game is started with its own folder as the working directory. This is important because many game builds rely on nearby files, folders, libraries, and assets.

For example, Unity games may require their `_Data` folder and supporting DLL files to remain beside the executable. Copy the complete game build into its game folder instead of copying only the `.exe`.

### Monitoring Running Games and Automatic Hub Return

A background process watcher monitors the launched game. When the game process closes, the Hub records the session and uses Kivy's `Clock` to safely update the interface.

The application then brings the Hub window back into view and returns to the Game Library.

Some games can use the optional exit overlay setting. This provides an additional way for visitors to close a game and return to the Hub.

### Analytics Integration

A session UUID is created for each game launch. The Hub records the start time before launching the game and the end time when the monitored process exits.

Duration is calculated from those timestamps in seconds. This represents the time the game process remained open, not necessarily the amount of active gameplay or whether the player completed the game.

## 7. analytics.py

**Location:** `Hub/SECTIONS/analytics/analytics.py`

### Purpose and CSV Storage

Stores visitor session information locally in:

```text
Hub/data/analytics.csv
```

The data folder and CSV file are created when needed. The current CSV structure contains the following fields:

```csv
Session ID,Game Name,Player Type,Age,Player Code,Start Time,End Time,Duration Seconds
```

### Session Tracking

Each game launch receives a unique session ID. The session is associated with the game name, visitor category, three-letter player code, start time, end time, and process duration.

The `Age` column is retained for older records. The current visitor form does not collect an exact age, so new sessions leave that field blank.

Timestamps use the local date and time recorded by the computer. Session information is stored locally rather than uploaded to an online account service.

### How It Works

- `save_game_session()` saves a completed game session.
- `load_sessions()` reads the saved session records.
- `delete_session(session_id)` removes a selected session by its unique ID.
- `clear_all_sessions()` removes all saved session records while retaining the CSV headings.
- `write_sessions()` rewrites retained records without dropping visitor fields.
- `category_counts()` summarizes Child, Adult, and unknown visitor categories.
- `player_session_label()` formats the player code and visitor category for display.

The application checks the existing CSV headings and can add newly introduced columns while preserving older records. Older records are not automatically assigned visitor categories or player codes that were never collected.

## 8. admin_screen.py

**Location:** `Hub/SECTIONS/admin/admin_screen.py`

### Purpose and How It Works

Provides the Ranger Control Center after a successful login.

The menu gives Rangers an overview of visitor engagement and the current game library. It includes quick session totals, average session duration, most-played game information, and a small game-usage overview.

The main administrative areas include:

- **Analytics:** Opens the full Visitor Engagement dashboard.
- **Game Hub Settings:** Opens the library management and configuration tools.
- **Current Games:** Provides a quick look at the installed game library and its current health status.
- **Close Launcher:** Closes the Hub application.

The overview can be refreshed to reread session information and update the displayed library status.

## 9. analytics_screen.py

**Location:** `Hub/SECTIONS/analytics/analytics_screen.py` (PDF output: `analytics_report.py` in the same folder)

### Purpose and Reading Analytics

Displays the full Ranger Visitor Engagement dashboard. This screen is used to review recorded game sessions and understand how visitors are interacting with the installed games.

The dashboard reads the local analytics CSV. It can be refreshed to load the latest saved sessions.

### Analytics Overview

The dashboard provides summary information about recorded sessions, including session totals, average session duration, game usage, and visitor engagement information.

The detailed overview helps Rangers review the collected information without needing to open the CSV manually.

### Filters and Session Review

The dashboard includes filtering and review controls so Rangers can narrow down the displayed session information.

Filters affect the displayed analytics rather than deleting the original records. Refreshing the dashboard reloads the locally saved session data.

Individual session records can be reviewed and deleted when necessary. Deleting a selected session removes that record from the stored analytics data. Clear All Session Data removes all saved sessions after confirmation.

### PDF Reports

The dashboard includes a PDF Report option. Rangers can preview a report and save the generated PDF to a selected location.

The report is generated from the session information available to the dashboard. The generated PDF is a separate report file and does not replace the original analytics CSV.

Generated reports are stored under `Hub/data/reports/` by default when that location is selected.

## 10. settings_screen.py

**Location:** `Hub/SECTIONS/settings/settings_screen.py` (popups: `arrange_games.py`, `kiosk_controls.py` in the same folder; leaderboard popup: `Hub/SECTIONS/leaderboard/leaderboard_screen.py`)

### Purpose and Current Features

Provides the main Ranger settings area for managing the game library and reviewing its health.

The screen contains the Game Library, Library Health, and a separate Leaderboard Settings area.

### Game Library Management

Rangers can review installed game entries and make supported changes to the game library.

Current management features include:

- Editing game descriptions and display information.
- Replacing game thumbnails and details artwork.
- Hiding or showing games in the visitor Game Library.
- Managing game order.
- Refreshing the game library after changes.

Changes to game information are saved to the relevant `game.json` file. Artwork replacements are copied into the game folder and referenced by the manifest. Original artwork files are retained.

### Library Health

Library Health checks game folders and their manifests for common problems.

Checks include missing files, invalid manifest information, unsafe paths, and optional leaderboard setup issues.

Health results distinguish between problems that prevent a game from loading or starting and warnings that need attention but do not necessarily block the game.

The health scan is a file and configuration check. It does not prove that a game will run correctly, that every asset works inside its original game engine, or that the complete game build is error-free.

### Leaderboard Settings

Leaderboard Settings provides a separate area for reviewing and configuring supported leaderboard functionality.

A game can launch without leaderboard integration. However, automatically recording a real score or completion time requires the game itself to submit a valid result file using the Hub's expected format.

## 11. Adding a New Game

1. Create a new folder inside the configured Games directory.
2. Copy the complete game build and all supporting files into that folder.
3. Add a valid `game.json` file.
4. Add a thumbnail image and, if needed, a separate details image or a short looping preview video (see "Details Page Preview Videos" below).
5. If the game will submit leaderboard results, add the required leaderboard configuration and implement the result-file submission described below.
6. Make sure the executable and image filenames match the manifest.
7. Use the Ranger library refresh or restart the Hub.
8. Check the game card, Details page, visitor form, launch, game exit, automatic return, and saved session.
9. If leaderboard integration is enabled, test both a completed result and an unfinished session.

Only the game manifest, supported image files, and each game's `preview.mp4` details video are generally tracked in Git. The executable and supporting build files must be installed separately when setting up the kiosk.

## 12. game.json Format

A basic game manifest can look like this:

```json
{
    "name": "New Game",
    "description": "Short description of the game.",
    "executable": "NewGame.exe",
    "thumbnail": "thumbnail.jpg",
    "details_image": "details_image.jpg",
    "details_video": "preview.mp4",
    "launch_args": ["-popupwindow"],
    "hidden": false,
    "order": 0,
    "needsExitOverlay": false
}
```

The `name` and `executable` fields are required. The description, thumbnail, details image, details video, launch arguments, visibility, order, and exit overlay settings provide additional information and behavior.

| Field | Purpose |
| --- | --- |
| `name` | Name displayed in the Game Library |
| `description` | Short description displayed on the Details page |
| `executable` | Relative path to the game's executable |
| `thumbnail` | Relative path to the Game Library thumbnail |
| `details_image` | Optional Details page image; can fall back to the thumbnail. Not shown when a valid `details_video` exists |
| `details_video` | Optional short looping `.mp4` shown on the Details page (muted, relative path) |
| `launch_args` | Optional list of command-line arguments passed to the game, for example `["-popupwindow"]` or `["-monitor", "1"]`. `{screen_width}` and `{screen_height}` are replaced with the primary monitor's pixel size |
| `hidden` | Hides the game from the visitor Game Library when set to `true` |
| `order` | Controls the game's position when set to a valid nonnegative integer |
| `needsExitOverlay` | Enables the optional exit overlay for games that need it |

Paths should be relative to the game's folder. Do not use absolute paths or `..` to reference files outside the folder. Use valid JSON with double quotes and no trailing commas.

### Details Page Preview Videos

The Details page can play a short looping video of the game instead of a still image or animated GIF. Videos are played with `ffpyplayer`, which is listed in `Documentation/requirements.txt`. The clip is muted, starts when the page opens, and stops when the page closes. If `details_video` is missing, the file is not found, or the clip cannot play, the Details page falls back to `details_image` (or the thumbnail). Library Health warns when the file is missing.

Record a clip of the game on the primary monitor and encode it small, for example:

```powershell
ffmpeg -y -f gdigrab -framerate 30 -t 8 -offset_x 0 -offset_y 0 -video_size 2560x1440 -i desktop -an -vf "scale=-2:720,fps=24" -c:v libx264 -profile:v main -crf 28 -preset slow -pix_fmt yuv420p -movflags +faststart "Games\Example Game\preview.mp4"
```

Use `-video_size` equal to the monitor's resolution. Keep clips around 5-10 seconds at 720p; each existing clip is a few hundred KB. Use H.264 with `yuv420p`, or it may not play. Name the file `preview.mp4` so Git tracks it. The Ranger artwork picker does not select videos yet; add `details_video` to `game.json` by hand.

## 13. Leaderboard Integration

### Purpose

The leaderboard system allows compatible games to submit a score or completion time to the Hub. The Hub can then associate the result with the session and display rankings for that game.

Adding a leaderboard configuration does not automatically extract scores from an existing game. The game itself must be updated to submit a result.

### leaderboard.json Configuration

A game that supports leaderboard results uses a `leaderboard.json` file beside its `game.json` manifest.

Example:

```json
{
    "version": 1,
    "enabled": true,
    "metric": "completion_time_seconds",
    "direction": "lower"
}
```

Supported metrics are:

- `score` — commonly ranked from highest to lowest.
- `completion_time_seconds` — commonly ranked from lowest to highest.

The `direction` value determines whether higher or lower values rank first.

### Game Result Submission

The Hub provides the launched game with environment variables that identify the current session and where its result should be saved.

| Environment Variable | Purpose |
| --- | --- |
| `GAME_HUB_SESSION_ID` | Unique ID for the current game launch |
| `GAME_HUB_GAME_ID` | Game folder name used as the game identifier |
| `GAME_HUB_RESULT_PATH` | Full path where the game should write its result JSON |

Example result format:

```json
{
    "version": 1,
    "session_id": "USE_THE_LAUNCH_ENVIRONMENT_VALUE",
    "game_id": "USE_THE_LAUNCH_ENVIRONMENT_VALUE",
    "completed": true,
    "score": 1250,
    "completion_time_seconds": 72.4
}
```

The example session and game IDs must be replaced with the values supplied by the Hub. A game should write its result file before the launched process exits.

For an unfinished run, the game can submit `completed: false` with the required version and IDs. For a completed run, it should submit the configured metric as a valid JSON number.

The Hub validates the result before saving it. Missing or invalid results can appear as Library Health warnings. Games without leaderboard integration can still launch and generate ordinary session analytics.

See `Documentation/VERIFICATION.md` for the more detailed result format, validation rules, and storage behavior.

## 14. Future Development and Remaining Work

The project has moved beyond the original launcher and basic analytics design. The main systems for Ranger access, game management, visitor engagement, session storage, reporting, and leaderboard support are implemented in the current development source.

The remaining work is focused on verification, deployment, and improving reliability.

- Final touchscreen testing on the actual kiosk hardware.
- Testing all installed game builds, including normal exits, early quits, crashes, and automatic Hub return.
- Verifying game-specific leaderboard integration and result handling.
- Confirming the configured Games directory and file permissions on the deployment device.
- Validating a clean installation using the setup scripts on the target Windows environment.
- Finalizing automatic startup, kiosk lockdown, fullscreen behavior, and controlled exit for deployment.
- Reviewing analytics accuracy and long-term storage needs.
- Improving error handling and documenting recovery steps for common library and game-launch problems.
- Completing packaging and preparing the final developer and sponsor handoff.

The current source includes packaging scripts under `Packaging/`, but a successful installer build and final kiosk deployment should be verified separately before treating them as complete.

For additional implementation details, see `Documentation/VERIFICATION.md`.
