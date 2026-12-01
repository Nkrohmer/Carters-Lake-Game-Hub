"""Ranger landing dashboard with analytics preview and quick game controls."""
from collections import Counter
from pathlib import Path
from kivy.app import App
from kivy.metrics import dp
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.image import Image
from kivy.uix.widget import Widget
from SECTIONS.analytics.analytics import load_sessions
from SECTIONS.library.game_loader import load_games
from SECTIONS.library.game_management import set_hidden
from SECTIONS.library.library_health import inspect_library, entry_severity, WARNING_COLOR
from core.hub_config import get_games_directory
from core.ui_common import (
    INK, MUTED, WATER, TEAL, FOREST, PAPER, SURFACE, WHITE, PALE,
    DANGER, LOGO_PATH, background, text_label, action_button,
    press_feedback, FilterOption, UsageBar, RANGER_BUTTON_HEIGHT,
)


def quick_health_status(game, entries, scan_error):
    """Keep file health separate from whether a Ranger hid the game."""
    if scan_error:
        return 'Check unavailable', False
    entry = entries.get(Path(game['folder']).name)
    if entry is None:
        return 'Not checked', False
    if not game['installed']:
        return 'Missing build', False
    if entry['issues']:
        return 'Needs attention', False
    return 'Healthy', True


def analytics_snapshot(sessions):
    counts = Counter(str(session.get('Game Name') or 'Unknown Game') for session in sessions)
    seconds = 0
    for session in sessions:
        try:
            seconds += max(0, int(session.get('Duration Seconds', 0)))
        except (ValueError, TypeError, OverflowError):
            pass
    average = seconds // len(sessions) if sessions else 0
    return counts, average


class AdminMenuScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.quick_games = {}
        self.games_open = True
        background(self, PAPER, 0)
        root = BoxLayout(orientation='vertical', padding=dp(12), spacing=dp(10))
        header = BoxLayout(padding=dp(12), spacing=dp(14), size_hint_y=None, height=dp(80))
        background(header, WATER)
        header.add_widget(action_button('< Home', self.go_back, size_hint_x=None, width=dp(100)))
        titles = BoxLayout(orientation='vertical')
        titles.add_widget(text_label('CARTERS LAKE / RANGER ACCESS', 12, PALE))
        self.header_title = text_label('Ranger Control Center', 28, WHITE, bold=True)
        titles.add_widget(self.header_title)
        header.add_widget(titles)
        logo = BoxLayout(size_hint_x=None, width=dp(130), padding=dp(6))
        background(logo, WHITE, 8)
        if LOGO_PATH.is_file():
            logo.add_widget(Image(source=str(LOGO_PATH), fit_mode='contain'))
        else:
            logo.add_widget(text_label('USACE\nLogo placement', 13, WATER))
        header.add_widget(logo)
        root.add_widget(header)

        # A fixed page frame; only the Current Games list scrolls.
        body = BoxLayout(orientation='vertical', spacing=dp(8))
        welcome = BoxLayout(spacing=dp(12), size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT))
        welcome.add_widget(text_label('Welcome, Ranger', 26, bold=True))
        welcome.add_widget(action_button('Refresh Overview', self.refresh_overview,
                                         size_hint_x=None, width=dp(175)))
        body.add_widget(welcome)
        self.overview_status = text_label('An overview of your library and visitor engagement.', 14, MUTED,
                                          size_hint_y=None, height=dp(28))
        body.add_widget(self.overview_status)
        self.options = GridLayout(cols=2, spacing=dp(14))

        analytics_panel = self.panel('01 / VISITOR INSIGHTS', 'Analytics', TEAL)
        analytics_panel.add_widget(text_label('All recorded sessions - a quick look before exploring the full dashboard.',
                                               15, MUTED, size_hint_y=None, height=dp(44)))
        metrics = GridLayout(cols=2, spacing=dp(12), size_hint_y=None, height=dp(90))
        self.session_value = self.metric(metrics, 'TOTAL SESSIONS')
        self.average_value = self.metric(metrics, 'AVG. SESSION')
        analytics_panel.add_widget(metrics)
        self.popular = text_label('Most played: No data yet', 17, FOREST, bold=True,
                                   size_hint_y=None, height=dp(40), shorten=True, shorten_from='right')
        analytics_panel.add_widget(self.popular)
        analytics_panel.add_widget(text_label('TOP GAMES / SESSION COUNT', 12, MUTED,
                                               size_hint_y=None, height=dp(24)))
        self.mini_chart = BoxLayout(orientation='vertical', spacing=dp(8), size_hint_y=None)
        self.mini_chart.bind(minimum_height=self.mini_chart.setter('height'))
        analytics_panel.add_widget(self.mini_chart)
        analytics_panel.add_widget(Widget())  # spacer keeps chart anchored to top
        analytics_panel.add_widget(action_button('Open Full Analytics  >', self.open_analytics, color=TEAL,
                                                 size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT)))
        self.options.add_widget(analytics_panel)

        settings_panel = self.panel('02 / LAUNCHER MANAGEMENT', 'Game Hub Settings', FOREST)
        self.library_summary = text_label('Reading library...', 16, size_hint_y=None, height=dp(42))
        settings_panel.add_widget(self.library_summary)
        self.directory_label = text_label('', 14, MUTED, size_hint_y=None, height=dp(38))
        settings_panel.add_widget(self.directory_label)
        self.games_toggle = action_button('Current Games  v', self.toggle_game_list,
                                           color=WATER, size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT))
        settings_panel.add_widget(self.games_toggle)
        self.games_list = BoxLayout(orientation='vertical', spacing=dp(6), size_hint_y=None)
        self.games_list.bind(minimum_height=self.games_list.setter('height'))
        self.games_scroll = ScrollView(do_scroll_x=False)
        self.games_scroll.add_widget(self.games_list)
        settings_panel.add_widget(self.games_scroll)
        self.quick_status = text_label('Red: cannot load/start. Yellow: needs attention. Open Full Settings for help.',
                                       13, MUTED, size_hint_y=None, height=dp(32))
        settings_panel.add_widget(self.quick_status)
        self.games_spacer = Widget(size_hint_y=None, height=0)
        settings_panel.add_widget(self.games_spacer)
        settings_panel.add_widget(action_button('Open Full Settings  >', self.open_settings,
                                                size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT)))
        self.options.add_widget(settings_panel)
        body.add_widget(self.options)

        footer = BoxLayout(size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT), spacing=dp(12))
        footer.add_widget(text_label('Carters Lake Game Hub / U.S. Army Corps of Engineers', 12, MUTED))
        footer.add_widget(action_button('Close Launcher', self.close_launcher, color=DANGER,
                                        size_hint_x=None, width=dp(165)))
        body.add_widget(footer)
        root.add_widget(body)
        self.add_widget(root)
        self.bind(width=self.resize_layout, height=self.resize_layout)
        self.resize_layout()

    def panel(self, eyebrow, title, accent):
        # Panels hold independent controls, so the background is not a button.
        panel = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(8))
        background(panel, SURFACE)
        panel.add_widget(text_label(eyebrow, 12, accent, bold=True, size_hint_y=None, height=dp(18)))
        panel.add_widget(text_label(title, 26, bold=True, size_hint_y=None, height=dp(32)))
        return panel

    def metric(self, parent, title):
        box = BoxLayout(orientation='vertical', padding=dp(12), spacing=dp(5))
        background(box, PAPER, 8)
        box.add_widget(text_label(title, 12, MUTED))
        value = text_label('0', 27, FOREST, bold=True)
        box.add_widget(value)
        parent.add_widget(box)
        return value

    def resize_layout(self, *args):
        # On kiosk displays both panels fit beside each other in the fixed frame.
        portrait = self.width < dp(850) and self.height >= dp(1100)
        self.options.cols = 1 if portrait else 2
        self.header_title.font_size = dp(22 if self.width < dp(950) else 28)

    def on_pre_enter(self, *args):
        self.refresh_overview()

    def refresh_overview(self, button=None):
        try:
            sessions = load_sessions()
            counts, average = analytics_snapshot(sessions)
            self.session_value.text = str(len(sessions))
            self.average_value.text = f'{average // 60}m {average % 60:02d}s'
            ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0].casefold()))
            self.popular.text = 'Most played: ' + (ranked[0][0] if ranked else 'No data yet')
            self.mini_chart.clear_widgets()
            for name, count in ranked[:3]:
                row = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(44))
                row.add_widget(text_label(name, 14, size_hint_x=.5, shorten=True, shorten_from='right'))
                row.add_widget(UsageBar(count / ranked[0][1], size_hint_x=.35))
                row.add_widget(text_label(str(count), 15, TEAL, size_hint_x=.15, bold=True))
                self.mini_chart.add_widget(row)
            if not ranked:
                self.mini_chart.add_widget(text_label('No sessions recorded yet. Play a game to start collecting analytics.', 15, MUTED,
                                                       size_hint_y=None, height=dp(44)))
            self.overview_status.text = 'Overview refreshed. Analytics totals cover all recorded sessions.'
        except Exception:
            self.overview_status.text = 'Analytics overview could not be refreshed.'
        self.refresh_library_preview()

    def refresh_library_preview(self):
        self.games_list.clear_widgets()
        try:
            games = load_games(include_hidden=True, require_executable=False)
            shown = load_games()
            report = inspect_library()
            health_entries = {entry['folder']: entry for entry in report['entries']}
            self.quick_games = {game['folder']: game for game in games}
            hidden = sum(game.get('hidden') is True for game in games)
            self.library_summary.text = f'{len(shown)} games shown on Home / {hidden} hidden\n{len(games)} valid game entries found'
            self.directory_label.text = 'Games directory:\n' + str(get_games_directory())
            for game in games:
                row = BoxLayout(spacing=dp(8), padding=(dp(10), dp(6)), size_hint_y=None, height=dp(56))
                background(row, PAPER, 10)
                row.add_widget(text_label(game['name'], 15, bold=True, shorten=True, shorten_from='right'))
                entry = health_entries.get(Path(game['folder']).name)
                severity = entry_severity(entry) if not report['error'] else 'unknown'
                status = {'healthy': 'Healthy', 'warning': 'Warning', 'severe': 'Severe issue', 'unknown': 'Not checked'}[severity]
                shade = FOREST if severity == 'healthy' else WARNING_COLOR if severity == 'warning' else DANGER
                badge = BoxLayout(size_hint_x=None, width=dp(140), padding=dp(4))
                background(badge, SURFACE, 8)
                status_label = text_label(status, 14, shade, bold=True)
                status_label.halign = 'center'
                badge.add_widget(status_label)
                row.add_widget(badge)
                row.add_widget(action_button('Show' if game.get('hidden') is True else 'Hide',
                                              lambda b, g=game: self.toggle_game(g),
                                              size_hint_x=None, width=dp(90)))
                self.games_list.add_widget(row)
            if not games:
                self.games_list.add_widget(text_label('No valid games found. Open Full Settings to check the library.',
                                                       14, MUTED, size_hint_y=None, height=dp(56)))
        except (OSError, ValueError):
            self.quick_games = {}
            self.library_summary.text = 'Library unavailable. Open Full Settings to check the library.'
            self.directory_label.text = 'Check the saved games directory.'
        self.update_game_list_size()

    def toggle_game_list(self, button):
        self.games_open = not self.games_open
        self.update_game_list_size()

    def update_game_list_size(self):
        self.games_toggle.text = f'Current Games ({len(self.quick_games)})  ' + ('v' if self.games_open else '>')
        self.games_scroll.size_hint_y = 1 if self.games_open else None
        if not self.games_open:
            self.games_scroll.height = 0
        self.games_scroll.opacity = 1 if self.games_open else 0
        self.games_scroll.disabled = not self.games_open
        self.games_spacer.size_hint_y = None if self.games_open else 1
        if self.games_open:
            self.games_spacer.height = 0

    def edit_game(self, game):
        # Open the existing editor directly, without navigating away.
        self.manager.get_screen('settings').edit(game)

    def toggle_game(self, game):
        hidden = game.get('hidden') is not True
        settings = self.manager.get_screen('settings')
        def apply():
            try:
                set_hidden(game['folder'], hidden)
                self.manager.get_screen('home').create_game_cards()
                settings.refresh()
                self.refresh_library_preview()
                self.quick_status.text = 'Saved. Home has been refreshed.'
            except (OSError, ValueError) as error:
                self.quick_status.text = 'Could not change visibility: ' + str(error)
        settings.confirm(('Hide ' if hidden else 'Show ') + game['name'] + '?', apply)

    def refresh_games(self, button):
        self.manager.get_screen('home').create_game_cards()
        self.manager.get_screen('settings').refresh()
        self.refresh_library_preview()
        self.quick_status.text = 'Game library refreshed. Open Full Settings for library health details.'

    def arrange_games(self, button):
        # Open the shared popup without leaving this dashboard.
        self.manager.get_screen('settings').arrange_games(button)

    def open_analytics(self, button):
        self.manager.transition.direction = 'left'
        self.manager.current = 'analytics'

    def open_settings(self, button):
        self.manager.transition.direction = 'left'
        self.manager.current = 'settings'

    def go_back(self, button):
        self.manager.transition.direction = 'right'
        self.manager.current = 'home'

    def close_launcher(self, button):
        App.get_running_app().stop()

