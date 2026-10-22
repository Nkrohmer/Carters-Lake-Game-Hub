"""Directory settings, library health, and Ranger password changes."""

from pathlib import Path
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from library_health import inspect_library, format_report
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
            title="Directory, Library Health, and Password",
            size_hint=(0.95, 0.95),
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

        for title, action in (
            ("Browse", self.browse),
            ("Apply Directory", self.apply_directory),
            ("Reset to Default", self.reset_directory),
        ):
            button = Button(text=title)
            button.bind(on_release=action)
            buttons.add_widget(button)

        content.add_widget(buttons)

        self.status = wrapped_label("")
        content.add_widget(self.status)

        self.refresh_button = Button(
            text="Refresh Games / Check Library",
            size_hint_y=None,
            height=55,
        )
        self.refresh_button.bind(
            on_release=self.refresh_library
        )
        content.add_widget(self.refresh_button)

        health_scroll = ScrollView(do_scroll_x=False)

        self.health = Label(
            text="",
            size_hint_y=None,
            halign="left",
            valign="top",
        )

        # Wrap the report and grow its height so it can be scrolled.
        self.health.bind(
            width=lambda label, width: setattr(
                label, "text_size", (width, None)
            ),
            texture_size=lambda label, size: setattr(
                label, "height", max(40, size[1] + 20)
            ),
        )

        health_scroll.add_widget(self.health)
        content.add_widget(health_scroll)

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

        self.bind(
            on_dismiss=lambda *args:
            Clock.unschedule(self.perform_refresh)
        )

        # Run a health check whenever this popup opens.
        self.refresh_library()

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
        """Open the native Windows folder picker above the launcher."""
        root = None
        previous_disabled = button.disabled
        button.disabled = True
        try:
            # Imported on demand so missing Tk support does not break startup.
            import tkinter as tk
            from tkinter import filedialog

            start = Path(self.path_input.text.strip()).expanduser()
            if not start.is_dir():
                start = DEFAULT_GAMES_DIR
            if not start.is_dir():
                start = DEFAULT_GAMES_DIR.parent
            if not start.is_dir():
                start = Path.home()

            # A hidden topmost owner keeps the native dialog above fullscreen Kivy.
            # Run on the UI thread: Tk dialogs must not be opened by a worker.
            root = tk.Tk()
            root.withdraw()
            root.attributes('-topmost', True)
            root.update_idletasks()
            selected = filedialog.askdirectory(
                parent=root,
                title='Select the games directory',
                initialdir=str(start),
                mustexist=True,
            )
            if selected:
                selected_path = Path(selected)
                if not selected_path.is_dir():
                    raise ValueError('The selected directory is no longer available.')
                self.path_input.text = str(selected_path)
                self.status.text = 'Folder selected. Choose Apply Directory to confirm the change.'
            # Cancel leaves the existing path and saved preference unchanged.
        except ImportError:
            self.status.text = ('Native folder selection requires Python Tcl/Tk support. '
                                'Enable Tcl/Tk in your Python installation, or type the folder path above.')
        except Exception as error:
            self.status.text = 'Could not open the folder picker: ' + str(error)
        finally:
            if root is not None:
                try:
                    root.destroy()
                except Exception:
                    pass
            button.disabled = previous_disabled
            try:
                Window.raise_window()
            except Exception:
                pass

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
        self.owner.status.text = "Games directory updated."

        # Changing the directory also refreshes the library report and Home.
        self.refresh_library()

    def refresh_library(self, button=None):
        self.refresh_button.disabled = True
        self.status.text = "Scanning the saved games directory..."

        # Let Kivy display the status before starting the scan.
        Clock.unschedule(self.perform_refresh)
        Clock.schedule_once(self.perform_refresh, 0)

    def perform_refresh(self, dt):
        try:
            report = inspect_library()
            self.health.text = format_report(report)

            # Rescan Ranger game rows and rebuild Home cards.
            # Newly copied games now appear without restarting.
            self.owner.refresh()
            self.owner.manager.get_screen(
                "home"
            ).create_game_cards()

            if report["error"]:
                self.status.text = (
                    "Library unavailable. See the report below."
                )
                return

            count = len(report["entries"])

            issues = sum(
                bool(entry["issues"])
                for entry in report["entries"]
            )

            self.directory.text = (
                "Current games directory:\n"
                + report["directory"]
            )

            self.status.text = (
                f"Refreshed: {count} game folders; "
                f"{report['ready']} shown on Home; "
                f"{issues} folders with issues."
            )

            self.owner.status.text = self.status.text

        except Exception:
            self.status.text = (
                "Refresh failed. Check folder permissions "
                "and retry after copying finishes."
            )

        finally:
            self.refresh_button.disabled = False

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
                password=False,
                multiline=False,
                size_hint_y=None,
                height=50,
            )

            fields.append(field)
            content.add_widget(field)

        content.add_widget(
            wrapped_label(
                "Use 4-64 characters supported "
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