# Carters Lake Game Hub

## Technical Documentation

Updated October 24, 2026.

This document explains the current structure and functionality of the Carters Lake Game Hub. It is intended to help current and future students understand how the project works, why certain design decisions were made, and how the system can be expanded later.

The Game Hub is being developed as an offline touchscreen kiosk. Visitors can choose a game, view its information, and launch it. Rangers/Admins can view anonymous game usage information through a separate menu.

The descriptions below reflect the current project files. Authentication, game management, and final kiosk deployment are still future work.

Device Specifications

Device: EloPOS / Windows I-Series
Operating System: Windows 10 IoT Enterprise 64-bit
Image Revision: D
Motherboard/Chipset: H310/Q370
Processor: Intel(R) Core(TM) i3-8100T CPU @ 3.10 GHz
RAM: 8.00 GB (7.87 GB usable)
System Type: 64-bit operating system, x64-based processor
Touch: 10-point touch support
Resolution: 1920 × 1080
Available Storage: Approximately 71.1 GB free

## 1. Current Project Structure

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
│   └── EachGameFolder/
│       ├── game.json          (in git)
│       ├── thumbnail and details images (in git)
│       ├── Game.exe           (not in git)
│       └── supporting game files (not in git)
├── Documentation/
│   ├── README.md
│   ├── SETUP.md
│   ├── TECHNICAL_DOCUMENTATION.md
│   ├── analytics.csv          (sample file)
│   ├── requirements.txt
│   ├── setup.bat
│   └── run.bat
└── .venv/                     (created by setup.bat, not in git)
```

Game builds are large, so `.gitignore` excludes everything in `Games/` except each game's `game.json` and image files (`.jpg`, `.jpeg`, `.png`, `.gif`). The live `Hub/data/analytics.csv` is also excluded. `Documentation/analytics.csv` is a sample showing the format.

`game_loader.py` finds `Games/` by going up one level from `Hub/`, and `analytics.py` stores data in `Hub/data/`. Both resolve paths from their own file location, so the app works from any working directory.

Different responsibilities are separated into different Python files. This keeps `main.py` simple and makes individual features easier to understand and maintain.

The old `Screens/admin_screen.py` analytics page has been renamed to `Screens/analytics_screen.py`. Its class is now `AnalyticsScreen`. The `admin` screen name now belongs to the separate Admin Menu.

## 2. Development Environment

The project uses Python, Kivy, local JSON files, and local CSV storage. VS Code is used for development, and Git/GitHub can be used for collaboration.

The Python virtual environment is named `.venv` and lives in the repository root. It keeps this project's packages separate from other Python installations. It is not stored in git, so each developer creates their own. Dependencies are listed in `Documentation/requirements.txt`.

On a fresh clone, run `Documentation\setup.bat` once (Windows, Python 3.10 to 3.13) and then `Documentation\run.bat` to start the Hub. `SETUP.md` has the manual steps.

From a terminal opened in the repository root, start the Hub directly with:

```powershell
.\.venv\Scripts\python.exe Hub\main.py
```

The current launcher starts Windows executable files. Each game must also be able to run locally for the complete kiosk experience to work offline.

## 3. main.py

### Purpose

`main.py` starts the Kivy application, creates the `ScreenManager`, registers the screens, and chooses the starting page.

### Screen Management

| Screen name | Class | File | Purpose |
| --- | --- | --- | --- |
| `home` | `HomeScreen` | `Hub/Screens/home_screen.py` | Visitor Game Library |
| `details` | `GameDetailsScreen` | `Hub/Screens/game_details_screen.py` | Selected game information and launch button |
| `admin` | `AdminMenuScreen` | `Hub/Screens/admin_menu_screen.py` | Ranger/Admin navigation menu |
| `analytics` | `AnalyticsScreen` | `Hub/Screens/analytics_screen.py` | Usage dashboard and session management |
| `settings` | `SettingsScreen` | `Hub/Screens/settings_screen.py` | Placeholder for future management controls |

### How It Works

`CartersLakeApp.build()` adds all five screens to one manager. The application starts with:

```python
screen_manager.current = "home"
```

Changing `self.manager.current` switches pages within the same Kivy application.

```text
Game Library (home)
├── Selected Game (details)
│   └── Play → External game → Game closes → Game Library
└── Ranger / Admin Menu (admin)
    ├── Analytics (analytics) → Back → Admin Menu
    └── Game Hub Settings (settings) → Back → Admin Menu

