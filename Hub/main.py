# ============================================================
# CARTERS LAKE GAME HUB ---
# Starts the Kivy application and manages the main screens.
# ============================================================

import ctypes
import math
import os
import sys

# Only one Hub at a time (startup entry + desktop shortcut + double clicks).
# A named mutex is held for the life of the process; a second copy sees it
# already exists and quits before Kivy loads. Local\ = per Windows session.
_ERROR_ALREADY_EXISTS = 183
_instance_mutex = None
try:
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateMutexW.restype = ctypes.c_void_p
    _instance_mutex = _kernel32.CreateMutexW(
        None, False, "Local\\CartersLakeGameHubSingleInstance"
    )
    if ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
        sys.exit(0)
except SystemExit:
    raise
except Exception:
    pass  # never block startup because the check itself failed

# Details-screen preview clips use ffpyplayer (must be set before Kivy imports).
os.environ.setdefault("KIVY_VIDEO", "ffpyplayer")

from kivy.config import Config

# Make the process DPI-aware so Windows reports real pixels, not scaled ones.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32
screen_w = user32.GetSystemMetrics(0)   # primary monitor width
screen_h = user32.GetSystemMetrics(1)   # primary monitor height

Config.set("graphics", "fullscreen", "0")
Config.set("graphics", "borderless", "1")
Config.set("graphics", "resizable", "0")
Config.set("graphics", "position", "custom")
Config.set("graphics", "left", "0")
# Kivy multiplies the requested window size by the Windows display scale
# (e.g. 1.5 at 150%), which made the window larger than the screen. Ask for
# the size divided by that scale so the final window matches the screen.
try:
    dpi_scale = user32.GetDpiForSystem() / 96.0
except Exception:
    dpi_scale = 1.0
# Round UP (and add a spare pixel when scaled): the window must fully cover the
# monitor or Windows won't treat it as full screen and the taskbar stays visible.
req_w = math.ceil(screen_w / dpi_scale)
req_h = math.ceil((screen_h + 1) / dpi_scale) + (1 if dpi_scale != 1.0 else 0)

Config.set("graphics", "width", str(req_w))
# Makes window 1px larger than screen to prevent the flashing/page not updating bug when screen sharing (not relavent for deployed version)
Config.set("graphics", "top", "-1")
Config.set("graphics", "height", str(req_h))

from kivy.app import App
from kivy.uix.screenmanager import ScreenManager
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.popup import Popup

# Opaque clear colour. The default is alpha 0, which leaves the framebuffer
# partly transparent under translucent drawing; with the ANGLE backend used by
# the packaged exe, Windows can composite that over white (washed-out look).
Window.clearcolor = (0, 0, 0, 1)
from SECTIONS.welcome.welcome_screen import WelcomeScreen
from SECTIONS.home.home_screen import HomeScreen
from SECTIONS.game_details.game_details_screen import GameDetailsScreen
from SECTIONS.admin.admin_screen import AdminMenuScreen
from SECTIONS.analytics.analytics_screen import AnalyticsScreen
from SECTIONS.settings.settings_screen import SettingsScreen
from core.tap_feedback import install_tap_feedback

Config.set('input', 'mouse', 'mouse,disable_multitouch')

class CartersLakeApp(App):

    title = "Carters Lake Game Hub"
    INACTIVITY_TIMEOUT = 60

    def reset_inactivity_timer(self, *args):
        event = getattr(self, "_inactivity_event", None)
        if event is not None:
            event.cancel()

        self._inactivity_event = Clock.schedule_once(
            self.return_to_welcome, self.INACTIVITY_TIMEOUT
        )

    def return_to_welcome(self, dt):
        for child in Window.children[:]:
            if isinstance(child, Popup):
                child.dismiss()

        if self.screen_manager.current != "welcome":
            self.screen_manager.transition.direction = "right"
            self.screen_manager.current = "welcome"
        else:
            self.reset_inactivity_timer()


        self.reset_inactivity_timer()

    def on_activity(self, *args):
        self.reset_inactivity_timer()
        return False

    def on_screen_change(self, instance, current_screen):
        self.reset_inactivity_timer()

    def cleanup(self, *args):
        event = getattr(self, "_inactivity_event", None)
        if event is not None:
            event.cancel()

        Window.unbind(on_touch_down=self.on_activity)
        Window.unbind(on_key_down=self.on_activity)

    def build(self):

        # ScreenManager controls which page is currently shown.
        screen_manager = ScreenManager()

        screen_manager.add_widget(
            WelcomeScreen(name="welcome")
        )
        
        screen_manager.add_widget(
            HomeScreen(name="home")
        )

        screen_manager.add_widget(
            GameDetailsScreen(name="details")
        )

        screen_manager.add_widget(
            AdminMenuScreen(name="admin")
        )

        screen_manager.add_widget(
            AnalyticsScreen(name="analytics")
        )

        screen_manager.add_widget(
            SettingsScreen(name="settings")
        )

        self.screen_manager = screen_manager

        # Start at welcome screen.
        screen_manager.current = "welcome"

        # Monitor mouse/touch and keyboard activity.
        Window.bind(on_touch_down=self.on_activity)
        Window.bind(on_key_down=self.on_activity)

        # Reset timer whenever screens change.
        screen_manager.bind(current=self.on_screen_change)

        # Start inactivity countdown.
        self.reset_inactivity_timer()

        self.tap_feedback = install_tap_feedback(screen_manager)

        self.bind(on_stop=self.cleanup)
        self.bind(on_stop=lambda *args: self.tap_feedback.dispose())

        return screen_manager


if __name__ == "__main__":
    CartersLakeApp().run()
