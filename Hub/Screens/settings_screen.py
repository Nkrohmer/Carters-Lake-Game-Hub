"""Offline Ranger game management, reached through the existing admin menu."""

from pathlib import Path

from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserListView

from game_loader import load_games
from game_management import update_game, set_hidden, save_order


class SettingsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10,
        )

        bar = BoxLayout(
            size_hint_y=None,
            height=55,
        )

        back = Button(
            text="< Back",
            size_hint_x=None,
            width=150,
        )
        back.bind(on_release=self.go_back)

        bar.add_widget(back)
        bar.add_widget(
            Label(
                text="Ranger Settings",
                font_size=28,
            )
        )
        layout.add_widget(bar)

        layout.add_widget(
            Label(
                text=(
                    "Hide/show, move, or edit games. "
                    "Changes save after confirmation."
                ),
                size_hint_y=None,
                height=45,
            )
        )

        self.status = Label(
            text="",
            size_hint_y=None,
            height=65,
        )
        self.status.bind(
            size=lambda widget, size: setattr(
                widget, "text_size", size
            )
        )
        layout.add_widget(self.status)

        scroll = ScrollView(do_scroll_x=False)

        self.rows = BoxLayout(
            orientation="vertical",
            spacing=10,
            size_hint_y=None,
        )
        self.rows.bind(
            minimum_height=self.rows.setter("height")
        )

        scroll.add_widget(self.rows)
        layout.add_widget(scroll)
        self.add_widget(layout)

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        self.games = load_games(
            include_hidden=True,
            require_executable=False,
        )

        self.rows.clear_widgets()

        if not self.games:
            self.rows.add_widget(
                Label(
                    text="No valid game manifests found in Games.",
                    size_hint_y=None,
                    height=70,
                )
            )

        for index, game in enumerate(self.games):
            row = BoxLayout(
                spacing=8,
                size_hint_y=None,
                height=100,
            )

            state = (
                "Hidden"
                if game.get("hidden") is True
                else "Shown"
            )

            if not game["installed"]:
                state += " / executable missing"

            label = Label(
                text=game["name"] + "\n" + state,
                size_hint_x=2,
            )
            label.bind(
                size=lambda widget, size: setattr(
                    widget, "text_size", size
                )
            )
            row.add_widget(label)

            # Default arguments give each button its own game or index.
            actions = [
                (
                    "Show" if game.get("hidden") is True else "Hide",
                    lambda b, g=game: self.toggle(g),
                ),
                (
                    "Up",
                    lambda b, i=index: self.move(i, -1),
                ),
                (
                    "Down",
                    lambda b, i=index: self.move(i, 1),
                ),
                (
                    "Edit",
                    lambda b, g=game: self.edit(g),
                ),
            ]

            for title, callback in actions:
                button = Button(text=title)

                button.disabled = (
                    (title == "Up" and index == 0)
                    or (
                        title == "Down"
                        and index == len(self.games) - 1
                    )
                )

                button.bind(on_release=callback)
                row.add_widget(button)

            self.rows.add_widget(row)

    def confirm(self, message, action):
        content = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=12,
        )

        label = Label(text=message)
        label.bind(
            size=lambda widget, size: setattr(
                widget, "text_size", size
            )
        )
        content.add_widget(label)

        buttons = BoxLayout(
            size_hint_y=None,
            height=55,
            spacing=10,
        )

        popup = Popup(
            title="Confirm change",
            content=content,
            size_hint=(0.8, 0.5),
            auto_dismiss=False,
        )

        cancel = Button(text="Cancel")
        cancel.bind(on_release=lambda b: popup.dismiss())

        apply = Button(text="Confirm")

        def perform(button):
            popup.dismiss()
            action()

        apply.bind(on_release=perform)

        buttons.add_widget(cancel)
        buttons.add_widget(apply)
        content.add_widget(buttons)

        popup.open()

    def save(self, action, editor=None):
        try:
            action()

        except Exception as error:
            # Keep an editor open so Rangers can correct input and retry.
            message = "Could not save: " + str(error)
            self.status.text = message

            if editor:
                editor["error"].text = message

            self.refresh()
            return

        if editor:
            editor["popup"].dismiss()

        self.status.text = "Saved. Home has been refreshed."

        self.refresh()
        self.manager.get_screen("home").create_game_cards()

    def toggle(self, game):
        hidden = game.get("hidden") is not True

        message = (
            ("Hide " if hidden else "Show ")
            + game["name"]
            + "?"
        )

        self.confirm(
            message,
            lambda: self.save(
                lambda: set_hidden(game["folder"], hidden)
            ),
        )

    def move(self, index, direction):
        games = list(self.games)
        other = index + direction

        if not 0 <= other < len(games):
            return

        games[index], games[other] = games[other], games[index]

        message = (
            "Move "
            + self.games[index]["name"]
            + (" up?" if direction < 0 else " down?")
        )

        self.confirm(
            message,
            lambda: self.save(lambda: save_order(games)),
        )

    def edit(self, game):
        content = BoxLayout(
            orientation="vertical",
            spacing=8,
            padding=12,
        )

        content.add_widget(
            Label(
                text="Game name (1-120 characters)",
                size_hint_y=None,
                height=28,
            )
        )

        name = TextInput(
            text=game["name"],
            multiline=False,
            size_hint_y=None,
            height=45,
        )
        content.add_widget(name)

        content.add_widget(
            Label(
                text="Description (up to 4000 characters)",
                size_hint_y=None,
                height=28,
            )
        )

        description = TextInput(
            text=game.get("description", ""),
            multiline=True,
        )
        content.add_widget(description)

        selected = {
            "thumbnail": "",
            "details_image": "",
        }

        image_fields = (
            ("thumbnail", "Thumbnail"),
            ("details_image", "Details image / GIF"),
        )

        for key, title in image_fields:
            row = BoxLayout(
                size_hint_y=None,
                height=55,
                spacing=8,
            )

            choose = Button(text="Replace " + title)

            current = Label(
                text=str(game.get(key) or "Uses thumbnail"),
                shorten=True,
                shorten_from="left",
            )

            choose.bind(
                on_release=lambda b, k=key, label=current:
                self.choose_image(
                    selected,
                    k,
                    label,
                    game["folder"],
                )
            )

            clear = Button(
                text="Keep current",
                size_hint_x=0.5,
            )

            def keep(button, k=key, label=current):
                selected[k] = ""
                label.text = str(game.get(k) or "Uses thumbnail")

            clear.bind(on_release=keep)

            row.add_widget(choose)
            row.add_widget(current)
            row.add_widget(clear)

            content.add_widget(row)

        content.add_widget(
            Label(
                text=(
                    "Replacement copies get new filenames. "
                    "Original images are retained."
                ),
                size_hint_y=None,
                height=30,
            )
        )

        error = Label(
            text="",
            size_hint_y=None,
            height=70,
        )
        error.bind(
            size=lambda widget, size: setattr(
                widget, "text_size", size
            )
        )
        content.add_widget(error)

        buttons = BoxLayout(
            size_hint_y=None,
            height=55,
            spacing=10,
        )

        popup = Popup(
            title="Edit " + game["name"],
            content=content,
            size_hint=(0.95, 0.95),
            auto_dismiss=False,
        )

        editor = {
            "popup": popup,
            "error": error,
        }

        cancel = Button(text="Cancel")
        cancel.bind(on_release=lambda b: popup.dismiss())

        save = Button(text="Save changes")

        def request_save(button):
            # Capture the confirmed values before writing any files.
            values = (
                name.text,
                description.text,
                selected["thumbnail"],
                selected["details_image"],
            )

            self.confirm(
                "Save text and selected artwork for "
                + game["name"]
                + "?",
                lambda: self.save(
                    lambda: update_game(game["folder"], *values),
                    editor,
                ),
            )

        save.bind(on_release=request_save)

        buttons.add_widget(cancel)
        buttons.add_widget(save)
        content.add_widget(buttons)

        popup.open()

    def choose_image(self, selected, key, label, folder):
        content = BoxLayout(
            orientation="vertical",
            spacing=8,
            padding=10,
        )

        # This browses local files; nothing is uploaded.
        chooser = FileChooserListView(
            path=folder,
            multiselect=False,
            dirselect=False,
        )
        content.add_widget(chooser)

        feedback = Label(
            text=(
                "Choose a PNG, JPG, JPEG, GIF, or BMP "
                "(maximum 50 MB)."
            ),
            size_hint_y=None,
            height=45,
        )
        content.add_widget(feedback)

        buttons = BoxLayout(
            size_hint_y=None,
            height=55,
            spacing=10,
        )

        popup = Popup(
            title="Choose replacement image",
            content=content,
            size_hint=(0.95, 0.9),
            auto_dismiss=False,
        )

        cancel = Button(text="Cancel")
        cancel.bind(on_release=lambda b: popup.dismiss())

        choose = Button(text="Use selected file")

        def accept(button):
            if (
                not chooser.selection
                or not Path(chooser.selection[0]).is_file()
            ):
                feedback.text = "Select a file first."
                return

            selected[key] = chooser.selection[0]
            label.text = Path(selected[key]).name
            popup.dismiss()

        choose.bind(on_release=accept)

        buttons.add_widget(cancel)
        buttons.add_widget(choose)
        content.add_widget(buttons)

        popup.open()

    def go_back(self, button):
        self.manager.transition.direction = "right"
        self.manager.current = "admin"