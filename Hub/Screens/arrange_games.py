"""Preview launcher order before saving. Supports drag and tap-to-place."""

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView


def merge_order(all_games, visible_games):
    # Hidden/uninstalled games keep their existing slots.
    # Only games appearing on Home change positions.
    replacements = iter(visible_games)

    return [
        next(replacements)
        if game["installed"] and game.get("hidden") is not True
        else game
        for game in all_games
    ]


class ArrangeCard(Button):
    def __init__(self, arranger, game, position, **kwargs):
        super().__init__(**kwargs)

        self.arranger = arranger
        self.game = game
        self.position = position
        self.pending = None
        self.touch = None
        self.dragging = False

        self.text = str(position + 1) + ". " + game["name"]
        self.valign = "bottom"
        self.halign = "center"
        self.padding = (8, 8)
        self.background_normal = ""
        self.background_color = (0.22, 0.27, 0.33, 1)

        self.image = Image(
            source=game.get("thumbnail_path", ""),
            fit_mode="contain",
        )
        self.add_widget(self.image)

        self.bind(
            size=self.layout_image,
            pos=self.layout_image,
            on_release=self.pick,
        )

    def layout_image(self, *args):
        self.text_size = (
            self.width - 16,
            self.height - 16,
        )

        self.image.size = (
            self.width - 20,
            self.height * 0.65,
        )

        self.image.pos = (
            self.x + 10,
            self.y + self.height * 0.35,
        )

    def pick(self, button):
        if not self.dragging:
            self.arranger.pick(self.position)

    def cancel_hold(self):
        if self.pending:
            self.pending.cancel()
            self.pending = None

    def on_touch_down(self, touch):
        if (
            self.collide_point(*touch.pos)
            and self.arranger.drag_card is None
        ):
            self.touch = touch
            self.start = touch.pos

            # Hold briefly to drag. Moving immediately scrolls the list.
            self.pending = Clock.schedule_once(
                self.begin_drag,
                0.4,
            )

        return super().on_touch_down(touch)

    def begin_drag(self, dt):
        self.pending = None

        if self.touch and any(
            reference() is self
            for reference in self.touch.grab_list
        ):
            self.dragging = True
            self.arranger.begin_drag(self, self.touch)

    def on_touch_move(self, touch):
        if touch is self.touch:
            if self.dragging:
                self.arranger.drag_move(touch)
                return True

            distance = (
                abs(touch.x - self.start[0])
                + abs(touch.y - self.start[1])
            )

            if distance > 12:
                self.cancel_hold()

        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch is self.touch:
            self.cancel_hold()

            # Prevent finishing a drag from also counting as a tap.
            result = super().on_touch_up(touch)

            if self.dragging:
                self.arranger.finish_drag(touch)

            self.dragging = False
            self.touch = None
            return result

        return super().on_touch_up(touch)


