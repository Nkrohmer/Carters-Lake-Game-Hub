"""Read games from the saved directory preference."""

import json
from pathlib import Path

import paths
from core.hub_config import get_games_directory


def game_artwork_path(game_info, details=False):
    """Choose existing game artwork, then shared artwork for missing pictures."""
    keys = ('details_image_path', 'thumbnail_path') if details else ('thumbnail_path',)
    candidates = [game_info.get(key) for key in keys]
    candidates.append(paths.DEFAULT_IMAGES_DIR / 'Game Controller Default.jpg')
    try:
        candidates.extend(sorted(paths.DEFAULT_IMAGES_DIR.iterdir(),
                                 key=lambda path: (path.name.casefold(), path.name)))
    except OSError:
        pass
    # The bundled background also gives a new installation a picture when its
    # optional Default Images folder has no approved artwork yet.
    candidates.append(paths.TEMP_BACKGROUND)
    for candidate in candidates:
        if not candidate:
            continue
        try:
            path = Path(candidate)
            if path.suffix.lower() in {'.png', '.jpg', '.jpeg', '.gif', '.bmp'} and path.is_file():
                return str(path)
        except (OSError, ValueError, TypeError):
            continue
    return ''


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
    """Only manage folders directly inside the selected games directory."""
    folder = Path(folder).resolve()
    root = get_games_directory().resolve()

    if folder.parent != root or not folder.is_dir():
        raise ValueError(
            "Select a game folder directly inside "
            "the current games directory."
        )

    return folder


def load_games(include_hidden=False, require_executable=True):
    games = []

    try:
        games_directory = get_games_directory()

        if not games_directory.is_dir():
            return games

        folders = sorted(
            games_directory.iterdir(),
            key=lambda path: (
                path.name.casefold(),
                path.name,
            ),
        )

    except (OSError, ValueError):
        # Keep the app running so Rangers can repair the directory setting.
        print(
            "Games directory unavailable. "
            "Check Ranger Settings."
        )
        return games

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

            if require_executable and not executable.is_file():
                continue

            if not include_hidden and info.get("hidden") is True:
                continue

            info["folder"] = str(folder)
            info["installed"] = executable.is_file()

            for key in ("thumbnail", "details_image"):
                relative = info.get(key)

                if not relative and key == "details_image":
                    relative = info.get("thumbnail")

                info[key + "_path"] = (
                    str(safe_path(folder, relative))
                    if relative
                    else ""
                )

            # Optional short looping preview clip (e.g. "Media/preview.mp4").
            video = info.get("details_video")
            info["details_video_path"] = (
                str(safe_path(folder, video))
                if isinstance(video, str) and video
                else ""
            )

            games.append(info)

        except (OSError, ValueError, TypeError):
            print(
                "Skipping invalid game folder:",
                folder.name,
            )

    def order(game):
        value = game.get("order")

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
