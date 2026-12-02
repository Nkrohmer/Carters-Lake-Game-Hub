"""Full Ranger settings with a themed library and management toolbar."""
from pathlib import Path
from io import BytesIO
from kivy.core.image import Image as CoreImage
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, Line, Ellipse
from kivy.uix.image import Image
from kivy.uix.gridlayout import GridLayout
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.widget import Widget
from core.ui_common import (
    RoundedActionButton as Button, background, text_label, action_button,
    PAPER, SURFACE, INK, MUTED, WATER, FOREST, PALE, TEAL, WHITE, DANGER, LOGO_PATH,
    RANGER_BUTTON_HEIGHT, GAME_HEALTH_BUTTON_HEIGHT,
)
from core.native_file_dialogs import choose_image_file
from SECTIONS.library.game_loader import load_games
from SECTIONS.library.library_health import inspect_library, entry_severity, WARNING_COLOR
from SECTIONS.library.game_management import update_game, set_hidden, save_order, static_artwork_png
from SECTIONS.leaderboard.leaderboard import saved_scores
from SECTIONS.settings.arrange_games import ArrangeGamesPopup
from SECTIONS.settings.kiosk_controls import KioskControlsPopup
from SECTIONS.leaderboard.leaderboard_screen import LeaderboardSettingsPopup


