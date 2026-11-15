"""Nonblocking tap ripples for public Hub screens only."""
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line
from kivy.metrics import dp
from kivy.uix.widget import Widget
from kivy.uix.modalview import ModalView

_instance = None


class TapFeedback(Widget):
    def __init__(self, manager=None, **kwargs):
        self.manager = manager
        super().__init__(size_hint=(None, None), **kwargs)
        self.pos = (0, 0)
        self.size = Window.size
        self.ripples = []
        self.event = None
        Window.bind(on_touch_down=self.tapped, size=self.resize)
        if self.manager is not None:
            self.manager.bind(current=self.screen_changed)

    def resize(self, *args):
        self.size = Window.size

    def enabled(self):
        manager = self.manager
        if manager is None:
            from kivy.app import App
            app = App.get_running_app()
            manager = app.root if app else None
        if getattr(manager, 'current', None) not in ('welcome', 'home', 'details'):
            return False
        # Ranger login lives on Home, so popups must also suppress public ripples.
        return not any(isinstance(child, ModalView) for child in Window.children)

    def screen_changed(self, *args):
        if not self.enabled():
            self.clear_feedback()

    def clear_feedback(self):
        for ripple in self.ripples[:]:
            self.remove_ripple(ripple)
        self.ripples.clear()
        if self.event is not None:
            self.event.cancel()
            self.event = None

    def tapped(self, window, touch):
        if not self.enabled():
            self.clear_feedback()
            return False
        # Ignore mouse-wheel scrolling; never consume a real click or touch.
        if getattr(touch, 'is_mouse_scrolling', False):
            return False
        if self.parent:
            Window.remove_widget(self)
        Window.add_widget(self)
        x, y = touch.spos[0] * Window.width, touch.spos[1] * Window.height
        with self.canvas:
            color = Color(.74, .97, 1, .6)
            ring = Line(circle=(x, y, 0), width=dp(1.8))
        self.ripples.append([x, y, 0, color, ring])
        if len(self.ripples) > 8:
            self.remove_ripple(self.ripples.pop(0))
        if self.event is None:
            self.event = Clock.schedule_interval(self.tick, 1 / 30)
        return False

    def remove_ripple(self, ripple):
        self.canvas.remove(ripple[3])
        self.canvas.remove(ripple[4])

    def tick(self, dt):
        if not self.enabled():
            self.clear_feedback()
            return False
        for ripple in self.ripples[:]:
            ripple[2] += dt / .48
            progress = min(1, ripple[2])
            ripple[3].a = .6 * (1 - progress)
            ripple[4].circle = (ripple[0], ripple[1], dp(38) * (1 - (1 - progress) ** 2))
            if progress >= 1:
                self.remove_ripple(ripple)
                self.ripples.remove(ripple)
        if not self.ripples:
            self.event = None
            return False

    # The decorative overlay must never steal taps from buttons underneath it.
    def on_touch_down(self, touch):
        return False

    def on_touch_move(self, touch):
        return False

    def on_touch_up(self, touch):
        return False

    def dispose(self):
        global _instance
        _instance = None
        Window.unbind(on_touch_down=self.tapped, size=self.resize)
        if self.manager is not None:
            self.manager.unbind(current=self.screen_changed)
        self.clear_feedback()
        if self.event:
            self.event.cancel()
        self.event = None
        if self.parent:
            Window.remove_widget(self)


def install_tap_feedback(manager=None):
    global _instance
    if _instance is None:
        _instance = TapFeedback(manager=manager)
    return _instance
