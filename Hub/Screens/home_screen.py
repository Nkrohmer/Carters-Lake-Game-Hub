# ============================================================
# HOME SCREEN
# Displays the game library and Ranger/Admin access.
# ============================================================

import os

from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.image import Image

from game_loader import load_games


class HomeScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main_layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10
        )

        # Top bar keeps Admin access separate from the games.
        top_bar = FloatLayout(
            size_hint_y=None,
            height=55,
        )

        title = Label(
            text="Carters Lake Game Hub",
            font_size=32,
            pos_hint={"center_x": 0.5, "center_y": 0.5}
        )

        top_bar.add_widget(title)

        admin_button = Button(
            text="Ranger / Admin",
            size_hint=(None, None),
            size=(150, 50),
            font_size=20,
            pos_hint={"right": 1, "center_y": 0.5}
        )

        admin_button.bind(
            on_release=self.open_admin
        )

        top_bar.add_widget(admin_button)
        main_layout.add_widget(top_bar)

        subtitle = Label(
            text="Choose a Game",
            font_size=20,
            size_hint_y=None,
            height=35
        )

        main_layout.add_widget(subtitle)

        # Games use two columns with fixed-height rows.
        # Extra rows can be reached by scrolling.
        self.game_grid = GridLayout(
            cols=2,
            spacing=20,
            padding=10,
            size_hint_y=None,
            row_default_height=300,
            row_force_default=True
        )

        self.game_grid.bind(
            minimum_height=self.game_grid.setter("height")
        )

        game_scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True
        )

        game_scroll.add_widget(
            self.game_grid
        )

        main_layout.add_widget(
            game_scroll
        )

        self.create_game_cards()

        self.add_widget(main_layout)

    def create_game_cards(self):

        games = load_games()

        # Build one card for every game found by game_loader.py.
        for game_info in games:

            game_card = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                height=300,
                spacing=5
            )

            thumbnail_path = game_info.get(
                "thumbnail_path",
                ""
            )

            if os.path.isfile(thumbnail_path):

                print(
                    "Displaying thumbnail:",
                    thumbnail_path
                )

                game_image = Image(
                    source=thumbnail_path,
                    fit_mode="contain"
                )

            else:

                print(
                    "Thumbnail not found:",
                    thumbnail_path
                )

                # Keep the card usable even if its image is missing.
                game_image = Label(
                    text="No Thumbnail"
                )

            game_button = Button(
                text=game_info.get(
                    "name",
                    "Unknown Game"
                ),
                size_hint_y=None,
                height=65,
                font_size=20
            )

            # Save this game's information with its own button.
            game_button.bind(
                on_release=lambda button,
                game=game_info:
                self.open_game(game)
            )

            game_card.add_widget(
                game_image
            )

            game_card.add_widget(
                game_button
            )

            self.game_grid.add_widget(
                game_card
            )

    def open_game(self, game_info):

        # Reuse the same Details screen for whichever game was selected.
        details_screen = self.manager.get_screen(
            "details"
        )

        details_screen.show_game(
            game_info
        )

        self.manager.current = "details"

    def open_admin(self, button):

        # Authentication will eventually protect this screen.
        self.manager.transition.direction = "left"
        self.manager.current = "admin"