def status_icon_button(kind, color, on_release, size):
    """Square colored button with a canvas-drawn icon (no font glyphs, so it renders on any kiosk)."""
    # RelativeLayout: the icon draws in local coordinates, so it always sits centered on the button.
    holder = RelativeLayout(size_hint_x=None, width=size)
    holder.add_widget(action_button('', on_release, color=color))
    icon = Widget()  # no touch handling, so taps fall through to the button below
    holder.add_widget(icon)
    with icon.canvas:
        Color(1, 1, 1, 1)
        shapes = [Line(width=dp(2.4), cap='round', joint='round') for _ in range(2)]
        dot = Ellipse()

    def draw(*args):
        cx, cy = icon.width / 2, icon.height / 2
        unit = min(icon.width, icon.height) / 2
        dot.size = (0, 0)
        for shape in shapes:
            shape.points = []
        if kind == 'healthy':
            shapes[0].points = [cx - unit * .42, cy, cx - unit * .1, cy - unit * .32, cx + unit * .45, cy + unit * .38]
        elif kind == 'warning':
            shapes[0].points = [cx, cy + unit * .5, cx + unit * .52, cy - unit * .38,
                                cx - unit * .52, cy - unit * .38, cx, cy + unit * .5]
            shapes[1].points = [cx, cy + unit * .2, cx, cy - unit * .08]
            dot.size = (dp(3.5), dp(3.5))
            dot.pos = (cx - dp(1.75), cy - unit * .28)
        else:
            shapes[0].points = [cx, cy + unit * .42, cx, cy - unit * .05]
            dot.size = (dp(4.5), dp(4.5))
            dot.pos = (cx - dp(2.25), cy - unit * .4)

    icon.bind(size=draw)
    draw()
    return holder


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
        # The page stays fixed; each preview list has its own ScrollView.
        body = BoxLayout(orientation='vertical', spacing=dp(14))
        metrics = GridLayout(cols=3, spacing=dp(12), size_hint_y=None, height=dp(112))
        self.overview_metrics = metrics
        self.total_value = self.metric(metrics, 'VALID GAME ENTRIES')
        self.shown_value = self.metric(metrics, 'SHOWN ON HOME')
        self.hidden_value = self.metric(metrics, 'HIDDEN GAMES')
        body.add_widget(metrics)
        self.tools = GridLayout(cols=3, spacing=dp(12), size_hint_y=None, height=dp(64))
        self.tools.add_widget(action_button('Directories', self.open_directory, color=WATER))
        self.tools.add_widget(action_button('Ranger Password', self.open_access, color=WATER))
        self.tools.add_widget(action_button('Refresh Games', self.refresh_games, color=TEAL))
        body.add_widget(self.tools)
        self.status = text_label('Open the Library Hub to manage games or review issues.', 18, MUTED,
                                  size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT))
        body.add_widget(self.status)
        # Two matching panels keep summaries readable without repeating game controls.
        self.management_panels = GridLayout(cols=2, spacing=dp(14))
        leaderboards = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(10))
        background(leaderboards, SURFACE)
        leaderboards.add_widget(text_label('Leaderboard Settings', 25, WATER, bold=True,
                                           size_hint_y=None, height=dp(34)))
        leaderboards.add_widget(text_label('Saved results at a glance', 17, MUTED,
                                           size_hint_y=None, height=dp(26)))
        totals = GridLayout(cols=2, spacing=dp(10), size_hint_y=None, height=dp(100))
        self.score_total = self.metric(totals, 'SAVED RESULTS')
        self.score_games = self.metric(totals, 'GAMES WITH RESULTS')
        leaderboards.add_widget(totals)
        self.leaderboard_summary = text_label('', 16, MUTED, size_hint_y=None, height=dp(26))
        leaderboards.add_widget(self.leaderboard_summary)
        score_scroll = ScrollView(do_scroll_x=False)
        self.score_preview = BoxLayout(orientation='vertical', spacing=dp(8), size_hint_y=None)
        self.score_preview.bind(minimum_height=self.score_preview.setter('height'))
        score_scroll.add_widget(self.score_preview)
        leaderboards.add_widget(score_scroll)
        leaderboards.add_widget(action_button('Open Leaderboard Settings',
            lambda button: self.open_leaderboard(), color=WATER, size_hint_y=None, height=dp(60)))
        self.management_panels.add_widget(leaderboards)

        self.health_panel = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(10))
        background(self.health_panel, SURFACE)
        self.health_panel.add_widget(text_label('Library Health', 25, WATER, bold=True,
                                                size_hint_y=None, height=dp(34)))
        self.health_panel.add_widget(text_label('Review issues or manage your games', 17, MUTED,
                                                size_hint_y=None, height=dp(26)))
        self.health_summary = text_label('', 17, MUTED, size_hint_y=None, height=dp(34))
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

        root.add_widget(body)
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
        self.tools.cols = 2 if narrow else 3
        self.tools.height = dp(128 if narrow else 56 if short else 64)
        self.management_panels.cols = 1 if narrow else 2
        # The two panels share the remaining space instead of extending the page.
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
            self.add_health_notice('Check Directories', 'The game library could not be checked.',
                                   DANGER, on_release=self.open_directory)
            return
        issues = [entry for entry in report['entries'] if entry['issues']]
        severe = sum(entry_severity(entry) == 'severe' for entry in issues)
        warnings = len(issues) - severe
        self.health_summary.text = f'Needs repair: {severe} / Warnings: {warnings} / Checked: {len(report["entries"])}'
        if not report['entries']:
            self.add_health_notice('No games found', 'No game folders were detected.', FOREST)
        # List every game; problem games first (severe, warning, healthy), scanner order kept within groups.
        order = {'severe': 0, 'warning': 1, 'healthy': 2}
        entries = sorted(report['entries'], key=lambda entry: order.get(entry_severity(entry), 2))
        for entry in entries:
            severity = entry_severity(entry)
            row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(GAME_HEALTH_BUTTON_HEIGHT))
            open_health = lambda button, folder=entry['folder']: self.open_game_health(folder)
            row.add_widget(action_button(entry['name'], open_health, color=WATER, font_size=dp(18)))
            # Small status box: red "!" = needs repair, orange triangle = warning, green check = healthy.
            shade = {'severe': DANGER, 'warning': WARNING_COLOR}.get(severity, FOREST)
            row.add_widget(status_icon_button(
                'warning' if severity == 'warning' else 'severe' if severity == 'severe' else 'healthy',
                shade, open_health, dp(GAME_HEALTH_BUTTON_HEIGHT)))
            self.health_preview.add_widget(row)

    def add_health_notice(self, title, message, shade, on_release=None):
        card = BoxLayout(orientation='vertical', padding=dp(12), spacing=dp(8), size_hint_y=None)
        card.bind(minimum_height=card.setter('height'))
        background(card, PAPER)
        if on_release is None:
            card.add_widget(text_label(title, 17, shade, bold=True, size_hint_y=None, height=dp(38)))
        else:
            card.add_widget(action_button(title, on_release, color=shade,
                                          size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT)))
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

    def open_health(self, button):
        popup = KioskControlsPopup(owner=self, section='health')
        popup.bind(on_dismiss=lambda *args: self.refresh())
        popup.open()

    def open_game_health(self, folder):
        KioskControlsPopup(owner=self, section='health', selected_folder=folder).open()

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
        return popup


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
                    try:
                        image.source = source
                        if source and Path(source).suffix.lower() != '.gif':
                            # Load fresh pixels instead of reusing a cached file texture.
                            png_data = static_artwork_png(source)
                            image.texture = CoreImage(BytesIO(png_data), ext='png', nocache=True).texture
                        image.canvas.ask_update()
                    except (OSError, ValueError) as problem:
                        image.source = ''
                        image.texture = None
                        error.text = 'Could not preview image: ' + str(problem)
        name.bind(text=refresh_preview)
        description.bind(text=refresh_preview)

        error = caption('', 0)
        error.bind(text=lambda label, value: setattr(label, 'height', dp(44) if value else 0))
        error.color = DANGER
        for key, title, card in (('thumbnail', 'Thumbnail', home_card), ('details_image', 'Details image / GIF', details_card)):
            row = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(88), spacing=dp(6))
            artwork_buttons = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT))
            choose = Button(text='Replace ' + title, font_size=dp(17), size_hint_y=None, height=dp(RANGER_BUTTON_HEIGHT))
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
