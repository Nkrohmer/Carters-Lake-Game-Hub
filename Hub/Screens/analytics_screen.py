"""Nature and water theme for the offline Ranger analytics dashboard."""

from datetime import datetime
from pathlib import Path
from threading import Thread
import weakref

from native_file_dialogs import choose_directory

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from analytics import load_sessions, delete_session, clear_all_sessions, category_counts, player_session_label


INK = (0.10, 0.22, 0.26, 1)
MUTED = (0.27, 0.36, 0.38, 1)
WATER = (0.06, 0.26, 0.34, 1)
TEAL = (0.08, 0.51, 0.57, 1)
FOREST = (0.17, 0.38, 0.29, 1)
PAPER = (0.72, 0.78, 0.76, 1)
SURFACE = (0.82, 0.86, 0.83, 1)
WHITE = (0.94, 0.96, 0.95, 1)
PALE = (0.68, 0.78, 0.74, 1)
DANGER = (0.60, 0.22, 0.19, 1)

LOGO_PATH = (
    Path(__file__).resolve().parent.parent
    / "assets"
    / "usace_logo.png"
)


def engagement_overview(sessions):
    """Summarize play sessions without treating them as unique visitors."""
    games = {}
    dates = {}
    unknown_dates = 0
    invalid_durations = 0

    for session in sessions:
        name = str(session.get("Game Name") or "Unknown Game")

        try:
            duration = int(session.get("Duration Seconds", 0))
            if duration < 0:
                raise ValueError("Negative duration")
        except (ValueError, TypeError, OverflowError):
            duration = 0
            invalid_durations += 1

        game = games.setdefault(
            name,
            {
                "name": name,
                "count": 0,
                "seconds": 0,
                "longest": 0,
            },
        )

        game["count"] += 1
        game["seconds"] += duration
        game["longest"] = max(game["longest"], duration)

        try:
            day = datetime.strptime(
                str(session.get("Start Time", "")),
                "%Y-%m-%d %H:%M:%S",
            ).date()
            dates[day] = dates.get(day, 0) + 1
        except ValueError:
            unknown_dates += 1

    ranked = sorted(
        games.values(),
        key=lambda game: (
            -game["count"],
            game["name"].casefold(),
            game["name"],
        ),
    )

    return {
        "count": len(sessions),
        "seconds": sum(game["seconds"] for game in ranked),
        "games": ranked,
        "dates": dates,
        "unknown_dates": unknown_dates,
        "invalid_durations": invalid_durations,
    }


def background(widget, color, radius=14):
    """Keep the background aligned while its widget moves or resizes."""
    with widget.canvas.before:
        Color(*color)
        rectangle = RoundedRectangle(
            pos=widget.pos,
            size=widget.size,
            radius=[dp(radius)],
        )

    def update(instance, value):
        rectangle.pos = instance.pos
        rectangle.size = instance.size

    widget.bind(pos=update, size=update)


def text_label(text="", font_size=16, color=INK, **kwargs):
    label = Label(
        text=text,
        font_size=dp(font_size),
        color=color,
        halign="left",
        valign="middle",
        **kwargs,
    )
    label.bind(
        size=lambda item, size: setattr(item, "text_size", size)
    )
    return label


def paint_button(button):
    """Pressed feedback takes priority over hover feedback."""
    normal = button._feedback_normal

    if button.disabled:
        target = normal
    elif button.state == "down":
        target = button._feedback_pressed
    elif button._feedback_hovered:
        target = button._feedback_hover
    else:
        target = normal

    if getattr(button, "_feedback_target", None) == target:
        return

    button._feedback_target = target
    Animation.cancel_all(button, "background_color")

    Animation(
        background_color=target,
        duration=0.06 if button.state == "down" else 0.12,
        t="out_quad",
    ).start(button)


class ButtonHover:
    """One hover listener shared by dashboard and popup buttons."""

    def __init__(self):
        self.previous = None
        Window.bind(mouse_pos=self.update)
        Clock.schedule_interval(self.update, 0.1)

    def hit_widget(self, widget, point):
        if getattr(widget, "opacity", 1) <= 0:
            return None

        if isinstance(widget, Screen):
            manager = widget.manager
            if manager and manager.current_screen is not widget:
                return None

        # collide_point uses the parent's coordinates.
        parent = widget.parent
        parent_point = (
            parent.to_widget(*point)
            if parent is not None
            else point
        )

        if not widget.collide_point(*parent_point):
            return None

        # The first child is drawn on top.
        for child in widget.children:
            hit = self.hit_widget(child, point)
            if hit is not None:
                return hit

        return widget

    def update(self, *args):
        hit = None

        for child in Window.children:
            hit = self.hit_widget(child, Window.mouse_pos)
            if hit is not None:
                break

        button = None
        node = hit

        while node is not None and node is not Window:
            if getattr(node, "disabled", False):
                button = None
                break

            if button is None and hasattr(node, "_feedback_normal"):
                button = node

            node = node.parent

        previous = self.previous() if self.previous else None

        if previous is button:
            return

        if previous is not None:
            previous._feedback_hovered = False
            paint_button(previous)

        if button is not None:
            button._feedback_hovered = True
            paint_button(button)

        self.previous = (
            weakref.ref(button)
            if button is not None
            else None
        )


