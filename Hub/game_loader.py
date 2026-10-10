# ============================================================
# GAME LOADER
# Finds installed games and reads their game.json files.
# ============================================================

import os
import json


def load_games():

    # Hub/ sits next to the Games/ folder at the project root.
    hub_folder = os.path.dirname(
        os.path.abspath(__file__)
    )

    base_folder = os.path.dirname(hub_folder)

    games_folder = os.path.join(
        base_folder,
        "Games"
    )

    games = []

    if not os.path.isdir(games_folder):
        print("Games folder not found.")
        return games

    # Search each folder for a game.json file.
    for folder_name in os.listdir(games_folder):

        game_folder = os.path.join(
            games_folder,
            folder_name
        )

        if not os.path.isdir(game_folder):
            continue

        json_path = os.path.join(
            game_folder,
            "game.json"
        )

        if not os.path.isfile(json_path):
            print(
                "Skipping",
                folder_name,
                "- game.json not found."
            )
            continue

        try:
            # Load the game's information from its manifest.
            with open(
                json_path,
                "r",
                encoding="utf-8"
            ) as file:
                game_info = json.load(file)

            # These fields are the minimum requirements in "game.json" for a game to show in the laumcher.
            required_fields = [
                "name",
                "executable"
            ]

            missing_fields = []

            for field in required_fields:
                if not game_info.get(field):
                    missing_fields.append(field)

            if missing_fields:
                print(
                    "Skipping",
                    folder_name,
                    "- missing required field(s):",
                    ", ".join(missing_fields)
                )
                continue

            # Make sure the actual game executable is installed.
            executable_name = game_info.get(
                "executable",
                ""
            )

            executable_path = os.path.join(
                game_folder,
                executable_name
            )

            if not os.path.isfile(executable_path):
                print(
                    "Skipping",
                    folder_name,
                    "- executable not found:",
                    executable_name
                )
                continue

            # Save paths that the other screens will need.
            game_info["folder"] = game_folder

            thumbnail_name = game_info.get(
                "thumbnail",
                ""
            )

            game_info["thumbnail_path"] = os.path.join(
                game_folder,
                thumbnail_name
            )

            # Use a separate Details image when provided.
            # Otherwise, use the normal thumbnail.
            details_image_name = game_info.get(
                "details_image",
                ""
            )

            if details_image_name:
                game_info["details_image_path"] = os.path.join(
                    game_folder,
                    details_image_name
                )
            else:
                game_info["details_image_path"] = (
                    game_info["thumbnail_path"]
                )

            games.append(game_info)

        # A broken game should not stop the rest of the Hub.
        except Exception as error:
            print(
                "Could not load:",
                folder_name,
                error
            )

    return games