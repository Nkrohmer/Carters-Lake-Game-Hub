# ============================================================
# CARTERS LAKE GAME HUB
# Starts the Kivy application and manages the main screens.
# ============================================================

# Set windows to borderless to prevent minimizing/closing the hub
from kivy.config import Config
Config.set("graphics", "fullscreen", "auto")

from kivy.app import App
from kivy.uix.screenmanager import ScreenManager

from Screens.welcome_screen import WelcomeScreen
from Screens.home_screen import HomeScreen
from Screens.game_details_screen import GameDetailsScreen
from Screens.admin_menu_screen import AdminMenuScreen
from Screens.analytics_screen import AnalyticsScreen
from Screens.settings_screen import SettingsScreen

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

        return screen_manager


if __name__ == "__main__":
    CartersLakeApp().run()
