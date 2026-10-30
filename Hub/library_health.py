"""Read-only library checks. No game files are modified or launched."""

import json
from leaderboard import health_issues

from game_loader import safe_path
from hub_config import get_games_directory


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

def issue_guidance(message):
    """Return severity and practical next steps for one scanner message."""
    text = message.lower()
    if text.startswith('leaderboard:'):
        return 'warning', 'The game can still run. Open its game folder and review leaderboard.json with your developer. Use the integration guide in Hub/docs. A supported game must write its result to GAME_HUB_RESULT_PATH before closing; completion_time_seconds is the game finish time, not launcher session duration. Do not invent scores for older games.'
    if 'executable' in text:
        return 'severe', 'Game cannot start. Ask the developer for the complete Windows game build, including its EXE and supporting folders. Copy the complete build into this game folder, then refresh Library Health.'
    if any(word in text for word in ('outside', 'safely', 'launcher skips', 'game.json', 'name field')):
        return 'severe', 'The launcher cannot safely load this game. Ask the developer to repair game.json and keep its referenced files inside this game folder. Do not rename an unrelated file to fix it. Refresh after the repair.'
    if 'thumbnail' in text or 'details image' in text:
        return 'warning', 'The game can still run, but its artwork needs attention. Open Full Settings, select Edit Game, and use Replace Thumbnail or Replace Details Image / GIF below the matching preview. Choose a PNG or JPG for a thumbnail, or a supported image/GIF for details. If your team supplies default artwork, select one of those images. Original images are kept.'
    if 'description' in text:
        return 'warning', 'The game can still run. Open Full Settings > Edit Game, add a short visitor-friendly description, then Save Changes.'
    if 'order' in text:
        return 'warning', 'The game can still run. Use Arrange Games and Save Order to choose its launcher position.'
    if 'hidden' in text:
        return 'warning', 'Use Hide or Show in Ranger Settings to save a valid visibility setting, then refresh.'
    return 'severe', 'Check that the game folder is accessible and copying has finished. Refresh Library Health. If this continues, give this message to the developer.'


def entry_severity(entry):
    if not entry:
        return 'unknown'
    levels = [issue_guidance(message)[0] for message in entry['issues']]
    return 'severe' if 'severe' in levels else ('warning' if levels else 'healthy')


def entry_help(entry):
    if not entry['issues']:
        return 'File checks passed. This does not test actual game play.'
    return '\n\n'.join(('SEVERE - ' if issue_guidance(message)[0] == 'severe' else 'WARNING - ') + message + '\nWhat to do: ' + issue_guidance(message)[1] for message in entry['issues'])
