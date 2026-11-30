"""Home game library and existing Ranger login."""

import json
import os
import time

from kivy.clock import Clock
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from SECTIONS.game_details.game_details_effects import BubbleZoomTransition, WaterHeader, BubblePanel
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

from SECTIONS.library.game_loader import load_games
from core.hub_config import verify_password_entry

import paths

HUB_DIR = str(paths.HUB_DIR)
PASSWORD_FILE = str(paths.PASSWORD_FILE)
LOCKOUT_FILE = str(paths.LOCKOUT_FILE)
BACKGROUND_FILE = str(paths.TEMP_BACKGROUND)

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

KEYBOARD_CARD = (0.06, 0.15, 0.18, 0.98)
KEYBOARD_FIELD = (0.04, 0.07, 0.09, 0.98)
KEYBOARD_KEY = (0.10, 0.22, 0.25, 1)
KEYBOARD_KEY_DOWN = (0.15, 0.34, 0.36, 1)
KEYBOARD_KEY_DISABLED = (0.08, 0.14, 0.16, 1)
KEYBOARD_MUTED = (0.72, 0.86, 0.85, 1)
KEYBOARD_ACCENT = (0.20, 0.68, 0.66, 1)
KEYBOARD_ACCENT_DOWN = (0.30, 0.80, 0.78, 1)


def add_rounded_background(widget, color, radius=PANEL_RADIUS):
    """Draw a rounded, colored rectangle behind a widget."""
    with widget.canvas.before:
        color_instr = Color(*color)
        rect = RoundedRectangle(
            pos=widget.pos,
            size=widget.size,
            radius=[radius] if isinstance(radius, (int, float)) else radius,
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


class KeyboardKeyButton(Button):
    """Rounded keyboard key with press feedback and an optional accent."""

    def __init__(self, accent=False, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("color", (1, 1, 1, 1))
        kwargs.setdefault("disabled_color", (1, 1, 1, 0.35))
        kwargs.setdefault("bold", True)
        super().__init__(**kwargs)
        self.accent = accent
        self._normal = KEYBOARD_ACCENT if accent else KEYBOARD_KEY
        self._pressed = KEYBOARD_ACCENT_DOWN if accent else KEYBOARD_KEY_DOWN
        self._key_color = add_rounded_background(
            self, self._normal, radius=dp(12)
        )
        self.bind(
            on_press=lambda *_: setattr(self._key_color, "rgba", self._pressed),
            on_release=lambda *_: setattr(self._key_color, "rgba", self._normal),
            disabled=self._on_disabled,
        )

    def _on_disabled(self, instance, disabled):
        self._key_color.rgba = (
            KEYBOARD_KEY_DISABLED if disabled else self._normal
        )


class ClickableGameImage(ButtonBehavior, Image):
    """The image remains a touch target while the bubble behind it moves."""
    pass


class HomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Sized manually (cover-style) but anchored to the LEFT edge, so on
        # screens narrower than the art only the right side is cropped and the
        # USACE logo (top-left, doubles as the admin button) is never cut off.
        self.background_image = Image(
            source=BACKGROUND_FILE,
            fit_mode="fill",
            size_hint=(None, None),
        )
        self.add_widget(self.background_image)
        self.bind(size=self.update_background, pos=self.update_background)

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
        self.bind(width=self.resize_game_grid, height=self.resize_game_grid)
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
        # The button's size is set by size_hint after layout; re-center when it changes.
        self.admin_button.bind(size=self.update_admin_position)
        self.background_image.bind(texture=self.update_background)
        Clock.schedule_once(self.update_background, 0)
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
    
    def update_background(self, *args):
        image = self.background_image
        if not image.texture:
            return
        tex_w, tex_h = image.texture.size
        if not tex_w or not tex_h or not self.width or not self.height:
            return
        scale = max(self.width / tex_w, self.height / tex_h)
        width, height = tex_w * scale, tex_h * scale
        image.size = (width, height)
        # Left-aligned horizontally, centered vertically.
        image.pos = (self.x, self.y - (height - self.height) / 2)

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
        image_x = 0.0763
        image_y = 0.904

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
        # Fit two rows on screen: subtract the header, screen padding/spacing,
        # grid padding and the gap between rows, then split what's left.
        available_height = self.height - dp(130) - dp(40) - dp(10) - dp(36) - dp(20)
        self.game_grid.row_default_height = max(
            dp(300), min(dp(440), available_height / 2, card_width * .67)
        )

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
            padding=(dp(20), dp(18), dp(20), dp(18)),
            spacing=dp(10),
        )
        add_rounded_background(content, KEYBOARD_CARD, radius=dp(26))

        self.status_label = Label(
            text="Enter admin password",
            font_size=dp(22),
            bold=True,
            color=KEYBOARD_MUTED,
            size_hint_y=None,
            height=dp(30),
        )
        content.add_widget(self.status_label)

        password_wrap = BoxLayout(
            size_hint_y=None,
            height=dp(62),
            padding=(dp(8), dp(4)),
        )
        add_rounded_background(password_wrap, KEYBOARD_FIELD, radius=dp(18))
        self.password_display = Label(
            text="",
            font_size=dp(34),
            bold=True,
            color=(1, 1, 1, 1),
        )
        password_wrap.add_widget(self.password_display)
        content.add_widget(password_wrap)

        keyboard = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
        )

        for row_index, row_keys in enumerate(KEY_ROWS):
            row = BoxLayout(
                spacing=dp(7),
                padding=(dp(2), dp(1)),
            )

            # Stagger the 9-key row like a real keyboard.
            if len(row_keys) == 9:
                row.padding = (dp(30), dp(1))

            for key in row_keys:
                key_button = KeyboardKeyButton(
                    text=key,
                    font_size=dp(27),
                )
                key_button.bind(
                    on_release=lambda b:
                    self.type_key(b.text)
                )

                self.key_buttons.append(key_button)
                row.add_widget(key_button)

            keyboard.add_widget(row)

        control_row = BoxLayout(spacing=dp(8))

        shift_button = KeyboardKeyButton(text="Shift", font_size=dp(16))
        shift_button.bind(
            on_release=lambda b: self.toggle_shift()
        )

        space_button = KeyboardKeyButton(
            text="Space",
            font_size=dp(16),
            size_hint_x=2,
        )
        space_button.bind(
            on_release=lambda b: self.type_key(" ")
        )

        back_button = KeyboardKeyButton(text="Delete", font_size=dp(16))
        back_button.bind(
            on_release=lambda b: self.backspace()
        )

        clear_button = KeyboardKeyButton(text="Clear", font_size=dp(16))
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
            height=dp(58),
            spacing=dp(12),
        )

        cancel_button = KeyboardKeyButton(text="Cancel", font_size=dp(18))
        cancel_button.bind(
            on_release=lambda b: self.close_admin_popup()
        )

        self.submit_button = KeyboardKeyButton(
            text="Submit",
            font_size=dp(18),
            accent=True,
        )
        self.submit_button.bind(
            on_release=lambda b: self.submit_password()
        )

        action_row.add_widget(cancel_button)
        action_row.add_widget(self.submit_button)
        content.add_widget(action_row)

        self.admin_popup = Popup(
            title="",
            separator_height=0,
            content=content,
            size_hint=(0.85, 0.88),
            auto_dismiss=False,
            background="",
            background_color=(0, 0, 0, 0),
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

        if verify_password_entry(self.entry, password):
            # Keep the verified value in memory for the active Ranger session.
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
