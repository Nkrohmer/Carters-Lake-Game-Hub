"""Read-only library checks. No game files are modified or launched."""

import json
from pathlib import Path
from SECTIONS.leaderboard.leaderboard import health_issues

from SECTIONS.library.game_loader import safe_path
from core.hub_config import get_games_directory


def inspect_library():
    report = {
        "directory": "",
        "entries": [],
        "error": "",
        "ready": 0,
    }

    try:
        root = get_games_directory().resolve()
        report["directory"] = str(root)

        if not root.is_dir():
            report["error"] = (
                "The games directory is missing or is not a folder."
            )
            return report

        folders = sorted(
            root.iterdir(),
            key=lambda path: (
                path.name.casefold(),
                path.name,
            ),
        )

    except (OSError, ValueError):
        report["error"] = (
            "The games directory or its saved setting could not "
            "be read. Check the path or use Reset to Default."
        )
        return report

    for original in folders:
        entry = {
            "folder": original.name,
            "name": original.name,
            "issues": [],
            "hidden": False,
            "ready": False,
        }

        issues = entry["issues"]

        try:
            # Only subfolders are treated as possible games.
            if not original.is_dir():
                continue

            folder = original.resolve()

            if folder.parent != root:
                issues.append(
                    "Folder link points outside the selected games directory."
                )
                report["entries"].append(entry)
                continue

            manifest = safe_path(folder, "game.json")

            if not manifest.is_file():
                issues.append(
                    "Missing game.json. Place it directly "
                    "inside this game folder."
                )
                report["entries"].append(entry)
                continue

            try:
                with manifest.open(encoding="utf-8") as file:
                    data = json.load(file)

            except (OSError, ValueError):
                issues.append(
                    "game.json cannot be read or contains invalid JSON. "
                    "If copying is in progress, refresh again afterward."
                )
                report["entries"].append(entry)
                continue

            if not isinstance(data, dict):
                issues.append(
                    "game.json must contain a JSON object."
                )
                report["entries"].append(entry)
                continue

            blocked = False

            name = data.get("name")

            if not isinstance(name, str) or not name.strip():
                issues.append(
                    "Missing or invalid name field; "
                    "launcher skips this game."
                )
                blocked = True
            else:
                entry["name"] = name

            description = data.get("description", "")

            if not isinstance(description, str):
                issues.append(
                    "Description must be text; launcher skips this game."
                )
                blocked = True

            elif not description.strip():
                issues.append("Description is empty.")

            try:
                executable = safe_path(
                    folder,
                    data.get("executable", ""),
                )

                if not executable.is_file():
                    issues.append(
                        "Executable file is missing: "
                        + str(data.get("executable"))
                    )
                    blocked = True

            except (OSError, ValueError, TypeError):
                issues.append(
                    "Executable path is missing, invalid, "
                    "or outside the game folder."
                )
                blocked = True

            for key, title in (
                ("thumbnail", "Thumbnail"),
                ("details_image", "Details image"),
            ):
                relative = data.get(key)

                if not relative and key == "details_image":
                    # This is allowed: Details uses the thumbnail instead.
                    continue

                if not relative:
                    issues.append(
                        "No thumbnail configured; "
                        "Home will show a placeholder."
                    )
                    continue

                try:
                    image = safe_path(folder, relative)

                    if not image.is_file():
                        issues.append(
                            title
                            + " file is missing: "
                            + str(relative)
                        )

                except (OSError, ValueError, TypeError):
                    issues.append(
                        title
                        + " path is invalid or outside the game folder; "
                        "launcher skips this game."
                    )
                    blocked = True

            video = data.get("details_video")
            if video:
                try:
                    if not safe_path(folder, video).is_file():
                        issues.append(
                            "Details video file is missing: "
                            + str(video)
                            + "; Details shows the image instead."
                        )
                except (OSError, ValueError, TypeError):
                    issues.append(
                        "Details video path is invalid or outside "
                        "the game folder; Details shows the image instead."
                    )

            entry["hidden"] = data.get("hidden") is True

            if (
                "hidden" in data
                and type(data["hidden"]) is not bool
            ):
                issues.append(
                    "hidden should be true or false; "
                    "launcher currently treats this game as shown."
                )

            order = data.get("order")

            if order is not None and (
                type(order) is not int or order < 0
            ):
                issues.append(
                    "Invalid order value; launcher uses "
                    "folder-name ordering for this game."
                )

            entry["ready"] = not blocked and not entry["hidden"]

            if entry["ready"]:
                report["ready"] += 1

        except (OSError, ValueError, TypeError):
            issues.append(
                "Folder or manifest path could not be read safely."
            )

        report["entries"].append(entry)

    # Leaderboard configuration is optional and never changes launch readiness.
    for entry in report['entries']:
        entry['issues'].extend(health_issues(root / entry['folder']))
    return report


