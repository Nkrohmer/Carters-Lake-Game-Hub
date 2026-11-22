# Carters Lake Game Hub — Technical Documentation

Updated October 30, 2026. Describes the inspected desktop source plus the accompanying scope/time-frame update. Apply the replacement Python files before relying on the new deletion controls.

## 1. Purpose and current capabilities

The Hub is an offline Windows touchscreen launcher built with Python and Kivy. Visitors browse games, open Details, provide a three-letter display tag and Child/Adult category, and launch a local executable. Rangers authenticate to manage the library, review analytics, generate reports, and manage leaderboard results.

Authentication, game management, analytics reporting, and local leaderboards are implemented; they are no longer placeholders. Existing games without result integration still launch and record session analytics, but cannot submit real scores automatically. No online account service, cloud leaderboard upload, GPS tracking, or extraction of scores from old binaries is implemented.

## 2. Project structure and responsibilities

```text
Carters-Lake-Game-Hub/
  README.md
  Hub/
    main.py
    paths.py
    exit_overlay.py
    core/
      hub_config.py
      native_file_dialogs.py
      tap_feedback.py
      ui_common.py
    SECTIONS/
      welcome/
        welcome_screen.py
        start_animation.py
      home/
        home_screen.py
      game_details/
        game_details_screen.py
        game_details_effects.py
      admin/
        admin_screen.py
      settings/
        settings_screen.py
        arrange_games.py
        kiosk_controls.py
      analytics/
        analytics_screen.py
        analytics.py
        analytics_report.py
      leaderboard/
        leaderboard_screen.py
        leaderboard.py
        setup_boating_sample_scores.py
        name_boating_sample_scores.py
      library/
        game_loader.py
        game_management.py
        library_health.py
    assets/
      Default Images/           # shared replacement artwork
    data/                       # private runtime data; ignored by git, not distributed
      reports/                  # generated PDFs; not distributed
  Games/
    EachGame/
      game.json
      leaderboard.json          # optional ranking configuration
      Game.exe and supporting build files
      images
  Documentation/
    TECHNICAL_DOCUMENTATION.md
    SETUP.md
    CHANGELOG.md
    requirements.txt
    setup.bat
    run.bat
  Student Documentation/
    README.md
    01 Getting Started.md
    02 Adding a Game.md
    03 Leaderboard Integration.md
    04 Testing and Troubleshooting.md
    05 Handoff Checklist.md
    Examples/
```

| Module | Responsibility |
| --- | --- |
| `main.py` | Windows DPI/window setup, ScreenManager, installation of public tap feedback |
| `SECTIONS/library/game_loader.py` | Validated manifest loading, game-folder/path checks, visibility and stable ordering |
| `SECTIONS/library/game_management.py` | Atomic manifest edits, nondestructive artwork replacement, hide/show and order persistence |
| `core/hub_config.py` | Configured games directory, Ranger password verification/change, preference persistence |
| `SECTIONS/library/library_health.py` | Read-only manifest/file checks, severity classification, plain-language guidance |
| `SECTIONS/leaderboard/leaderboard.py` | Optional configuration, per-launch contexts, result validation, storage, ranking and deletion |
| `SECTIONS/analytics/analytics.py` | Session CSV, schema migration, category summaries and deletion |
| `SECTIONS/analytics/analytics_report.py` | In-memory one-page PDF creation/preview and unique dated PDF saves |
| `core/native_file_dialogs.py` | Topmost Tk native folder/image pickers on the main UI thread |
| `SECTIONS/welcome/start_animation.py` | Translucent Start-button ripple and Home crossfade |
| `SECTIONS/game_details/game_details_effects.py` | Water heading, independent animated bubble panels, reversible scale/fade transition |
| `core/tap_feedback.py` | Nonblocking, bounded public tap ripples; suppressed on Ranger screens and modals |
| `paths.py` | Single source of truth for data, asset, report, password and Games locations |
| `core/ui_common.py` | Shared Ranger colors, buttons, labels and widgets |
| `exit_overlay.py` | Optional delayed Windows game exit control |

Shared Ranger colors, rounded buttons/spinners, hover/press helpers and chart bars live in `core/ui_common.py`; every Ranger screen imports them from there (`analytics_screen` re-exports them for older imports). All file locations (data, assets, reports, password file, Games) are defined once in `paths.py`; do not compute paths from `__file__` elsewhere.

## 3. Screens and navigation

Screen modules live in `Hub/SECTIONS/<section>/<section>_screen.py` and are registered in `main.py`.

