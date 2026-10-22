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
from game_management import update_game, set_hidden, save_order
from Screens.arrange_games import ArrangeGamesPopup
from Screens.kiosk_controls import KioskControlsPopup


class SettingsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        background(self, PAPER, 0)
        root = BoxLayout(orientation='vertical', padding=dp(20), spacing=dp(14))
        header = BoxLayout(padding=dp(16), spacing=dp(14), size_hint_y=None, height=dp(100))
        background(header, WATER)
        header.add_widget(action_button('< Back', self.go_back, size_hint_x=None, width=dp(100)))
        titles = BoxLayout(orientation='vertical')
        titles.add_widget(text_label('CARTERS LAKE / LAUNCHER MANAGEMENT', 12, PALE))
        self.page_title = text_label('Ranger Settings', 28, WHITE, bold=True)
        titles.add_widget(self.page_title)
        header.add_widget(titles)
        if LOGO_PATH.is_file():
            header.add_widget(Image(source=str(LOGO_PATH), fit_mode='contain', size_hint_x=None, width=dp(100)))
        root.add_widget(header)
        scroll = ScrollView(do_scroll_x=False)
        body = BoxLayout(orientation='vertical', spacing=dp(14), size_hint_y=None)
        body.bind(minimum_height=body.setter('height'))
        metrics = GridLayout(cols=3, spacing=dp(12), size_hint_y=None, height=dp(100))
        self.total_value = self.metric(metrics, 'VALID GAME ENTRIES')
        self.shown_value = self.metric(metrics, 'SHOWN ON HOME')
        self.hidden_value = self.metric(metrics, 'HIDDEN GAMES')
        body.add_widget(metrics)
        self.tools = GridLayout(cols=4, spacing=dp(12), size_hint_y=None, height=dp(52))
        self.tools.add_widget(action_button('Game Directory', self.open_directory, color=WATER))
        self.tools.add_widget(action_button('Arrange Games', self.arrange_games))
        self.tools.add_widget(action_button('Ranger Password', self.open_access, color=WATER))
        self.tools.add_widget(action_button('Refresh Games', self.refresh_games, color=TEAL))
        body.add_widget(self.tools)
        self.status = text_label('Manage artwork, descriptions, and game visibility below.', 14, MUTED,
                                  size_hint_y=None, height=dp(44))
        body.add_widget(self.status)
        body.add_widget(text_label('Game library', 23, bold=True, size_hint_y=None, height=dp(40)))
        self.rows = BoxLayout(orientation='vertical', spacing=dp(10), size_hint_y=None)
        self.rows.bind(minimum_height=self.rows.setter('height'))
        body.add_widget(self.rows)
        health = BoxLayout(orientation='vertical', padding=dp(18), spacing=dp(10), size_hint_y=None)
        health.bind(minimum_height=health.setter('height'))
        background(health, SURFACE)
        health.add_widget(text_label('Library Health', 22, bold=True, size_hint_y=None, height=dp(34)))
        health.add_widget(text_label('Check missing files, invalid manifests, and games needing attention.',
                                     14, MUTED, size_hint_y=None, height=dp(42)))
        health.add_widget(action_button('Open Library Health', self.open_health, color=TEAL,
                                        size_hint_y=None, height=dp(48)))
        body.add_widget(health)

        scroll.add_widget(body)
        root.add_widget(scroll)
        self.add_widget(root)
        self.bind(width=self.resize_settings)
        self.resize_settings()

    def metric(self, parent, title):
        card = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(8))
        background(card, SURFACE)
        card.add_widget(text_label(title, 12, MUTED))
        value = text_label('0', 28, FOREST, bold=True)
        card.add_widget(value)
        parent.add_widget(card)
        return value

    def resize_settings(self, *args):
        narrow = self.width < dp(850)
        self.tools.cols = 1 if narrow else 4
        self.tools.height = dp(244 if narrow else 52)
        self.page_title.font_size = dp(23 if narrow else 28)

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        self.games = load_games(include_hidden=True, require_executable=False)
        self.total_value.text = str(len(self.games))
        self.shown_value.text = str(len(load_games()))
        self.hidden_value.text = str(sum(game.get('hidden') is True for game in self.games))
        self.rows.clear_widgets()
        if not self.games:
            self.rows.add_widget(text_label('No valid games found. Check Game Directory above or Library Health below.',
                                            16, MUTED, size_hint_y=None, height=dp(90)))
        for game in self.games:
            row = BoxLayout(spacing=dp(12), padding=dp(14), size_hint_y=None, height=dp(118))
            background(row, SURFACE)
            thumbnail = game.get('thumbnail_path', '')
            if thumbnail and Path(thumbnail).is_file():
                row.add_widget(Image(source=thumbnail, fit_mode='contain', size_hint_x=None, width=dp(100)))
            else:
                row.add_widget(text_label('No image', 12, MUTED, size_hint_x=None, width=dp(100)))
            details = BoxLayout(orientation='vertical', spacing=dp(4))
            details.add_widget(text_label(game['name'], 18, bold=True, shorten=True, shorten_from='right'))
            state = 'Hidden' if game.get('hidden') is True else ('Shown on Home' if game['installed'] else 'Executable missing')
            details.add_widget(text_label(state, 13, FOREST if state == 'Shown on Home' else MUTED))
            details.add_widget(text_label(Path(game['folder']).name, 12, MUTED, shorten=True, shorten_from='right'))
            row.add_widget(details)
            actions = BoxLayout(orientation='horizontal', spacing=dp(10), size_hint_x=None, width=dp(270))
            actions.add_widget(action_button('Edit Game', lambda b, g=game: self.edit(g), color=TEAL))
            actions.add_widget(action_button('Show' if game.get('hidden') is True else 'Hide', lambda b, g=game: self.toggle(g)))
            row.add_widget(actions)
            self.rows.add_widget(row)

    def open_directory(self, button):
        popup = KioskControlsPopup(owner=self, section='directory')
        popup.bind(on_dismiss=lambda *args: self.refresh())
        popup.open()

    def open_health(self, button):
        popup = KioskControlsPopup(owner=self, section='health')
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
        # A compact form scrolls on smaller screens instead of filling the display.
        content = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(14))
        background(content, SURFACE)
        scroll = ScrollView(do_scroll_x=False)
        form = BoxLayout(orientation='vertical', spacing=dp(8), size_hint_y=None)
        form.bind(minimum_height=form.setter('height'))
        scroll.add_widget(form)
        content.add_widget(scroll)

        def caption(text, height=24):
            label = Label(text=text, font_size=dp(14), color=INK, halign='left',
                          valign='middle', size_hint_y=None, height=dp(height))
            label.bind(size=lambda item, size: setattr(item, 'text_size', size))
            return label

        form.add_widget(caption('Game name (1-120 characters)'))
        name = TextInput(text=game['name'], multiline=False, size_hint_y=None, height=dp(42),
                         background_normal='', background_active='', background_color=PALE,
                         foreground_color=INK, cursor_color=WATER)
        form.add_widget(name)
        form.add_widget(caption('Description (up to 4000 characters)'))
        description = TextInput(text=game.get('description', ''), multiline=True,
                                size_hint_y=None, height=dp(90), background_normal='',
                                background_active='', background_color=PALE,
                                foreground_color=INK, cursor_color=WATER)
        form.add_widget(description)
        form.add_widget(caption('Live preview - changes are not saved yet'))

        previews = GridLayout(cols=2, spacing=dp(12), size_hint_y=None, height=dp(470))
        home_card = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(6))
        background(home_card, PAPER, 10)
        home_card.add_widget(caption('Home card', 22))
        thumbnail_preview = Image(fit_mode='contain')
        home_card.add_widget(thumbnail_preview)
        home_name = Label(text=game['name'], color=INK, font_size=dp(15), bold=True,
                          shorten=True, shorten_from='right', size_hint_y=None, height=dp(36))
        home_name.bind(size=lambda item, size: setattr(item, 'text_size', size))
        home_card.add_widget(home_name)
        previews.add_widget(home_card)

        details_card = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(5))
        background(details_card, PAPER, 10)
        details_card.add_widget(caption('Game details', 22))
        details_image = Image(fit_mode='contain')
        details_card.add_widget(details_image)
        details_name = Label(text=game['name'], color=INK, font_size=dp(15), bold=True,
                             shorten=True, shorten_from='right', size_hint_y=None, height=dp(26))
        details_name.bind(size=lambda item, size: setattr(item, 'text_size', size))
        details_card.add_widget(details_name)
        details_description = Label(text=game.get('description', ''), color=INK, font_size=dp(12),
                                    halign='left', valign='top', shorten=True, shorten_from='right',
                                    size_hint_y=None, height=dp(48))
        details_description.bind(size=lambda item, size: setattr(item, 'text_size', size))
        details_card.add_widget(details_description)
        previews.add_widget(details_card)
        form.add_widget(previews)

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

        error = caption('', 56)
        for key, title, card in (('thumbnail', 'Thumbnail', home_card), ('details_image', 'Details image / GIF', details_card)):
            row = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(142), spacing=dp(6))
            choose = Button(text='Replace ' + title, font_size=dp(17), size_hint_y=None, height=dp(52))
            current = Label(text=str(game.get(key) or 'Uses thumbnail'), color=INK,
                            shorten=True, shorten_from='left', font_size=dp(12))
            current.bind(size=lambda item, size: setattr(item, 'text_size', size))
            choose.bind(on_release=lambda b, k=key, label=current: self.choose_image(
                selected, k, label, game['folder'], refresh_preview, error))
            keep = Button(text='Keep current', font_size=dp(17), size_hint_y=None, height=dp(48))
            def restore(b, k=key, label=current):
                selected[k] = ''
                label.text = str(game.get(k) or 'Uses thumbnail')
                error.text = ''
                refresh_preview()
            keep.bind(on_release=restore)
            row.add_widget(choose)
            row.add_widget(current)
            row.add_widget(keep)
            card.add_widget(row)
        form.add_widget(caption('Original artwork is retained. New files are copied only after saving.', 40))
        content.add_widget(error)
        buttons = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        popup = Popup(title='Edit ' + game['name'], content=content, size_hint=(None, None),
                      auto_dismiss=False, background='', background_color=WATER,
                      title_color=WHITE, separator_color=TEAL)
        def resize_editor(*args):
            popup.size = (Window.width * .90, Window.height * .94)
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
        save = Button(text='Save changes')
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
