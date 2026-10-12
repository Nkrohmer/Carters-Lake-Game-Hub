"""Read local manifests; Settings also sees hidden and uninstalled games."""

import json
from pathlib import Path

GAMES_DIR = Path(__file__).resolve().parent.parent / "Games"


def safe_path(folder, relative):
    """Keep manifest file paths inside their own game folder."""
    folder = Path(folder).resolve()

    if (
        not isinstance(relative, str)
        or not relative
        or Path(relative).is_absolute()
    ):
        raise ValueError("Expected a relative file path.")

    if ".." in Path(relative).parts:
        raise ValueError("Parent folder paths are not allowed.")

    target = (folder / relative).resolve()

    if not target.is_relative_to(folder) or target == folder:
        raise ValueError("File must stay inside its game folder.")

    return target


def game_folder(folder):
    """Only manage game folders directly inside the project's Games folder."""
    folder = Path(folder).resolve()

    if folder.parent != GAMES_DIR.resolve() or not folder.is_dir():
        raise ValueError("Select a game folder directly inside Games.")

    return folder


def load_games(include_hidden=False, require_executable=True):
    games = []

    if not GAMES_DIR.is_dir():
        return games

    folders = sorted(
        GAMES_DIR.iterdir(),
        key=lambda path: (path.name.casefold(), path.name),
    )

    for folder in folders:
        try:
            folder = game_folder(folder)

            with safe_path(folder, "game.json").open(
                encoding="utf-8"
            ) as file:
                info = json.load(file)

            if (
                not isinstance(info, dict)
                or not isinstance(info.get("name"), str)
                or not info["name"].strip()
            ):
                continue

            if not isinstance(info.get("description", ""), str):
                continue

            executable = safe_path(
                folder,
                info.get("executable", ""),
            )

            # Home still requires a real executable.
            # Settings can manage games whose builds are not installed yet.
            if require_executable and not executable.is_file():
                continue

            if not include_hidden and info.get("hidden") is True:
                continue

            info["folder"] = str(folder)
            info["installed"] = executable.is_file()

            for key in ("thumbnail", "details_image"):
                relative = info.get(key)

                # A missing Details image falls back to the thumbnail.
                if not relative and key == "details_image":
                    relative = info.get("thumbnail")

                info[key + "_path"] = (
                    str(safe_path(folder, relative))
                    if relative
                    else ""
                )

            games.append(info)

        except (OSError, ValueError, TypeError):
            # One damaged manifest must not stop the library.
            print("Skipping invalid game folder:", folder.name)

    def order(game):
        value = game.get("order")

        # Games without saved positions go after ordered games.
        # Folder names break ties so restarting keeps the same order.
        position = (
            value
            if type(value) is int and value >= 0
            else float("inf")
        )

        folder_name = Path(game["folder"]).name

        return (
            position,
            folder_name.casefold(),
            folder_name,
        )

    return sorted(games, key=order)