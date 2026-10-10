# ============================================================
# GAME HUB SETTINGS SCREEN
# Gives Rangers access to Game Hub management options.
# ============================================================

from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.button import Button


class SettingsScreen(Screen):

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
            text="Game Hub Settings",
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

        description = Label(
            text=(
                "Manage games and kiosk settings."
            ),
            font_size=20,
            size_hint_y=None,
            height=50
        )

        main_layout.add_widget(
            description
        )

        # Game management section.
        game_section_title = Label(
            text="Game Management",
            font_size=26,
            size_hint_y=None,
            height=55
        )

        main_layout.add_widget(
            game_section_title
        )

        game_management_button = Button(
            text="Manage Games",
            size_hint=(0.6, None),
            height=70,
            pos_hint={"center_x": 0.5},
            font_size=22,
            disabled=True
        )

        main_layout.add_widget(
            game_management_button
        )

        game_management_note = Label(
            text="Game management will be added next.",
            font_size=16,
            size_hint_y=None,
            height=40
        )

        main_layout.add_widget(
            game_management_note
        )

        # Kiosk settings section.
        kiosk_section_title = Label(
            text="Kiosk Controls",
            font_size=26,
            size_hint_y=None,
            height=55
        )

        main_layout.add_widget(
            kiosk_section_title
        )

        kiosk_note = Label(
            text=(
                "Additional kiosk controls will be "
                "available here."
            ),
            font_size=16,
            size_hint_y=None,
            height=40
        )

        main_layout.add_widget(
            kiosk_note
        )

        # Empty space keeps navigation near the bottom.
        main_layout.add_widget(
            Label()
        )

        self.add_widget(
            main_layout
        )

    def go_back(self, button):

        self.manager.transition.direction = "right"
        self.manager.current = "admin"