_hover_manager = None


def press_feedback(button, normal_color):
    """Lighten on hover and darken while pressed."""
    global _hover_manager

    normal = tuple(normal_color)
    button._feedback_normal = normal
    button._feedback_pressed = tuple(
        channel * 0.72 for channel in normal[:3]
    ) + (normal[3],)
    button._feedback_hover = tuple(
        channel + (1 - channel) * 0.16
        for channel in normal[:3]
    ) + (normal[3],)

    button._feedback_hovered = False
    button.background_normal = ""
    button.background_down = ""

    button.bind(
        state=lambda instance, state: paint_button(instance),
        disabled=lambda instance, value: paint_button(instance),
    )

    if _hover_manager is None:
        _hover_manager = ButtonHover()

    paint_button(button)
    return button


class RoundedActionButton(Button):
    """Rounded buttons used throughout the Ranger screens."""

    def __init__(self, **kwargs):
        kwargs.setdefault("background_color", FOREST)
        kwargs.setdefault("color", WHITE)
        kwargs.setdefault("font_size", dp(15))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")

        super().__init__(**kwargs)

        self.canvas.clear()

        with self.canvas:
            self._fill_color = Color(*self.background_color)
            self._rounded_fill = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(12)],
            )
            self._text_color = Color(*self.color)
            self._text_rectangle = Rectangle(
                texture=self.texture,
                size=self.texture_size,
            )

        self.bind(
            pos=self._draw_button,
            size=self._draw_button,
            background_color=self._draw_button,
            color=self._draw_button,
            disabled=self._draw_button,
            texture=self._draw_button,
            texture_size=self._draw_button,
        )

        press_feedback(self, self.background_color)
        self._draw_button()

    def _draw_button(self, *args):
        self.text_size = (
            max(0, self.width - dp(18)),
            None,
        )

        shade = tuple(self.background_color)
        self._fill_color.rgba = shade[:3] + (
            shade[3] * (0.45 if self.disabled else 1),
        )

        self._rounded_fill.pos = self.pos
        self._rounded_fill.size = self.size
        self._rounded_fill.radius = [
            min(dp(12), self.height / 2)
        ]

        self._text_color.rgba = tuple(self.color[:3]) + (
            self.color[3] * (0.55 if self.disabled else 1),
        )

        self._text_rectangle.texture = self.texture
        self._text_rectangle.size = self.texture_size
        self._text_rectangle.pos = (
            self.center_x - self.texture_size[0] / 2,
            self.center_y - self.texture_size[1] / 2,
        )


def action_button(text, callback, color=FOREST, **kwargs):
    button = RoundedActionButton(
        text=text,
        font_size=dp(15),
        color=WHITE,
        background_normal="",
        background_down="",
        background_color=color,
        **kwargs,
    )
    button.bind(on_release=callback)
    return button


class RoundedSpinner(Spinner, RoundedActionButton):
    """Normal Spinner behavior with the rounded button style."""

    pass


class FilterOption(SpinnerOption, RoundedActionButton):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_color", WATER)
        super().__init__(**kwargs)
        self.color = WHITE
        self.height = dp(48)
        self.font_size = dp(15)


class UsageBar(Widget):
    def __init__(self, fraction, **kwargs):
        super().__init__(**kwargs)
        self.fraction = fraction

        with self.canvas:
            Color(*PALE)
            self.track = RoundedRectangle(radius=[dp(6)])
            Color(*TEAL)
            self.fill = RoundedRectangle(radius=[dp(6)])

        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *args):
        position = (self.x, self.center_y - dp(7))
        self.track.pos = position
        self.track.size = (self.width, dp(14))
        self.fill.pos = position
        self.fill.size = (
            self.width * self.fraction,
            dp(14),
        )


class AnalyticsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.all_sessions = []
        self.filtered_sessions = []
        self.loading = False

        background(self, PAPER, 0)

        root = BoxLayout(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(16),
        )

        header = BoxLayout(
            padding=dp(16),
            spacing=dp(14),
            size_hint_y=None,
            height=dp(100),
        )
        background(header, WATER)

        header.add_widget(
            action_button(
                "< Back",
                self.go_back,
                color=FOREST,
                size_hint_x=None,
                width=dp(90),
            )
        )

        titles = BoxLayout(orientation="vertical")
        titles.add_widget(
            text_label(
                "CARTERS LAKE / RANGER DASHBOARD",
                12,
                PALE,
            )
        )
        titles.add_widget(
            text_label(
                "Visitor Engagement",
                28,
                WHITE,
                bold=True,
            )
        )
        header.add_widget(titles)

        logo = BoxLayout(
            size_hint_x=None,
            width=dp(130),
            padding=dp(6),
        )
        background(logo, WHITE, 8)

        if LOGO_PATH.is_file():
            logo.add_widget(
                Image(
                    source=str(LOGO_PATH),
                    fit_mode="contain",
                )
            )
        else:
            logo.add_widget(
                text_label("USACE\nLogo placement", 13, WATER)
            )

        header.add_widget(logo)
        root.add_widget(header)

        scroll = ScrollView(do_scroll_x=False)
        body = BoxLayout(
            orientation="vertical",
            spacing=dp(16),
            size_hint_y=None,
        )
        body.bind(minimum_height=body.setter("height"))
        scroll.add_widget(body)
        root.add_widget(scroll)

        overview = BoxLayout(
            size_hint_y=None,
            height=dp(48),
            spacing=dp(12),
        )
        overview.add_widget(
            text_label("Analytics overview", 22, bold=True)
        )
        overview.add_widget(
            action_button(
                "Refresh",
                self.refresh_analytics,
                size_hint_x=None,
                width=dp(110),
            )
        )
        overview.add_widget(
            action_button(
                "Detailed Overview",
                self.detailed_overview,
                color=WATER,
                size_hint_x=None,
                width=dp(180),
            )
        )
        overview.add_widget(
            action_button(
                "PDF Report",
                self.report_form,
                color=TEAL,
                size_hint_x=None,
                width=dp(130),
            )
        )
        body.add_widget(overview)

        self.summary = GridLayout(
            cols=3,
            spacing=dp(12),
            size_hint_y=None,
            height=dp(120),
        )

        self.total_sessions_label = self.create_summary_card(
            "TOTAL SESSIONS", "0"
        )
        self.most_played_label = self.create_summary_card(
            "MOST PLAYED GAME", "No Data"
        )
        self.average_time_label = self.create_summary_card(
            "AVG. SESSION TIME", "0 sec"
        )

        for card in (
            self.total_sessions_label,
            self.most_played_label,
            self.average_time_label,
        ):
            self.summary.add_widget(card)

        body.add_widget(self.summary)
        self.category_summary = text_label('', 18, WATER, size_hint_y=None, height=dp(42))
        body.add_widget(self.category_summary)

        filter_panel = self.panel(body, "Explore your data")
        self.filter_grid = GridLayout(
            cols=4,
            spacing=dp(10),
            size_hint_y=None,
            height=dp(76),
        )

        definitions = [
            ("Game", "All Games", ("All Games",)),
            (
                "From date",
                "Any Start Date",
                ("Any Start Date",),
            ),
            (
                "To date",
                "Any End Date",
                ("Any End Date",),
            ),
            (
                "Session length",
                "All Durations",
                (
                    "All Durations",
                    "Under 1 Minute",
                    "1 - 5 Minutes",
                    "Over 5 Minutes",
                ),
            ),
        ]

        filters = []

        for title, default, values in definitions:
            column = BoxLayout(
                orientation="vertical",
                spacing=dp(5),
            )
            column.add_widget(
                text_label(
                    title,
                    13,
                    MUTED,
                    size_hint_y=None,
                    height=dp(22),
                )
            )

            spinner = RoundedSpinner(
                text=default,
                values=values,
                option_cls=FilterOption,
                background_normal="",
                background_color=WATER,
                color=WHITE,
                font_size=dp(14),
            )
            spinner.bind(text=self.apply_filters)
            filters.append(spinner)
            column.add_widget(spinner)
            self.filter_grid.add_widget(column)

        (
            self.game_filter,
            self.start_date_filter,
            self.end_date_filter,
            self.duration_filter,
        ) = filters

        filter_panel.add_widget(self.filter_grid)
        filter_panel.add_widget(
            action_button(
                "Clear Filters",
                self.clear_filters,
                color=TEAL,
                size_hint_y=None,
                height=dp(44),
            )
        )

        self.result_label = text_label(
            "",
            13,
            MUTED,
            size_hint_y=None,
            height=dp(36),
        )
        filter_panel.add_widget(self.result_label)

        # Equal-height panels scroll independently.
        self.data_panels = GridLayout(
            cols=2,
            spacing=dp(14),
            size_hint_y=None,
        )
        body.add_widget(self.data_panels)

        usage = self.panel(
            self.data_panels,
            "Game usage",
            stretch=True,
        )
        usage.add_widget(
            text_label(
                "Sessions per game within the selected filters",
                13,
                MUTED,
                size_hint_y=None,
                height=dp(32),
            )
        )

        self.graph_layout = self.auto_column()
        graph_scroll = ScrollView(do_scroll_x=False)
        graph_scroll.add_widget(self.graph_layout)
        usage.add_widget(graph_scroll)

        history = self.panel(
            self.data_panels,
            "Play session history",
            stretch=True,
        )
        history.add_widget(
            text_label(
                "Newest sessions first",
                13,
                MUTED,
                size_hint_y=None,
                height=dp(28),
            )
        )

        headings = BoxLayout(
            spacing=dp(8),
            size_hint_y=None,
            height=dp(38),
        )

        for title, width in [
            ("Date", 0.13),
            ("Game", 0.25),
            ("Player / Category", 0.22),
            ("Start", 0.12),
            ("Duration", 0.13),
            ("Action", 0.15),
        ]:
            headings.add_widget(
                text_label(
                    title,
                    13,
                    MUTED,
                    bold=True,
                    size_hint_x=width,
                )
            )

        history.add_widget(headings)

        self.session_list = self.auto_column()
        session_scroll = ScrollView(do_scroll_x=False)
        session_scroll.add_widget(self.session_list)
        history.add_widget(session_scroll)

        footer = BoxLayout(
            size_hint_y=None,
            height=dp(48),
            spacing=dp(12),
        )
        footer.add_widget(
            text_label(
                "Local analytics / Carters Lake Game Hub",
                12,
                MUTED,
            )
        )
        footer.add_widget(
            action_button(
                "Clear all session data",
                self.confirm_clear_all,
                color=DANGER,
                size_hint_x=None,
                width=dp(200),
            )
        )

        body.add_widget(footer)
        self.add_widget(root)

        self.bind(width=self.resize_layout)
        self.resize_layout()

    def auto_column(self):
        column = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            size_hint_y=None,
        )
        column.bind(minimum_height=column.setter("height"))
        return column

    def panel(self, parent, heading, stretch=False):
        if stretch:
            panel = BoxLayout(
                orientation="vertical",
                spacing=dp(8),
            )
        else:
            panel = self.auto_column()

        panel.padding = dp(18)
        background(panel, SURFACE)
        panel.add_widget(
            text_label(
                heading,
                20,
                bold=True,
                size_hint_y=None,
                height=dp(34),
            )
        )
        parent.add_widget(panel)
        return panel

    def resize_layout(self, *args):
        narrow = self.width < dp(1100)
        self.data_panels.cols = 1 if narrow else 2

        panel_height = max(
            dp(420),
            min(dp(620), self.width * 0.38),
        )
        self.data_panels.height = (
            panel_height * 2 + dp(14)
            if narrow
            else panel_height
        )

        self.summary.cols = 1 if narrow else 3
        self.summary.height = dp(330 if narrow else 120)
        self.filter_grid.cols = 2 if narrow else 4
        self.filter_grid.height = dp(162 if narrow else 76)

    def create_summary_card(self, heading, value):
        card = BoxLayout(
            orientation="vertical",
            padding=dp(18),
            spacing=dp(5),
        )
        background(card, SURFACE)
        card.add_widget(
            text_label(
                heading,
                12,
                MUTED,
                size_hint_y=None,
                height=dp(24),
            )
        )

        card.value_label = text_label(
            value,
            23,
            FOREST,
            bold=True,
            shorten=True,
            shorten_from="right",
        )
        card.add_widget(card.value_label)
        return card

    def load_analytics(self):
        self.loading = True

        try:
            self.all_sessions = load_sessions()
            self.update_filter_options()

            for control in (
                self.game_filter,
                self.start_date_filter,
                self.end_date_filter,
            ):
                if control.text not in control.values:
                    control.text = control.values[0]
        finally:
            self.loading = False

        self.apply_filters()

    def update_graph(self, sessions):
        self.graph_layout.clear_widgets()
        counts = {}

        for session in sessions:
            name = session.get("Game Name", "Unknown Game")
            counts[name] = counts.get(name, 0) + 1

        if not counts:
            self.graph_layout.add_widget(
                text_label(
                    "No sessions to display. Try changing the filters.",
                    15,
                    MUTED,
                    size_hint_y=None,
                    height=dp(52),
                )
            )
            return

        highest = max(counts.values())

        for name, count in sorted(counts.items()):
            row = BoxLayout(
                spacing=dp(12),
                size_hint_y=None,
                height=dp(48),
            )
            row.add_widget(
                text_label(
                    name,
                    15,
                    size_hint_x=0.38,
                    shorten=True,
                    shorten_from="right",
                )
            )
            row.add_widget(
                UsageBar(count / highest, size_hint_x=0.5)
            )
            row.add_widget(
                text_label(
                    str(count),
                    15,
                    TEAL,
                    bold=True,
                    size_hint_x=0.12,
                )
            )
            self.graph_layout.add_widget(row)

    def update_session_list(self, sessions):
        self.session_list.clear_widgets()

        if not sessions:
            self.session_list.add_widget(
                text_label(
                    "No sessions match these filters.",
                    15,
                    MUTED,
                    size_hint_y=None,
                    height=dp(60),
                )
            )

        ordered = sorted(
            sessions,
            key=lambda session: (
                self.get_session_datetime(session)
                or datetime.min
            ),
            reverse=True,
        )

        for index, session in enumerate(ordered):
            row = BoxLayout(
                spacing=dp(8),
                padding=(dp(6), 0),
                size_hint_y=None,
                height=dp(56),
            )

            if index % 2 == 0:
                background(row, PAPER, 6)

            values = [
                (self.get_session_date(session), .13),
                (session.get('Game Name', 'Unknown Game'), .25),
                (player_session_label(session), .22),
                (self.get_session_time(session), .12),
                (self.format_duration(self.get_duration(session)), .13),
            ]

            for value, width in values:
                row.add_widget(
                    text_label(
                        value,
                        14,
                        size_hint_x=width,
                        shorten=True,
                        shorten_from="right",
                    )
                )

            session_id = session.get("Session ID", "")
            button = action_button(
                "Delete",
                lambda b, selected_id=session_id: (
                    self.confirm_delete_session(selected_id)
                ),
                color=DANGER,
                size_hint_x=0.15,
            )
            button.disabled = not session_id
            row.add_widget(button)
            self.session_list.add_widget(row)

        self.result_label.text = (
            f"{len(sessions)} of "
            f"{len(self.all_sessions)} recorded sessions shown"
        )

        if (
            self.start_date_filter.text != "Any Start Date"
            and self.end_date_filter.text != "Any End Date"
            and datetime.strptime(
                self.start_date_filter.text,
                "%m/%d/%Y",
            )
            > datetime.strptime(
                self.end_date_filter.text,
                "%m/%d/%Y",
            )
        ):
            self.result_label.text = (
                "Choose a start date on or before the end date."
            )

    def confirm_action(self, title, message, action):
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(18),
            padding=dp(18),
        )
        background(content, PAPER)
        content.add_widget(text_label(message, 17))

        buttons = BoxLayout(
            size_hint_y=None,
            height=dp(50),
            spacing=dp(12),
        )
        popup = Popup(
            title=title,
            content=content,
            size_hint=(0.85, 0.5),
            auto_dismiss=False,
        )

        buttons.add_widget(
            action_button(
                "Cancel",
                lambda button: popup.dismiss(),
            )
        )
        buttons.add_widget(
            action_button(
                "Delete permanently",
                lambda button: action(popup),
                color=DANGER,
            )
        )
        content.add_widget(buttons)
        popup.open()

    def confirm_delete_session(self, session_id):
        self.confirm_action(
            "Delete session",
            "Permanently delete this play session? "
            "This cannot be undone.",
            lambda popup: self.delete_selected_session(
                session_id,
                popup,
            ),
        )

    def confirm_clear_all(self, button):
        self.confirm_action(
            "Clear analytics",
            "Permanently delete ALL recorded sessions, "
            "including sessions outside the current filters? "
            "This cannot be undone.",
            self.clear_all_data,
        )

    def on_enter(self):
        self.load_analytics()

    def update_filter_options(self):
        games = set()
        dates = set()

        for session in self.all_sessions:
            game_name = session.get("Game Name", "")
            if game_name:
                games.add(game_name)

            session_date = self.get_session_date(session)
            if session_date != "Unknown Date":
                dates.add(session_date)

        self.game_filter.values = (
            "All Games",
            *sorted(games),
        )

        sorted_dates = sorted(
            dates,
            key=lambda date: datetime.strptime(
                date,
                "%m/%d/%Y",
            ),
        )

        self.start_date_filter.values = (
            "Any Start Date",
            *sorted_dates,
        )
        self.end_date_filter.values = (
            "Any End Date",
            *sorted_dates,
        )

    def apply_filters(self, *args):
        if self.loading:
            return

        filtered_sessions = []

        for session in self.all_sessions:
            if not self.matches_game_filter(session):
                continue
            if not self.matches_date_range(session):
                continue
            if not self.matches_duration_filter(session):
                continue

            filtered_sessions.append(session)

        self.filtered_sessions = filtered_sessions
        self.update_dashboard()

    def matches_game_filter(self, session):
        if self.game_filter.text == "All Games":
            return True

        return (
            session.get("Game Name", "")
            == self.game_filter.text
        )

    def matches_date_range(self, session):
        session_datetime = self.get_session_datetime(session)

        if session_datetime is None:
            return False

        session_date = session_datetime.date()

        if self.start_date_filter.text != "Any Start Date":
            start_date = datetime.strptime(
                self.start_date_filter.text,
                "%m/%d/%Y",
            ).date()

            if session_date < start_date:
                return False

        if self.end_date_filter.text != "Any End Date":
            end_date = datetime.strptime(
                self.end_date_filter.text,
                "%m/%d/%Y",
            ).date()

            if session_date > end_date:
                return False

        return True

    def matches_duration_filter(self, session):
        if self.duration_filter.text == "All Durations":
            return True

        duration = self.get_duration(session)

        if self.duration_filter.text == "Under 1 Minute":
            return duration < 60

        if self.duration_filter.text == "1 - 5 Minutes":
            return 60 <= duration <= 300

        if self.duration_filter.text == "Over 5 Minutes":
            return duration > 300

        return True

    def clear_filters(self, button):
        self.game_filter.text = "All Games"
        self.start_date_filter.text = "Any Start Date"
        self.end_date_filter.text = "Any End Date"
        self.duration_filter.text = "All Durations"

        self.filtered_sessions = list(self.all_sessions)
        self.update_dashboard()

    def update_dashboard(self):
        sessions = self.filtered_sessions
        self.update_summary_cards(sessions)
        self.update_graph(sessions)
        self.update_session_list(sessions)

    def update_summary_cards(self, sessions):
        counts = category_counts(sessions)
        self.category_summary.text = (f"Player categories / Child: {counts['child']} / Adult: {counts['adult']} / Not recorded: {counts['unknown']}")
        total_sessions = len(sessions)

        if total_sessions == 0:
            self.total_sessions_label.value_label.text = "0"
            self.most_played_label.value_label.text = "No Data"
            self.average_time_label.value_label.text = "0 sec"
            return

        game_counts = {}
        total_duration = 0

        for session in sessions:
            game_name = session.get(
                "Game Name",
                "Unknown Game",
            )
            game_counts[game_name] = (
                game_counts.get(game_name, 0) + 1
            )
            total_duration += self.get_duration(session)

        most_played_game = max(
            game_counts,
            key=game_counts.get,
        )
        average_duration = int(
            total_duration / total_sessions
        )

        self.total_sessions_label.value_label.text = str(
            total_sessions
        )
        self.most_played_label.value_label.text = (
            most_played_game
        )
        self.average_time_label.value_label.text = (
            self.format_duration(average_duration)
        )

    def delete_selected_session(self, session_id, popup):
        delete_session(session_id)
        popup.dismiss()
        self.load_analytics()

    def clear_all_data(self, popup):
        clear_all_sessions()
        popup.dismiss()
        self.load_analytics()

    def get_duration(self, session):
        try:
            return int(session.get("Duration Seconds", 0))
        except (ValueError, TypeError):
            return 0

    def get_session_datetime(self, session):
        start_time = session.get("Start Time", "")

        try:
            return datetime.strptime(
                start_time,
                "%Y-%m-%d %H:%M:%S",
            )
        except (ValueError, TypeError):
            return None

    def get_session_date(self, session):
        session_time = self.get_session_datetime(session)

        if session_time is None:
            return "Unknown Date"

        return session_time.strftime("%m/%d/%Y")

    def get_session_time(self, session):
        session_time = self.get_session_datetime(session)

        if session_time is None:
            return "Unknown"

        return session_time.strftime("%I:%M %p")

    def format_duration(self, seconds):
        minutes = seconds // 60
        remaining_seconds = seconds % 60

        if minutes == 0:
            return f"{remaining_seconds} sec"

        return f"{minutes}m {remaining_seconds}s"

    def refresh_analytics(self, button):
        self.load_analytics()

    def go_back(self, button):
        self.manager.transition.direction = "right"
        self.manager.current = "admin"

    def detailed_overview(self, button):
        # This view does not generate a PDF or temporary file.
        data = engagement_overview(
            self.filtered_sessions
        )

        content = BoxLayout(
            orientation="vertical",
            padding=dp(16),
            spacing=dp(12),
        )
        background(content, PAPER)

        scroll = ScrollView(do_scroll_x=False)
        body = self.auto_column()
        scroll.add_widget(body)
        content.add_widget(scroll)

        def paragraph(text, color=INK, size=17):
            label = Label(
                text=text,
                color=color,
                font_size=dp(size),
                halign="left",
                valign="top",
                size_hint_y=None,
            )
            label.bind(
                width=lambda widget, width: setattr(
                    widget,
                    "text_size",
                    (width, None),
                ),
                texture_size=lambda widget, texture: setattr(
                    widget,
                    "height",
                    texture[1] + dp(16),
                ),
            )
            return label

        body.add_widget(
            paragraph(
                "Visitor Engagement / Detailed Overview",
                WATER,
                25,
            )
        )

        filters = " | ".join(
            widget.text
            for widget in (
                self.game_filter,
                self.start_date_filter,
                self.end_date_filter,
                self.duration_filter,
            )
        )

        body.add_widget(
            paragraph(
                "Selected filters: " + filters,
                MUTED,
                15,
            )
        )

        counts = category_counts(self.filtered_sessions)
        body.add_widget(paragraph(f"Player categories: {counts['child']} Child / {counts['adult']} Adult / {counts['unknown']} Not recorded", WATER, 18))
        count = data["count"]
        summary = self.panel(body, "At a glance")
        total = self.format_duration(data["seconds"])
        average = self.format_duration(
            data["seconds"] // count if count else 0
        )

        summary.add_widget(
            paragraph(
                f"{count} recorded play sessions across "
                f"{len(data['games'])} games.\n"
                f"Total play time: {total} | "
                f"Average session: {average}"
            )
        )

        if data["games"]:
            top_count = data["games"][0]["count"]
            leaders = [
                game["name"]
                for game in data["games"]
                if game["count"] == top_count
            ]

            heading = (
                "Most played: "
                if len(leaders) == 1
                else "Tied for most played: "
            )

            summary.add_widget(
                paragraph(
                    heading
                    + ", ".join(leaders)
                    + f" ({top_count} sessions each).",
                    FOREST,
                )
            )
        else:
            summary.add_widget(
                paragraph(
                    "No sessions match these filters. "
                    "Close this overview and adjust the filters."
                )
            )

        activity = self.panel(
            body,
            "Activity and timing",
        )

        if data["dates"]:
            days = sorted(data["dates"])
            busiest_count = max(data["dates"].values())
            busiest = [
                day.strftime("%b %d, %Y")
                for day in days
                if data["dates"][day] == busiest_count
            ]

            activity.add_widget(
                paragraph(
                    "Recorded dates: "
                    + days[0].strftime("%b %d, %Y")
                    + " to "
                    + days[-1].strftime("%b %d, %Y")
                    + f"\n{len(days)} days with recorded sessions.\n"
                    + "Busiest recorded day(s): "
                    + ", ".join(busiest)
                    + f" ({busiest_count} sessions each)."
                )
            )
        else:
            activity.add_widget(
                paragraph(
                    "No valid session dates are available "
                    "for this selection."
                )
            )

        longest = max(
            (
                game["longest"]
                for game in data["games"]
            ),
            default=0,
        )
        activity.add_widget(
            paragraph(
                "Longest recorded session: "
                + self.format_duration(longest)
            )
        )

        comparisons = self.panel(
            body,
            "Games compared",
        )
        comparisons.add_widget(
            paragraph(
                "Ranked by session count. Bars show each "
                "game's share of the selected sessions.",
                MUTED,
                15,
            )
        )

        for game in data["games"]:
            share = game["count"] / count

            card = self.auto_column()
            card.padding = dp(12)
            background(card, PAPER)

            card.add_widget(
                paragraph(game["name"], WATER, 20)
            )
            card.add_widget(
                UsageBar(
                    share,
                    size_hint_y=None,
                    height=dp(22),
                )
            )
            card.add_widget(
                paragraph(
                    f"{game['count']} sessions / "
                    f"{share:.0%} of selected sessions\n"
                    "Total: "
                    + self.format_duration(game["seconds"])
                    + " / Average: "
                    + self.format_duration(
                        game["seconds"] // game["count"]
                    )
                    + " / Longest: "
                    + self.format_duration(game["longest"]),
                    size=16,
                )
            )
            comparisons.add_widget(card)

        note = (
            "Counts represent play sessions, not unique visitors. "
            "Only games with matching recorded sessions appear. "
            "This overview reflects the filters at the time "
            "it was opened."
        )

        if data["unknown_dates"]:
            note += (
                f" {data['unknown_dates']} sessions have unknown "
                "dates and are excluded from date-based insights."
            )

        if data["invalid_durations"]:
            note += (
                f" {data['invalid_durations']} invalid durations "
                "are counted as zero."
            )

        body.add_widget(paragraph(note, MUTED, 14))

        popup = Popup(
            title="Detailed Visitor Engagement",
            content=content,
            size_hint=(0.94, 0.92),
            auto_dismiss=False,
            background="",
            background_color=WATER,
            title_color=WHITE,
            separator_color=TEAL,
        )
        content.add_widget(
            action_button(
                "Close Overview",
                lambda b: popup.dismiss(),
                size_hint_y=None,
                height=dp(58),
            )
        )
        popup.open()

    def report_form(self, button):
        from io import BytesIO
        from kivy.core.image import Image as CoreImage

        # Preview and saved PDF use the same session snapshot.
        sessions = [
            dict(session)
            for session in self.filtered_sessions
        ]
        filters = {
            "game": self.game_filter.text,
            "start": self.start_date_filter.text,
            "end": self.end_date_filter.text,
            "duration": self.duration_filter.text,
        }
        state = {
            "pdf": None,
            "closed": False,
            "saving": False,
        }

        content = BoxLayout(
            orientation="vertical",
            spacing=dp(10),
            padding=dp(14),
        )
        background(content, SURFACE)

        preview_area = BoxLayout(padding=dp(6))
        preview = Image(fit_mode="contain")
        preview_area.add_widget(preview)
        content.add_widget(preview_area)

        content.add_widget(
            text_label(
                "Save PDF to this folder:",
                14,
                size_hint_y=None,
                height=dp(24),
            )
        )

        folder = TextInput(
            text=str(
                Path(__file__).resolve().parent.parent
                / "reports"
            ),
            multiline=False,
            size_hint_y=None,
            height=dp(44),
        )
        content.add_widget(folder)

        status = text_label(
            "Building preview...",
            14,
            size_hint_y=None,
            height=dp(76),
        )
        content.add_widget(status)

        buttons = BoxLayout(
            size_hint_y=None,
            height=dp(50),
            spacing=dp(10),
        )

        popup = Popup(
            title="Preview and save PDF report",
            content=content,
            size_hint=(0.96, 0.96),
            auto_dismiss=False,
        )
        close = action_button(
            "Close",
            lambda b: popup.dismiss(),
        )

        def discard(*args):
            state["closed"] = True
            state["pdf"] = None
            preview.texture = None

        popup.bind(on_dismiss=discard)

        def browse(b):
            b.disabled = True

            try:
                selected = choose_directory(
                    folder.text.strip(),
                    "Choose report save location",
                )
                if selected:
                    folder.text = selected
            except Exception as error:
                status.text = (
                    "Could not choose save location: "
                    + str(error)
                )
            finally:
                b.disabled = False

        browse_button = action_button(
            "Save Location",
            browse,
        )

        def busy(value):
            browse_button.disabled = value
            close.disabled = value
            folder.disabled = value
            save.disabled = (
                value or state["pdf"] is None
            )

        def build(b=None):
            busy(True)
            state["pdf"] = None
            preview.texture = None
            status.text = "Building the PDF preview..."

            def finished(pdf_bytes, png_bytes, error):
                if state["closed"]:
                    return

                try:
                    if error:
                        raise RuntimeError(error)

                    if not png_bytes:
                        raise ValueError(
                            "The PDF renderer returned "
                            "no preview image."
                        )

                    rendered = CoreImage(
                        BytesIO(png_bytes),
                        ext="png",
                        nocache=True,
                    )

                    if rendered.texture is None:
                        raise ValueError(
                            "Kivy could not create a preview "
                            "texture from the rendered PDF."
                        )

                    preview.texture = rendered.texture
                    state["pdf"] = pdf_bytes
                    status.text = (
                        "Preview ready. Nothing has been saved yet. "
                        "Choose Save PDF to keep this exact report."
                    )

                except Exception as problem:
                    state["pdf"] = None
                    status.text = (
                        "Could not show preview: "
                        + str(problem)
                    )

                    error_content = BoxLayout(
                        orientation="vertical",
                        padding=dp(18),
                        spacing=dp(14),
                    )
                    background(error_content, SURFACE)

                    error_content.add_widget(
                        text_label(
                            "The PDF preview could not be displayed."
                            "\n\n"
                            + str(problem)
                            + "\n\nClose the report and reopen it "
                            "after correcting the issue.",
                            16,
                        )
                    )

                    error_popup = Popup(
                        title="Report preview unavailable",
                        content=error_content,
                        size_hint=(0.85, 0.6),
                        auto_dismiss=False,
                    )
                    error_content.add_widget(
                        action_button(
                            "OK",
                            lambda b: error_popup.dismiss(),
                            size_hint_y=None,
                            height=dp(48),
                        )
                    )
                    error_popup.open()

                finally:
                    busy(False)

            def work():
                pdf_bytes = None
                png_bytes = None
                error = None

                try:
                    from analytics_report import (
                        build_report_pdf,
                        render_report_preview,
                    )

                    pdf_bytes = build_report_pdf(
                        sessions,
                        filters,
                        LOGO_PATH,
                    )
                    png_bytes = render_report_preview(
                        pdf_bytes
                    )

                except Exception as problem:
                    error = str(problem)

                Clock.schedule_once(
                    lambda dt,
                    pdf=pdf_bytes,
                    png=png_bytes,
                    message=error: finished(
                        pdf,
                        png,
                        message,
                    ),
                    0,
                )

            Thread(
                target=work,
                daemon=True,
            ).start()

        def save_pdf(b):
            # Ignore duplicate clicks while a save is pending.
            if (
                state["pdf"] is None
                or state["saving"]
                or state["closed"]
            ):
                return

            state["saving"] = True
            destination = folder.text.strip()
            pdf_bytes = state["pdf"]

            busy(True)
            save.text = "Saving..."
            status.text = "Saving the previewed PDF..."

            def finished(path, error):
                if state["closed"]:
                    return

                if error:
                    state["saving"] = False
                    save.text = "Save PDF"
                    status.text = (
                        "Could not save PDF: " + error
                    )
                    busy(False)
                    return

                popup.dismiss(animation=False)

                notice_content = BoxLayout(
                    orientation="vertical",
                    padding=dp(20),
                    spacing=dp(16),
                )
                background(notice_content, SURFACE)

                notice_content.add_widget(
                    text_label(
                        "Report saved successfully",
                        23,
                        FOREST,
                        bold=True,
                        size_hint_y=None,
                        height=dp(48),
                    )
                )
                notice_content.add_widget(
                    text_label(
                        "Your PDF has been saved here:\n\n"
                        + str(path),
                        16,
                    )
                )

                notice = Popup(
                    title="Report saved",
                    content=notice_content,
                    size_hint=(0.85, 0.5),
                    auto_dismiss=False,
                )
                notice_content.add_widget(
                    action_button(
                        "Done",
                        lambda button: notice.dismiss(),
                        size_hint_y=None,
                        height=dp(50),
                    )
                )
                notice.open()

            def work():
                path = None
                error = None

                try:
                    from analytics_report import save_report_pdf

                    path = save_report_pdf(
                        pdf_bytes,
                        destination,
                    )
                except Exception as problem:
                    error = str(problem)

                Clock.schedule_once(
                    lambda dt,
                    result=path,
                    message=error: finished(
                        result,
                        message,
                    ),
                    0,
                )

            Thread(
                target=work,
                daemon=True,
            ).start()

        save = action_button(
            "Save PDF",
            save_pdf,
            color=TEAL,
        )
        save.disabled = True

        for item in (browse_button, close, save):
            buttons.add_widget(item)

        content.add_widget(buttons)
        popup.open()
        build()