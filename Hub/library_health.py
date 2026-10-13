"""Read-only library checks. No game files are modified or launched."""

import json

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