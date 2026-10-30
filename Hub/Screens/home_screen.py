"""Home game library and existing Ranger login."""

import json
import os
import time

from kivy.clock import Clock
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from game_details_effects import BubbleZoomTransition, WaterHeader, BubblePanel
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.behaviors import ButtonBehavior
from kivy.metrics import dp

from game_loader import load_games
from hub_config import verify_password_entry

HUB_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)
PASSWORD_FILE = os.path.join(
    HUB_DIR, "admin_panel_password.txt"
)
LOCKOUT_FILE = os.path.join(
    HUB_DIR, "data", "admin_lockout.json"
)
BACKGROUND_FILE = os.path.join(
    HUB_DIR, "assets", "temp_background.png"
)

MAX_ATTEMPTS = 3
LOCKOUT_SECONDS = 5 * 60

PANEL_COLOR = (0.10, 0.11, 0.13, 0.80)
PANEL_COLOR_DOWN = (0.25, 0.27, 0.31, 0.90)
PANEL_RADIUS = 8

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


def add_rounded_background(widget, color, radius=PANEL_RADIUS):
    """Draw a rounded, colored rectangle behind a widget."""
    with widget.canvas.before:
        color_instr = Color(*color)
        rect = RoundedRectangle(
            pos=widget.pos,
            size=widget.size,
            radius=radius,
        )

    def update(*args):
        rect.pos = widget.pos
        rect.size = widget.size

    widget.bind(pos=update, size=update)
    return color_instr


class PanelButton(Button):
    """Flat, dark, semi-transparent rounded button."""

    def __init__(self, **kwargs):
        radius = kwargs.pop("radius", [0, 0, 8, 8])
        if isinstance(radius, (int, float)):
            radius = [radius]
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        super().__init__(**kwargs)

        self._color_instr = add_rounded_background(
            self,
            PANEL_COLOR,
            radius=radius,
        )
        self.bind(
            on_press=self._on_press_style,
            on_release=self._on_release_style,
        )

    def _on_press_style(self, *args):
        self._color_instr.rgba = PANEL_COLOR_DOWN

    def _on_release_style(self, *args):
        self._color_instr.rgba = PANEL_COLOR


class ClickableGameImage(ButtonBehavior, Image):
    """The image remains a touch target while the bubble behind it moves."""
    pass


class HomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.background_image = Image(
            source=BACKGROUND_FILE,
            fit_mode="cover",
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
        )
        self.add_widget(self.background_image)

        main_layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10,
        )

        top_bar = FloatLayout(
            size_hint_y=None,
            height=dp(130),
        )

        header_box = WaterHeader(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(660), dp(130)),
            spacing=dp(0),
            padding=[dp(55), dp(16), dp(55), dp(16)],
            pos_hint={
                "center_x": 0.5,
                "center_y": 0.5,
            },
        )

        self.home_water_header = header_box
        self.bind(width=lambda screen, width: setattr(header_box, 'width', min(dp(660), max(dp(240), width - dp(40)))))
        header_box.width = min(dp(660), max(dp(240), self.width - dp(40)))

        title = Label(
            text="Carters Lake Game Hub",
            font_size=32,
            color=(1, 1, 1, 1),
            size_hint=(1, 0.6),
        )

        choose_game = Label(
            text="Choose a Game",
            font_size=20,
            color=(1, 1, 1, 1),
            size_hint=(1, 0.4),
        )

        header_box.add_widget(title)
        header_box.add_widget(choose_game)

        top_bar.add_widget(header_box)

        main_layout.add_widget(top_bar)

        self.game_grid = GridLayout(
            cols=2,
            spacing=[dp(20), dp(20)],
            padding=[0, dp(24), 0, dp(12)],
            size_hint=(None, None),
            width=dp(1320),
            col_force_default=True,
            col_default_width=dp(650),
            row_default_height=dp(430),
            row_force_default=True,
        )
        self.game_grid.bind(
            minimum_height=self.game_grid.setter("height")
        )

        game_scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
        )

        grid_container = AnchorLayout(
            anchor_x="center",
            anchor_y="top",
            size_hint=(1, None),
        )
        grid_container.add_widget(self.game_grid)

        self.game_grid.bind(
            minimum_height=grid_container.setter("height")
        )

        game_scroll.add_widget(grid_container)
        main_layout.add_widget(game_scroll)

        self.game_bubbles = []
        self.bind(width=self.resize_game_grid)
        self.resize_game_grid()
        self.create_game_cards()
        self.add_widget(main_layout)

        
        self.admin_overlay = FloatLayout(
            size_hint=(1, 1),
        )
        self.add_widget(self.admin_overlay)

        self.admin_button = PanelButton(
            text="",
            size_hint=(.08, .11),
            opacity=0,
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            color=(0, 0, 0, 0),
        )
        self.admin_button.bind(on_release=self.open_admin)
        self.admin_overlay.add_widget(self.admin_button)

        self.background_image.bind(
            pos=self.update_admin_position,
            size=self.update_admin_position,
        )
        self.bind(
            size=self.update_admin_position,
        )
        Clock.schedule_once(self.update_admin_position, 0)

    # Inactivity timer to return to welcome screen after 60 seconds of inactivity.
    def reset_inactivity_timer(self, *args):
        Clock.unschedule(self.return_to_welcome)

        if self.manager and self.manager.current == "home":
            Clock.schedule_once(self.return_to_welcome, 60)


    def return_to_welcome(self, dt):
        if self.manager and self.manager.current == "home":
            self.manager.transition.direction = "right"
            self.manager.current = "welcome"
    
    def update_admin_position(self, *args):
        image = self.background_image
        button = self.admin_button

        if not image.texture:
            return
        image_width, image_height = image.texture.size
        if not image_width or not image_height or not image.width or not image.height:
            return

        scale = max(
            image.width / image_width,
            image.height / image_height,
        )

        displayed_width = image_width * scale
        displayed_height = image_height * scale

        crop_x = (displayed_width - image.width) / 2
        crop_y = (displayed_height - image.height) / 2

        # Use to position the button relative to the background image.
        image_x = 0.04
        image_y = 0.855

        button.center_x = (
            image.x + image_x * displayed_width - crop_x
        )
        button.center_y = (
            image.y + image_y * displayed_height - crop_y
        )


    def resize_game_grid(self, *args):
        available = max(dp(240), self.width - dp(56))
        width = min(dp(1320), available)
        columns = 2 if width >= dp(900) else 1
        card_width = (width - dp(20) * (columns - 1)) / columns
        self.game_grid.cols = columns
        self.game_grid.width = width
        self.game_grid.col_default_width = card_width
        self.game_grid.row_default_height = max(dp(380), min(dp(440), card_width * .67))

    def create_game_cards(self):
        # Dispose old animation timers before refreshing visibility or ordering.
        for bubble in getattr(self, 'game_bubbles', []):
            bubble.stop()
        self.game_bubbles = []
        self.game_grid.clear_widgets()
        games = load_games()
        if not games:
            self.game_grid.add_widget(Label(text='No installed games are currently shown.', color=(1, 1, 1, 1)))
        for index, game_info in enumerate(games):
            card = BubblePanel(phase=index * 1.7, orientation='vertical', spacing=dp(10),
                               size_hint_y=None, height=self.game_grid.row_default_height)
            thumbnail = game_info.get('thumbnail_path', '')
            if thumbnail and os.path.isfile(thumbnail):
                image = ClickableGameImage(source=thumbnail, fit_mode='contain')
                image.bind(on_release=lambda widget, game=game_info: self.open_game(game))
                card.add_widget(image)
            else:
                card.add_widget(Label(text='No thumbnail available', color=(1, 1, 1, 1), font_size=dp(18)))
            button = Button(text=game_info.get('name', 'Unknown Game'),
                                 size_hint_y=None, height=dp(58), font_size=dp(22),
                                 halign='center', valign='middle', color=(1, 1, 1, 1),
                                 background_normal='', background_down='', background_color=(0, 0, 0, 0))
            button.shorten = True
            button.shorten_from = 'right'
            button.bind(size=lambda widget, size: setattr(widget, 'text_size', (max(0, size[0] - dp(20)), size[1])))
            button.bind(on_release=lambda widget, game=game_info: self.open_game(game))
            card.add_widget(button)
            self.game_grid.add_widget(card)
            self.game_bubbles.append(card)
            if self.manager and self.manager.current == 'home':
                card.start()

    def on_pre_enter(self, *args):
        # Returning to the public launcher ends the Ranger display session.
        self.manager.ranger_password = None
        self.create_game_cards()

    # Inactivity timer.
    def on_enter(self, *args):
        self.home_water_header.start()
        for bubble in self.game_bubbles:
            bubble.start()
        self.reset_inactivity_timer()
    def on_leave(self, *args):
        self.home_water_header.stop()
        for bubble in self.game_bubbles:
            bubble.stop()
        Clock.unschedule(self.return_to_welcome)
    def on_touch_down(self, touch):
        self.reset_inactivity_timer()
        return super().on_touch_down(touch)

    def open_game(self, game_info):
        manager = self.manager
        if manager.transition.is_active:
            return
        details_screen = manager.get_screen('details')
        details_screen.show_game(game_info)
        previous = manager.transition
        transition = BubbleZoomTransition(duration=.48)

        def restore(*args):
            transition.unbind(on_complete=restore)
            if manager.transition is transition:
                manager.transition = previous

        transition.bind(on_complete=restore)
        manager.transition = transition
        manager.current = 'details'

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
                    font_size=40,
                )
                key_button.bind(
                    on_release=lambda b:
                    self.type_key(b.text)
                )

                self.key_buttons.append(key_button)
                row.add_widget(key_button)

            keyboard.add_widget(row)

        control_row = BoxLayout(spacing=5)

        shift_button = Button(text="Shift", font_size=22)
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

        back_button = Button(text="Del", font_size=22)
        back_button.bind(
            on_release=lambda b: self.backspace()
        )

        clear_button = Button(text="Clear", font_size=22)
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

        cancel_button = Button(text="Cancel", font_size=22)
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

    def submit_password(self):
        if self.is_locked_out():
            return

        password = self.read_password()

        if password is None:
            self.status_label.text = "No admin password is set"
            self.clear_entry()
            return

        # Accept the old format and the new salted-hash format.
        if verify_password_entry(self.entry, password):
            # Keep the verified value in memory for the active Ranger session.
            # Passwords on disk remain hashed after changes.
            self.manager.ranger_password = self.entry
            self.save_lockout_state(0, 0)
            self.close_admin_popup()
            self.manager.transition.direction = "left"
            self.manager.current = "admin"
            return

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
            self.close_admin_popup()

    def read_password(self):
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
            print("Could not save lockout state:", error)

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
            "Too many attempts. Try again in "
            f"{minutes}:{seconds:02d}"
        )
