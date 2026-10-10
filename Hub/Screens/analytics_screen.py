# ============================================================
# ADMIN ANALYTICS SCREEN
# Displays and manages visitor engagement data for Rangers.
# ============================================================

from datetime import datetime

from kivy.graphics import Color, Rectangle
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner
from kivy.uix.popup import Popup

from analytics import (
    load_sessions,
    delete_session,
    clear_all_sessions
)


class AnalyticsScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.all_sessions = []
        self.filtered_sessions = []

        main_layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=12
        )

        # Top navigation.
        top_bar = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=50,
            spacing=10
        )

        back_button = Button(
            text="< Back",
            size_hint=(None, None),
            size=(150, 50),
            font_size=20
        )

        back_button.bind(
            on_release=self.go_back
        )

        refresh_button = Button(
            text="Refresh",
            size_hint=(None, None),
            size=(150, 50),
            font_size=20
        )

        refresh_button.bind(
            on_release=self.refresh_analytics
        )

        top_bar.add_widget(back_button)
        top_bar.add_widget(Label())
        top_bar.add_widget(refresh_button)

        main_layout.add_widget(top_bar)

        title = Label(
            text="Ranger Analytics",
            font_size=32,
            size_hint_y=None,
            height=55
        )

        main_layout.add_widget(title)

        # Summary cards show the most important information first.
        summary_layout = GridLayout(
            cols=3,
            spacing=15,
            size_hint_y=None,
            height=115
        )

        self.total_sessions_label = self.create_summary_card(
            "TOTAL SESSIONS",
            "0"
        )

        self.most_played_label = self.create_summary_card(
            "MOST PLAYED GAME",
            "No Data"
        )

        self.average_time_label = self.create_summary_card(
            "AVG. SESSION TIME",
            "0 sec"
        )

        summary_layout.add_widget(
            self.total_sessions_label
        )

        summary_layout.add_widget(
            self.most_played_label
        )

        summary_layout.add_widget(
            self.average_time_label
        )

        main_layout.add_widget(summary_layout)

        # Filters update the dashboard as soon as a choice is made.
        filter_layout = BoxLayout(
            orientation="horizontal",
            spacing=10,
            size_hint_y=None,
            height=55
        )

        self.game_filter = Spinner(
            text="All Games",
            values=("All Games",),
            font_size=16
        )

        self.start_date_filter = Spinner(
            text="Any Start Date",
            values=("Any Start Date",),
            font_size=16
        )

        self.end_date_filter = Spinner(
            text="Any End Date",
            values=("Any End Date",),
            font_size=16
        )

        self.duration_filter = Spinner(
            text="All Durations",
            values=(
                "All Durations",
                "Under 1 Minute",
                "1 - 5 Minutes",
                "Over 5 Minutes"
            ),
            font_size=16
        )

        clear_filter_button = Button(
            text="Clear Filters",
            font_size=16
        )

        clear_filter_button.bind(
            on_release=self.clear_filters
        )

        # Changing any filter immediately updates the dashboard.
        self.game_filter.bind(
            text=self.apply_filters
        )

        self.start_date_filter.bind(
            text=self.apply_filters
        )

        self.end_date_filter.bind(
            text=self.apply_filters
        )

        self.duration_filter.bind(
            text=self.apply_filters
        )

        filter_layout.add_widget(
            self.game_filter
        )

        filter_layout.add_widget(
            self.start_date_filter
        )

        filter_layout.add_widget(
            self.end_date_filter
        )

        filter_layout.add_widget(
            self.duration_filter
        )

        filter_layout.add_widget(
            clear_filter_button
        )

        main_layout.add_widget(
            filter_layout
        )

        # The lower dashboard scrolls when many sessions are recorded.
        dashboard_scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True
        )

        self.dashboard_content = BoxLayout(
            orientation="vertical",
            spacing=15,
            size_hint_y=None
        )

        self.dashboard_content.bind(
            minimum_height=self.dashboard_content.setter(
                "height"
            )
        )

        graph_title = Label(
            text="Game Usage",
            font_size=24,
            size_hint_y=None,
            height=45
        )

        self.dashboard_content.add_widget(
            graph_title
        )

        self.graph_layout = BoxLayout(
            orientation="vertical",
            spacing=8,
            size_hint_y=None
        )

        self.graph_layout.bind(
            minimum_height=self.graph_layout.setter(
                "height"
            )
        )

        self.dashboard_content.add_widget(
            self.graph_layout
        )

        session_title = Label(
            text="Individual Play Sessions",
            font_size=24,
            size_hint_y=None,
            height=50
        )

        self.dashboard_content.add_widget(
            session_title
        )

        # Headings for the individual session history.
        session_header = GridLayout(
            cols=5,
            size_hint_y=None,
            height=45,
            spacing=5
        )

        session_header.add_widget(
            Label(text="Date")
        )

        session_header.add_widget(
            Label(text="Game")
        )

        session_header.add_widget(
            Label(text="Start Time")
        )

        session_header.add_widget(
            Label(text="Duration")
        )

        session_header.add_widget(
            Label(text="Action")
        )

        self.dashboard_content.add_widget(
            session_header
        )

        self.session_list = BoxLayout(
            orientation="vertical",
            spacing=5,
            size_hint_y=None
        )

        self.session_list.bind(
            minimum_height=self.session_list.setter(
                "height"
            )
        )

        self.dashboard_content.add_widget(
            self.session_list
        )

        dashboard_scroll.add_widget(
            self.dashboard_content
        )

        main_layout.add_widget(
            dashboard_scroll
        )

        # Clearing everything is separate because it is permanent.
        clear_all_button = Button(
            text="CLEAR ALL SESSION DATA",
            size_hint=(0.5, None),
            height=55,
            pos_hint={"center_x": 0.5},
            font_size=18
        )

        clear_all_button.bind(
            on_release=self.confirm_clear_all
        )

        main_layout.add_widget(
            clear_all_button
        )

        self.add_widget(
            main_layout
        )

    def create_summary_card(self, heading, value):

        card = BoxLayout(
            orientation="vertical",
            padding=8
        )

        with card.canvas.before:
            Color(0.18, 0.18, 0.18, 1)

            background = Rectangle(
                pos=card.pos,
                size=card.size
            )

        def update_background(instance, value):
            background.pos = instance.pos
            background.size = instance.size

        card.bind(
            pos=update_background,
            size=update_background
        )

        heading_label = Label(
            text=heading,
            font_size=16
        )

        value_label = Label(
            text=value,
            font_size=23
        )

        card.add_widget(
            heading_label
        )

        card.add_widget(
            value_label
        )

        card.value_label = value_label

        return card

    def on_enter(self):

        self.load_analytics()

    def load_analytics(self):

        self.all_sessions = load_sessions()

        self.update_filter_options()

        self.filtered_sessions = list(
            self.all_sessions
        )

        self.update_dashboard()

    def update_filter_options(self):

        games = set()
        dates = set()

        for session in self.all_sessions:

            game_name = session.get(
                "Game Name",
                ""
            )

            if game_name:
                games.add(
                    game_name
                )

            session_date = self.get_session_date(
                session
            )

            if session_date != "Unknown Date":
                dates.add(
                    session_date
                )

        self.game_filter.values = (
            "All Games",
            *sorted(games)
        )

        # Sort actual dates correctly instead of sorting the text.
        sorted_dates = sorted(
            dates,
            key=lambda date: datetime.strptime(
                date,
                "%m/%d/%Y"
            )
        )

        self.start_date_filter.values = (
            "Any Start Date",
            *sorted_dates
        )

        self.end_date_filter.values = (
            "Any End Date",
            *sorted_dates
        )

    def apply_filters(self, *args):

        filtered_sessions = []

        for session in self.all_sessions:

            if not self.matches_game_filter(
                session
            ):
                continue

            if not self.matches_date_range(
                session
            ):
                continue

            if not self.matches_duration_filter(
                session
            ):
                continue

            filtered_sessions.append(
                session
            )

        self.filtered_sessions = (
            filtered_sessions
        )

        self.update_dashboard()

    def matches_game_filter(self, session):

        if self.game_filter.text == "All Games":
            return True

        return session.get(
            "Game Name",
            ""
        ) == self.game_filter.text

    def matches_date_range(self, session):

        session_datetime = self.get_session_datetime(
            session
        )

        if session_datetime is None:
            return False

        session_date = session_datetime.date()

        # A start date includes that date and everything after it.
        if self.start_date_filter.text != "Any Start Date":

            start_date = datetime.strptime(
                self.start_date_filter.text,
                "%m/%d/%Y"
            ).date()

            if session_date < start_date:
                return False

        # An end date includes that date and everything before it.
        if self.end_date_filter.text != "Any End Date":

            end_date = datetime.strptime(
                self.end_date_filter.text,
                "%m/%d/%Y"
            ).date()

            if session_date > end_date:
                return False

        return True

    def matches_duration_filter(self, session):

        if self.duration_filter.text == "All Durations":
            return True

        duration = self.get_duration(
            session
        )

        if self.duration_filter.text == "Under 1 Minute":
            return duration < 60

        if self.duration_filter.text == "1 - 5 Minutes":
            return 60 <= duration <= 300

        if self.duration_filter.text == "Over 5 Minutes":
            return duration > 300

        return True

    def clear_filters(self, button):

        self.game_filter.text = "All Games"

        self.start_date_filter.text = (
            "Any Start Date"
        )

        self.end_date_filter.text = (
            "Any End Date"
        )

        self.duration_filter.text = (
            "All Durations"
        )

        self.filtered_sessions = list(
            self.all_sessions
        )

        self.update_dashboard()

    def update_dashboard(self):

        sessions = self.filtered_sessions

        self.update_summary_cards(
            sessions
        )

        self.update_graph(
            sessions
        )

        self.update_session_list(
            sessions
        )

    def update_summary_cards(self, sessions):

        total_sessions = len(
            sessions
        )

        if total_sessions == 0:

            self.total_sessions_label.value_label.text = (
                "0"
            )

            self.most_played_label.value_label.text = (
                "No Data"
            )

            self.average_time_label.value_label.text = (
                "0 sec"
            )

            return

        game_counts = {}
        total_duration = 0

        for session in sessions:

            game_name = session.get(
                "Game Name",
                "Unknown Game"
            )

            game_counts[game_name] = (
                game_counts.get(
                    game_name,
                    0
                ) + 1
            )

            total_duration += self.get_duration(
                session
            )

        most_played_game = max(
            game_counts,
            key=game_counts.get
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
            self.format_duration(
                average_duration
            )
        )

    def update_graph(self, sessions):

        self.graph_layout.clear_widgets()

        game_counts = {}

        for session in sessions:

            game_name = session.get(
                "Game Name",
                "Unknown Game"
            )

            game_counts[game_name] = (
                game_counts.get(
                    game_name,
                    0
                ) + 1
            )

        if not game_counts:

            no_data = Label(
                text="No analytics data available.",
                size_hint_y=None,
                height=45
            )

            self.graph_layout.add_widget(
                no_data
            )

            return

        highest_count = max(
            game_counts.values()
        )

        for game_name, count in sorted(
            game_counts.items()
        ):

            row = BoxLayout(
                orientation="horizontal",
                spacing=10,
                size_hint_y=None,
                height=45
            )

            name_label = Label(
                text=game_name,
                size_hint_x=0.35
            )

            bar_holder = BoxLayout(
                orientation="horizontal",
                size_hint_x=0.5
            )

            # Bar length is based on the most-played game.
            bar = Label(
                text="",
                size_hint_x=(
                    count / highest_count
                )
            )

            with bar.canvas.before:
                Color(
                    0.25,
                    0.65,
                    0.35,
                    1
                )

                bar_rectangle = Rectangle(
                    pos=bar.pos,
                    size=bar.size
                )

            def update_bar(
                instance,
                value,
                rectangle=bar_rectangle
            ):
                rectangle.pos = instance.pos
                rectangle.size = instance.size

            bar.bind(
                pos=update_bar,
                size=update_bar
            )

            empty_space = Label(
                text="",
                size_hint_x=(
                    1 - (
                        count / highest_count
                    )
                )
            )

            bar_holder.add_widget(
                bar
            )

            bar_holder.add_widget(
                empty_space
            )

            count_label = Label(
                text=str(count),
                size_hint_x=0.15
            )

            row.add_widget(
                name_label
            )

            row.add_widget(
                bar_holder
            )

            row.add_widget(
                count_label
            )

            self.graph_layout.add_widget(
                row
            )

    def update_session_list(self, sessions):

        self.session_list.clear_widgets()

        if not sessions:

            no_data = Label(
                text="No sessions match the current filters.",
                size_hint_y=None,
                height=50
            )

            self.session_list.add_widget(
                no_data
            )

            return

        # Newest sessions appear first.
        sessions_to_show = sorted(
            sessions,
            key=lambda session: (
                self.get_session_datetime(session)
                or datetime.min
            ),
            reverse=True
        )

        for session in sessions_to_show:

            row = GridLayout(
                cols=5,
                spacing=5,
                size_hint_y=None,
                height=55
            )

            date_text = self.get_session_date(
                session
            )

            start_text = self.get_session_time(
                session
            )

            duration = self.get_duration(
                session
            )

            row.add_widget(
                Label(
                    text=date_text
                )
            )

            row.add_widget(
                Label(
                    text=session.get(
                        "Game Name",
                        "Unknown Game"
                    )
                )
            )

            row.add_widget(
                Label(
                    text=start_text
                )
            )

            row.add_widget(
                Label(
                    text=self.format_duration(
                        duration
                    )
                )
            )

            delete_button = Button(
                text="Delete",
                font_size=15
            )

            session_id = session.get(
                "Session ID",
                ""
            )

            delete_button.bind(
                on_release=lambda button,
                selected_id=session_id:
                self.confirm_delete_session(
                    selected_id
                )
            )

            row.add_widget(
                delete_button
            )

            self.session_list.add_widget(
                row
            )

    def confirm_delete_session(self, session_id):

        content = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=15
        )

        message = Label(
            text=(
                "Delete this play session?\n\n"
                "This session will be permanently removed."
            )
        )

        buttons = BoxLayout(
            orientation="horizontal",
            spacing=10,
            size_hint_y=None,
            height=50
        )

        cancel_button = Button(
            text="Cancel"
        )

        delete_button = Button(
            text="Delete Session"
        )

        buttons.add_widget(
            cancel_button
        )

        buttons.add_widget(
            delete_button
        )

        content.add_widget(
            message
        )

        content.add_widget(
            buttons
        )

        popup = Popup(
            title="Delete Session",
            content=content,
            size_hint=(0.55, 0.4),
            auto_dismiss=False
        )

        cancel_button.bind(
            on_release=popup.dismiss
        )

        delete_button.bind(
            on_release=lambda button:
            self.delete_selected_session(
                session_id,
                popup
            )
        )

        popup.open()

    def delete_selected_session(
        self,
        session_id,
        popup
    ):

        delete_session(
            session_id
        )

        popup.dismiss()

        self.load_analytics()

    def confirm_clear_all(self, button):

        content = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=15
        )

        message = Label(
            text=(
                "Clear all analytics data?\n\n"
                "This will permanently remove all "
                "recorded play sessions."
            )
        )

        buttons = BoxLayout(
            orientation="horizontal",
            spacing=10,
            size_hint_y=None,
            height=50
        )

        cancel_button = Button(
            text="Cancel"
        )

        clear_button = Button(
            text="Clear All"
        )

        buttons.add_widget(
            cancel_button
        )

        buttons.add_widget(
            clear_button
        )

        content.add_widget(
            message
        )

        content.add_widget(
            buttons
        )

        popup = Popup(
            title="Clear Analytics",
            content=content,
            size_hint=(0.6, 0.4),
            auto_dismiss=False
        )

        cancel_button.bind(
            on_release=popup.dismiss
        )

        clear_button.bind(
            on_release=lambda button:
            self.clear_all_data(
                popup
            )
        )

        popup.open()

    def clear_all_data(self, popup):

        clear_all_sessions()

        popup.dismiss()

        self.load_analytics()

    def get_duration(self, session):

        try:
            return int(
                session.get(
                    "Duration Seconds",
                    0
                )
            )

        except (ValueError, TypeError):
            return 0

    def get_session_datetime(self, session):

        start_time = session.get(
            "Start Time",
            ""
        )

        try:
            return datetime.strptime(
                start_time,
                "%Y-%m-%d %H:%M:%S"
            )

        except ValueError:
            return None

    def get_session_date(self, session):

        session_time = self.get_session_datetime(
            session
        )

        if session_time is None:
            return "Unknown Date"

        return session_time.strftime(
            "%m/%d/%Y"
        )

    def get_session_time(self, session):

        session_time = self.get_session_datetime(
            session
        )

        if session_time is None:
            return "Unknown"

        return session_time.strftime(
            "%I:%M %p"
        )

    def format_duration(self, seconds):

        minutes = seconds // 60
        remaining_seconds = seconds % 60

        if minutes == 0:
            return (
                f"{remaining_seconds} sec"
            )

        return (
            f"{minutes}m "
            f"{remaining_seconds}s"
        )

    def refresh_analytics(self, button):

        self.load_analytics()

    def go_back(self, button):

        self.manager.transition.direction = "right"
        self.manager.current = "admin"