Admin Menu → Back to Game Library → home
```

## 4. game_loader.py

### Purpose and Automatic Game Detection

`load_games()` scans the folders directly inside `Games/` in the repository root. Each usable game has its own folder and `game.json` manifest. A manifest is a small file that describes the game to the Hub.

The Home screen uses the returned game information instead of a hard-coded list of games.

### Game Manifest Validation

The current required fields are `name`, `executable`, and `thumbnail`. Their values must not be missing or empty. `description` and `details_image` are optional.

The loader handles installation problems as follows:

- A missing `Games/` folder returns an empty game list.
- Folders without `game.json` are skipped.
- Corrupted JSON or other loading errors are reported in the terminal, and the affected game is skipped.
- Games with missing or empty required fields are skipped.
- Games whose executable file cannot be found are skipped.
- A missing thumbnail image file does not prevent the game from loading. The Home screen displays `No Thumbnail`.
- A problem with one game does not stop other valid games from loading.

### Generated Paths

The loader adds `folder`, `thumbnail_path`, and `details_image_path` to each game's information. These tell the other screens where its files are located.

When `details_image` is omitted or empty, the Details image path uses the thumbnail. If a separate Details image is listed but missing, the Details screen clears its image and prints a message; it does not automatically switch to the thumbnail in that case.

### How It Works

The loader finds a folder, reads its manifest, checks the required fields and executable, builds the paths, and adds the valid game to the returned list. Restart the Hub after installing a new game because the current Home screen builds its cards during initialization.

## 5. home_screen.py

### Purpose and Game Library

The Home screen is the main visitor page. It shows the Hub title, a `Ranger / Admin` button, and a two-column game grid inside a vertical `ScrollView`.

### Dynamic Game Cards

`create_game_cards()` calls `load_games()` and creates one card for each returned game. Each card contains a thumbnail or `No Thumbnail` label and a button with the game's display name. Extra rows can be reached by scrolling.

### Opening a Game

`open_game(game_info)` finds the `details` screen, calls `show_game(game_info)`, and switches to `details`. One Details screen is reused for all games.

### Ranger/Admin Access

The `Ranger / Admin` button opens `admin`, which is now the Admin Menu. It does not open the analytics dashboard directly.

There is currently no password check. Authentication is planned between the Home screen and the Admin Menu so one login can protect both Analytics and Settings.

## 6. game_details_screen.py

### Purpose and Displaying Game Information

The Details screen shows a Back button, game title, Details image, short description, `PLAY GAME` button, and a leaderboard placeholder.

`show_game()` stores the selected dictionary in `self.current_game` and updates the displayed information. Back returns to `home`.

Individual games currently manage their own scores. The Hub's leaderboard label is a placeholder and is not connected to a shared score database.

### Launching Games

`play_game()` combines the game folder and executable name with `os.path.join()`. It checks that the executable still exists before launching it.

The start time is captured immediately before launch. The game is started with:

```python
subprocess.Popen([executable_path], cwd=game_folder)
```

`cwd` tells the game to run from its own folder. Unity builds often need their `_Data` folder, DLL files, and other supporting files beside the executable. Keep the complete build together.

Missing executables and launch errors are reported in the terminal.

### Monitoring Running Games

The Hub stays running while the external game runs. A separate daemon thread calls `watch_game()` and waits with `game_process.wait()`.

Waiting in a background thread keeps Kivy's interface from freezing. Monitoring follows the specific process returned by `Popen`. A game that starts a separate child process and immediately closes its original process needs additional testing or handling.

### Automatic Hub Return and Analytics Integration

When the monitored process ends, `watch_game()` records the end time and calculates whole seconds of duration. It calls `save_game_session()` and then uses `Clock.schedule_once()` to request a safe interface update on Kivy's main thread.

`return_to_hub()` calls `Window.show()`, raises the Hub window, and switches to `home`. This prepares the Game Library for the next visitor.

```text
Select game → Open Details → Press PLAY GAME
→ Record start → Launch and monitor external process
→ Process ends → Record end and duration → Save session
→ Show Hub → Return to Game Library
```

Duration measures how long the monitored process ran. It does not prove that the visitor was actively playing for the entire time or completed the game.

## 7. analytics.py

### Purpose and CSV Storage

`analytics.py` manages anonymous game-session data in `Hub/data/analytics.csv`. It creates the data folder when needed. The first save creates the CSV headings if the file does not already exist.

The current headings are:

```csv
Session ID,Game Name,Start Time,End Time,Duration Seconds
```

| Column | Meaning |
| --- | --- |
| Session ID | Unique UUID generated for each saved session |
| Game Name | Game display name |
| Start Time | Local start timestamp in `YYYY-MM-DD HH:MM:SS` format |
| End Time | Local end timestamp in the same format |
| Duration Seconds | Whole seconds between the start and end |

No visitor name is required. A Session ID identifies a saved play session, not a person.

### Session Functions

| Function | Responsibility |
| --- | --- |
| `get_analytics_file()` | Create the data folder if needed and return the CSV path |
| `save_game_session(...)` | Generate a Session ID and append one completed session |
| `load_sessions()` | Read CSV rows as dictionaries; return an empty list if the file is absent |
| `delete_session(session_id)` | Remove rows matching the selected Session ID |
| `clear_all_sessions()` | Remove every session row while retaining the current headings |
| `write_sessions(sessions)` | Rewrite headings and the rows retained after a deletion |

New sessions are appended rather than replacing earlier sessions. Deletion rewrites the file with the remaining rows. Clearing all data resets the whole file to its headings.

### Older CSV Files

Earlier versions used four columns without `Session ID`. The current code does not automatically migrate those files or assign IDs to their old rows. Saving five-column rows into an old four-column file can make later reads incorrect.

Before using the current analytics version with older data, back up the CSV and deliberately migrate it to the five-column format with a unique ID for every row, or intentionally reset it. Individual deletion depends on valid unique IDs. Do not treat blank IDs as safe row identifiers.

## 8. admin_menu_screen.py

### Purpose

`AdminMenuScreen` gives Rangers/Admins one place to choose an administrative page.

### How It Works

The `ANALYTICS` button opens `analytics`. The `GAME HUB SETTINGS` button opens `settings`. `Back to Game Library` opens `home`.

The menu contains navigation. Session calculations and deletion controls belong to the Analytics screen.

## 9. analytics_screen.py

### Purpose and Reading Analytics

`AnalyticsScreen` reads sessions through `load_sessions()` and turns them into a dashboard. It replaces the former `AdminScreen` analytics class.

Entering the page or pressing `Refresh` reloads the CSV and rebuilds the game and date choices. The current reload also sets the dashboard back to all loaded sessions. Filter labels may retain previous selections, so use `Clear Filters` to return the controls and displayed results to a consistent unfiltered state.

### Analytics Calculations

The summary cards show total sessions, most played game, and average session time. These are calculated from the currently displayed session set.

Total sessions is the number of rows. Play counts count how often each game name appears. The most played game has the highest count. Average time is total duration divided by session count, converted to whole seconds and displayed as seconds or minutes and seconds.

When there are no sessions, the cards show `0`, `No Data`, and `0 sec`.

### Automatic Filters

Changing a filter immediately updates the summary cards, graph, and session list. There is no separate Apply button.

| Filter | Current behavior |
| --- | --- |
| Game | All games or one game name found in saved sessions |
| Start date | Include sessions starting on or after the selected date |
| End date | Include sessions starting on or before the selected date |
| Duration | All durations, under 1 minute, 1–5 minutes, or over 5 minutes |

Both date limits use the date portion of `Start Time`. The End Date control is the upper limit of that range; it does not filter the CSV's `End Time` column. Date choices come from recorded session start dates and are displayed as `MM/DD/YYYY`.

Duration boundaries are less than 60 seconds, 60 through 300 seconds inclusive, and more than 300 seconds. Selected filters are combined, so a session must match all of them. When filtering, rows with an unreadable start timestamp are excluded. Invalid duration values are treated as zero by the current display helper.

`Clear Filters` restores all games, unrestricted dates, and all durations. It changes the displayed selection without deleting data.

### Game Usage Graph

The `Game Usage` section displays horizontal green bars and a count for each game in the current results. Bar lengths are relative to the highest count in those results. The graph measures recorded plays, rather than scores or total playing time.

### Individual Play Sessions

The scrollable list shows Date, Game, Start Time, Duration, and an Action column. Newest sessions appear first. Each row has a `Delete` button tied to its Session ID, even though the ID is not displayed in the list.

### Delete and Clear Controls

Deleting a session opens a confirmation popup. Cancel leaves the data unchanged. Confirm calls `delete_session()` and reloads the dashboard.

`CLEAR ALL SESSION DATA` opens a separate confirmation popup. Confirm calls `clear_all_sessions()` and removes every stored session, including sessions hidden by filters. The CSV headings remain. There is no undo feature.

These controls are different from `Clear Filters`, which only resets viewing options. Back returns to `admin`.

## 10. settings_screen.py

### Purpose and Current State

`SettingsScreen` is currently a placeholder for future Game Hub management.

It displays a Game Management section with a disabled `Manage Games` button and a note that management will be added later. The Kiosk Controls section also contains an explanatory note rather than working controls.

There is currently no interface for installing, editing, enabling, disabling, or removing games, and no working kiosk configuration control on this page. `Back to Admin Menu` returns to `admin`.

## 11. Offline Design and Scorekeeping

The Hub reads local JSON manifests and stores analytics in a local CSV. No online service or centralized SQL database is required by the current Hub.

Individual games retain their own scoring systems and leaderboards. Usage analytics are separate from those scores. The Hub's Details leaderboard remains a placeholder.

## 12. Adding a New Game

1. Create a folder for the game inside `Games/`.
2. Copy the complete game build into it, including supporting folders and DLL files. The build stays out of git. Share it with the team separately.
3. Add a `game.json` with nonempty `name`, `executable`, and `thumbnail` values.
4. Add the thumbnail and, optionally, a separate Details image and description. `game.json` and image files (`.jpg`, `.jpeg`, `.png`, `.gif`) are committed to git.
5. Make sure filenames in the manifest match the installed files.
6. Restart the Hub to rebuild the Game Library.
7. Check the card, Details page, launch, return to the Hub, and saved analytics session.

```text
Games/
└── NewGame/
    ├── NewGame.exe
    ├── game.json
    ├── thumbnail.jpg
    ├── details_image.jpg
    └── other files required by the game
