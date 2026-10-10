# ============================================================
# GAME DETAILS SCREEN
# Shows game information, launches games, and tracks sessions.
# ============================================================

import os
import subprocess
import threading
from datetime import datetime

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.image import AsyncImage

from analytics import save_game_session


class GameDetailsScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Keeps track of the game the visitor selected.
        self.current_game = None

        main_layout = BoxLayout(
            orientation="vertical",
            padding=25,
            spacing=10
        )

        # Top bar
        top_bar = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=55
        )

        back_button = Button(
            text="< Back",
            size_hint=(None, None),
            size=(150, 55),
            font_size=20
        )

        back_button.bind(
            on_release=self.go_back
        )

        top_bar.add_widget(back_button)

        # Empty space keeps the Back button on the left.
        top_bar.add_widget(Label())

        main_layout.add_widget(top_bar)

        # Game information
        self.game_title = Label(
            text="Game Name",
            font_size=32,
            size_hint_y=None,
            height=60
        )

        main_layout.add_widget(
            self.game_title
        )

        self.game_image = AsyncImage(
            fit_mode="contain"
        )

        main_layout.add_widget(
            self.game_image
        )

        self.game_description = Label(
            text="Game description",
            font_size=20,
            size_hint_y=None,
            height=60,
            halign="center",
            valign="middle"
        )

        self.game_description.bind(
            size=self.update_description_text
        )

        main_layout.add_widget(
            self.game_description
        )

        # Launch the selected game.
        play_button = Button(
            text="PLAY GAME",
            size_hint=(0.55, None),
            height=75,
            pos_hint={"center_x": 0.5},
            font_size=26
        )

        play_button.bind(
            on_release=self.play_game
        )

        main_layout.add_widget(
            play_button
        )

        # Individual games currently manage their own scores.
        self.leaderboard = Label(
            text=(
                "HIGH SCORES\n"
                "Leaderboard information will appear here."
            ),
            font_size=18,
            size_hint_y=None,
            height=100,
            halign="center"
        )

        main_layout.add_widget(
            self.leaderboard
        )

        self.add_widget(main_layout)

    def show_game(self, game_info):

        self.current_game = game_info

        self.game_title.text = game_info.get(
            "name",
            "Unknown Game"
        )

        self.game_description.text = game_info.get(
            "description",
            ""
        )

        # Load the Details image chosen in game.json.
        image_path = game_info.get(
            "details_image_path",
            ""
        )

        if os.path.isfile(image_path):

            print(
                "Loading details image:",
                image_path
            )

            self.game_image.source = image_path
            self.game_image.reload()

        else:

            self.game_image.source = ""

            print(
                "Details image not found:",
                image_path
            )

    def update_description_text(self, label, size):

        label.text_size = (
            label.width,
            None
        )

    def go_back(self, button):

        self.manager.transition.direction = "right"
        self.manager.current = "home"

    def play_game(self, button):

        if not self.current_game:
            print("No game selected.")
            return

        game_name = self.current_game.get(
            "name",
            "Unknown Game"
        )

        executable_name = self.current_game.get(
            "executable",
            ""
        )

        game_folder = self.current_game.get(
            "folder",
            ""
        )

        if not executable_name:
            print(
                "No executable listed for:",
                game_name
            )
            return

        executable_path = os.path.join(
            game_folder,
            executable_name
        )

        if not os.path.isfile(executable_path):
            print(
                "Game executable not found:",
                executable_path
            )
            return

        # Start timing immediately before launching the game.
        start_time = datetime.now()

        print(
            "Launching game:",
            game_name
        )

        print(
            "Session started:",
            start_time
        )

        try:
            # cwd keeps games such as Unity builds connected
            # to the supporting files inside their own folder.
            game_process = subprocess.Popen(
                [executable_path],
                cwd=game_folder
            )

            # Monitor the game separately so Kivy does not freeze
            # while waiting for the external game to close.
            watch_thread = threading.Thread(
                target=self.watch_game,
                args=(
                    game_process,
                    game_name,
                    start_time
                ),
                daemon=True
            )

            watch_thread.start()

        except Exception as error:

            print(
                "Could not launch game:",
                error
            )

    def watch_game(
        self,
        game_process,
        game_name,
        start_time
    ):

        # Wait here until the external game closes.
        game_process.wait()

        end_time = datetime.now()

        duration = end_time - start_time

        duration_seconds = int(
            duration.total_seconds()
        )

        print(
            "Game closed:",
            game_name
        )

        print(
            "Session duration:",
            duration_seconds,
            "seconds"
        )

        # Save the completed session to the local analytics CSV.
        save_game_session(
            game_name,
            start_time.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            end_time.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            duration_seconds
        )

        # UI changes need to be sent back to Kivy's main thread.
        Clock.schedule_once(
            self.return_to_hub,
            0
        )

    def return_to_hub(self, dt):

        print("Returning to Game Hub.")

        # Bring the existing Hub window back for the next visitor.
        Window.show()
        Window.raise_window()

        self.manager.current = "home"