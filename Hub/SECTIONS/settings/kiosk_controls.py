"""Separate Ranger controls with compact, expandable library diagnostics."""
from pathlib import Path
import os
import paths
from SECTIONS.library.game_loader import load_games
from SECTIONS.library.game_management import update_game
from core.native_file_dialogs import choose_directory
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.button import Button as KivyButton
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.uix.label import Label
from SECTIONS.library.library_health import inspect_library, entry_severity, entry_help, issue_guidance, issue_summary, developer_report, WARNING_COLOR
from core.hub_config import DEFAULT_GAMES_DIR, get_games_directory, set_games_directory, change_password, verify_password_entry
from core.ui_common import (
    INK, MUTED, WATER, TEAL, FOREST, PAPER, SURFACE, WHITE, PALE, DANGER, LOGO_PATH,
    background, text_label, action_button, paint_button, RoundedActionButton as Button,
    RANGER_BUTTON_HEIGHT, GAME_HEALTH_BUTTON_HEIGHT,
)



KEY_ROWS = [
    list("1234567890"),
    list("qwertyuiop"),
    list("asdfghjkl"),
    list("zxcvbnm.-_"),
]
SHIFT_MAP = {c: c.upper() for c in "qwertyuiopasdfghjklzxcvbnm"}
SHIFT_MAP.update(dict(zip("1234567890-.", "!@#$%^&*()_,")))
UNSHIFT_MAP = {v: k for k, v in SHIFT_MAP.items()}

KEYBOARD_CARD = (0.06, 0.15, 0.18, 0.98)
KEYBOARD_FIELD = (0.04, 0.07, 0.09, 0.98)
KEYBOARD_KEY = (0.10, 0.22, 0.25, 1)
KEYBOARD_KEY_DOWN = (0.15, 0.34, 0.36, 1)
KEYBOARD_KEY_DISABLED = (0.08, 0.14, 0.16, 1)
KEYBOARD_MUTED = (0.72, 0.86, 0.85, 1)
KEYBOARD_ACCENT = (0.20, 0.68, 0.66, 1)
KEYBOARD_ACCENT_DOWN = (0.30, 0.80, 0.78, 1)


def add_keyboard_background(widget, color, radius=12):
    with widget.canvas.before:
        color_instruction = Color(*color)
        rectangle = RoundedRectangle(
            pos=widget.pos, size=widget.size, radius=[dp(radius)]
        )

    def update(*_):
        rectangle.pos = widget.pos
        rectangle.size = widget.size

    widget.bind(pos=update, size=update)
    return color_instruction


