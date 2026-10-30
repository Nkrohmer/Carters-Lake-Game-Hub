"""Welcome screen: Get Started opens Home, Admin opens the Ranger login."""

import os
from start_animation import open_home_with_animation

from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.screenmanager import Screen

_HERE = os.path.dirname(os.path.abspath(__file__))
_HUB_DIR = os.path.dirname(_HERE)
BACKGROUND_CANDIDATES = [
    os.path.join(_HUB_DIR, "assets", "home_background.png")
]

BUTTON_FILL = (0.02, 0.07, 0.11, 0.92)
BUTTON_FILL_PRESSED = (0.08, 0.17, 0.25, 0.92)
  

def find_background():
    for path in BACKGROUND_CANDIDATES:
        if os.path.isfile(path):
            return path
    return ""


class PillButton(Button):

    def __init__(self, radius_ratio=0.30, **kwargs):
        super().__init__(**kwargs)
        self.radius_ratio = radius_ratio
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = (1, 1, 1, 1)
        self.bold = True

        with self.canvas.before:
            self._color = Color(*BUTTON_FILL)
            self._shape = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[self.height * radius_ratio],
            )

        self.bind(
            pos=self._update_shape,
            size=self._update_shape,
            state=self._update_state,
        )

    def _update_shape(self, *args):
        self._shape.pos = self.pos
        self._shape.size = self.size
        self._shape.radius = [self.height * self.radius_ratio]
        self.font_size = self.height * self.font_scale

    def _update_state(self, *args):
        self._color.rgba = (
            BUTTON_FILL_PRESSED
            if self.state == "down"
            else BUTTON_FILL
        )

    font_scale = 0.30


class WelcomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()

        background = Image(
            source=find_background(),
            fit_mode="cover",
            allow_stretch=True,
            keep_ratio=False,
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
        )
        root.add_widget(background)

        self.start_button = PillButton(
            text="Get Started",
            radius_ratio=0.30,
            size_hint=(0.277, 0.198),
            pos_hint={"center_x": .5, "center_y": .25},
        )
        self.start_button.font_scale = 0.24
        self.start_button._color.rgba = (0.02, 0.07, 0.11, 0.92)
        self.start_button.bind(on_release=self.get_started)
        root.add_widget(self.start_button)

        self.admin_button = PillButton(
            text="",
            radius_ratio=0.5,
            size_hint=(0.098, 0.1),
            pos_hint={"center_x": 0.078, "center_y": .915},
            opacity=0,
        )
        self.admin_button.font_scale = 0.42
        self.admin_button._color.rgba = (0, 0, 0, 0)
        self.admin_button.bind(on_release=self.open_admin)
        root.add_widget(self.admin_button)

        self.add_widget(root)

    def get_started(self, button):
        open_home_with_animation(self, button)

    def open_admin(self, button):
        self.manager.get_screen("home").open_admin(button)