| Screen name | Class | Purpose |
| --- | --- | --- |
| `welcome` | `WelcomeScreen` | Initial Get Started screen; routes Ranger login through Home |
| `home` | `HomeScreen` | Responsive scrolling bubble game cards and animated heading |
| `details` | `GameDetailsScreen` | Separate game and leaderboard bubbles; visitor form; external launch |
| `admin` | `AdminMenuScreen` | Ranger Control Center with analytics and quick library controls |
| `analytics` | `AnalyticsScreen` | Visitor Engagement, filters, detailed on-screen summary, PDF and session deletion |
| `settings` | `SettingsScreen` | Game Library, quick Library Health, separate Leaderboard Settings section |

Startup selects `welcome`. Public flow is `welcome → home → details → visitor form → external game → home`. Ranger flow is `authenticated login → admin → analytics/settings → admin`; returning Home ends the in-memory Ranger display session. Do not rename classes without updating imports in `main.py`.

Opening Details expands and fades; Back shrinks and fades. Bubble motion affects decorative edges, not child layout. Animation timers stop when their screens leave and old card timers stop before library rebuilds. The safe interior is calculated against maximum edge movement so titles and Play remain inside the bubble.

## 4. Environment and launch

The inspected development environment uses Python 3.13.15, Kivy 2.3.1, Pillow 10.4.0, ReportLab 5.0.1, pypdfium2 5.14.0 and ffpyplayer 4.5.4 (Details page videos). These are observed dependency versions, not a claim that clean installation or kiosk deployment has been retested. Tcl/Tk is provided by the Python installation rather than a pip package.

Existing `Documentation/setup.bat` searches Python 3.12, 3.13, 3.11 and 3.10, creates `.venv`, and installs `Documentation/requirements.txt`. `run.bat` launches through that environment. The main app configures a borderless Windows-sized window; unattended startup, OS lockdown and final distribution remain deployment work.

Earlier project notes identify a Windows 10 IoT/EloPOS kiosk with an i3-8100T, 8 GB RAM, 1920×1080 display and touch support. Those hardware notes were not independently audited during this update. Check the actual sponsor device, graphics support and usable storage before handoff.

## 5. Game discovery and manifests

The default library is the project's `Games` folder. `hub_config.get_games_directory()` honors the configured directory in `Hub/data/hub_settings.json`. The loader checks direct subfolders, not a recursive tree of arbitrary executables.

`game.json` must be an object with a nonblank string `name` and a valid relative `executable` path. If present, `description` must be text. Missing artwork can use a fallback and generates a health warning; a missing executable excludes the game from normal Home loading. Unsafe image paths can invalidate a manifest even if the EXE exists. `details_image` falls back to the thumbnail when omitted; a separately configured but missing details image is reported instead of silently changing configuration. An optional `details_video` (a short muted looping `.mp4`, played by ffpyplayer) replaces the details image on the Details page when the file exists; if it is missing or fails to play, the image is shown and Library Health warns about a missing file. An optional `launch_args` list is passed to the game executable at launch, with `{screen_width}` and `{screen_height}` replaced by the primary monitor size.

```json
{
  "name": "Lake Challenge",
  "description": "Find hazards and keep lake visitors safe.",
  "executable": "LakeChallenge.exe",
  "thumbnail": "thumbnail.png",
  "details_image": "details.png",
  "details_video": "preview.mp4",
  "launch_args": ["-monitor", "1"],
  "hidden": false,
  "order": 0,
  "needsExitOverlay": false
}
```

The loader adds `folder`, `installed`, `thumbnail_path`, `details_image_path` and `details_video_path` in memory. Do not persist these generated absolute paths in manifests. Paths must stay inside the game folder; absolute paths, `..` traversal and escaping links are rejected. Preserve Unity `_Data` folders, DLLs and other build files beside the EXE.

Valid nonnegative integer `order` values sort first; folder-name ordering is the stable fallback. Hidden games are omitted from Home. Ranger views request hidden games and games missing executables so repairs remain possible. Refresh Games reloads Home cards after installations or edits.

## 6. Ranger library and health

Ranger Settings has Game Library and Library Health side by side on wide displays. Leaderboard Settings is a separate section below Game Library, not a button under every game. Edit/Hide remain side by side. The editor provides text fields, preview cards and matching artwork controls, with confirmation before save.

Manifest writes use temporary files and replace-on-success. Artwork is verified, limited to 50 MB, copied to unique names in the game folder, then referenced from the manifest. Supported extensions are PNG, JPG, JPEG, GIF and BMP. Original images are retained. The picker handles images only; `details_video` is edited in `game.json` by hand. Native Windows dialogs select files/folders; `Hub/assets/Default Images` is a shared replacement-artwork folder opened from Directories.

The quick health preview is intentionally concise: issue, short impact and additional-issue count. Tapping a game opens full Library Health with that folder selected. Full health has a game list on the left and selected issue cards/repair controls on the right. Red means a load/start blocker; yellow means nonblocking attention, including optional leaderboard setup/results. Colors are supplemented by text. Scan readiness is not changed by optional leaderboard warnings.