def format_report(report):
    if report["error"]:
        return report["error"]

    entries = report["entries"]

    if not entries:
        return (
            "No game subfolders found. Copy each complete game "
            "into its own subfolder, with game.json directly "
            "inside it, then refresh."
        )

    lines = []

    for entry in entries:
        if entry["ready"]:
            state = "Shown on Home"
        elif entry["hidden"]:
            state = "Hidden"
        else:
            state = "Not available on Home"

        lines.append(
            entry["name"]
            + " ("
            + entry["folder"]
            + ") - "
            + state
        )

        if entry["issues"]:
            lines.extend(
                "  - " + issue
                for issue in entry["issues"]
            )
        else:
            lines.append(
                "  No missing files or manifest issues detected."
            )

        lines.append("")

    lines.append(
        "Checks cover manifests, path safety, and file presence. "
        "They do not test game execution or image decoding."
    )

    return "\n".join(lines)

WARNING_COLOR = (0.64, 0.40, 0.04, 1)

def issue_summary(message):
    """Use short visitor-service language; keep the original finding for details."""
    text = message.lower()
    if text.startswith('leaderboard:'):
        if 'missing' in text:
            return 'Leaderboard is not set up.'
        if 'awaiting' in text:
            return 'No game results received yet.'
        return 'Leaderboard needs attention.'
    if 'executable' in text:
        return 'Game program is missing or cannot be found.'
    if any(word in text for word in ('outside', 'safely', 'launcher skips', 'game.json', 'name field')):
        return 'Game setup needs repair.'
    if 'thumbnail' in text:
        return 'Home picture is missing.'
    if 'details image' in text:
        return 'Game details picture is missing.'
    if 'description' in text:
        return 'Game description is missing.'
    if 'order' in text:
        return 'Game position needs to be saved again.'
    if 'hidden' in text:
        return 'Show or Hide setting needs to be saved again.'
    return 'Game folder could not be checked.'


def issue_guidance(message):
    """Keep severity decisions while giving Rangers one clear next step."""
    text = message.lower()
    if text.startswith('leaderboard:'):
        if 'awaiting' in text:
            return 'warning', 'Play one round in a supported game. If no result appears, ask the student team to check score sharing.'
        return 'warning', 'The game can still be played. Ask the student team to connect or repair its leaderboard.'
    if 'executable' in text:
        return 'severe', 'Ask the student team for the complete game folder, then choose Refresh Games in Ranger Settings.'
    if any(word in text for word in ('outside', 'safely', 'launcher skips', 'game.json', 'name field')):
        return 'severe', 'This game cannot be loaded. Open its folder and ask the student team to repair the game setup.'
    if 'thumbnail' in text or 'details image' in text:
        return 'warning', 'Choose a default picture, or use Edit Artwork to select a replacement. The game can still be played.'
    if 'description' in text:
        return 'warning', 'Use Edit Description to add a short explanation of the game.'
    if 'order' in text:
        return 'warning', 'Use Arrange Games to choose a position, then save.'
    if 'hidden' in text:
        return 'warning', 'Open Game Library and choose Show or Hide again.'
    return 'severe', 'Wait for any file copying to finish, then refresh. If this continues, ask the student team for help.'


def entry_severity(entry):
    if not entry:
        return 'unknown'
    levels = [issue_guidance(message)[0] for message in entry['issues']]
    return 'severe' if 'severe' in levels else ('warning' if levels else 'healthy')


def entry_help(entry):
    if not entry['issues']:
        return 'File checks passed. This does not test actual game play.'
    return '\n\n'.join(('SEVERE - ' if issue_guidance(message)[0] == 'severe' else 'WARNING - ') + message + '\nWhat to do: ' + issue_guidance(message)[1] for message in entry['issues'])


