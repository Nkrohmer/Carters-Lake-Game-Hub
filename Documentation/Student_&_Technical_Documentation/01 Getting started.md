# 1. Getting started

## Run the project first

Follow [Setup](../Documentation/SETUP.md). In VS Code, open the project folder, select `.venv\Scripts\python.exe`, and launch from the project terminal:

```powershell
& ".\.venv\Scripts\python.exe" ".\Hub\main.py"
```

Python source belongs in the file editor. Commands belong in the terminal. Save each file before running, and keep file names/class names matched. For example, `game_details_screen.py` must contain `GameDetailsScreen`, not the Welcome screen pasted under a different filename.

## Learn the flow

Get Started opens the public Home game library. A game card opens Details. Play asks for a three-letter player tag and Child/Adult, then launches the game. When the launched process ends, the Hub returns Home and saves session analytics. A supported game can also submit a score/time.

Rangers log in to the Control Center. Analytics is called Visitor Engagement. Full Settings contains Game Library, Library Health, Directories, Ranger Password, ordering and a separate Leaderboard Settings section. Tap ripple effects are public-only; ordinary hover/press feedback remains in the Ranger UI.

## Know which file to change

| Task | File or area |
| --- | --- |
| Add your game's title, description and build path | Your game folder's `game.json` |
| Choose how your game ranks | Your game folder's `leaderboard.json` |
| Report a result | Code inside your game, using the Hub-provided result destination |
| Read result/leaderboard logic | `Hub/leaderboard.py` |
| Change game loading rules | `Hub/game_loader.py` |
| Change game launching | `Hub/Screens/game_details_screen.py` |
| Change public visual effects | `Hub/game_details_effects.py`, `Hub/start_animation.py`, `Hub/tap_feedback.py` |
| Review session storage | `Hub/analytics.py` |

Use small focused changes. Keep existing games, Ranger login and analytics working. Back up authorized runtime data privately before storage changes. Do not include credentials, real CSVs, saved scores or exported reports in commits or public examples.

## Important distinction

The player tag is a display name for one session, not a unique account. The session ID is what links analytics to the submitted result. Two visitors may both choose ABC; do not merge their records into one person.
