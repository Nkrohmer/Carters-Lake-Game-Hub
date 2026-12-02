"""UI-independent helpers for safe Ranger edits."""

import json
import os
import shutil
import tempfile
import uuid
from io import BytesIO
from pathlib import Path

from SECTIONS.library.game_loader import game_folder, safe_path

IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".bmp",
}


def static_artwork_png(source):
    """Decode static artwork into a consistent PNG for the Hub to display."""
    from PIL import Image, ImageOps

    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert("RGBA")
        output = BytesIO()
        image.save(output, format="PNG")
        return output.getvalue()


def read_manifest(folder):
    path = safe_path(game_folder(folder), "game.json")

    with path.open(encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError("game.json must contain an object.")

    return data


def write_manifest(folder, data):
    """Finish writing new JSON before replacing the existing manifest."""
    folder = game_folder(folder)
    target = safe_path(folder, "game.json")

    descriptor, temporary = tempfile.mkstemp(
        dir=folder,
        prefix=".ranger-",
        suffix=".tmp",
    )

    try:
        with os.fdopen(
            descriptor,
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                data,
                file,
                indent=4,
                ensure_ascii=False,
            )
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary, target)

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def update_game(
    folder,
    name,
    description,
    thumbnail="",
    details_image="",
):
    folder = game_folder(folder)

    if (
        not isinstance(name, str)
        or not name.strip()
        or len(name.strip()) > 120
    ):
        raise ValueError(
            "Enter a game name between 1 and 120 characters."
        )

    if (
        not isinstance(description, str)
        or len(description) > 4000
    ):
        raise ValueError(
            "Description must be at most 4000 characters."
        )

    # Read the original manifest so unrelated fields remain intact.
    data = read_manifest(folder)
    created = []

    try:
        replacements = (
            ("thumbnail", thumbnail),
            ("details_image", details_image),
        )

        for key, selected in replacements:
            if not selected:
                continue

            source = Path(selected).resolve(strict=True)

            if (
                not source.is_file()
                or source.suffix.lower() not in IMAGE_EXTENSIONS
            ):
                raise ValueError(
                    "Choose a PNG, JPG, JPEG, GIF, or BMP file."
                )

            if source.stat().st_size > 50 * 1024 * 1024:
                raise ValueError(
                    "Images must be no larger than 50 MB."
                )

            # Check the image contents instead of trusting its extension.
            from PIL import Image

            with Image.open(source) as image:
                image.verify()

            # PNG gives the display a consistent pixel format. Keep GIF files
            # intact so their animation continues to work.
            png_data = None
            extension = source.suffix.lower()
            if extension != ".gif":
                png_data = static_artwork_png(source)
                extension = ".png"

            # Unique filenames keep original artwork untouched
            # and prevent Kivy from reusing a cached old image.
            relative = (
                "ranger_"
                + key
                + "_"
                + uuid.uuid4().hex
                + extension
            )

            destination = safe_path(folder, relative)

            with source.open("rb") as incoming:
                with destination.open("xb") as outgoing:
                    created.append(destination)
                    if png_data is None:
                        shutil.copyfileobj(incoming, outgoing)
                    else:
                        outgoing.write(png_data)

            data[key] = relative

        data["name"] = name.strip()
        data["description"] = description

        # Some existing manifests also use this alternate name field.
        if "displayName" in data:
            data["displayName"] = name.strip()

        write_manifest(folder, data)

    except Exception:
        # Remove only copies created by this failed operation.
        # Never delete the game's existing artwork.
        for path in created:
            path.unlink(missing_ok=True)

        raise


def set_hidden(folder, hidden):
    data = read_manifest(folder)
    data["hidden"] = bool(hidden)
    write_manifest(folder, data)


def save_order(games):
    """Save all positions, including slots occupied by hidden games."""
    originals = [
        (
            game["folder"],
            read_manifest(game["folder"]),
        )
        for game in games
    ]

    written = []

    try:
        for position, (folder, original) in enumerate(originals):
            data = dict(original)
            data["order"] = position

            write_manifest(folder, data)
            written.append((folder, original))

    except Exception as error:
        # Restore earlier manifests if a later write fails.
        failed = False

        for folder, original in reversed(written):
            try:
                write_manifest(folder, original)
            except OSError:
                failed = True

        if failed:
            raise OSError(
                "Order save and rollback failed. "
                "Check game.json files before retrying."
            ) from error

        raise