```

## 13. game.json Format

```json
{
    "name": "New Game",
    "description": "Short description of the game.",
    "executable": "NewGame.exe",
    "thumbnail": "thumbnail.jpg",
    "details_image": "details_image.jpg"
}
```

`name` is the display name. `executable` identifies the program to launch. `thumbnail` identifies the Game Library image. These three fields are required.

`description` is optional text for the Details screen. `details_image` is an optional larger image or supported animated image. If omitted, the thumbnail path is used. Filenames are resolved relative to the game's folder.

Use valid JSON with double quotes and no trailing comma after the last field. Keep visitor descriptions short and easy to read.

## 14. Important Design Decisions

- Separate files keep startup, loading, visitor screens, analytics storage, and administrative pages understandable.
- Manifest-based discovery allows new game packages without editing the Home screen's code.
- Local CSV storage supports offline use and can be opened outside the Hub.
- Session IDs allow a specific saved session to be removed without relying on game names or timestamps.
- Background process monitoring keeps the interface responsive while the game runs.
- The Admin Menu provides one future authentication entry point for both administrative pages.

## 15. Current Features

The current source includes all five screens, a dynamic scrolling game library, manifest validation, game Details images, external executable launching, process monitoring, automatic return to the library, local session storage with IDs, summary statistics, automatic filters, a game usage graph, individual session history, and confirmed delete/clear controls.

Earlier project notes report successful multi-session storage and game-loader error checks. This documentation update was checked against the current source; it does not establish that every feature has passed final kiosk testing.

## 16. Future Development

- Add Ranger/Admin authentication before the Admin Menu.
- Implement actual game management in Settings, including the proposed enable/disable workflow.
- Implement kiosk controls, automatic startup, final fullscreen behavior, and controlled Ranger exit.
- Improve styling, spacing, accessibility, and touchscreen usability.
- Test all installed games, normal and early exits, window focus, and long-running kiosk use.
- Improve analytics reload/filter consistency, older CSV migration, and storage error handling.
- Consider analytics export and additional statistics if needed by the sponsor.
- Decide whether the Hub leaderboard placeholder should be connected to games or removed.
- Complete packaging, deployment, maintenance instructions, and handoff documentation.

## 17. Notes for Future Students

Keep each file focused on its own responsibility. Put game-specific information in `game.json` rather than hard-coding it in the interface.

Keep Unity builds together. Back up analytics before changing CSV columns, deleting sessions, or resetting the file. Both `analytics.py` and `analytics_screen.py` depend on the current column names.

The import in `main.py` must match the actual class name:

```python
from Screens.analytics_screen import AnalyticsScreen
```

The folder name `Screens` is case-sensitive on some systems, so keep the import and the folder capitalization identical.

The class in that file must be `AnalyticsScreen`, and its Back action must return to `admin`. Keep this documentation and the README updated when behavior changes.