Checks cover file presence, manifest types and path safety, not successful game play, asset decoding in every engine, or the integrity of a complete build. Repair buttons route to an editor, ordering/visibility controls, the Default Images picker, or the game's folder in File Explorer.

## 7. Visitor form and session identity

The form requires Child/Adult and exactly three ASCII letters, normalized uppercase. The name is a session display tag, not a unique user/account or verified identity. Multiple visitors can use the same tag.

The launcher creates one session UUID before starting a game. Analytics and a valid submitted leaderboard result use that same ID. Player tag/category are attached from the Hub's captured context, not trusted from fields supplied by the external game. No exact age is collected by this form; Age stays blank. Older records are preserved rather than inferred or rewritten.

## 8. External game lifecycle

The Hub validates the selected EXE, captures start time, and uses `subprocess.Popen([executable_path], cwd=game_folder, env=...)`. A background watcher waits for that exact process. Kivy updates return through `Clock.schedule_once` on the UI thread. The Windows focus helper raises the game, and `needsExitOverlay: true` enables the optional exit overlay.

On process exit the Hub records runtime analytics and independently collects a possible game result. Errors in optional result collection do not prevent ordinary launching. A bootstrap EXE must keep running until its child game exits; otherwise the Hub may record an early end and miss a later result. Test early quit, crash, normal finish and exit-overlay behavior.

## 9. Leaderboard contract and storage

There are two essential JSON roles:

1. The developer supplies a static `leaderboard.json` beside `game.json`: version, enabled state, metric and ranking direction.
2. The developer writes game code that creates a separate session result JSON before exit. The Hub supplies its full path and IDs in environment variables. Merely adding configuration does not extract an old game's score.

```json
{"version": 1, "enabled": true, "metric": "completion_time_seconds", "direction": "lower"}
```

Valid metrics are `score` and `completion_time_seconds`; direction is `higher` or `lower`. A disabled configuration may contain `{"version":1,"enabled":false}`. Lower time is the standard fastest-finish setup; points commonly use higher. One primary metric ranks a game, although a result may carry both numbers.

| Environment variable | Meaning |
| --- | --- |
| `GAME_HUB_SESSION_ID` | Unique ID for this launch |
| `GAME_HUB_GAME_ID` | Game folder name; not the editable display name |
| `GAME_HUB_RESULT_PATH` | Absolute path to this session's result file |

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

The example IDs are placeholders. For an unfinished run, send `completed:false` with version and IDs; metric fields are unnecessary. On a completed run, include the configured metric. Values must be JSON numbers, not strings or booleans, finite, and within magnitude 10^12. Completion time must be greater than zero. Omit metrics you do not have; do not send a zero placeholder completion time in a points game.

Write a temporary file beside the destination, flush and close it, then atomically replace the destination before the launched process exits. Only one final result is collected per launch. The game defines how to choose its final/best run and how its gameplay timer treats pauses; launcher process duration is not a finish time.

Results/configuration are limited to 256 KiB. The Hub checks schema basics, IDs, metric, numeric values and linked paths. Successful results are consumed; malformed/missing results surface yellow health warnings. Duplicate session IDs are not appended again. Invalid files are retained for developer diagnosis.

Runtime storage under `Hub/data/leaderboards` includes `scores.json`, `status.json`, temporary per-session result files and optional presentation-setup markers. `scores.json` rows contain session/game IDs, UTC `received_at`, metric fields, and optional `player_code`/`player_type`. Old/unnamed results display `---`. The current saved-score read limit is 16 MiB; plan maintenance before large long-term deployments. Use one Hub process per kiosk; locking is in-process, not cross-process database coordination.

The public leaderboard highlights the top ten and can scroll through all saved results for that game. Ranking ties use received time then session ID. Game identity is its folder name: renaming a folder changes identity, while editing the display name does not. Replacing the library with another same-named folder can reuse that identity. Changing ranking rules can change which existing records qualify; it is not a separate season system.

These are local game-reported scores, not a tamper-proof tournament service. Future secure online competition would require a different trust/storage design.

## 10. Ranger leaderboard deletion

Game selection is on the left; score records and actions are on the right. In **All games**, the three actions are global score deletion, time-frame deletion and Refresh. For a **specific game**, global deletion is absent; actions are that game's deletion, time-frame deletion and Refresh. Individual rows also have Delete. Method-level guards reject global deletion when a game is selected.

Time frames use the score's `received_at`, not when an individual round began:

