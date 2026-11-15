"""Shared Ranger-screen look: palette, buttons, labels and small widgets.

Used by every admin/settings/analytics screen so sections do not have to
import each other for styling.
"""

import weakref

import paths

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Rectangle
from kivy.metrics import dp
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.widget import Widget

INK = (0.10, 0.22, 0.26, 1)
MUTED = (0.27, 0.36, 0.38, 1)
WATER = (0.06, 0.26, 0.34, 1)
TEAL = (0.08, 0.51, 0.57, 1)
FOREST = (0.17, 0.38, 0.29, 1)
PAPER = (0.72, 0.78, 0.76, 1)
SURFACE = (0.82, 0.86, 0.83, 1)
WHITE = (0.94, 0.96, 0.95, 1)
PALE = (0.68, 0.78, 0.74, 1)
DANGER = (0.60, 0.22, 0.19, 1)

RANGER_BUTTON_HEIGHT = 56
GAME_HEALTH_BUTTON_HEIGHT = 72

LOGO_PATH = paths.LOGO_FILE


def background(widget, color, radius=14):
    """Keep the background aligned while its widget moves or resizes."""
    with widget.canvas.before:
        Color(*color)
        rectangle = RoundedRectangle(
            pos=widget.pos,
            size=widget.size,
            radius=[dp(radius)],
        )

    def update(instance, value):
        rectangle.pos = instance.pos
        rectangle.size = instance.size

    widget.bind(pos=update, size=update)


def text_label(text="", font_size=16, color=INK, **kwargs):
    label = Label(
        text=text,
        font_size=dp(font_size),
        color=color,
        halign="left",
        valign="middle",
        **kwargs,
    )
    label.bind(
        size=lambda item, size: setattr(item, "text_size", size)
    )
    return label


def paint_button(button):
    """Pressed feedback takes priority over hover feedback."""
    normal = button._feedback_normal

    if button.disabled:
        target = normal
    elif button.state == "down":
        target = button._feedback_pressed
    elif button._feedback_hovered:
        target = button._feedback_hover
    else:
        target = normal

    if getattr(button, "_feedback_target", None) == target:
        return

    button._feedback_target = target
    Animation.cancel_all(button, "background_color")

    Animation(
        background_color=target,
        duration=0.06 if button.state == "down" else 0.12,
        t="out_quad",
    ).start(button)


class ButtonHover:
    """One hover listener shared by dashboard and popup buttons."""

    def __init__(self):
        self.previous = None
        Window.bind(mouse_pos=self.update)
        Clock.schedule_interval(self.update, 0.1)

    def hit_widget(self, widget, point):
        if getattr(widget, "opacity", 1) <= 0:
            return None

        if isinstance(widget, Screen):
            manager = widget.manager
            if manager and manager.current_screen is not widget:
                return None

        # collide_point uses the parent's coordinates.
        parent = widget.parent
        parent_point = (
            parent.to_widget(*point)
            if parent is not None
            else point
        )

        if not widget.collide_point(*parent_point):
            return None

        # The first child is drawn on top.
        for child in widget.children:
            hit = self.hit_widget(child, point)
            if hit is not None:
                return hit

        return widget

    def update(self, *args):
        hit = None

        for child in Window.children:
            hit = self.hit_widget(child, Window.mouse_pos)
            if hit is not None:
                break

        button = None
        node = hit

        while node is not None and node is not Window:
            if getattr(node, "disabled", False):
                button = None
                break

            if button is None and hasattr(node, "_feedback_normal"):
                button = node

            node = node.parent

        previous = self.previous() if self.previous else None

        if previous is button:
            return

        if previous is not None:
            previous._feedback_hovered = False
            paint_button(previous)

        if button is not None:
            button._feedback_hovered = True
            paint_button(button)

        self.previous = (
            weakref.ref(button)
            if button is not None
            else None
        )


_hover_manager = None


def press_feedback(button, normal_color):
    """Lighten on hover and darken while pressed."""
    global _hover_manager

    normal = tuple(normal_color)
    button._feedback_normal = normal
    button._feedback_pressed = tuple(
        channel * 0.72 for channel in normal[:3]
    ) + (normal[3],)
    button._feedback_hover = tuple(
        channel + (1 - channel) * 0.16
        for channel in normal[:3]
    ) + (normal[3],)

    button._feedback_hovered = False
    button.background_normal = ""
    button.background_down = ""

    button.bind(
        state=lambda instance, state: paint_button(instance),
        disabled=lambda instance, value: paint_button(instance),
    )

    if _hover_manager is None:
        _hover_manager = ButtonHover()

    paint_button(button)
    return button


class RoundedActionButton(Button):
    """Rounded buttons used throughout the Ranger screens."""

    def __init__(self, **kwargs):
        kwargs.setdefault("background_color", FOREST)
        kwargs.setdefault("color", WHITE)
        kwargs.setdefault("font_size", dp(16))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")

        super().__init__(**kwargs)

        self.canvas.clear()

        with self.canvas:
            self._fill_color = Color(*self.background_color)
            self._rounded_fill = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(12)],
            )
            self._text_color = Color(*self.color)
            self._text_rectangle = Rectangle(
                texture=self.texture,
                size=self.texture_size,
            )

        self.bind(
            pos=self._draw_button,
            size=self._draw_button,
            background_color=self._draw_button,
            color=self._draw_button,
            disabled=self._draw_button,
            texture=self._draw_button,
            texture_size=self._draw_button,
        )

        press_feedback(self, self.background_color)
        self._draw_button()

    def _draw_button(self, *args):
        self.text_size = (
            max(0, self.width - dp(18)),
            None,
        )

        shade = tuple(self.background_color)
        self._fill_color.rgba = shade[:3] + (
            shade[3] * (0.45 if self.disabled else 1),
        )

        self._rounded_fill.pos = self.pos
        self._rounded_fill.size = self.size
        self._rounded_fill.radius = [
            min(dp(12), self.height / 2)
        ]

        self._text_color.rgba = tuple(self.color[:3]) + (
            self.color[3] * (0.55 if self.disabled else 1),
        )

        self._text_rectangle.texture = self.texture
        self._text_rectangle.size = self.texture_size
        self._text_rectangle.pos = (
            self.center_x - self.texture_size[0] / 2,
            self.center_y - self.texture_size[1] / 2,
        )


def action_button(text, callback, color=FOREST, **kwargs):
    button = RoundedActionButton(
        text=text,
        color=WHITE,
        background_normal="",
        background_down="",
        background_color=color,
        **kwargs,
    )
    button.bind(on_release=callback)
    return button


class RoundedSpinner(Spinner, RoundedActionButton):
    """Normal Spinner behavior with the rounded button style."""

    pass


class FilterOption(SpinnerOption, RoundedActionButton):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_color", WATER)
        super().__init__(**kwargs)
        self.color = WHITE
        self.height = dp(RANGER_BUTTON_HEIGHT)
        self.font_size = dp(16)


class UsageBar(Widget):
    def __init__(self, fraction, **kwargs):
        super().__init__(**kwargs)
        self.fraction = fraction

        with self.canvas:
            Color(*PALE)
            self.track = RoundedRectangle(radius=[dp(6)])
            Color(*TEAL)
            self.fill = RoundedRectangle(radius=[dp(6)])

        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *args):
        position = (self.x, self.center_y - dp(7))
        self.track.pos = position
        self.track.size = (self.width, dp(14))
        self.fill.pos = position
        self.fill.size = (
            self.width * self.fraction,
            dp(14),
        )