class ArrangeGamesPopup(Popup):
    def __init__(self, games, on_save, **kwargs):
        super().__init__(
            title="Arrange Home Games",
            size_hint=(0.95, 0.95),
            auto_dismiss=False,
            **kwargs,
        )

        # Rearranging changes this preview, not files on disk.
        self.all_games = list(games)

        self.games = [
            game
            for game in games
            if game["installed"] and game.get("hidden") is not True
        ]

        self.on_save_order = on_save
        self.selected = None
        self.drag_card = None
        self.ghost = None

        layout = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=12,
        )

        self.status = Label(
            text=(
                "Hold and drag a card, or tap a card "
                "then its destination."
            ),
            size_hint_y=None,
            height=65,
        )
        self.status.bind(
            size=lambda label, size: setattr(
                label, "text_size", size
            )
        )
        layout.add_widget(self.status)

        self.scroll = ScrollView(do_scroll_x=False)

        self.grid = GridLayout(
            cols=2,
            spacing=12,
            padding=8,
            size_hint_y=None,
            row_default_height=210,
            row_force_default=True,
        )
        self.grid.bind(
            minimum_height=self.grid.setter("height")
        )

        self.scroll.add_widget(self.grid)
        layout.add_widget(self.scroll)

        excluded = [
            game["name"]
            for game in games
            if game not in self.games
        ]

        note = Label(
            text=(
                "Hidden or uninstalled (positions retained): "
                + (", ".join(excluded) or "None")
            ),
            size_hint_y=None,
            height=65,
        )
        note.bind(
            size=lambda label, size: setattr(
                label, "text_size", size
            )
        )
        layout.add_widget(note)

        buttons = BoxLayout(
            size_hint_y=None,
            height=55,
            spacing=12,
        )

        cancel = Button(text="Cancel")
        cancel.bind(on_release=lambda button: self.dismiss())

        save = Button(
            text="Save Order",
            disabled=len(self.games) < 2,
        )
        save.bind(on_release=self.save_order)

        buttons.add_widget(cancel)
        buttons.add_widget(save)
        layout.add_widget(buttons)

        self.content = layout
        self.bind(on_dismiss=self.cleanup)
        self.redraw()

    def redraw(self):
        self.grid.clear_widgets()
        self.cards = []

        for position, game in enumerate(self.games):
            card = ArrangeCard(
                arranger=self,
                game=game,
                position=position,
            )

            self.cards.append(card)
            self.grid.add_widget(card)

        if not self.games:
            self.grid.add_widget(
                Label(
                    text="No installed games are currently shown."
                )
            )

    def pick(self, position):
        if self.selected is None:
            self.selected = position

            self.cards[position].background_color = (
                0.15, 0.55, 0.8, 1
            )

            self.status.text = (
                "Selected "
                + self.games[position]["name"]
                + ". Tap its new position."
            )

        else:
            self.place(self.selected, position)

    def place(self, source, destination):
        # Insert the game and shift intervening cards.
        game = self.games.pop(source)
        self.games.insert(destination, game)

        self.selected = None
        self.redraw()

        self.status.text = (
            "Preview updated. Save Order applies it; "
            "Cancel discards it."
        )

    def begin_drag(self, card, touch):
        self.selected = None
        self.drag_card = card
        self.scroll.do_scroll_y = False

        # Show a floating copy following the pointer.
        self.ghost = Button(
            text=card.game["name"],
            size_hint=(None, None),
            size=(240, 80),
            opacity=0.8,
            disabled=True,
        )

        Window.add_widget(self.ghost)
        self.drag_move(touch)

    def destination(self, touch):
        # Use window coordinates so scrolling does not offset the drop.
        point = (
            touch.spos[0] * Window.width,
            touch.spos[1] * Window.height,
        )

        if not self.scroll.collide_point(
            *self.scroll.to_widget(*point)
        ):
            return None

        return next(
            (
                card.position
                for card in self.cards
                if card.collide_point(
                    *card.to_widget(*point)
                )
            ),
            None,
        )

    def drag_move(self, touch):
        self.ghost.pos = (
            touch.spos[0] * Window.width - 120,
            touch.spos[1] * Window.height - 40,
        )

        target = self.destination(touch)

        for card in self.cards:
            card.background_color = (
                (0.15, 0.55, 0.8, 1)
                if card.position == target
                else (0.22, 0.27, 0.33, 1)
            )

        self.status.text = (
            "Release over a highlighted card "
            "to place the game there."
        )

    def finish_drag(self, touch):
        source = self.drag_card.position
        target = self.destination(touch)

        self.cleanup()

        if target is not None:
            self.place(source, target)

        else:
            self.redraw()

            self.status.text = (
                "Drop canceled. Hold and drag, or tap "
                "a card then its destination."
            )

    def cleanup(self, *args):
        if self.ghost is not None:
            Window.remove_widget(self.ghost)
            self.ghost = None

        self.drag_card = None
        self.scroll.do_scroll_y = True

        for card in self.cards:
            card.cancel_hold()

    def save_order(self, button):
        if self.drag_card is not None:
            return

        ordered_games = merge_order(
            self.all_games,
            self.games,
        )

        self.on_save_order(ordered_games, self)