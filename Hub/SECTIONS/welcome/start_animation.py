"""A translucent water ripple with a gentle fade into the game library."""

from math import hypot
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line
from kivy.metrics import dp
from kivy.properties import NumericProperty
from kivy.uix.screenmanager import FadeTransition
from kivy.uix.widget import Widget


class StartRipple(Widget):
    progress = NumericProperty(0)
    fade = NumericProperty(1)

    def __init__(self, center, **kwargs):
        super().__init__(size_hint=(None, None), **kwargs)
        self.origin = center
        self.pos = (0, 0)
        self.size = Window.size
        with self.canvas:
            # A light tint rather than an opaque blue screen.
            self.water_color = Color(.10, .55, .63, 0)
            self.water = Ellipse(size=(0, 0))
            self.ring_colors = []
            self.rings = []
            for index in range(3):
                self.ring_colors.append(Color(.64, .91, .94, 0))
                self.rings.append(Line(circle=(0, 0, 0), width=dp(1.6)))
        self.bind(progress=self.draw, fade=self.draw)
        Window.bind(size=self.draw)
        self.draw()

    def draw(self, *args):
        self.size = Window.size
        x, y = self.origin
        reach = max(hypot(x - px, y - py) for px, py in (
            (0, 0), (Window.width, 0), (0, Window.height), Window.size
        )) + dp(8)
        radius = reach * self.progress
        self.water_color.a = .12 * self.fade
        self.water.pos = (x - radius, y - radius)
        self.water.size = (radius * 2, radius * 2)
        for index, ring in enumerate(self.rings):
            ring.circle = (x, y, max(0, radius - index * dp(30)))
            self.ring_colors[index].a = (.42 - index * .08) * self.fade

    def on_touch_down(self, touch):
        return True

    def on_touch_move(self, touch):
        return True

    def on_touch_up(self, touch):
        return True


def open_home_with_animation(screen, button):
    manager = screen.manager
    if getattr(screen, '_starting', False) or manager.transition.is_active:
        return
    screen._starting = True
    button.disabled = True

    # center is already expressed in parent coordinates. Do not add the
    # button's position again or substitute half its width and height.
    center = button.to_window(*button.center)
    ripple = StartRipple(center)
    Window.add_widget(ripple)
    previous = manager.transition
    transition = FadeTransition(duration=.65)

    def restore(*args):
        transition.unbind(on_complete=restore)
        if manager.transition is transition:
            manager.transition = previous

    def cleanup(*args):
        Window.unbind(size=ripple.draw)
        if ripple.parent:
            Window.remove_widget(ripple)
        screen._starting = False
        button.disabled = False

    def reveal(dt):
        if manager.current_screen is not screen:
            return
        transition.bind(on_complete=restore)
        manager.transition = transition
        manager.current = 'home'

    # Let the first ring appear on the button, then crossfade while it expands.
    Clock.schedule_once(reveal, .10)
    expand = Animation(progress=1, fade=0, duration=.95, t='out_quad')
    expand.bind(on_complete=cleanup)
    expand.start(ripple)
