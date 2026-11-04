# ============================================================
# CARTERS LAKE GAME HUB ---
# Starts the Kivy application and manages the main screens.
# ============================================================

import ctypes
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
Config.set("graphics", "width", str(screen_w))
# Makes window 1px larger than screen to prevent the flashing/page not updating bug when screen sharing (not relavent for deployed version)
Config.set("graphics", "top", "-1")
Config.set("graphics", "height", str(screen_h + 1))

from kivy.app import App
from kivy.uix.screenmanager import ScreenManager
from kivy.clock import Clock
from kivy.core.window import Window
from Screens.welcome_screen import WelcomeScreen
from Screens.home_screen import HomeScreen
from Screens.game_details_screen import GameDetailsScreen
from Screens.admin_menu_screen import AdminMenuScreen
from Screens.analytics_screen import AnalyticsScreen
from Screens.settings_screen import SettingsScreen
from tap_feedback import install_tap_feedback

Config.set('input', 'mouse', 'mouse,disable_multitouch')

class CartersLakeApp(App):

    title = "Carters Lake Game Hub"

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

        # Visitors start at the new welcome page.
        screen_manager.current = "welcome"

        self.tap_feedback = install_tap_feedback(screen_manager)
        self.bind(on_stop=lambda *args: self.tap_feedback.dispose())
        return screen_manager


if __name__ == "__main__":
    CartersLakeApp().run()
