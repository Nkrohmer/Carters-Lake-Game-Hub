"""Full Ranger settings with a themed library and management toolbar."""
from pathlib import Path
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.image import Image
from kivy.uix.gridlayout import GridLayout
from Screens.analytics_screen import (
    RoundedActionButton as Button, background, text_label, action_button,
    PAPER, SURFACE, INK, MUTED, WATER, FOREST, PALE, TEAL, WHITE, DANGER, LOGO_PATH,
)
from native_file_dialogs import choose_image_file
from game_loader import load_games
from library_health import inspect_library, entry_severity, issue_guidance, issue_summary, WARNING_COLOR
from game_management import update_game, set_hidden, save_order
from leaderboard import saved_scores
from Screens.arrange_games import ArrangeGamesPopup
from Screens.kiosk_controls import KioskControlsPopup
from Screens.leaderboard_settings import LeaderboardSettingsPopup


class SettingsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        background(self, PAPER, 0)
        root = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(10))
        header = BoxLayout(padding=dp(18), spacing=dp(18), size_hint_y=None, height=dp(120))
        self.header = header
        background(header, WATER)
        header.add_widget(action_button('< Back', self.go_back, size_hint_x=None, width=dp(100)))
        titles = BoxLayout(orientation='vertical')
        titles.add_widget(text_label('CARTERS LAKE / LAUNCHER MANAGEMENT', 15, PALE))
        self.page_title = text_label('Ranger Settings', 34, WHITE, bold=True)
        titles.add_widget(self.page_title)
        header.add_widget(titles)
        if LOGO_PATH.is_file():
            header.add_widget(Image(source=str(LOGO_PATH), fit_mode='contain', size_hint_x=None, width=dp(110)))
        root.add_widget(header)
        scroll = ScrollView(do_scroll_x=False)
        body = BoxLayout(orientation='vertical', spacing=dp(14), size_hint_y=None)
        body.bind(minimum_height=body.setter('height'))
        metrics = GridLayout(cols=3, spacing=dp(12), size_hint_y=None, height=dp(112))
        self.overview_metrics = metrics
        self.total_value = self.metric(metrics, 'VALID GAME ENTRIES')
        self.shown_value = self.metric(metrics, 'SHOWN ON HOME')
        self.hidden_value = self.metric(metrics, 'HIDDEN GAMES')
        body.add_widget(metrics)
        self.tools = GridLayout(cols=4, spacing=dp(12), size_hint_y=None, height=dp(64))
        self.tools.add_widget(action_button('Directories', self.open_directory, color=WATER))
        self.tools.add_widget(action_button('Arrange Games', self.arrange_games))
        self.tools.add_widget(action_button('Ranger Password', self.open_access, color=WATER))
        self.tools.add_widget(action_button('Refresh Games', self.refresh_games, color=TEAL))
        body.add_widget(self.tools)
        self.status = text_label('Open the Library Hub to manage games or review issues.', 18, MUTED,
                                  size_hint_y=None, height=dp(52))
        body.add_widget(self.status)
        # Two matching panels keep summaries readable without repeating game controls.
        self.management_panels = GridLayout(cols=2, spacing=dp(14), size_hint_y=None)
        leaderboards = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(12))
        background(leaderboards, SURFACE)
        leaderboards.add_widget(text_label('Leaderboard Settings', 25, WATER, bold=True,
                                           size_hint_y=None, height=dp(40)))
        leaderboards.add_widget(text_label('Saved results at a glance', 17, MUTED,
                                           size_hint_y=None, height=dp(30)))
        totals = GridLayout(cols=2, spacing=dp(10), size_hint_y=None, height=dp(104))
        self.score_total = self.metric(totals, 'SAVED RESULTS')
        self.score_games = self.metric(totals, 'GAMES WITH RESULTS')
        leaderboards.add_widget(totals)
        self.leaderboard_summary = text_label('', 16, MUTED, size_hint_y=None, height=dp(32))
        leaderboards.add_widget(self.leaderboard_summary)
        score_scroll = ScrollView(do_scroll_x=False)
        self.score_preview = BoxLayout(orientation='vertical', spacing=dp(8), size_hint_y=None)
        self.score_preview.bind(minimum_height=self.score_preview.setter('height'))
        score_scroll.add_widget(self.score_preview)
        leaderboards.add_widget(score_scroll)
        leaderboards.add_widget(action_button('Open Leaderboard Settings',
            lambda button: self.open_leaderboard(), color=WATER, size_hint_y=None, height=dp(60)))
        self.management_panels.add_widget(leaderboards)

        self.health_panel = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(12))
        background(self.health_panel, SURFACE)
        self.health_panel.add_widget(text_label('Library Health', 25, WATER, bold=True,
                                                size_hint_y=None, height=dp(40)))
        self.health_panel.add_widget(text_label('Review issues or manage your games', 17, MUTED,
                                                size_hint_y=None, height=dp(30)))
        self.health_summary = text_label('', 17, MUTED, size_hint_y=None, height=dp(40))
        self.health_panel.add_widget(self.health_summary)
        self.health_preview = GridLayout(cols=1, spacing=dp(10), size_hint_y=None)
        self.health_preview.bind(minimum_height=self.health_preview.setter('height'))
        health_scroll = ScrollView(do_scroll_x=False)
        health_scroll.add_widget(self.health_preview)
        self.health_panel.add_widget(health_scroll)
        self.health_panel.add_widget(action_button('Library Hub / Game Library', self.open_health,
                                                   color=TEAL, size_hint_y=None, height=dp(60)))
        self.management_panels.add_widget(self.health_panel)
        body.add_widget(self.management_panels)

        scroll.add_widget(body)
        root.add_widget(scroll)
        self.add_widget(root)
        self.bind(width=self.resize_settings, height=self.resize_settings)
        self.resize_settings()

    def metric(self, parent, title):
        card = BoxLayout(orientation='vertical', padding=(dp(12), dp(8)), spacing=dp(6))
        background(card, SURFACE)
        card.add_widget(text_label(title, 13, MUTED, size_hint_y=None, height=dp(24)))
        # Fixed label heights reserve room for the full number, including its edges.
        value = text_label('0', 34, FOREST, bold=True, size_hint_y=None, height=dp(48))
        card.add_widget(value)
        parent.add_widget(card)
        return value

    def resize_settings(self, *args):
        narrow = self.width < dp(850)
        short = self.height < dp(900)
        self.header.height = dp(96 if short else 120)
        self.overview_metrics.height = dp(100 if short else 112)
        self.status.height = dp(36 if short else 52)
        self.tools.cols = 2 if narrow else 4
        self.tools.height = dp(128 if narrow else 56 if short else 64)
        self.management_panels.cols = 1 if narrow else 2
        panel_height = max(dp(400), self.height - dp(380 if short else 440))
        self.management_panels.height = panel_height * 2 + dp(14) if narrow else panel_height
        self.page_title.font_size = dp(28 if narrow else 34)

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        self.games = load_games(include_hidden=True, require_executable=False)
        self.total_value.text = str(len(self.games))
        self.shown_value.text = str(len(load_games()))
        self.hidden_value.text = str(sum(game.get('hidden') is True for game in self.games))
        self.refresh_score_preview()
        self.refresh_health_preview()

    def refresh_score_preview(self):
        """Show counts by game, without exposing player names or adding more buttons."""
        self.score_preview.clear_widgets()
        try:
            results = saved_scores()
            counts = {}
            for result in results:
                game_id = str(result.get('game_id') or 'Unknown game')
                counts[game_id] = counts.get(game_id, 0) + 1
            self.score_total.text = str(len(results))
            self.score_games.text = str(len(counts))
            self.leaderboard_summary.text = 'RESULTS BY GAME' if counts else 'No saved results yet'
            names = {Path(game['folder']).name: game['name'] for game in self.games}
            for game_id, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0].casefold())):
                row = BoxLayout(padding=dp(12), spacing=dp(12), size_hint_y=None, height=dp(62))
                background(row, PAPER)
                row.add_widget(text_label(names.get(game_id, game_id), 18, INK,
                                           shorten=True, shorten_from='right'))
                row.add_widget(text_label(str(count), 24, FOREST, bold=True,
                                           size_hint_x=None, width=dp(80)))
                self.score_preview.add_widget(row)
            if not counts:
                self.score_preview.add_widget(text_label(
                    'Results from supported games will appear here after visitors finish playing.',
                    17, MUTED, size_hint_y=None, height=dp(90)))
        except (OSError, ValueError, TypeError):
            self.score_total.text = '-'
            self.score_games.text = '-'
            self.leaderboard_summary.text = 'Results unavailable'
            self.score_preview.add_widget(text_label('Open Leaderboard Settings for more information.',
                17, MUTED, size_hint_y=None, height=dp(90)))

    def refresh_health_preview(self):
        self.health_preview.clear_widgets()
        try:
            report = inspect_library()
        except (OSError, ValueError) as error:
            report = {'error': str(error), 'entries': []}
        if report['error']:
            self.health_summary.text = 'Library check unavailable'
            self.add_health_notice('Check Directories', 'The game library could not be checked. Open Library Health for details.', DANGER)
            return
        issues = [entry for entry in report['entries'] if entry['issues']]
        severe = sum(entry_severity(entry) == 'severe' for entry in issues)
        warnings = len(issues) - severe
        self.health_summary.text = f'Needs repair: {severe} / Warnings: {warnings} / Checked: {len(report["entries"])}'
        if not issues:
            self.add_health_notice('No issues found' if report['entries'] else 'No games found',
                                   'File checks passed. This does not test game play.' if report['entries'] else
                                   'No game folders were detected.', FOREST)
        # Show blocked games first, while preserving the scanner order within each group.
        issues.sort(key=lambda entry: entry_severity(entry) != 'severe')
        for entry in issues[:4]:
            severe_issue = entry_severity(entry) == 'severe'
            shade = DANGER if severe_issue else WARNING_COLOR
            message = next((message for message in entry['issues']
                            if issue_guidance(message)[0] == 'severe'), entry['issues'][0])
            title = ('NEEDS REPAIR - ' if severe_issue else 'WARNING - ') + entry['name']
            impact = 'Cannot load or start.' if severe_issue else 'Can still run; needs attention.'
            # Keep troubleshooting instructions in the full Library Health view.
            summary = issue_summary(message)
            extra = len(entry['issues']) - 1
            detail = summary + '\n' + impact
            if extra:
                detail += f' {extra} more issue(s).'
            self.add_health_notice(title, detail, shade, folder=entry['folder'])

    def add_health_notice(self, title, message, shade, folder=None):
        card = BoxLayout(orientation='vertical', padding=dp(12), spacing=dp(8), size_hint_y=None)
        card.bind(minimum_height=card.setter('height'))
        background(card, PAPER)
        card.add_widget(action_button(title, lambda button, target=folder: self.open_health(button, selected_folder=target), color=shade,
                                      size_hint_y=None, height=dp(58)))
        label = Label(text=message, color=INK, font_size=dp(16), halign='left',
                      valign='top', size_hint_y=None)
        label.bind(width=lambda widget, width: setattr(widget, 'text_size', (width, None)),
                   texture_size=lambda widget, size: setattr(widget, 'height', size[1] + dp(12)))
        card.add_widget(label)
        self.health_preview.add_widget(card)

    def open_leaderboard(self, game=None):
        LeaderboardSettingsPopup(owner=self, game=game).open()

    def open_directory(self, button):
        popup = KioskControlsPopup(owner=self, section='directory')
        popup.bind(on_dismiss=lambda *args: self.refresh())
        popup.open()

    def open_health(self, button, selected_folder=None):
        popup = KioskControlsPopup(owner=self, section='health', selected_folder=selected_folder)
        popup.bind(on_dismiss=lambda *args: self.refresh())
        popup.open()

    def open_access(self, button):
        KioskControlsPopup(owner=self, section='access').open()

    def refresh_games(self, button):
        self.refresh()
        self.manager.get_screen('home').create_game_cards()
        if self.manager.has_screen('admin'):
            self.manager.get_screen('admin').refresh_library_preview()
        self.status.text = 'Library refreshed. Newly installed games are available on Home.'

    def confirm(self, message, action):
        content = BoxLayout(orientation='vertical', spacing=dp(18), padding=dp(24))
        background(content, SURFACE)
        content.add_widget(text_label('Review your changes', 24, WATER, bold=True, size_hint_y=None, height=dp(40)))
        label = Label(text=message, color=INK, font_size=dp(22), halign='left', valign='middle')
        label.bind(size=lambda widget, size: setattr(widget, 'text_size', size))
        content.add_widget(label)
        buttons = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(14))
        popup = Popup(title='Confirm Changes', title_size=dp(22), content=content, size_hint=(None, None), size=(min(dp(850), Window.width * .92), min(dp(430), Window.height * .85)), auto_dismiss=False, background='', background_color=WATER, title_color=WHITE, separator_color=TEAL)
        cancel = Button(text='Cancel', font_size=dp(19))
        cancel.bind(on_release=lambda b: popup.dismiss())
        apply = Button(text='Confirm Changes', font_size=dp(19))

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
            message = 'Could not save: ' + str(error)
            self.status.text = message
            if editor:
                editor['error'].text = message
            self.refresh()
            return
        if editor:
            editor['popup'].dismiss()
        self.status.text = 'Saved. Home has been refreshed.'
        self.refresh()
        self.manager.get_screen('home').create_game_cards()
        if self.manager.has_screen('admin'):
            self.manager.get_screen('admin').refresh_library_preview()

    def toggle(self, game):
        hidden = game.get('hidden') is not True
        self.confirm(('Hide ' if hidden else 'Show ') + game['name'] + '?', lambda: self.save(lambda: set_hidden(game['folder'], hidden)))

    def arrange_games(self, button):
        games = load_games(include_hidden=True, require_executable=False)

        def request_save(ordered_games, popup):
            self.confirm('Apply this arrangement to the Home launcher?', lambda: self.save(lambda: save_order(ordered_games), {'popup': popup, 'error': popup.status}))
        popup = ArrangeGamesPopup(games=games, on_save=request_save)
        popup.open()


    def edit(self, game):
        # Fit the editor to its overlay; only the description field scrolls for long text.
        content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(10))
        background(content, PAPER)
        heading = BoxLayout(orientation='vertical', padding=dp(6), size_hint_y=None, height=dp(54))
        background(heading, WATER)
        heading.add_widget(text_label('Edit Game', 25, WHITE, bold=True))
        heading.add_widget(text_label('Update visitor text and artwork. Preview changes before saving.', 15, PALE))
        content.add_widget(heading)
        form = BoxLayout(orientation='vertical', spacing=dp(6))
        content.add_widget(form)

        def caption(text, height=24):
            label = Label(text=text, font_size=dp(14), color=INK, halign='left',
                          valign='middle', size_hint_y=None, height=dp(height))
            label.bind(size=lambda item, size: setattr(item, 'text_size', size))
            return label

        sections = BoxLayout(spacing=dp(10))
        form.add_widget(sections)
        text_card = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(6), size_hint_x=.34)
        background(text_card, SURFACE)
        text_card.add_widget(text_label('Game information', 22, WATER, bold=True, size_hint_y=None, height=dp(30)))
        sections.add_widget(text_card)
        text_card.add_widget(caption('Game name (1-120 characters)'))
        name = TextInput(text=game['name'], multiline=False, size_hint_y=None, height=dp(48), font_size=dp(18),
                         background_normal='', background_active='', background_color=PALE,
                         foreground_color=INK, cursor_color=WATER)
        text_card.add_widget(name)
        text_card.add_widget(caption('Description (up to 4000 characters)'))
        description = TextInput(text=game.get('description', ''), multiline=True,
                                font_size=dp(19), padding=(dp(12), dp(12)), background_normal='',
                                background_active='', background_color=PALE,
                                foreground_color=INK, cursor_color=WATER)
        text_card.add_widget(description)


        previews = GridLayout(cols=2, spacing=dp(10), size_hint_x=.66)
        home_card = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(6))
        background(home_card, PAPER, 10)
        home_card.add_widget(text_label('Home Thumbnail', 21, WATER, bold=True, size_hint_y=None, height=dp(30)))
        thumbnail_preview = Image(fit_mode='contain')
        home_card.add_widget(thumbnail_preview)
        home_name = Label(text=game['name'], color=INK, font_size=dp(15), bold=True,
                          shorten=True, shorten_from='right', size_hint_y=None, height=dp(36))
        home_name.bind(size=lambda item, size: setattr(item, 'text_size', size))
        home_card.add_widget(home_name)
        previews.add_widget(home_card)

        details_card = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(5))
        background(details_card, PAPER, 10)
        details_card.add_widget(text_label('Details Image / GIF', 21, WATER, bold=True, size_hint_y=None, height=dp(30)))
        details_image = Image(fit_mode='contain')
        details_card.add_widget(details_image)
        details_name = Label(text=game['name'], color=INK, font_size=dp(15), bold=True,
                             shorten=True, shorten_from='right', size_hint_y=None, height=dp(26))
        details_name.bind(size=lambda item, size: setattr(item, 'text_size', size))
        details_card.add_widget(details_name)
        details_description = Label(text=game.get('description', ''), color=INK, font_size=dp(12),
                                    halign='left', valign='top', shorten=True, shorten_from='right',
                                    size_hint_y=None, height=dp(36))
        details_description.bind(size=lambda item, size: setattr(item, 'text_size', size))
        details_card.add_widget(details_description)
        previews.add_widget(details_card)
        sections.add_widget(previews)

        selected = {'thumbnail': '', 'details_image': ''}
        def refresh_preview(*args):
            draft_name = name.text.strip() or 'Game name'
            home_name.text = details_name.text = draft_name
            details_description.text = description.text
            thumbnail = selected['thumbnail'] or game.get('thumbnail_path', '')
            details = selected['details_image'] or (game.get('details_image_path', '')
                       if game.get('details_image') else thumbnail)
            for image, path in ((thumbnail_preview, thumbnail), (details_image, details)):
                source = str(path) if path and Path(path).is_file() else ''
                if image.source != source:
                    image.source = source
        name.bind(text=refresh_preview)
        description.bind(text=refresh_preview)

        error = caption('', 0)
        error.bind(text=lambda label, value: setattr(label, 'height', dp(44) if value else 0))
        error.color = DANGER
        for key, title, card in (('thumbnail', 'Thumbnail', home_card), ('details_image', 'Details image / GIF', details_card)):
            row = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(84), spacing=dp(6))
            artwork_buttons = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(52))
            choose = Button(text='Replace ' + title, font_size=dp(17), size_hint_y=None, height=dp(52))
            current = Label(text=str(game.get(key) or 'Uses thumbnail'), color=INK,
                            shorten=True, shorten_from='left', font_size=dp(12))
            current.bind(size=lambda item, size: setattr(item, 'text_size', size))
            choose.bind(on_release=lambda b, k=key, label=current: self.choose_image(
                selected, k, label, game['folder'], refresh_preview, error))
            keep = Button(text='Keep current', font_size=dp(15), size_hint_x=.65)
            def restore(b, k=key, label=current):
                selected[k] = ''
                label.text = str(game.get(k) or 'Uses thumbnail')
                error.text = ''
                refresh_preview()
            keep.bind(on_release=restore)
            artwork_buttons.add_widget(choose)
            artwork_buttons.add_widget(keep)
            row.add_widget(current)
            row.add_widget(artwork_buttons)
            card.add_widget(row)
        form.add_widget(caption('Preview only until saved. Original artwork is retained.', 28))
        content.add_widget(error)
        buttons = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(12))
        popup = Popup(title='Edit ' + game['name'], content=content, size_hint=(None, None),
                      auto_dismiss=False, background='', background_color=WATER,
                      title_color=WHITE, separator_color=TEAL)
        def resize_editor(*args):
            popup.size = (Window.width * .95, Window.height * .95)
            # Proportional sections use the available height, without a page scroll.
            sections.orientation = 'horizontal'
            text_card.size_hint_x = .34
            previews.size_hint_x = .66
        resize_editor()
        Window.bind(size=resize_editor)
        def cleanup(*args):
            Window.unbind(size=resize_editor)
            thumbnail_preview.source = ''
            details_image.source = ''
        popup.bind(on_dismiss=cleanup)
        editor = {'popup': popup, 'error': error}
        cancel = Button(text='Cancel')
        cancel.bind(on_release=lambda b: popup.dismiss())
        save = Button(text='Save Changes', font_size=dp(19))
        def request_save(b):
            values = (name.text, description.text, selected['thumbnail'], selected['details_image'])
            self.confirm('Save text and selected artwork for ' + game['name'] + '?',
                         lambda: self.save(lambda: update_game(game['folder'], *values), editor))
        save.bind(on_release=request_save)
        buttons.add_widget(cancel)
        buttons.add_widget(save)
        content.add_widget(buttons)
        refresh_preview()
        popup.open()
        return popup

    def choose_image(self, selected, key, label, folder, on_change=None, feedback=None):
        try:
            chosen = choose_image_file(folder, 'Choose replacement ' + key.replace('_', ' '))
            if not chosen:
                return
            path = Path(chosen)
            if path.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.gif', '.bmp'}:
                raise ValueError('Choose a PNG, JPG, JPEG, GIF, or BMP file.')
            if path.stat().st_size > 50 * 1024 * 1024:
                raise ValueError('Images must be no larger than 50 MB.')
            from PIL import Image as CheckedImage
            with CheckedImage.open(path) as image:
                image.verify()
            selected[key] = str(path)
            label.text = path.name
            if feedback is not None:
                feedback.text = ''
            if on_change is not None:
                on_change()
        except Exception as error:
            message = 'Could not select image: ' + str(error)
            if feedback is not None:
                feedback.text = message
            else:
                self.status.text = message


    def go_back(self, button):
        self.manager.transition.direction = 'right'
        self.manager.current = 'admin'