- Last week: rolling previous 7 days, including cutoff and now.
- Last month: rolling previous 30 days, not the previous calendar month.
- Custom: inclusive local calendar dates entered as `YYYY-MM-DD`. They are converted to UTC bounds using the kiosk timezone. The end is capped at now; a future start or reversed/malformed range is rejected.

Unknown dates are excluded from time-frame deletion, but can still be removed individually or through the appropriate all-score operation. Confirmation states scope, time bounds and count. Deletion uses the confirmed session IDs so later-arriving scores are kept. Writes are atomic. Deleting scores does not delete analytics, manifests, assets or ranking configuration. There is no in-app undo.

## 11. Analytics and reporting

`Hub/data/analytics.csv` stores:

```csv
Session ID,Game Name,Player Type,Age,Player Code,Start Time,End Time,Duration Seconds
```

Timestamps are local `YYYY-MM-DD HH:MM:SS`; score receipt timestamps use timezone-aware UTC ISO strings. Session duration measures process runtime, including menus/pauses; completion status is not implied. Player Type is child/adult for current form records, Age blank, and Player Code the three-letter tag. Older rows may lack these values.

CSV schema migration preserves known columns when introducing current headings; it does not invent IDs, categories, tags or ages for legacy rows. Treat these data as pseudonymous session records, not unique-visitor counts. Use caution exporting combinations of tags, category and dates.

Visitor Engagement includes selected-session totals, most played game, average time, category counts, game/date/duration filters, side-by-side game usage/history, and player/category in history. Detailed Overview is a scrollable Kivy summary without generating a PDF. PDF Report builds the report in memory, automatically previews it through pypdfium2, opens native Save Location selection, and writes a dated unique PDF only on Save. Successful save closes the viewer and displays confirmation. The existing one-page PDF focuses on game usage and timing; category breakdown is currently in the dashboard/detailed overview/CSV, not an added PDF section.

Analytics row/global deletions are separate from leaderboard deletion. Both ask for confirmation. Back up authorized sponsor data privately before maintenance; never package a live CSV as test data.

## 12. Ranger authentication and sensitive files

Ranger login protects the admin menu. Current source uses three failed attempts and a five-minute persisted lockout. Password changes support 4–64 characters from the on-screen keyboard. Passwords are stored as plain text (default `test`) so a locked-out Ranger can edit `admin_panel_password.txt` with the Hub closed. Installed, it sits in the install folder next to `Hub.exe` (`C:\CartersLakeHub\admin_panel_password.txt` by default); in the source tree it is `Hub/admin_panel_password.txt`. Legacy PBKDF2 hash entries from older installs are still accepted until the password is changed.

The authenticated session keeps the verified password in memory for the requested display/change interface. Returning Home clears that display-session value. Current-password re-entry is not required from the Ranger change form; the backend verifies the cached credential before changing it. Never commit, quote, print or distribute the contents of `Hub/admin_panel_password.txt`. Password recovery when no authenticated session is available is an operational handoff matter, not an unauthenticated reset button.

`Hub/data` (including `Hub/data/reports`), exported reports and access files stay out of distributable source; `Hub/data/` is listed in `.gitignore` so each machine keeps its own runtime data. This update contains no passwords or live visitor results. Review the actual Git index before sharing: adding an ignore rule does not untrack a file already committed.

## 13. Presentation/sample utilities

The one-time Boating setup/extra-score scripts merge fictional results into ordinary storage and mark them `sample:true`; older demo utilities may use `demo:true`. They are never run automatically by the app. A separate naming utility can add temporary three-letter names to some sample rows while leaving others unnamed. These are fictional identities and must not be counted as real sponsor activity.

There is no sample loader button in Ranger Settings. Remove sample records before production. If real records have mixed with samples, do not delete all game records indiscriminately; inspect the sample metadata privately and use a controlled cleanup. Remove/archive setup scripts and old `leaderboard_demo.json` after testing, but keep real `leaderboard.json`, result integration and app modules. Do not package runtime score files or setup markers.

## 14. Verification and remaining work

This update includes automated checks with synthetic files for scope guards, date boundaries, confirmation snapshots, name assignment and integration contracts. Earlier updates checked score/time validation, duplicates, session attribution and bubble containment. Source inspection and unit-style tests are not equivalent to kiosk acceptance.

Remaining acceptance work: run on the actual Windows touchscreen; check text and custom-date entry, native dialogs, both animation directions, all real executable exit paths, player/category recording, real game-written results, result errors, deletion confirmations, long leaderboard scrolling, PDF preview/save and offline operation. Fresh dependency installation, packaging, OS lockdown, autostart and prolonged performance still require validation.

Use the [student guide index](../Student%20Documentation/README.md) for a simpler game-developer path and the [handoff checklist](../Student%20Documentation/05%20Handoff%20Checklist.md) for delivery review.
