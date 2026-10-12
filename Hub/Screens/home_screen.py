# ============================================================
# HOME SCREEN
# Displays the game library and Ranger/Admin access.
# ============================================================

import hmac
import json
import os
import time

from kivy.clock import Clock
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.image import Image

from game_loader import load_games

HUB_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)
PASSWORD_FILE = os.path.join(
    HUB_DIR, "admin_panel_password.txt"
)
LOCKOUT_FILE = os.path.join(
    HUB_DIR, "data", "admin_lockout.json"
)

MAX_ATTEMPTS = 3
LOCKOUT_SECONDS = 5 * 60

KEY_ROWS = [
    list("1234567890"),
    list("qwertyuiop"),
    list("asdfghjkl"),
    list("zxcvbnm.-_"),
]

SHIFT_MAP = {
    c: c.upper()
    for c in "qwertyuiopasdfghjklzxcvbnm"
}
SHIFT_MAP.update(
    dict(zip("1234567890-.", "!@#$%^&*()_,"))
)
UNSHIFT_MAP = {
    v: k for k, v in SHIFT_MAP.items()
}


class HomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main_layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10,
        )

        top_bar = FloatLayout(
            size_hint_y=None,
            height=55,
        )

        title = Label(
            text="Carters Lake Game Hub",
            font_size=32,
            pos_hint={
                "center_x": 0.5,
                "center_y": 0.5,
            },
        )
        top_bar.add_widget(title)

        admin_button = Button(
            text="Ranger / Admin",
            size_hint=(None, None),
            size=(150, 50),
            font_size=20,
            pos_hint={
                "right": 1,
                "center_y": 0.5,
            },
        )
        admin_button.bind(on_release=self.open_admin)

        top_bar.add_widget(admin_button)
        main_layout.add_widget(top_bar)

        subtitle = Label(
            text="Choose a Game",
            font_size=20,
            size_hint_y=None,
            height=35,
        )
        main_layout.add_widget(subtitle)

        self.game_grid = GridLayout(
            cols=2,
            spacing=20,
            padding=10,
            size_hint_y=None,
            row_default_height=300,
            row_force_default=True,
        )
        self.game_grid.bind(
            minimum_height=self.game_grid.setter("height")
        )

        game_scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
        )
        game_scroll.add_widget(self.game_grid)
        main_layout.add_widget(game_scroll)

        self.create_game_cards()
        self.add_widget(main_layout)

    def create_game_cards(self):
        # Remove old cards before rebuilding after Ranger changes.
        self.game_grid.clear_widgets()
        games = load_games()

        if not games:
            self.game_grid.add_widget(
                Label(
                    text="No installed games are currently shown."
                )
            )

        for game_info in games:
            game_card = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                height=300,
                spacing=5,
            )

            thumbnail_path = game_info.get(
                "thumbnail_path", ""
            )

            if os.path.isfile(thumbnail_path):
                print(
                    "Displaying thumbnail:",
                    thumbnail_path,
                )

                game_image = Image(
                    source=thumbnail_path,
                    fit_mode="contain",
                )

            else:
                print(
                    "Thumbnail not found:",
                    thumbnail_path,
                )

                game_image = Label(text="No Thumbnail")

            game_button = Button(
                text=game_info.get(
                    "name", "Unknown Game"
                ),
                size_hint_y=None,
                height=65,
                font_size=20,
            )

            game_button.bind(
                on_release=lambda button, game=game_info:
                self.open_game(game)
            )

            game_card.add_widget(game_image)
            game_card.add_widget(game_button)
            self.game_grid.add_widget(game_card)

    def on_pre_enter(self, *args):
        # Also pick up changes whenever the visitor returns Home.
        self.create_game_cards()

    def open_game(self, game_info):
        details_screen = self.manager.get_screen("details")
        details_screen.show_game(game_info)
        self.manager.current = "details"

    def open_admin(self, button):
        self.shift_on = False
        self.entry = ""
        self.key_buttons = []

        content = BoxLayout(
            orientation="vertical",
            padding=10,
            spacing=8,
        )

        self.password_display = Label(
            text="",
            font_size=32,
            size_hint_y=None,
            height=55,
        )

        self.status_label = Label(
            text="Enter admin password",
            font_size=20,
            size_hint_y=None,
            height=35,
        )

        content.add_widget(self.status_label)
        content.add_widget(self.password_display)

        keyboard = BoxLayout(
            orientation="vertical",
            spacing=5,
        )

        for row_keys in KEY_ROWS:
            row = BoxLayout(spacing=5)

            for key in row_keys:
                key_button = Button(
                    text=key,
                    font_size=24,
                )
                key_button.bind(
                    on_release=lambda b:
                    self.type_key(b.text)
                )

                self.key_buttons.append(key_button)
                row.add_widget(key_button)

            keyboard.add_widget(row)

        control_row = BoxLayout(spacing=5)

        shift_button = Button(
            text="Shift",
            font_size=22,
        )
        shift_button.bind(
            on_release=lambda b: self.toggle_shift()
        )

        space_button = Button(
            text="Space",
            font_size=22,
            size_hint_x=2,
        )
        space_button.bind(
            on_release=lambda b: self.type_key(" ")
        )

        back_button = Button(
            text="Del",
            font_size=22,
        )
        back_button.bind(
            on_release=lambda b: self.backspace()
        )

        clear_button = Button(
            text="Clear",
            font_size=22,
        )
        clear_button.bind(
            on_release=lambda b: self.clear_entry()
        )

        for widget in (
            shift_button,
            space_button,
            back_button,
            clear_button,
        ):
            control_row.add_widget(widget)

        keyboard.add_widget(control_row)
        content.add_widget(keyboard)

        action_row = BoxLayout(
            size_hint_y=None,
            height=60,
            spacing=10,
        )

        cancel_button = Button(
            text="Cancel",
            font_size=22,
        )
        cancel_button.bind(
            on_release=lambda b: self.close_admin_popup()
        )

        self.submit_button = Button(
            text="Submit",
            font_size=22,
        )
        self.submit_button.bind(
            on_release=lambda b: self.submit_password()
        )

        action_row.add_widget(cancel_button)
        action_row.add_widget(self.submit_button)
        content.add_widget(action_row)

        self.admin_popup = Popup(
            title="Ranger / Admin Login",
            content=content,
            size_hint=(0.95, 0.9),
            auto_dismiss=False,
        )

        self.admin_popup.open()
        self.refresh_lockout_state()

    # ---------- On-screen keyboard helpers ----------

    def type_key(self, char):
        if self.is_locked_out() or len(self.entry) >= 64:
            return

        self.entry += char
        self.password_display.text = "*" * len(self.entry)

    def backspace(self):
        self.entry = self.entry[:-1]
        self.password_display.text = "*" * len(self.entry)

    def clear_entry(self):
        self.entry = ""
        self.password_display.text = ""

    def toggle_shift(self):
        self.shift_on = not self.shift_on

        for key_button in self.key_buttons:
            key_button.text = (
                SHIFT_MAP.get(
                    key_button.text,
                    key_button.text,
                )
                if self.shift_on
                else UNSHIFT_MAP.get(
                    key_button.text,
                    key_button.text,
                )
            )

    def close_admin_popup(self):
        Clock.unschedule(self.update_lockout_countdown)
        self.entry = ""
        self.admin_popup.dismiss()

    # ---------- Password check and lockout ----------

    def submit_password(self):
        if self.is_locked_out():
            return

        password = self.read_password()

        if password is None:
            self.status_label.text = "No admin password is set"
            self.clear_entry()
            return

        if hmac.compare_digest(
            self.entry.encode("utf-8"),
            password.encode("utf-8"),
        ):
            self.save_lockout_state(0, 0)
            self.close_admin_popup()
            self.manager.transition.direction = "left"
            self.manager.current = "admin"
            return

        # Preserve the existing wrong-password behavior.
        failed, _ = self.load_lockout_state()
        failed += 1
        self.clear_entry()

        if failed >= MAX_ATTEMPTS:
            self.save_lockout_state(
                0,
                time.time() + LOCKOUT_SECONDS,
            )
            self.refresh_lockout_state()
        else:
            self.save_lockout_state(failed, 0)
            remaining = MAX_ATTEMPTS - failed
            self.close_admin_popup()

    def read_password(self):
        # A missing or empty password file prevents access.
        try:
            with open(
                PASSWORD_FILE,
                "r",
                encoding="utf-8",
            ) as file:
                password = file.read().strip("\r\n")

        except OSError:
            return None

        return password or None

    def load_lockout_state(self):
        try:
            with open(
                LOCKOUT_FILE,
                "r",
                encoding="utf-8",
            ) as file:
                state = json.load(file)

            return (
                int(state["failed"]),
                float(state["locked_until"]),
            )

        except (OSError, ValueError, KeyError, TypeError):
            return 0, 0

    def save_lockout_state(self, failed, locked_until):
        # Persist the timeout so restarting does not reset it.
        try:
            os.makedirs(
                os.path.dirname(LOCKOUT_FILE),
                exist_ok=True,
            )

            with open(
                LOCKOUT_FILE,
                "w",
                encoding="utf-8",
            ) as file:
                json.dump(
                    {
                        "failed": failed,
                        "locked_until": locked_until,
                    },
                    file,
                )

        except OSError as error:
            print(
                "Could not save lockout state:",
                error,
            )

    def is_locked_out(self):
        _, locked_until = self.load_lockout_state()
        return time.time() < locked_until

    def refresh_lockout_state(self):
        Clock.unschedule(self.update_lockout_countdown)

        if self.is_locked_out():
            self.submit_button.disabled = True
            Clock.schedule_interval(
                self.update_lockout_countdown,
                1,
            )
            self.update_lockout_countdown(0)
        else:
            self.submit_button.disabled = False

    def update_lockout_countdown(self, dt):
        _, locked_until = self.load_lockout_state()
        remaining = int(locked_until - time.time())

        if remaining <= 0:
            Clock.unschedule(self.update_lockout_countdown)
            self.submit_button.disabled = False
            self.status_label.text = "Enter admin password"
            return False

        minutes, seconds = divmod(remaining, 60)

        self.status_label.text = (
            f"Too many attempts. Try again in "
            f"{minutes}:{seconds:02d}"
        )