"""Touch-friendly Ranger leaderboard review and confirmed score deletion."""
from pathlib import Path
from datetime import datetime
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from SECTIONS.library.game_loader import load_games
from SECTIONS.leaderboard.leaderboard import saved_scores, scores_to_delete, delete_score_ids, deletion_window
from core.ui_common import (
    background, text_label, action_button, RoundedActionButton as Button, RoundedSpinner, FilterOption,
    PAPER, SURFACE, WATER, TEAL, FOREST, INK, MUTED, WHITE, DANGER,
)


class LeaderboardSettingsPopup(Popup):
    def __init__(self, owner, game=None, **kwargs):
        super().__init__(title='Ranger Leaderboard Settings', size_hint=(.94, .92),
                         auto_dismiss=False, background='', background_color=WATER,
                         title_color=WHITE, separator_color=TEAL, **kwargs)
        self.owner = owner
        self.games = {Path(item['folder']).name: item for item in load_games(include_hidden=True, require_executable=False)}
        content = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(12))
        background(content, PAPER)
        content.add_widget(text_label('Saved scores and completion times', 25, WATER, bold=True,
                                      size_hint_y=None, height=dp(44)))
        self.selected_id = Path(game['folder']).name if game else None
        self.status = text_label('', 17, MUTED, size_hint_y=None, height=dp(58))
        content.add_widget(self.status)
        self.columns = BoxLayout(spacing=dp(16))
        self.game_panel = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(12), size_hint_x=.34)
        background(self.game_panel, SURFACE)
        self.game_panel.add_widget(text_label('Choose a game', 23, WATER, bold=True,
                                             size_hint_y=None, height=dp(40)))
        game_scroll = ScrollView(do_scroll_x=False)
        self.game_rows = BoxLayout(orientation='vertical', spacing=dp(10), size_hint_y=None)
        self.game_rows.bind(minimum_height=self.game_rows.setter('height'))
        game_scroll.add_widget(self.game_rows)
        self.game_panel.add_widget(game_scroll)
        self.columns.add_widget(self.game_panel)

        self.score_panel = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(10), size_hint_x=.66)
        background(self.score_panel, SURFACE)
        self.selection_title = text_label('', 23, WATER, bold=True, size_hint_y=None, height=dp(44), shorten=True)
        self.score_panel.add_widget(self.selection_title)
        self.summary = text_label('', 16, MUTED, size_hint_y=None, height=dp(36))
        self.score_panel.add_widget(self.summary)
        self.period = RoundedSpinner(text='Last month (30 days)',
            values=('Last week (7 days)', 'Last month (30 days)', 'Custom dates'),
            option_cls=FilterOption, background_color=WATER, size_hint_y=None, height=dp(52))
        self.score_panel.add_widget(self.period)
        self.custom_dates = BoxLayout(spacing=dp(10), size_hint_y=None, height=0, opacity=0, disabled=True)
        self.start_date = TextInput(hint_text='Start: YYYY-MM-DD', multiline=False,
                                   font_size=dp(18), background_color=PAPER, foreground_color=INK)
        self.end_date = TextInput(hint_text='End: YYYY-MM-DD', multiline=False,
                                 font_size=dp(18), background_color=PAPER, foreground_color=INK)
        self.custom_dates.add_widget(self.start_date)
        self.custom_dates.add_widget(self.end_date)
        self.score_panel.add_widget(self.custom_dates)
        self.period.bind(text=self.period_changed)
        self.actions = GridLayout(cols=3, spacing=dp(10), size_hint_y=None, height=dp(68))
        self.delete_game_button = action_button("Delete this game's scores", self.delete_game, color=DANGER)
        self.delete_all_button = action_button('Delete ALL games / ALL scores', self.delete_all, color=DANGER)
        self.delete_period_button = action_button('Delete last month', self.delete_period, color=DANGER)
        self.refresh_button = action_button('Refresh results', lambda b: self.refresh(), color=TEAL)
        self.score_panel.add_widget(self.actions)
        scroll = ScrollView(do_scroll_x=False)
        self.rows = BoxLayout(orientation='vertical', spacing=dp(10), size_hint_y=None)
        self.rows.bind(minimum_height=self.rows.setter('height'))
        scroll.add_widget(self.rows)
        self.score_panel.add_widget(scroll)
        self.columns.add_widget(self.score_panel)
        content.add_widget(self.columns)
        content.add_widget(action_button('Done', lambda b: self.dismiss(), size_hint_y=None, height=dp(58)))
        self.content = content
        Window.bind(size=self.resize_columns)
        self.bind(on_dismiss=lambda *args: Window.unbind(size=self.resize_columns))
        self.resize_columns()
        self.refresh()

    def resize_columns(self, *args):
        stacked = Window.width * .94 < dp(850)
        self.columns.orientation = 'vertical' if stacked else 'horizontal'
        self.game_panel.size_hint_x = 1 if stacked else .34
        self.score_panel.size_hint_x = 1 if stacked else .66
        self.game_panel.size_hint_y = .30 if stacked else 1
        self.score_panel.size_hint_y = .70 if stacked else 1

    def configure_actions(self):
        # Never offer global deletion while a specific game's results are selected.
        self.actions.clear_widgets()
        self.actions.add_widget(self.delete_all_button if self.selected_id is None else self.delete_game_button)
        self.actions.add_widget(self.delete_period_button)
        self.actions.add_widget(self.refresh_button)

    def period_changed(self, *args):
        custom = self.period.text == 'Custom dates'
        self.custom_dates.height = dp(54) if custom else 0
        self.custom_dates.opacity = 1 if custom else 0
        self.custom_dates.disabled = not custom
        self.delete_period_button.text = ('Delete custom date range' if custom else
                                           'Delete last week' if self.period.text.startswith('Last week') else 'Delete last month')

    def selected_game(self):
        return self.selected_id

    def choose_game(self, game_id):
        self.selected_id = game_id
        self.refresh()

    def refresh(self):
        self.rows.clear_widgets()
        self.game_rows.clear_widgets()
        try:
            self.games = {Path(item['folder']).name: item for item in load_games(include_hidden=True, require_executable=False)}
            all_rows = saved_scores()
            ids = sorted(set(self.games) | {str(row.get('game_id', 'Unknown')) for row in all_rows}, key=str.casefold)
            if self.selected_id is not None and self.selected_id not in ids:
                self.selected_id = None
            counts = {}
            for row in all_rows:
                key = row.get('game_id', 'Unknown')
                counts[key] = counts.get(key, 0) + 1
            for key in [None] + ids:
                name = 'All games' if key is None else str(self.games.get(key, {}).get('name', key))
                count = len(all_rows) if key is None else counts.get(key, 0)
                active = key == self.selected_id
                button = Button(text=name + f'\n{count} saved result(s)', font_size=dp(18),
                                background_color=WATER if active else PAPER,
                                color=WHITE if active else INK, size_hint_y=None, height=dp(90))
                button.bind(on_release=lambda b, selected=key: self.choose_game(selected))
                self.game_rows.add_widget(button)
            selected = self.selected_id
            name = 'All games' if selected is None else str(self.games.get(selected, {}).get('name', selected))
            self.selection_title.text = name
            self.configure_actions()
            rows = [row for row in all_rows if selected is None or row.get('game_id') == selected]
            rows.sort(key=lambda row: str(row.get('received_at', '')), reverse=True)
            self.summary.text = f'{len(rows)} saved results / newest first'
            if not rows:
                self.rows.add_widget(text_label('No saved scores for this selection.', 19, MUTED,
                                                size_hint_y=None, height=dp(80)))
            for record in rows:
                row = BoxLayout(padding=dp(12), spacing=dp(12), size_hint_y=None, height=dp(110))
                background(row, PAPER)
                words = BoxLayout(orientation='vertical', spacing=dp(4))
                name = self.games.get(record.get('game_id'), {}).get('name', record.get('game_id', 'Unknown game'))
                words.add_widget(text_label(str(name), 18, WATER, bold=True, shorten=True))
                identity = str(record.get('player_code') or '---') + ' / ' + str(record.get('player_type') or 'Not recorded').title()
                words.add_widget(text_label(identity + ' / Score: ' + str(record.get('score', '-')) +
                    ' / Time: ' + str(record.get('completion_time_seconds', '-')) + ' sec', 16, INK, shorten=True))
                stamp = str(record.get('received_at', 'Unknown date'))
                try:
                    stamp = datetime.fromisoformat(stamp).astimezone().strftime('%b %d, %Y %I:%M %p')
                except ValueError:
                    pass
                words.add_widget(text_label(stamp, 14, MUTED, shorten=True))
                row.add_widget(words)
                button = action_button('Delete', lambda b, item=record: self.request_delete([item], 'Delete this saved result?'),
                                       color=DANGER, size_hint_x=None, width=dp(100))
                button.disabled = not bool(record.get('session_id'))
                row.add_widget(button)
                self.rows.add_widget(row)
        except (OSError, ValueError, TypeError) as error:
            self.status.text = 'Could not read saved scores: ' + str(error)

    def request_delete(self, rows, description):
        identifiers = {row['session_id'] for row in rows if isinstance(row.get('session_id'), str)}
        if not identifiers:
            self.status.text = 'No matching scores to delete.'
            return

        def apply():
            try:
                count = delete_score_ids(identifiers)
                self.status.text = f'Deleted {count} saved result(s). Visitor analytics were kept.'
                self.refresh()
                self.refresh_other_screens()
            except (OSError, ValueError, TypeError) as error:
                self.status.text = 'Could not delete scores: ' + str(error)
        self.owner.confirm(description + f'\n{len(identifiers)} result(s) will be permanently removed. This cannot be undone.', apply)

    def delete_game(self, button):
        selected = self.selected_game()
        if selected is None:
            self.status.text = 'Select a specific game first.'
            return
        self.safe_delete(selected, False, 'Delete all scores for ' + selected + '?')

    def delete_period(self, button):
        selected = self.selected_game()
        scope = selected or 'ALL games'
        try:
            kind = ('custom' if self.period.text == 'Custom dates' else
                    'week' if self.period.text.startswith('Last week') else 'month')
            since, until = deletion_window(kind, self.start_date.text, self.end_date.text)
            rows = scores_to_delete(selected, since=since, until=until)
            local_range = (since.astimezone().strftime('%Y-%m-%d %I:%M %p') + ' through ' +
                           until.astimezone().strftime('%Y-%m-%d %I:%M %p'))
            self.request_delete(rows, 'Delete results for ' + scope + '?\nTime frame: ' + local_range)
        except (OSError, ValueError, TypeError) as error:
            self.status.text = 'Could not prepare deletion: ' + str(error)

    def delete_all(self, button):
        if self.selected_game() is not None:
            self.status.text = 'Choose All games before deleting results across games.'
            return
        self.safe_delete(None, False, 'Delete every saved leaderboard result for ALL games?')

    def safe_delete(self, selected, recent, description):
        try:
            self.request_delete(scores_to_delete(selected, recent=recent), description)
        except (OSError, ValueError, TypeError) as error:
            self.status.text = 'Could not prepare deletion: ' + str(error)

    def refresh_other_screens(self):
        self.owner.refresh()
        manager = self.owner.manager
        if manager.has_screen('details'):
            details = manager.get_screen('details')
            if details.current_game:
                details.refresh_leaderboard()
        if manager.has_screen('admin'):
            manager.get_screen('admin').refresh_library_preview()
