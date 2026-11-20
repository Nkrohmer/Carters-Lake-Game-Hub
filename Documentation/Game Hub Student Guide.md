# Game Hub Student Guide

Interactive Game Hub & Engagement Analysis | Carters Lake Visitor Center, U.S. Army Corps of Engineers

Team 02, IT 4983 Capstone, Kennesaw State University | November 20, 2026

## 1. Who this guide is for

This guide is for future students who inherit the Game Hub, such as a later capstone team, a developer adding games, or anyone maintaining the kiosk software. It explains what the Hub does, how the project is organized, how to run it on your own computer, how to add a game, and how to build and deliver it to the kiosk. Rangers who just use the Hub should read the Ranger Guide instead.

## 2. What the Hub is

The Game Hub is a touchscreen launcher for the visitor center kiosk. Visitors pick a game, enter a short player setup, and play. The Hub records anonymous session data (which game, how long) so rangers can see engagement figures. It is written in Python with the Kivy framework and runs fully offline.

What the Hub does:

- Opens full screen and shows a welcome screen at launch and after one minute of inactivity.
- Builds the game library automatically from game folders, in a scrolling 2x2 grid with a details screen for each game.
- Collects a player category, age and a three-letter code using a custom on-screen keyboard. Names are checked by a profanity filter, and flagged names never reach analytics. No personal information is collected.
- Launches one copy of a game at a time and shows an exit button over games that lack one.
- Gives rangers a password-protected area with lockout, game management (hide, show, reorder, edit), a library health check, an analytics view, and a one-page PDF report.

## 3. Kiosk environment

Build and test with these limits in mind:

- EloPOS I-Series touchscreen, Windows 10 IoT Enterprise 64-bit, Intel Core i3-8100T, 8 GB RAM, 1920x1080 10-point touch.
- No internet on the kiosk, so everything must install and run offline.
- Files are delivered by USB stick, in person. Reaching the kiosk USB port requires unscrewing the mount.
- The existing games are compiled Unity builds with no recoverable source code. The Hub launches them and tracks sessions from outside the game.

## 4. Project layout

The private GitHub repository (Carters-Lake-Game-Hub) is organized like this:

- **README.md** (repository root): project overview.
- **Documentation**: SETUP.md, VERIFICATION.md, requirements.txt, setup.bat, run.bat, and this guide.
- **Games**: one folder per game, each with its own game.json manifest.
- **Hub**: the launcher and Ranger/Admin code, with related Python files grouped into subfolders.
- **Packaging**: the files used to build the delivery package for the kiosk.
- **.gitignore**: files Git should not track.

Do not move or rename Hub folders casually. Files reference each other by path, and the folder reorganization was done carefully to avoid breaking directories. If you restructure, run the full test list in section 9 afterward.

## 5. Running the Hub on your computer

1. Get access to the private GitHub repository (Carters-Lake-Game-Hub) from the current owner, then clone it.
2. Read Documentation/SETUP.md for the full setup notes.
3. Run setup.bat (in Documentation). It creates the virtual environment and installs the packages listed in requirements.txt.
4. Run run.bat to start the Hub.
5. Confirm that the installed games appear in the library, open a Game Details screen, and launch a game.

If you see a missing-Kivy error, setup did not finish on that machine. Re-run setup.bat and make sure run.bat uses the virtual environment it created.

## 6. Adding a game

New games are dropped in, with no launcher code changes. The launcher scans the games directory, reads each folder's game.json, and builds the game card automatically.

1. Create a new folder inside Games, named for the game.
2. Put the game's executable and files in that folder.
3. Copy the game.json from an existing game folder into the new one and edit it. It describes the game: a name, a description, a thumbnail, a details image (with an optional second image), and animated GIF previews. Keep the same field names and structure as the existing file.
4. Open Ranger Settings and use Refresh Games.
5. Run the library health check. It flags missing executables and images, invalid manifests, and unsafe paths. Fix anything it reports. A game showing Healthy is ready.

Tips:

- Keep file paths in game.json relative to the game's own folder.
- If a game opens behind the launcher or launches twice, check the launch guard before editing the game.
- Games with no quit option need the exit overlay. See the existing I Spy... Water Safety game for an example.

## 7. How analytics work

Because game source code is unavailable, the Hub tracks each session from outside the game: which game was played, when it started, and how long it lasted. Data stays on the kiosk.

- Game metadata is stored as JSON. Session records are stored as CSV. There is no central database.
- The visitor category and age entered at player setup feed the analytics.
- Rangers can filter by game, date and duration, and read figures right from the screen. A one-page PDF report with an in-app preview is available.
- A CSV export for the sponsor was confirmed as optional, so the on-screen view and PDF are the priority.

If you add a new analytics field, add it through the data files rather than hard-coding it, and check the dashboard and PDF report still render.

## 8. Building and delivering to the kiosk

1. **Package**: build with PyInstaller so the kiosk needs no separate Python install. The build files are in the Packaging folder.
2. **Transfer**: copy the package to a USB stick.
3. **Install**: use the setup and run scripts, which include repair and uninstall options.
4. **Run**: the Hub should open full screen on the touchscreen and launch on power-up.

Before a real delivery, test the package on a clean Windows machine with no internet. The in-person kiosk test is the final check for auto-launch, touchscreen behavior and USB install.

## 9. Testing checklist

Run these after any significant change:

- Fresh clone, setup and launch from GitHub.
- All games detected, each with working details.
- Game Details screen and automatic return to the welcome screen after one minute idle.
- Ranger login, lockout and password change.
- Settings screens (hide, show, reorder, edit) and the library health check.
- Analytics filters and PDF report.
- Exit overlay on every game.
- Offline persistence: data survives restarts with no network.
- Touchscreen usability on the real kiosk.

Log defects in GitHub Issues.

## 10. Known limits and ideas for the next team

- Source code for the original games is not available, so changes to those games are out of scope.
- A leaderboard is optional and was deprioritized by the sponsor.
- Possible future work: new games built with Unity or Unreal that use a shared score library, deeper analytics, and a stronger Ranger authentication model if the sponsor's security needs grow.
- Kiosk hardware access and USB handoff are the main delivery risks. Plan the in-person visit early.

## 11. Contacts

Sponsor: Ashley McKittrick and Robert Allen Earhart, U.S. Army Corps of Engineers, Carters Lake Visitor Center. Course staff: Professor Donald Privitera; Alla Kemelmakher, Robin Moss, Taylor Cuffie. Always copy the professor and capstone staff when emailing the sponsor.