class KeyboardKeyButton(KivyButton):

    def __init__(self, accent=False, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("color", (1, 1, 1, 1))
        kwargs.setdefault("bold", True)
        super().__init__(**kwargs)
        self._normal = KEYBOARD_ACCENT if accent else KEYBOARD_KEY
        self._pressed = KEYBOARD_ACCENT_DOWN if accent else KEYBOARD_KEY_DOWN
        self._key_color = add_keyboard_background(self, self._normal)
        self.bind(
            on_press=lambda *_: setattr(self._key_color, "rgba", self._pressed),
            on_release=lambda *_: setattr(self._key_color, "rgba", self._normal),
            disabled=self._on_disabled,
        )

    def _on_disabled(self, instance, disabled):
        self._key_color.rgba = KEYBOARD_KEY_DISABLED if disabled else self._normal


def wrapped_label(text, height=65):
    return text_label(text, 15, size_hint_y=None, height=dp(height))


class KioskControlsPopup(Popup):
    def __init__(self, owner, section='directory', selected_folder=None, **kwargs):
        titles = {'directory': 'Directories', 'health': 'Library Hub', 'access': 'Ranger Password'}
        if section not in titles:
            raise ValueError('Unknown Ranger controls section.')
        view_title = titles[section]
        super().__init__(title=view_title, size_hint=(None, None),
                         background='', background_color=WATER, title_color=WHITE,
                         separator_color=TEAL, auto_dismiss=False, **kwargs)
        self.section = section
        self.owner = owner
        self.report = None
        self.selected_folder = selected_folder
        if selected_folder is not None:
            self.title = 'Game health'
            self.build_game_health()
            return
        self.issues_only = True
        self.library_mode = section == 'health'
        self.library_games = {}
        self.expanded = {}
        content = BoxLayout(orientation='vertical', padding=dp(12 if section == 'health' else 16),
                            spacing=dp(8 if section == 'health' else 12))
        background(content, PAPER)
        header = BoxLayout(size_hint_y=None, height=dp(52 if section == 'health' else 72),
                           padding=dp(10), spacing=dp(12))
        background(header, WATER)
        header.add_widget(text_label(view_title, 23, WHITE, bold=True))
        if LOGO_PATH.is_file():
            header.add_widget(Image(source=str(LOGO_PATH), fit_mode='contain', size_hint_x=None, width=dp(75)))
        content.add_widget(header)
        self.status = wrapped_label('', 28 if section == 'health' else 48)
        content.add_widget(self.status)
        self.active_area = BoxLayout()
        content.add_widget(self.active_area)
        self.panels = {}

        directory_scroll, directory = self.tab_panel('directory')
        directory.add_widget(text_label('Games directory', 22, bold=True, size_hint_y=None, height=dp(40)))
        self.directory = wrapped_label('', 38)
        directory.add_widget(self.directory)
        directory.add_widget(wrapped_label('Select the folder containing your games. Changes apply after confirmation.', 50))
        self.path_input = TextInput(multiline=False, size_hint_y=None, height=dp(50),
                                   background_normal='', background_active='', background_color=PALE,
                                   foreground_color=INK, cursor_color=WATER, padding=(dp(12), dp(12)))
        directory.add_widget(self.path_input)
        self.action_grid = GridLayout(cols=3, spacing=dp(10), size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT))
        for title, callback, shade in (('Browse', self.browse, WATER), ('Apply Directory', self.apply_directory, FOREST),
                                       ('Reset to Default', self.reset_directory, TEAL)):
            self.action_grid.add_widget(action_button(title, callback, color=shade))
        directory.add_widget(self.action_grid)
        directory.add_widget(wrapped_label('Your game folders and original artwork are kept in place.', 46))
        directory.add_widget(text_label('Default images', 22, bold=True,
                                        size_hint_y=None, height=dp(40)))
        directory.add_widget(wrapped_label(
            'Keep shared replacement thumbnails and details images here. '
            'Choose Default Image in Library Health uses this same folder.', 70))
        directory.add_widget(action_button(
            'Open Default Images Folder', self.open_default_images_folder,
            color=TEAL, size_hint_y=None, height=dp(60)))


        health_root = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(12))
        background(health_root, SURFACE)
        self.panels['health'] = health_root
        metrics = GridLayout(cols=3, spacing=dp(10), size_hint_y=None, height=dp(64))
        self.folder_value = self.metric(metrics, 'GAME FOLDERS')
        self.home_value = self.metric(metrics, 'ON HOME')
        self.issue_value = self.metric(metrics, 'NEED ATTENTION')
        health_root.add_widget(metrics)
        controls = GridLayout(cols=2, size_hint_y=None, height=dp(56), spacing=dp(10))
        self.health_controls = controls
        self.view_action_button = action_button('Arrange Games', self.use_view_action, color=WATER)
        controls.add_widget(self.view_action_button)
        self.library_button = action_button('Library Health', self.toggle_library_view, color=FOREST)
        controls.add_widget(self.library_button)
        health_root.add_widget(controls)
        self.selected_health_folder = None
        self.health_columns = BoxLayout(spacing=dp(16))
        game_list = BoxLayout(orientation='vertical', padding=dp(12), spacing=dp(10), size_hint_x=.33)
        background(game_list, PAPER)
        game_list.add_widget(text_label('Choose a game', 20, WATER, bold=True,
                                        size_hint_y=None, height=dp(36)))
        health_scroll = ScrollView(do_scroll_x=False)
        self.health_rows = BoxLayout(orientation='vertical', spacing=dp(12), size_hint_y=None)
        self.health_rows.bind(minimum_height=self.health_rows.setter('height'))
        health_scroll.add_widget(self.health_rows)
        game_list.add_widget(health_scroll)
        self.health_columns.add_widget(game_list)
        detail_panel = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(10), size_hint_x=.67)
        background(detail_panel, PAPER)
        self.health_detail_title = text_label('Issues and repair options', 21, WATER, bold=True,
                                              size_hint_y=None, height=dp(54), shorten=True)
        detail_panel.add_widget(self.health_detail_title)
        detail_scroll = ScrollView(do_scroll_x=False)
        self.health_detail_rows = BoxLayout(orientation='vertical', spacing=dp(16), size_hint_y=None)
        self.health_detail_rows.bind(minimum_height=self.health_detail_rows.setter('height'))
        detail_scroll.add_widget(self.health_detail_rows)
        detail_panel.add_widget(detail_scroll)
        self.health_columns.add_widget(detail_panel)
        self.health_game_list = game_list
        self.health_detail_panel = detail_panel
        health_root.add_widget(self.health_columns)
        health_root.add_widget(text_label('File checks help find missing items. They do not test game play.', 12, MUTED,
                                          size_hint_y=None, height=dp(32)))

        access_scroll, access = self.tab_panel('access')
        access.add_widget(text_label('Ranger password', 22, bold=True, size_hint_y=None, height=dp(40)))
        self.current_password_label = wrapped_label('', 110)
        self.current_password_label.font_size = dp(22)
        access.add_widget(self.current_password_label)
        access.add_widget(action_button('Reset / Change Ranger Password', self.password_form, size_hint_y=None, height=dp(68)))
        content.add_widget(action_button('Done', lambda button: self.dismiss(), size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT)))
        self.content = content
        Window.bind(size=self.resize_controls)
        self.bind(on_dismiss=self.cleanup_controls)
        self.resize_controls()
        self.refresh_directory()
        self.show_tab(section)
        if section == 'health':
            self.refresh_library()

    def build_game_health(self):
        # A warning opens a single game's details without building the library list.
        content = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(10))
        background(content, PAPER)
        self.health_detail_title = text_label('Checking game…', 21, WATER, bold=True,
                                              size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT), shorten=True)
        content.add_widget(self.health_detail_title)
        scroll = ScrollView(do_scroll_x=False)
        self.health_detail_rows = BoxLayout(orientation='vertical', spacing=dp(10), size_hint_y=None)
        self.health_detail_rows.bind(minimum_height=self.health_detail_rows.setter('height'))
        scroll.add_widget(self.health_detail_rows)
        content.add_widget(scroll)
        content.add_widget(action_button('Done', lambda button: self.dismiss(),
                                         size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT)))
        self.content = content
        Window.bind(size=self.resize_controls)
        self.bind(on_dismiss=self.cleanup_controls)
        self.resize_controls()
        self.refresh_library()

    def render_game_health(self):
        if self.report['error']:
            self.render_game_health_error()
            return
        entry = next((item for item in self.report['entries']
                      if item['folder'] == self.selected_folder), None)
        if entry is None:
            self.health_detail_rows.clear_widgets()
            self.health_detail_title.text = 'Game folder unavailable'
            self.health_detail_rows.add_widget(self.health_text(
                'Check that the game is still in the games folder, then choose Refresh Games in Ranger Settings.'))
            return
        self.show_health_details(entry)

    def tab_panel(self, key):
        scroll = ScrollView(do_scroll_x=False)
        panel = BoxLayout(orientation='vertical', padding=dp(18), spacing=dp(12), size_hint_y=None)
        panel.bind(minimum_height=panel.setter('height'))
        background(panel, SURFACE)
        scroll.add_widget(panel)
        self.panels[key] = scroll
        return scroll, panel

    def metric(self, parent, title):
        card = BoxLayout(orientation='vertical', padding=dp(12), spacing=dp(6))
        background(card, PAPER, 10)
        card.add_widget(text_label(title, 11, MUTED))
        value = text_label('0', 26, FOREST, bold=True)
        card.add_widget(value)
        parent.add_widget(card)
        return value

    def show_tab(self, selected):
        # Display only the view selected from Full Ranger Settings.
        self.active_area.clear_widgets()
        self.active_area.add_widget(self.panels[selected])
        if selected == 'access':
            self.refresh_current_password()

    def resize_controls(self, *args):
        if self.selected_folder is not None:
            self.size = (min(dp(840), Window.width * .92), min(dp(680), Window.height * .90))
            return
        # Password controls use a compact dialog rather than the full library view.
        if self.section == 'access':
            self.size = (min(dp(900), Window.width * .92), min(dp(580), Window.height * .86))
        else:
            self.size = (Window.width * .96, Window.height * .94)
        stacked = self.width < dp(780)
        self.health_columns.orientation = 'vertical' if stacked else 'horizontal'
        self.health_game_list.size_hint_x = 1 if stacked else .33
        self.health_detail_panel.size_hint_x = 1 if stacked else .67
        self.health_game_list.size_hint_y = .35 if stacked else 1
        self.health_detail_panel.size_hint_y = .65 if stacked else 1
        narrow_health = self.width < dp(600)
        self.health_controls.cols = 1 if narrow_health else 2
        self.health_controls.height = dp(122 if narrow_health else 56)
        narrow = self.width < dp(700)
        self.action_grid.cols = 1 if narrow else 3
        self.action_grid.height = dp(3 * RANGER_BUTTON_HEIGHT + 20 if narrow else RANGER_BUTTON_HEIGHT)

    def cleanup_controls(self, *args):
        Window.unbind(size=self.resize_controls)
        Clock.unschedule(self.perform_refresh)
        if self.selected_folder is None:
            self.current_password_label.text = ''

    def refresh_directory(self):
        try:
            path = get_games_directory()
            self.directory.text = 'Active folder: ' + path.name
            self.path_input.text = str(path)
        except (OSError, ValueError):
            self.directory.text = 'Saved directory unavailable'
            self.path_input.text = str(DEFAULT_GAMES_DIR)
            self.status.text = 'Use Reset to Default to repair the directory setting.'

    def toggle_health_filter(self, button):
        self.issues_only = not self.issues_only
        self.render_health()

    def use_view_action(self, button):
        if self.library_mode:
            self.open_arrange_games(button)
        else:
            self.toggle_health_filter(button)

    def open_arrange_games(self, button):
        popup = self.owner.arrange_games(button)
        popup.bind(on_dismiss=lambda *args: self.refresh_library())

    def toggle_library_view(self, button):
        # Keep the current selection if it is visible under the health filter.
        self.library_mode = not self.library_mode
        self.library_button.text = 'Library Health' if self.library_mode else 'Game Library'
        self.render_health()

    def render_health(self):
        if self.library_mode:
            self.view_action_button.text = 'Arrange Games'
            self.render_game_library()
            return
        self.health_rows.clear_widgets()
        self.health_detail_rows.clear_widgets()
        self.view_action_button.text = 'Show All Games' if self.issues_only else 'Issues Only'
        if not self.report:
            return
        if self.report['error']:
            self.health_detail_title.text = 'Library unavailable'
            self.health_detail_rows.add_widget(self.health_text('The games folder could not be checked.', DANGER))
            self.health_detail_rows.add_widget(self.health_text(
                'Open Directories to choose the games folder. Use Refresh Games in Ranger Settings after repairs.'))
            self.health_detail_rows.add_widget(action_button('Open Directories', self.owner.open_directory,
                                                color=WATER, size_hint_y=None, height=dp(60)))
            return
        entries = [entry for entry in self.report['entries'] if entry['issues'] or not self.issues_only]
        entries.sort(key=lambda entry: {'severe': 0, 'warning': 1, 'healthy': 2}[entry_severity(entry)])
        if not entries:
            self.health_detail_title.text = 'Library Health'
            message = ('No issues found. Choose Show All Games to review healthy games.'
                       if self.report['entries'] else 'No game folders found. Open Directories to check the games folder.')
            self.health_detail_rows.add_widget(self.health_text(message, FOREST))
            self.selected_health_folder = None
            return
        selected = next((entry for entry in entries if entry['folder'] == self.selected_health_folder), entries[0])
        self.selected_health_folder = selected['folder']
        for entry in entries:
            severity = entry_severity(entry)
            shade = DANGER if severity == 'severe' else WARNING_COLOR if severity == 'warning' else FOREST
            active = entry['folder'] == self.selected_health_folder
            card = BoxLayout(orientation='vertical', spacing=dp(6), padding=dp(8),
                             size_hint_y=None, height=dp(130))
            background(card, SURFACE)
            # Selection uses lake blue; severity is a separate text badge.
            button = Button(text=entry['name'], background_color=WATER if active else PALE,
                            color=WHITE if active else INK, font_size=dp(18),
                            size_hint_y=None, height=dp(GAME_HEALTH_BUTTON_HEIGHT))
            button.bind(on_release=lambda b, folder=entry['folder']: self.select_health_game(folder))
            card.add_widget(button)
            count = len(entry['issues'])
            caption = ('NEEDS REPAIR' if severity == 'severe' else 'WARNING' if severity == 'warning' else 'HEALTHY')
            caption += f' / {count} issue(s)'
            if entry['hidden']:
                caption += ' / Hidden'
            card.add_widget(text_label(caption, 13, shade, bold=True))
            self.health_rows.add_widget(card)
        self.show_health_details(selected)

    def technical_details(self, message):
        content = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(12))
        background(content, PAPER)
        scroll = ScrollView(do_scroll_x=False)
        scroll.add_widget(self.health_text(message))
        content.add_widget(scroll)
        popup = Popup(title='Details for developers', content=content,
                      size_hint=(.88, .82), background='', background_color=WATER,
                      title_color=WHITE, separator_color=TEAL)
        content.add_widget(action_button('Close', lambda b: popup.dismiss(),
                                        size_hint_y=None, height=dp(56)))
        popup.open()
        return popup

    def render_game_library(self):
        self.health_rows.clear_widgets()
        self.health_detail_rows.clear_widgets()
        try:
            games = load_games(include_hidden=True, require_executable=False)
            self.library_games = {Path(game['folder']).name: game for game in games}
        except (OSError, ValueError):
            self.library_games = {}
            self.health_detail_title.text = 'Games unavailable'
            self.health_detail_rows.add_widget(self.health_text('Open Directories and check the games folder.'))
            return
        # Keep the Home ordering; include unreadable entries so they can still be repaired.
        entries = self.report['entries'] if self.report else []
        entries_by_folder = {entry['folder']: entry for entry in entries}
        folders = list(self.library_games) + [entry['folder'] for entry in entries
                                             if entry['folder'] not in self.library_games]
        if not folders:
            self.selected_health_folder = None
            self.health_detail_title.text = 'Game Library'
            self.health_detail_rows.add_widget(self.health_text('No games found. Check Directories, then refresh.'))
            return
        if self.selected_health_folder not in folders:
            self.selected_health_folder = folders[0]
        for folder in folders:
            game = self.library_games.get(folder)
            title = game['name'] if game else entries_by_folder[folder]['name']
            active = folder == self.selected_health_folder
            button = Button(text=title, background_color=WATER if active else PALE,
                            color=WHITE if active else INK, font_size=dp(18),
                            size_hint_y=None, height=dp(78))
            button.bind(on_release=lambda b, target=folder: self.select_health_game(target))
            self.health_rows.add_widget(button)
        self.show_library_game(self.library_games.get(self.selected_health_folder))

    def show_library_game(self, game):
        self.health_detail_title.text = game['name'] if game else 'Game setup needs repair'
        if game is None:
            entry = next((entry for entry in self.report['entries']
                          if entry['folder'] == self.selected_health_folder), None)
            self.health_detail_rows.add_widget(self.health_text('This game needs a setup repair before it can be edited.'))
            if entry:
                self.health_detail_rows.add_widget(action_button('View Issues',
                    lambda b: self.view_game_issues(), color=TEAL,
                    size_hint_y=None, height=dp(60)))
            return
        thumbnail = game.get('thumbnail_path', '')
        if thumbnail and Path(thumbnail).is_file():
            self.health_detail_rows.add_widget(Image(source=thumbnail, fit_mode='contain',
                                                      size_hint_y=None, height=dp(180)))
        self.health_detail_rows.add_widget(self.health_text(game.get('description') or 'No description yet.'))
        visibility = 'Hidden from Home' if game.get('hidden') is True else 'Set to show on Home'
        self.health_detail_rows.add_widget(self.health_text(visibility, FOREST, bold=True))
        actions = BoxLayout(spacing=dp(12), size_hint_y=None, height=dp(68))
        actions.add_widget(action_button('Edit Game', lambda b: self.edit_library_game(game), color=TEAL))
        actions.add_widget(action_button('Show' if game.get('hidden') is True else 'Hide',
                                         lambda b: self.toggle_library_game(game), color=FOREST))
        self.health_detail_rows.add_widget(actions)

    def edit_library_game(self, game):
        editor = self.owner.edit(game)
        editor.bind(on_dismiss=lambda *args: self.refresh_library())

    def toggle_library_game(self, game):
        # Reuse the existing confirmation and atomic save, then rescan this window.
        from SECTIONS.library.game_management import set_hidden
        hidden = game.get('hidden') is not True
        def apply():
            self.owner.save(lambda: set_hidden(game['folder'], hidden))
            self.refresh_library()
        self.owner.confirm(('Hide ' if hidden else 'Show ') + game['name'] + '?', apply)

    def view_game_issues(self):
        self.issues_only = False
        if self.library_mode:
            self.toggle_library_view(None)
        else:
            self.render_health()

    def select_health_game(self, folder):
        self.selected_health_folder = folder
        self.render_health()

    def health_text(self, words, color=INK, bold=False, size=17):
        label = Label(text=words, color=color, bold=bold, font_size=dp(size),
                      halign='left', valign='top', size_hint_y=None)
        label.bind(width=lambda widget, width: setattr(widget, 'text_size', (width, None)),
                   texture_size=lambda widget, texture: setattr(widget, 'height', texture[1] + dp(12)))
        return label

    def show_health_details(self, entry):
        self.health_detail_rows.clear_widgets()
        self.health_detail_title.text = (entry['name'] if self.selected_folder is not None
                                         else entry['name'] + ' / Issues and fixes')
        if not entry['issues']:
            self.health_detail_rows.add_widget(self.health_text('Healthy - file checks passed.', FOREST, bold=True))
            self.health_detail_rows.add_widget(self.health_text('No missing files or manifest issues detected. These checks do not test actual game play.'))
            return
        for number, message in enumerate(entry['issues'], start=1):
            level, hint = issue_guidance(message)
            shade = DANGER if level == 'severe' else WARNING_COLOR
            card = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(10), size_hint_y=None)
            card.bind(minimum_height=card.setter('height'))
            background(card, SURFACE)
            card.add_widget(self.health_text('ISSUE ' + str(number) + ' / ' + level.upper(), shade, bold=True, size=15))
            card.add_widget(self.health_text(issue_summary(message), bold=True, size=20))
            card.add_widget(self.health_text(hint))
            if self.selected_folder is None:
                actions = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(62))
                action = self.issue_action(message)
                actions.add_widget(action_button(action[0],
                    lambda b, item=entry, msg=message: self.fix_issue(item, msg), color=TEAL))
                if action[1] == 'image':
                    actions.add_widget(action_button('Choose Default Image',
                        lambda b, item=entry, msg=message: self.default_image(item, msg), color=FOREST))
                card.add_widget(actions)
            self.health_detail_rows.add_widget(card)
        # Keep detailed file names available without adding another button to every issue.
        if self.selected_folder is None:
            details = developer_report(entry, self.report.get('directory') or str(get_games_directory()))
            self.health_detail_rows.add_widget(action_button('Details for developers',
                lambda b, finding=details: self.technical_details(finding), color=WATER,
                size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT)))

    @staticmethod
    def issue_action(message):
        text = message.lower()
        if text.startswith('leaderboard:'):
            return 'Leaderboard Setup', 'folder'
        if ('thumbnail' in text or 'details image' in text) and not any(word in text for word in ('outside', 'invalid', 'skips')):
            return 'Edit Artwork', 'image'
        if 'description' in text and 'skips' not in text:
            return 'Edit Description', 'edit'
        if 'order' in text:
            return 'Arrange Games', 'arrange'
        if 'hidden' in text:
            return 'Game Visibility', 'settings'
        return 'Open Game Folder', 'folder'

    def checked_game_folder(self, entry):
        # Never open a scanner-supplied path outside the selected library.
        root = get_games_directory().resolve()
        folder = (root / entry['folder']).resolve()
        if folder.parent != root or not folder.is_dir():
            raise ValueError('Game folder is missing or outside the selected library. Check Directories.')
        return folder

    def find_game(self, entry):
        folder = self.checked_game_folder(entry)
        return next((game for game in load_games(include_hidden=True, require_executable=False)
                     if Path(game['folder']).resolve() == folder), None)

    def fix_issue(self, entry, message):
        try:
            action = self.issue_action(message)[1]
            if action in ('image', 'edit'):
                game = self.find_game(entry)
                if game is None:
                    raise ValueError('This game cannot be edited until its game.json is repaired. Use Open Game Folder.')
                self.edit_library_game(game)
            elif action == 'arrange':
                self.open_arrange_games(None)
            elif action == 'settings':
                if not self.library_mode:
                    self.toggle_library_view(None)
            else:
                os.startfile(str(self.checked_game_folder(entry)))
                self.status.text = 'Game folder opened. After repairs, use Refresh Games in Ranger Settings.'
        except (OSError, ValueError, RuntimeError) as error:
            self.status.text = 'Could not open repair option: ' + str(error)

    def default_image(self, entry, message):
        try:
            game = self.find_game(entry)
            if game is None:
                raise ValueError('Repair game.json before selecting artwork. Use Open Game Folder.')
            defaults = paths.DEFAULT_IMAGES_DIR
            defaults.mkdir(exist_ok=True)
            key = 'details_image' if 'details image' in message.lower() else 'thumbnail'
            selected = {key: ''}
            # Reuse the editor's native picker, image validation, and error feedback.
            label = type('SelectionLabel', (), {'text': ''})()
            self.owner.choose_image(selected, key, label, str(defaults), feedback=self.status)
            if not selected[key]:
                return
            def apply():
                try:
                    # Refresh metadata so choosing artwork cannot undo another edit.
                    latest = self.find_game(entry)
                    if latest is None:
                        raise ValueError('Game metadata is no longer available. Refresh the library.')
                    update_game(latest['folder'], latest['name'], latest.get('description', ''),
                                **{key: selected[key]})
                    self.owner.refresh()
                    self.owner.manager.get_screen('home').create_game_cards()
                    if self.owner.manager.has_screen('admin'):
                        self.owner.manager.get_screen('admin').refresh_library_preview()
                    self.refresh_library()
                except (OSError, ValueError) as error:
                    self.status.text = 'Could not save artwork: ' + str(error)
            self.owner.confirm('Use ' + Path(selected[key]).name + ' for ' + game['name'] +
                               '? A copy will be saved in the game folder; original images are kept.', apply)
        except (OSError, ValueError, RuntimeError) as error:
            self.status.text = 'Could not choose default image: ' + str(error)

    def perform_refresh(self, dt):
        try:
            self.report = inspect_library()
            if self.selected_folder is not None:
                self.render_game_health()
                return
            self.folder_value.text = str(len(self.report['entries']))
            self.home_value.text = str(self.report['ready'])
            count = sum(bool(entry['issues']) for entry in self.report['entries'])
            self.issue_value.text = str(count)
            self.render_health()
            self.owner.refresh()
            self.owner.manager.get_screen('home').create_game_cards()
            self.status.text = 'Library unavailable. Check Directories.' if self.report['error'] else f'Library refreshed / {count} game folders need attention.'
            self.owner.status.text = self.status.text
        except Exception:
            if self.selected_folder is not None:
                self.render_game_health_error()
            else:
                self.status.text = 'Library check failed. Check the games folder in Directories.'

    def render_game_health_error(self):
        self.health_detail_title.text = 'Game health unavailable'
        self.health_detail_rows.clear_widgets()
        self.health_detail_rows.add_widget(self.health_text(
            'Check the games folder in Directories, then choose Refresh Games in Ranger Settings.'))

    def refresh_current_password(self):
        stored = self.owner.manager.get_screen('home').read_password()
        if stored and not stored.startswith('pbkdf2_sha256$'):
            self.current_password_label.text = 'Current Ranger password: ' + stored
        else:
            # Old hashed file from an earlier install cannot be shown; changing it stores plain text.
            self.current_password_label.text = 'Current password is stored in an old hidden format. Change it here to replace it.'

    def open_default_images_folder(self, button):
        """Open the shared artwork folder in Windows File Explorer."""
        try:
            folder = paths.DEFAULT_IMAGES_DIR
            folder.mkdir(exist_ok=True)
            os.startfile(str(folder))
            self.status.text = 'Default Images opened in File Explorer. Add your approved images there.'
        except OSError as error:
            self.status.text = 'Could not open Default Images: ' + str(error)

    def browse(self, button):
        previous_disabled = button.disabled
        button.disabled = True
        try:
            selected = choose_directory(self.path_input.text.strip(), 'Select the games directory')
            if selected:
                self.path_input.text = selected
                self.status.text = 'Folder selected. Choose Apply Directory to confirm the change.'
        except Exception as error:
            self.status.text = 'Could not choose directory: ' + str(error)
        finally:
            button.disabled = previous_disabled

    def apply_directory(self, button):
        chosen = self.path_input.text.strip()
        self.owner.confirm('Switch the launcher to this folder?\n' + chosen, lambda: self.save_directory(chosen))

    def reset_directory(self, button):
        self.owner.confirm('Reset the launcher to the default folder?\n' + str(DEFAULT_GAMES_DIR), lambda: self.save_directory(None))

    def save_directory(self, value):
        try:
            set_games_directory(value)
        except (OSError, ValueError) as error:
            self.status.text = 'Could not save directory: ' + str(error)
            return
        self.refresh_directory()
        self.owner.refresh()
        self.owner.manager.get_screen('home').create_game_cards()
        if self.owner.manager.has_screen('admin'):
            self.owner.manager.get_screen('admin').refresh_library_preview()
        self.status.text = 'Directory saved. Home has been refreshed.'
        self.owner.status.text = self.status.text

    def refresh_library(self):
        Clock.unschedule(self.perform_refresh)
        Clock.schedule_once(self.perform_refresh, 0)

    def password_form(self, button):
        content = BoxLayout(
            orientation='vertical',
            spacing=dp(8),
            padding=(dp(18), dp(14), dp(18), dp(14)),
        )
        add_keyboard_background(content, KEYBOARD_CARD, radius=26)

        current = Label(
            text=self.current_password_label.text,
            font_size=dp(19),
            color=KEYBOARD_MUTED,
            size_hint_y=None,
            height=dp(48),
            halign='center',
            valign='middle',
        )
        current.bind(size=lambda widget, size: setattr(widget, 'text_size', size))
        content.add_widget(current)

        fields = []
        field_buttons = []
        active_field = {'index': 0}

        for title in ('New password', 'Confirm new password'):
            label = Label(
                text=title,
                font_size=dp(17),
                bold=True,
                color=KEYBOARD_MUTED,
                size_hint_y=None,
                height=dp(24),
            )
            content.add_widget(label)

            field = TextInput(
                password=False,
                multiline=False,
                size_hint_y=None,
                height=dp(48),
                font_size=dp(22),
                background_normal='',
                background_active='',
                background_color=KEYBOARD_FIELD,
                foreground_color=WHITE,
                cursor_color=KEYBOARD_ACCENT,
                selection_color=(0.20, 0.68, 0.66, 0.45),
                padding=(dp(12), dp(10)),
            )
            fields.append(field)
            content.add_widget(field)

            field.bind(focus=lambda instance, focused, f=field:
                       active_field.__setitem__('index', fields.index(f))
                       if focused else None)

        content.add_widget(Label(
            text='Use 4-64 characters. The keyboard accepts letters, numbers, and symbols.',
            font_size=dp(13),
            color=KEYBOARD_MUTED,
            size_hint_y=None,
            height=dp(26),
        ))

        keyboard = BoxLayout(orientation='vertical', spacing=dp(6))
        key_buttons = []
        shift_state = {'on': False}

        def type_character(character):
            field = fields[active_field['index']]
            if len(field.text) < 64:
                field.insert_text(character)

        for row_keys in KEY_ROWS:
            row = BoxLayout(spacing=dp(6), padding=(dp(2), dp(1)))
            if len(row_keys) == 9:
                row.padding = (dp(30), dp(1))
            for key in row_keys:
                key_button = KeyboardKeyButton(text=key, font_size=dp(23))
                key_button.bind(on_release=lambda instance: type_character(instance.text))
                key_buttons.append(key_button)
                row.add_widget(key_button)
            keyboard.add_widget(row)

        control_row = BoxLayout(spacing=dp(7))
        shift_button = KeyboardKeyButton(text='Shift', font_size=dp(15))
        space_button = KeyboardKeyButton(text='Space', font_size=dp(15), size_hint_x=1.6)
        delete_button = KeyboardKeyButton(text='Delete', font_size=dp(15))
        clear_button = KeyboardKeyButton(text='Clear', font_size=dp(15))

        def toggle_shift(*_):
            shift_state['on'] = not shift_state['on']
            for key_button in key_buttons:
                key_button.text = (
                    SHIFT_MAP.get(key_button.text, key_button.text)
                    if shift_state['on']
                    else UNSHIFT_MAP.get(key_button.text, key_button.text)
                )

        def backspace(*_):
            field = fields[active_field['index']]
            field.do_backspace()

        def clear_active(*_):
            fields[active_field['index']].text = ''

        shift_button.bind(on_release=toggle_shift)
        space_button.bind(on_release=lambda *_: type_character(' '))
        delete_button.bind(on_release=backspace)
        clear_button.bind(on_release=clear_active)
        for control in (shift_button, space_button, delete_button, clear_button):
            control_row.add_widget(control)
        keyboard.add_widget(control_row)
        content.add_widget(keyboard)

        status = Label(
            text='',
            font_size=dp(14),
            color=KEYBOARD_MUTED,
            size_hint_y=None,
            height=dp(28),
            halign='center',
            valign='middle',
        )
        status.bind(size=lambda widget, size: setattr(widget, 'text_size', size))
        content.add_widget(status)

        buttons = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(10))
        popup = Popup(
            title='Reset / Change Ranger Password',
            content=content,
            size_hint=(None, None),
            size=(min(dp(1500), Window.width * .98), min(dp(1000), Window.height * .98)),
            auto_dismiss=False,
            background='',
            background_color=WATER,
            title_color=WHITE,
            separator_color=TEAL,
        )

        def clear_fields(*_):
            for field in fields:
                field.text = ''
                field.focus = False
            current.text = ''

        popup.bind(on_dismiss=clear_fields)

        cancel = Button(text='Cancel')
        cancel.bind(on_release=lambda instance: popup.dismiss())
        save = Button(text='Set New Password', font_size=dp(18))

        def submit(instance):
            def apply():
                try:
                    # Reuse the credential verified at Ranger login; never store it in a file.
                    verified = getattr(self.owner.manager, 'ranger_password', None)
                    if not verified:
                        raise ValueError('Your Ranger session has expired. Return Home and sign in again.')
                    change_password(verified, fields[0].text, fields[1].text)
                except (OSError, ValueError) as error:
                    status.text = str(error)
                    return
                self.owner.manager.ranger_password = fields[0].text
                self.refresh_current_password()
                self.owner.manager.get_screen('home').save_lockout_state(0, 0)
                popup.dismiss()
                self.status.text = 'Password changed. Use the new password next time you log in.'

            self.owner.confirm('Change the Ranger password now?', apply)

        save.bind(on_release=submit)
        buttons.add_widget(cancel)
        buttons.add_widget(save)
        content.add_widget(buttons)

        fields[0].focus = True
        popup.open()

