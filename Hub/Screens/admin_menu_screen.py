# ============================================================
# ADMIN MENU SCREEN
# Gives Rangers access to analytics and Game Hub settings.
# ============================================================

from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.app import App


class AdminMenuScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main_layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10
        )

        # Top bar for back button and title
        top_bar = FloatLayout(
            size_hint_y=None,
            height=55,
        )

        # Page title.
        title = Label(
            text="Ranger / Admin Panel",
            font_size=32,
            pos_hint={"center_x": 0.5, "center_y": 0.5}
        )

        top_bar.add_widget(title)

        back_button = Button(
                    text="< Back",
                    size_hint=(None, None),
                    size=(150, 50),
                    font_size=20,
                    pos_hint={"left": 0, "center_y": 0.5}
                )
        
        back_button.bind(
            on_release=self.go_back
        )

        top_bar.add_widget(back_button)
        main_layout.add_widget(top_bar)

        # Large buttons make the menu easier to use on the kiosk.
        options_layout = BoxLayout(
            orientation="horizontal",
            spacing=30,
            padding=30
        )

        analytics_button = Button(
            text=(
                "ANALYTICS\n\n"
                "View visitor engagement\n"
                "and game usage"
            ),
            font_size=22
        )

        analytics_button.bind(
            on_release=self.open_analytics
        )

        settings_button = Button(
            text=(
                "GAME HUB SETTINGS\n\n"
                "Manage games and\n"
                "kiosk settings"
            ),
            font_size=22
        )

        settings_button.bind(
            on_release=self.open_settings
        )

        options_layout.add_widget(
            analytics_button
        )

        options_layout.add_widget(
            settings_button
        )

        main_layout.add_widget(
            options_layout
        )

        exit_button = Button(
            text="Close Launcher",
            size_hint=(None, None),
            size=(150, 50),
            font_size=20,
            pos_hint={"center_x": 0.5, "center_y": 0.5}
        )
                
        exit_button.bind(
            on_release=lambda button: App.get_running_app().stop()
        )
        
        main_layout.add_widget(exit_button)
        
        self.add_widget(
            main_layout
        )

    def open_analytics(self, button):
        
        self.manager.transition.direction = "left"
        self.manager.current = "analytics"

    def open_settings(self, button):

        self.manager.transition.direction = "left"
        self.manager.current = "settings"

    def go_back(self, button):

        self.manager.transition.direction = "right"
        self.manager.current = "home"