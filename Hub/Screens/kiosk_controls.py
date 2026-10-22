"""Separate Ranger controls with compact, expandable library diagnostics."""
from pathlib import Path
from native_file_dialogs import choose_directory
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.uix.label import Label
from library_health import inspect_library
from hub_config import DEFAULT_GAMES_DIR, get_games_directory, set_games_directory, change_password, verify_password_entry
from Screens.analytics_screen import (
    INK, MUTED, WATER, TEAL, FOREST, PAPER, SURFACE, WHITE, PALE, DANGER, LOGO_PATH,
    background, text_label, action_button, paint_button, RoundedActionButton as Button,
)


def wrapped_label(text, height=65):
    return text_label(text, 15, size_hint_y=None, height=dp(height))


class KioskControlsPopup(Popup):
    def __init__(self, owner, section='directory', **kwargs):
        titles = {'directory': 'Game Directory', 'health': 'Library Health', 'access': 'Ranger Password'}
        if section not in titles:
            raise ValueError('Unknown Ranger controls section.')
        view_title = titles[section]
        super().__init__(title=view_title, size_hint=(None, None),
                         background='', background_color=WATER, title_color=WHITE,
                         separator_color=TEAL, auto_dismiss=False, **kwargs)
        self.section = section
        self.owner = owner
        self.report = None
        self.issues_only = True
        self.expanded = {}
        content = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(12))
        background(content, PAPER)
        header = BoxLayout(size_hint_y=None, height=dp(72), padding=dp(12), spacing=dp(12))
        background(header, WATER)
        header.add_widget(text_label(view_title, 23, WHITE, bold=True))
        if LOGO_PATH.is_file():
            header.add_widget(Image(source=str(LOGO_PATH), fit_mode='contain', size_hint_x=None, width=dp(75)))
        content.add_widget(header)
        self.status = wrapped_label('', 48)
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
        self.action_grid = GridLayout(cols=3, spacing=dp(10), size_hint_y=None, height=dp(48))
        for title, callback, shade in (('Browse', self.browse, WATER), ('Apply Directory', self.apply_directory, FOREST),
                                       ('Reset to Default', self.reset_directory, TEAL)):
            self.action_grid.add_widget(action_button(title, callback, color=shade))
        directory.add_widget(self.action_grid)
        directory.add_widget(wrapped_label('Your game folders and original artwork are kept in place.', 46))

        health_root = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(12))
        background(health_root, SURFACE)
        self.panels['health'] = health_root
        metrics = GridLayout(cols=3, spacing=dp(10), size_hint_y=None, height=dp(90))
        self.folder_value = self.metric(metrics, 'GAME FOLDERS')
        self.home_value = self.metric(metrics, 'ON HOME')
        self.issue_value = self.metric(metrics, 'NEED ATTENTION')
        health_root.add_widget(metrics)
        controls = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        self.refresh_button = action_button('Refresh Library', self.refresh_library, color=TEAL)
        controls.add_widget(self.refresh_button)
        self.filter_button = action_button('Show All Games', self.toggle_health_filter, color=WATER)
        controls.add_widget(self.filter_button)
        health_root.add_widget(controls)
        health_scroll = ScrollView(do_scroll_x=False)
        self.health_rows = BoxLayout(orientation='vertical', spacing=dp(10), size_hint_y=None)
        self.health_rows.bind(minimum_height=self.health_rows.setter('height'))
        health_scroll.add_widget(self.health_rows)
        health_root.add_widget(health_scroll)
        health_root.add_widget(text_label('Checks cover manifests and file presence, not game execution.', 12, MUTED,
                                          size_hint_y=None, height=dp(32)))

        access_scroll, access = self.tab_panel('access')
        access.add_widget(text_label('Ranger password', 22, bold=True, size_hint_y=None, height=dp(40)))
        self.current_password_label = wrapped_label('', 110)
        self.current_password_label.font_size = dp(22)
        access.add_widget(self.current_password_label)
        access.add_widget(action_button('Reset / Change Ranger Password', self.password_form, size_hint_y=None, height=dp(68)))
        content.add_widget(action_button('Done', lambda button: self.dismiss(), size_hint_y=None, height=dp(48)))
        self.content = content
        Window.bind(size=self.resize_controls)
        self.bind(on_dismiss=self.cleanup_controls)
        self.resize_controls()
        self.refresh_directory()
        self.refresh_current_password()
        self.show_tab(section)
        if section == 'health':
            self.refresh_library()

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
        # Password controls use a compact dialog rather than the full library view.
        if self.section == 'access':
            self.size = (min(dp(900), Window.width * .92), min(dp(580), Window.height * .86))
        else:
            self.size = (min(dp(1320), Window.width * .92), Window.height * .90)
        narrow = self.width < dp(700)
        self.action_grid.cols = 1 if narrow else 3
        self.action_grid.height = dp(164 if narrow else 48)

    def cleanup_controls(self, *args):
        Window.unbind(size=self.resize_controls)
        Clock.unschedule(self.perform_refresh)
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

    def render_health(self):
        self.health_rows.clear_widgets()
        self.filter_button.text = 'Show All Games' if self.issues_only else 'Issues Only'
        if not self.report:
            return
        if self.report['error']:
            self.health_rows.add_widget(wrapped_label(self.report['error'], 110))
            return
        entries = [entry for entry in self.report['entries'] if entry['issues'] or not self.issues_only]
        if not entries:
            message = 'No issues found. Choose Show All Games to review the library.' if self.report['entries'] else 'No game folders found. Check the Directory tab.'
            self.health_rows.add_widget(wrapped_label(message, 90))
        for entry in entries:
            block = BoxLayout(orientation='vertical', spacing=dp(6), padding=dp(10), size_hint_y=None)
            block.bind(minimum_height=block.setter('height'))
            background(block, PAPER, 10)
            state = f"{len(entry['issues'])} issue(s)" if entry['issues'] else ('Hidden' if entry['hidden'] else 'Ready')
            heading = action_button(entry['name'] + ' / ' + state, lambda b: None,
                                     color=WATER, size_hint_y=None, height=dp(60))
            block.add_widget(heading)
            details = Label(text='\n'.join('- ' + issue for issue in entry['issues']) if entry['issues'] else 'No missing files or manifest issues detected.',
                            color=INK, font_size=dp(14), halign='left', valign='top', size_hint_y=None)
            details.bind(width=lambda label, width: setattr(label, 'text_size', (width, None)),
                         texture_size=lambda label, size: setattr(label, 'height', max(dp(44), size[1] + dp(12))))
            key = entry['folder']
            if self.expanded.get(key, bool(entry['issues'])):
                block.add_widget(details)
            def toggle(b, container=block, label=details, folder=key):
                is_open = label.parent is container
                self.expanded[folder] = not is_open
                if is_open:
                    container.remove_widget(label)
                else:
                    container.add_widget(label)
            heading.bind(on_release=toggle)
            self.health_rows.add_widget(block)

    def perform_refresh(self, dt):
        try:
            self.report = inspect_library()
            self.folder_value.text = str(len(self.report['entries']))
            self.home_value.text = str(self.report['ready'])
            count = sum(bool(entry['issues']) for entry in self.report['entries'])
            self.issue_value.text = str(count)
            self.render_health()
            self.owner.refresh()
            self.owner.manager.get_screen('home').create_game_cards()
            self.status.text = 'Library unavailable. Open Library Health for details.' if self.report['error'] else f'Library refreshed / {count} game folders need attention.'
            self.owner.status.text = self.status.text
        except Exception:
            self.status.text = 'Refresh failed. Check folder permissions and try again.'
        finally:
            self.refresh_button.disabled = False

    def refresh_current_password(self):
        cached = getattr(self.owner.manager, 'ranger_password', None)
        stored = self.owner.manager.get_screen('home').read_password()
        if cached and verify_password_entry(cached, stored):
            self.current_password_label.text = 'Current Ranger password: ' + cached
        else:
            self.current_password_label.text = 'Current password unavailable in this session. Return Home and sign in again to display it.'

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

    def refresh_library(self, button=None):
        self.refresh_button.disabled = True
        self.status.text = 'Scanning the saved games directory...'
        Clock.unschedule(self.perform_refresh)
        Clock.schedule_once(self.perform_refresh, 0)

    def password_form(self, button):
        content = BoxLayout(orientation='vertical', spacing=10, padding=12)
        background(content, SURFACE)
        current = wrapped_label(self.current_password_label.text, 70)
        current.font_size = dp(21)
        content.add_widget(current)
        fields = []
        for title in ('New password', 'Confirm new password'):
            label = wrapped_label(title, 30)
            label.font_size = dp(18)
            content.add_widget(label)
            field = TextInput(password=False, multiline=False, size_hint_y=None, height=dp(60), font_size=dp(22), background_normal='', background_active='', background_color=PALE, foreground_color=INK, cursor_color=WATER)
            fields.append(field)
            content.add_widget(field)
        content.add_widget(wrapped_label('Use 4-64 characters supported by the Home login keyboard.'))
        status = wrapped_label('')
        content.add_widget(status)
        buttons = BoxLayout(size_hint_y=None, height=55, spacing=10)
        popup = Popup(title='Reset / Change Ranger Password', content=content, size_hint=(None, None), size=(min(dp(900), Window.width * .92), min(dp(680), Window.height * .92)), auto_dismiss=False, background='', background_color=WATER, title_color=WHITE, separator_color=TEAL)

        def clear(*args):
            for field in fields:
                field.text = ''
        popup.bind(on_dismiss=clear)
        popup.bind(on_dismiss=lambda *args: setattr(current, 'text', ''))
        cancel = Button(text='Cancel')
        cancel.bind(on_release=lambda b: popup.dismiss())
        save = Button(text='Set New Password', font_size=dp(19))

        def submit(b):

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
        popup.open()
