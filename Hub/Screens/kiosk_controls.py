"""Directory selection and password forms for Ranger Settings."""

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput

from hub_config import (
    DEFAULT_GAMES_DIR,
    get_games_directory,
    set_games_directory,
    change_password,
)


def wrapped_label(text, height=65):
    label = Label(
        text=text,
        size_hint_y=None,
        height=height,
    )
    label.bind(
        size=lambda widget, size: setattr(
            widget, "text_size", size
        )
    )
    return label


class KioskControlsPopup(Popup):
    def __init__(self, owner, **kwargs):
        super().__init__(
            title="Directory and Password",
            size_hint=(0.95, 0.8),
            auto_dismiss=False,
            **kwargs,
        )

        self.owner = owner

        content = BoxLayout(
            orientation="vertical",
            spacing=12,
            padding=12,
        )

        self.directory = wrapped_label("")
        content.add_widget(self.directory)

        content.add_widget(
            wrapped_label(
                "Select an existing games folder. "
                "This does not move or delete games."
            )
        )

        self.path_input = TextInput(
            multiline=False,
            size_hint_y=None,
            height=50,
        )
        content.add_widget(self.path_input)

        buttons = BoxLayout(
            size_hint_y=None,
            height=55,
            spacing=10,
        )

        actions = (
            ("Browse", self.browse),
            ("Apply Directory", self.apply_directory),
            ("Reset to Default", self.reset_directory),
        )

        for title, action in actions:
            button = Button(text=title)
            button.bind(on_release=action)
            buttons.add_widget(button)

        content.add_widget(buttons)

        self.status = wrapped_label("")
        content.add_widget(self.status)

        password = Button(
            text="Change Ranger Password",
            size_hint_y=None,
            height=60,
        )
        password.bind(on_release=self.password_form)
        content.add_widget(password)

        close = Button(
            text="Close",
            size_hint_y=None,
            height=55,
        )
        close.bind(on_release=lambda button: self.dismiss())
        content.add_widget(close)

        self.content = content
        self.refresh_directory()

    def refresh_directory(self):
        try:
            path = get_games_directory()

            self.directory.text = (
                "Current games directory:\n" + str(path)
            )
            self.path_input.text = str(path)

        except (OSError, ValueError):
            self.directory.text = (
                "Saved directory settings could not be read."
            )
            self.path_input.text = str(DEFAULT_GAMES_DIR)
            self.status.text = (
                "Use Reset to Default to repair the setting."
            )

    def browse(self, button):
        content = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=10,
        )

        chooser = FileChooserListView(
            path=str(DEFAULT_GAMES_DIR.parent),
            dirselect=True,
            multiselect=False,
        )
        content.add_widget(chooser)

        content.add_widget(
            wrapped_label(
                "Open the desired folder, "
                "then choose Use Open Folder."
            )
        )

        buttons = BoxLayout(
            size_hint_y=None,
            height=55,
            spacing=10,
        )

        popup = Popup(
            title="Choose games folder",
            content=content,
            size_hint=(0.95, 0.9),
            auto_dismiss=False,
        )

        cancel = Button(text="Cancel")
        cancel.bind(on_release=lambda b: popup.dismiss())

        use = Button(text="Use Open Folder")

        def select(b):
            self.path_input.text = chooser.path
            popup.dismiss()

        use.bind(on_release=select)

        buttons.add_widget(cancel)
        buttons.add_widget(use)
        content.add_widget(buttons)

        popup.open()

    def apply_directory(self, button):
        chosen = self.path_input.text.strip()

        self.owner.confirm(
            "Switch the launcher to this folder?\n" + chosen,
            lambda: self.save_directory(chosen),
        )

    def reset_directory(self, button):
        self.owner.confirm(
            "Reset the launcher to the default folder?\n"
            + str(DEFAULT_GAMES_DIR),
            lambda: self.save_directory(None),
        )

    def save_directory(self, value):
        try:
            set_games_directory(value)

        except (OSError, ValueError) as error:
            self.status.text = (
                "Could not save directory: " + str(error)
            )
            return

        self.refresh_directory()
        self.owner.refresh()

        self.owner.manager.get_screen(
            "home"
        ).create_game_cards()

        self.status.text = (
            "Directory saved. Home refreshed. Games without "
            "installed executables will not appear."
        )
        self.owner.status.text = "Games directory updated."

    def password_form(self, button):
        content = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=12,
        )

        fields = []

        for title in (
            "Current password",
            "New password",
            "Confirm new password",
        ):
            content.add_widget(wrapped_label(title, 30))

            field = TextInput(
                password=True,
                multiline=False,
                size_hint_y=None,
                height=50,
            )

            fields.append(field)
            content.add_widget(field)

        content.add_widget(
            wrapped_label(
                "Use 8-64 characters supported "
                "by the Home login keyboard."
            )
        )

        status = wrapped_label("")
        content.add_widget(status)

        buttons = BoxLayout(
            size_hint_y=None,
            height=55,
            spacing=10,
        )

        popup = Popup(
            title="Change Ranger Password",
            content=content,
            size_hint=(0.95, 0.95),
            auto_dismiss=False,
        )

        def clear(*args):
            # Clear entered passwords when the form closes.
            for field in fields:
                field.text = ""

        popup.bind(on_dismiss=clear)

        cancel = Button(text="Cancel")
        cancel.bind(on_release=lambda b: popup.dismiss())

        save = Button(text="Change Password")

        def submit(b):
            def apply():
                try:
                    change_password(
                        *(field.text for field in fields)
                    )

                except (OSError, ValueError) as error:
                    status.text = str(error)
                    fields[0].text = ""
                    return

                self.owner.manager.get_screen(
                    "home"
                ).save_lockout_state(0, 0)

                popup.dismiss()

                self.status.text = (
                    "Password changed. Use the new password "
                    "next time you log in."
                )

            self.owner.confirm(
                "Change the Ranger password now?",
                apply,
            )

        save.bind(on_release=submit)

        buttons.add_widget(cancel)
        buttons.add_widget(save)
        content.add_widget(buttons)

        popup.open()