def developer_guidance(message):
    """More detailed repair notes, shown only when the developer view is opened."""
    text = message.lower()
    if text.startswith('leaderboard:'):
        return (
            'Leaderboard integration is optional; this finding does not block game launch.\n'
            'Check leaderboard.json directly inside the game folder. For a points game use '
            '{"version": 1, "enabled": true, "metric": "score", "direction": "higher"}. '
            'For a timed game use metric "completion_time_seconds" and direction "lower". '
            'Use enabled=false if the game intentionally has no leaderboard.\n'
            'The game must inherit GAME_HUB_SESSION_ID, GAME_HUB_GAME_ID, and GAME_HUB_RESULT_PATH '
            'from the Hub. Before the monitored game process exits, write a JSON object to that result path '
            'with version=1, the matching session_id and game_id, completed=true, and the configured metric. '
            'Use a finite JSON number, not a quoted string or boolean; completion time must be greater than zero. '
            'A cancelled or unfinished game should report completed=false.\n'
            'Write a temporary file beside the result and replace the result path atomically. '
            'If an EXE starts a second process and immediately exits, the result may arrive too late; '
            'ensure the process monitored by the Hub remains running until the result has been written. '
            'Use a fresh Hub-launched session for each test; already accepted session IDs are not imported twice.\n'
            'The Hub supplies the player name and category from its pre-game form. Test through the Hub, '
            'finish one round, then check the public leaderboard and Ranger Leaderboard Settings. '
            'Sample scores demonstrate display only; they do not prove that the EXE reports results. '
            'Keep the game folder name stable because saved results use it as the game ID.'
        )
    if 'executable' in text:
        return (
            'Launch-blocking issue. Check the executable field in game.json inside this game folder. '
            'It must name an existing program using a relative path inside the same game folder, '
            'for example "Build/Game.exe". Absolute paths, parent-folder paths, and links outside the folder '
            'are rejected. Match the actual filename and subfolder.\n'
            'Copy the complete exported Windows build, including its supporting data folders and libraries; '
            'copying only the EXE may leave a game unable to run. Do not rename an unrelated file to match '
            'the manifest. After copying finishes, refresh the library. Then test the executable and launch '
            'the game from the Hub. A passing file check alone does not verify runtime dependencies or game play.'
        )
    if any(word in text for word in ('outside', 'safely', 'launcher skips', 'game.json', 'name field')):
        return (
            'Launch-blocking setup or path issue. Put game.json directly inside the game folder. '
            'It must be a valid UTF-8 JSON object: double-quoted keys and strings, no comments, and no trailing commas. '
            'Provide a non-empty string for name, a relative executable path, and a text description.\n'
            'Check the field named in the original finding. File paths must stay inside this game folder, '
            'including after resolving folder links. Avoid absolute paths and parent-folder traversal. '
            'Artwork paths with an unsafe location also prevent loading. Replace those paths with safe local '
            'filenames; do not disable path validation. Verify that the account running the kiosk can read the '
            'folder and files. Refresh after correcting the setup, then test launch from Home.'
        )
    if 'thumbnail' in text or 'details image' in text:
        return (
            'Artwork warning; the game can still launch. The thumbnail field identifies the Home image. '
            'The details_image field identifies the game-details image or GIF. Both paths are relative to '
            'the game folder. If details_image is omitted, the Hub uses the thumbnail.\n'
            'Check the exact filename and extension in the original finding, including subfolders. '
            'Use Edit Game to replace the matching preview, or Choose Default Image to select approved artwork '
            'from Hub/assets/Default Images. The editor accepts PNG, JPG, JPEG, GIF, and BMP files up to 50 MB '
            'and verifies that the selected file can be decoded. A PNG or JPG is a suitable static thumbnail.\n'
            'Save and confirm the change. The editor copies replacement artwork into the game folder under a '
            'new filename and updates game.json; original images are retained. Refresh the library and check '
            'both Home and the details screen. The library scanner checks existence and path safety, not image '
            'decoding, so an existing but damaged image still needs an editor or visual check.'
        )
    if 'description' in text:
        return (
            'Use Game Library > Edit Game to save a plain-text description of up to 4000 characters. '
            'The description field in game.json must be a string. An empty description is a warning; '
            'a non-text value prevents loading. Confirm the save and verify the text on the game details screen.'
        )
    if 'order' in text:
        return (
            'The optional order field must be a non-negative integer, not a quoted number or boolean. '
            'Use Arrange Games and save the arrangement so the Hub writes valid positions. '
            'Invalid or absent positions use the launcher fallback ordering. Check Home after saving.'
        )
    if 'hidden' in text:
        return (
            'The hidden field must be the JSON boolean true or false, not a quoted string or number. '
            'Use Game Library > Show or Hide and confirm to save a valid value. Hiding a game preserves '
            'its files and scores. Check Home after saving; a shown game still requires a valid executable.'
        )
    return (
        'Confirm that copying has finished and the configured games directory still exists. '
        'Check read permissions for the kiosk account and any folder links or unavailable drives. '
        'Keep every game in its own subfolder with game.json directly inside it. '
        'Refresh the library after repairs and reproduce the issue through the Hub.'
    )


def developer_report(entry, directory):
    """Build a read-only diagnostic report without reading passwords or saved player data."""
    folder = Path(directory) / entry['folder']
    lines = [
        'Game: ' + entry['name'],
        'Game folder: ' + str(folder),
        'Manifest: ' + str(folder / 'game.json'),
        'Library checks cover file presence and safe paths; they do not run the game.',
    ]
    for number, message in enumerate(entry['issues'], 1):
        severity = issue_guidance(message)[0].upper()
        lines.extend([f'ISSUE {number} / {severity}', 'Original finding: ' + message,
                      developer_guidance(message)])
    lines.append('After repairs, choose Refresh Games in Ranger Settings. Then check Home and test the affected feature.')
    return '\n\n'.join(lines)
