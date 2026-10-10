# ============================================================
# ADMIN MENU SCREEN
# Gives Rangers access to analytics and Game Hub settings.
# ============================================================

from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button


class AdminMenuScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main_layout = BoxLayout(
            orientation="vertical",
            padding=40,
            spacing=25
        )

        # Page title.
        title = Label(
            text="Ranger / Admin",
            font_size=36,
            size_hint_y=None,
            height=70
        )

        subtitle = Label(
            text="Choose an administrative option",
            font_size=20,
            size_hint_y=None,
            height=45
        )

        main_layout.add_widget(title)
        main_layout.add_widget(subtitle)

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

        # Returns the Ranger to the visitor Game Library.
        back_button = Button(
            text="< Back to Game Library",
            size_hint=(0.4, None),
            height=55,
            pos_hint={"center_x": 0.5},
            font_size=18
        )

        back_button.bind(
            on_release=self.go_back
        )

        main_layout.add_widget(
            back_button
        )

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