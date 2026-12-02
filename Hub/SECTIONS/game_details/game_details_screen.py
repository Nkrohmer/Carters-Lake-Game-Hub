
# ============================================================
# GAME DETAILS SCREEN
# Shows game information, launches games, and tracks sessions.
# Compatible with Windows and macOS.
# ============================================================

import ctypes
import os
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Line
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.image import AsyncImage, Image
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.video import Video
from kivy.uix.scrollview import ScrollView

from SECTIONS.game_details.game_details_effects import BubblePanel, BubbleZoomTransition
from SECTIONS.game_details.profanity_filter import is_name_blocked, display_name
from SECTIONS.analytics.analytics import save_game_session
from SECTIONS.library.game_loader import game_artwork_path
from SECTIONS.leaderboard.leaderboard import prepare_session, session_environment, collect_result, rankings


# ------------------------------------------------------------
# PLATFORM SETTINGS
# ------------------------------------------------------------

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"

# exit_overlay.py is located in the Hub folder.
import paths

EXIT_OVERLAY_SCRIPT = str(paths.EXIT_OVERLAY_SCRIPT)

HUB_DIR = str(paths.HUB_DIR)
BACKGROUND_FILE = str(paths.TEMP_BACKGROUND_BLUR)

# Same look as the home screen buttons and panels.
PANEL_COLOR = (0.10, 0.11, 0.13, 0.80)
PANEL_COLOR_DOWN = (0.25, 0.27, 0.31, 0.90)
PANEL_RADIUS = 8

class PreviewVideo(Video):
    """Video that does not try to load its .mp4 source as a still image
    (Kivy's Image base class does, then logs a harmless 'Error loading')."""

    def texture_update(self, *args):
        pass


SHOW_EXIT_BUTTON_DELAY = 5
BRING_TO_FRONT_INTERVAL = 1.0
MAX_FRONT_ATTEMPTS = 120  # seconds to wait for a slow game (30-60 s loads) to show a window
FRONT_SETTLE_ATTEMPTS = 10  # keep re-raising this long after the window first appears

# A running game is closed after this many seconds with no touch, mouse or
# keyboard input anywhere on the machine, so the kiosk never sits on a game.
GAME_INACTIVITY_TIMEOUT = 60
GAME_IDLE_CHECK_INTERVAL = 5


# ------------------------------------------------------------
# WINDOWS WINDOW MANAGEMENT
# Only initialize Windows APIs when running on Windows.
# ------------------------------------------------------------

user32 = None
WNDENUMPROC = None

if IS_WINDOWS:
    user32 = ctypes.windll.user32

    SW_SHOW = 5
    HWND_TOP = 0
    SWP_NOSIZE = 0x0001
    SWP_NOMOVE = 0x0002
    SWP_SHOWWINDOW = 0x0040
    HWND_TOPMOST = -1
    VK_MENU = 0x12
    KEYEVENTF_KEYUP = 0x0002

    user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    user32.ShowWindow.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
    ]
    user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
    user32.BringWindowToTop.argtypes = [ctypes.c_void_p]
    user32.GetWindowThreadProcessId.restype = ctypes.c_ulong
    user32.GetForegroundWindow.restype = ctypes.c_void_p

    user32.GetWindowThreadProcessId.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_ulong),
    ]

    user32.SetWindowPos.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint,
    ]

    WNDENUMPROC = ctypes.WINFUNCTYPE(
        ctypes.c_bool,
        ctypes.c_void_p,
        ctypes.c_void_p,
    )


def find_window_for_pid(pid):
    """Find the visible Windows window belonging to a process."""

    if not IS_WINDOWS:
        return None

    found = []

    def check(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            owner = ctypes.c_ulong()

            user32.GetWindowThreadProcessId(
                hwnd,
                ctypes.byref(owner),
            )

            if owner.value == pid:
                found.append(hwnd)
                return False

        return True

    user32.EnumWindows(WNDENUMPROC(check), 0)

    return found[0] if found else None


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def seconds_since_last_input():
    """Seconds since the last touch/mouse/keyboard input system-wide (Windows).

    Games are separate processes, so the Hub cannot see their input events;
    Windows tracks the last input for the whole session. Returns 0 if unknown.
    """

    if not IS_WINDOWS:
        return 0

    try:
        info = _LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(_LASTINPUTINFO)

        if not user32.GetLastInputInfo(ctypes.byref(info)):
            return 0

        now = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
        return ((now - info.dwTime) & 0xFFFFFFFF) / 1000.0

    except Exception:
        return 0


def raise_window(hwnd):
    """Bring a game window above the Hub and give it focus (Windows).

    Windows often refuses SetForegroundWindow from a background process, so the
    window is also made topmost (it then stays above the Hub, which is not
    topmost) and a tapped Alt key plus thread attachment let the focus change
    through.
    """

    if not IS_WINDOWS or hwnd is None:
        return

    user32.ShowWindow(hwnd, SW_SHOW)

    # Topmost first: this alone keeps the game visible over the Hub.
    user32.SetWindowPos(
        hwnd,
        HWND_TOPMOST,
        0,
        0,
        0,
        0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
    )

    # A synthetic Alt press lifts the foreground lock.
    try:
        user32.keybd_event(VK_MENU, 0, 0, 0)
        user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
    except Exception:
        pass

    # Share input state with the current foreground window's thread.
    attached = False
    this_thread = ctypes.windll.kernel32.GetCurrentThreadId()
    fore_thread = 0

    try:
        fore = user32.GetForegroundWindow()
        if fore:
            fore_thread = user32.GetWindowThreadProcessId(fore, None)
        if fore_thread and fore_thread != this_thread:
            attached = bool(
                user32.AttachThreadInput(this_thread, fore_thread, True)
            )

        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)

    finally:
        if attached:
            user32.AttachThreadInput(this_thread, fore_thread, False)


# ------------------------------------------------------------
# PANEL STYLING (matches home_screen.py)
# ------------------------------------------------------------

def add_rounded_background(widget, color, radius=PANEL_RADIUS):
    """Draw a rounded, colored rectangle behind a widget."""

    with widget.canvas.before:
        color_instr = Color(*color)
        rect = RoundedRectangle(
            pos=widget.pos,
            size=widget.size,
            radius=[radius] if isinstance(radius, (int, float)) else radius,
        )

    def update(*args):
        rect.pos = widget.pos
        rect.size = widget.size

    widget.bind(pos=update, size=update)
    return color_instr


class PanelButton(Button):
    """Flat, dark, semi-transparent rounded button."""

    def __init__(self, **kwargs):
        radius = kwargs.pop("radius", PANEL_RADIUS)
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("color", (1, 1, 1, 1))
        super().__init__(**kwargs)

        self._color_instr = add_rounded_background(
            self,
            PANEL_COLOR,
            radius=radius,
        )
        self.bind(
            on_press=self._on_press_style,
            on_release=self._on_release_style,
        )

    def _on_press_style(self, *args):
        self._color_instr.rgba = PANEL_COLOR_DOWN

    def _on_release_style(self, *args):
        self._color_instr.rgba = PANEL_COLOR


class OptionButton(PanelButton):
    """Rounded choice button that stays highlighted while selected."""

    ACCENT = (0.20, 0.68, 0.66, 1)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected = False

    def set_selected(self, selected):
        self.selected = selected
        self._color_instr.rgba = self.ACCENT if selected else PANEL_COLOR

    def _on_press_style(self, *args):
        if not self.selected:
            self._color_instr.rgba = PANEL_COLOR_DOWN

    def _on_release_style(self, *args):
        self._color_instr.rgba = self.ACCENT if self.selected else PANEL_COLOR


# ------------------------------------------------------------
# CARters LAKE GAME LOADING OVERLAY
# ------------------------------------------------------------

class LakeRipple(Widget):
    """Subtle expanding water rings using the Home screen's lake palette."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.phase = 0.0
        with self.canvas:
            self.ripple_colors = [Color(.48, .86, .86, .42) for _ in range(3)]
            self.ripple_lines = [Line(circle=(0, 0, 1), width=dp(1.6)) for _ in range(3)]
            self.center_color = Color(.42, .82, .80, .9)
            self.center_dot = Line(circle=(0, 0, dp(4)), width=dp(2))
        self.bind(pos=self.redraw, size=self.redraw)
        self._event = None
        self.redraw()

    def start(self):
        if self._event is None:
            self._event = Clock.schedule_interval(self.advance, 1 / 30)

    def stop(self):
        if self._event is not None:
            self._event.cancel()
            self._event = None

    def advance(self, dt):
        self.phase = (self.phase + dt * .48) % 1.0
        self.redraw()

    def redraw(self, *args):
        cx, cy = self.center
        max_radius = max(dp(12), min(self.width, self.height) * .40)
        for index, (color, ring) in enumerate(zip(self.ripple_colors, self.ripple_lines)):
            progress = (self.phase + index / 3.0) % 1.0
            radius = dp(5) + progress * max_radius
            color.a = .48 * (1.0 - progress)
            ring.circle = (cx, cy, radius)
        self.center_dot.circle = (cx, cy, dp(4))


class LakeLoadingOverlay(FloatLayout):
    """Carters Lake-themed loading overlay shown while a game starts."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.started_at = None
        self._timer = None
        # Track visibility separately: opacity=0 does not disable touch dispatch.
        self._is_showing = False
        self.opacity = 0
        self.disabled = True

        with self.canvas.before:
            self.shade_color = Color(.015, .075, .095, .91)
            self.shade = RoundedRectangle(pos=self.pos, size=self.size, radius=[0])
        self.bind(pos=self._update_shade, size=self._update_shade)

        self.card = BoxLayout(
            orientation='vertical',
            spacing=dp(8),
            padding=(dp(28), dp(22)),
            size_hint=(.72, .54),
            pos_hint={'center_x': .5, 'center_y': .5},
        )
        with self.card.canvas.before:
            self.card_fill_color = Color(.035, .15, .19, .98)
            self.card_fill = RoundedRectangle(pos=self.card.pos, size=self.card.size,
                                               radius=[dp(28)])
            self.card_edge_color = Color(.25, .70, .72, .82)
            self.card_edge = Line(rounded_rectangle=(0, 0, 1, 1, dp(28)), width=dp(1.35))
        self.card.bind(pos=self._update_card, size=self._update_card)

        self.ripple = LakeRipple(size_hint=(1, .38))
        self.card.add_widget(self.ripple)
        self.heading = Label(
            text='GETTING YOUR GAME READY',
            color=(.80, .96, .94, 1),
            bold=True,
            font_size=dp(23),
            size_hint_y=None,
            height=dp(38),
            halign='center',
            valign='middle',
        )
        self.heading.bind(size=lambda label, size: setattr(label, 'text_size', size))
        self.card.add_widget(self.heading)
        self.game_label = Label(
            text='', color=(1, 1, 1, 1), bold=True, font_size=dp(20),
            size_hint_y=None, height=dp(34), halign='center', valign='middle',
        )
        self.game_label.bind(size=lambda label, size: setattr(label, 'text_size', size))
        self.card.add_widget(self.game_label)
        self.wait_label = Label(
            text='Hang tight! Your lake adventure is loading...',
            color=(.68, .86, .86, 1), font_size=dp(16),
            size_hint_y=None, height=dp(30), halign='center', valign='middle',
        )
        self.wait_label.bind(size=lambda label, size: setattr(label, 'text_size', size))
        self.card.add_widget(self.wait_label)
        self.elapsed_label = Label(
            text='This may take a moment', color=(.52, .77, .78, 1),
            font_size=dp(14), size_hint_y=None, height=dp(26),
            halign='center', valign='middle',
        )
        self.elapsed_label.bind(size=lambda label, size: setattr(label, 'text_size', size))
        self.card.add_widget(self.elapsed_label)
        self.add_widget(self.card)

    def on_touch_down(self, touch):
        # When hidden, let touches pass through to the Game Details screen.
        # While visible, consume touches so the launch overlay is modal.
        return bool(self._is_showing)

    def on_touch_move(self, touch):
        return bool(self._is_showing)

    def on_touch_up(self, touch):
        return bool(self._is_showing)

    def _update_shade(self, *args):
        self.shade.pos = self.pos
        self.shade.size = self.size

    def _update_card(self, *args):
        self.card_fill.pos = self.card.pos
        self.card_fill.size = self.card.size
        self.card_edge.rounded_rectangle = (*self.card.pos, *self.card.size, dp(28))

    def show(self, game_name):
        self.game_label.text = game_name or 'Your game'
        self.elapsed_label.text = 'This may take a moment'
        self.started_at = time.time()
        self._is_showing = True
        self.opacity = 1
        self.disabled = False
        self.ripple.start()
        if self._timer is not None:
            self._timer.cancel()
        self._timer = Clock.schedule_interval(self._update_elapsed, .5)

    def _update_elapsed(self, dt):
        if self.started_at is not None:
            elapsed = int(time.time() - self.started_at)
            self.elapsed_label.text = f'Loading... {elapsed} seconds'

    def hide(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self.ripple.stop()
        self.started_at = None
        self._is_showing = False
        self.opacity = 0
        self.disabled = True


# ------------------------------------------------------------
# GAME DETAILS SCREEN
# ------------------------------------------------------------

class GameDetailsScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.current_game = None
        self.game_running = False
        self.game_process = None
        self.overlay_process = None
        self.front_attempts = 0
        self.game_launch_time = 0
        self.game_window_seen = None
        self.front_went_home = False
        self.settle_attempts = 0

        # Use the Home screen's background, dark translucent cards and white text.
        add_rounded_background(self, (0.03, 0.10, 0.13, 1), radius=0)
        backdrop_image = BACKGROUND_FILE if os.path.isfile(BACKGROUND_FILE) else os.path.join(HUB_DIR, 'assets', 'temp_background.png')
        if os.path.isfile(backdrop_image):
            self.add_widget(Image(source=backdrop_image, fit_mode='cover'))
        root = BoxLayout(orientation='vertical', padding=(dp(28), dp(24)), spacing=dp(12))
        top = BoxLayout(spacing=dp(18), size_hint_y=None, height=dp(58))
        # No full-width dark banner; the bubble provides a unified reading surface.
        back = PanelButton(text='< Back', size_hint_x=None, width=dp(120), font_size=dp(20), radius=dp(28))
        back.bind(on_release=self.go_back)
        top.add_widget(back)
        root.add_widget(top)

        self.details_columns = BoxLayout(spacing=dp(18))
        self.game_panel = BubblePanel(orientation='vertical', padding=(dp(46), dp(40)),
                                   spacing=dp(12), size_hint_x=.64)
        # Title, image, description and Play all belong to the same safe interior.
        self.game_title = Label(text='Game', font_size=dp(30), bold=True,
                                halign='center', valign='middle', shorten=True,
                                shorten_from='right', size_hint_y=None, height=dp(54))
        self.game_title.bind(size=lambda label, size: setattr(label, 'text_size', size))
        self.game_panel.add_widget(self.game_title)

        # Poster image sits underneath; the looping preview clip fades in
        # over it once its first frame is ready (no spinner, no blank flash).
        media = FloatLayout(size_hint_y=.65)
        # FloatLayout only positions children that have a pos_hint.
        self.game_image = AsyncImage(fit_mode='contain', pos_hint={'x': 0, 'y': 0})
        media.add_widget(self.game_image)
        self.game_video = PreviewVideo(fit_mode='contain', state='stop',
                                options={'eos': 'loop'}, volume=0, opacity=0,
                                pos_hint={'x': 0, 'y': 0})
        self.game_video.bind(texture=self._video_texture_changed)
        media.add_widget(self.game_video)
        self.game_panel.add_widget(media)
        about = Label(text='ABOUT THIS GAME', color=(.72, .86, .85, 1),
                      font_size=dp(14), bold=True, size_hint_y=None, height=dp(26))
        self.game_panel.add_widget(about)
        self.game_description = Label(text='', color=(1, 1, 1, 1), font_size=dp(21),
                                      halign='center', valign='middle', size_hint_y=None)
        self.game_description.bind(size=self.update_description_text,
            texture_size=lambda label, size: setattr(label, 'height', max(self.description_viewport.height if hasattr(self, 'description_viewport') else dp(36), size[1])))
        description_scroll = ScrollView(do_scroll_x=False, size_hint_y=.35)
        self.description_viewport = description_scroll
        self._description_fit = Clock.create_trigger(self.fit_description, 0)
        description_scroll.bind(size=self._description_fit)
        self.game_description.bind(text=self._description_fit)
        description_scroll.add_widget(self.game_description)
        self.game_panel.add_widget(description_scroll)
        play = PanelButton(text='PLAY GAME', font_size=dp(24), bold=True,
                           size_hint_y=None, height=dp(64), radius=dp(32))
        play.bind(on_release=self.play_game)
        self.game_panel.add_widget(play)
        self.details_columns.add_widget(self.game_panel)

        self.leaderboard_panel = BubblePanel(phase=2, orientation='vertical', padding=(dp(46), dp(40)),
                                          spacing=dp(12), size_hint_x=.36)
        self.leaderboard_panel.add_widget(Label(text='LEADERBOARD', font_size=dp(24),
            bold=True, color=(1, 1, 1, 1), size_hint_y=None, height=dp(42)))
        self.ranking_description = Label(text='', font_size=dp(16), color=(.72, .86, .85, 1),
                                         size_hint_y=None, height=dp(48), halign='center', valign='middle')
        self.ranking_description.bind(size=lambda label, size: setattr(label, 'text_size', size))
        self.leaderboard_panel.add_widget(self.ranking_description)
        ranking_scroll = ScrollView(do_scroll_x=False)
        self.ranking_rows = BoxLayout(orientation='vertical', spacing=dp(10), size_hint_y=None)
        self.ranking_rows.bind(minimum_height=self.ranking_rows.setter('height'))
        self.ranking_viewport = ranking_scroll
        ranking_scroll.bind(height=self.resize_score_rows)
        ranking_scroll.add_widget(self.ranking_rows)
        self.leaderboard_panel.add_widget(ranking_scroll)
        self.leaderboard_panel.add_widget(Label(text='Top 10 highlighted / Scroll for all saved results',
            font_size=dp(13), color=(.72, .86, .85, 1), size_hint_y=None, height=dp(32)))
        self.details_columns.add_widget(self.leaderboard_panel)
        root.add_widget(self.details_columns)
        self.add_widget(root)
        self.loading_overlay = LakeLoadingOverlay()
        self.add_widget(self.loading_overlay)
        self.bind(size=self.resize_details)
        self.resize_details()

    def resize_details(self, *args):
        # Stack only for portrait displays; landscape kiosks show both cards together.
        portrait = self.width < dp(850) and self.height > self.width
        self.details_columns.orientation = 'vertical' if portrait else 'horizontal'
        self.game_panel.size_hint_x = 1 if portrait else .64
        self.leaderboard_panel.size_hint_x = 1 if portrait else .36
        self.game_panel.size_hint_y = .62 if portrait else 1
        self.leaderboard_panel.size_hint_y = .38 if portrait else 1
        self.game_title.font_size = dp(24 if self.width < dp(1000) else 30)

    def fit_description(self, *args):
        # Fill short descriptions generously; retain reading access for very long text.
        width = max(dp(40), self.description_viewport.width - dp(12))
        height = max(dp(30), self.description_viewport.height - dp(8))
        chosen = dp(16)
        for size in range(34, 15, -1):
            measured = CoreLabel(text=self.game_description.text, font_size=dp(size),
                                 font_name=self.game_description.font_name,
                                 text_size=(width, None), halign='center')
            measured.refresh()
            if (measured.texture.size[1] if measured.texture else 0) <= height:
                chosen = dp(size)
                break
        self.game_description.font_size = chosen
        self.game_description.text_size = (width, None)
        self.game_description.height = max(self.description_viewport.height,
                                           self.game_description.texture_size[1])

    def refresh_leaderboard(self):
        self.ranking_rows.clear_widgets()
        self.ranking_description.text = ''
        scores = []
        try:
            config, scores = rankings(self.current_game['folder'], limit=None)
            if not config.get('enabled'):
                scores = []
        except (OSError, ValueError, TypeError, KeyError):
            scores = []
        if not scores:
            message = Label(text='Leaderboards are not available at this time.', font_size=dp(21),
                            color=(.87, .93, .92, 1), halign='center', valign='middle',
                            size_hint_y=None, height=dp(150))
            message.bind(size=lambda label, size: setattr(label, 'text_size', size))
            self.ranking_rows.add_widget(message)
            return
        metric = config['metric']
        timed = metric == 'completion_time_seconds'
        rule = 'Lowest wins' if config['direction'] == 'lower' else 'Highest wins'
        self.ranking_description.text = ('Finish time / ' if timed else 'Score / ') + rule + f' / {len(scores)} saved'
        for place, score in enumerate(scores, start=1):
            if place == 11:
                self.ranking_rows.add_widget(Label(text='MORE SAVED RESULTS', color=(.72, .86, .85, 1),
                    font_size=dp(13), size_hint_y=None, height=dp(32)))
            value = (f"{score[metric]:,.3f}".rstrip('0').rstrip('.') + ' sec'
                     if timed else f"{score[metric]:,}")
            row = BoxLayout(padding=(dp(10), dp(4)), spacing=dp(10),
                            size_hint_y=None, height=dp(64))
            shade = (.10, .30, .32, .94) if place <= 10 else (.12, .17, .20, .88)
            add_rounded_background(row, shade, radius=dp(10))
            row.add_widget(Label(text=str(place).zfill(2), font_size=dp(19),
                                 color=(.72, .86, .85, 1), size_hint_x=None, width=dp(44)))
            player = display_name(score.get('player_code'))
            row.add_widget(Label(text=player, font_size=dp(19), bold=True,
                                 color=(.87, .97, .96, 1), size_hint_x=None, width=dp(60)))
            row.add_widget(Label(text=value, font_size=dp(23), bold=True,
                                 color=(1, 1, 1, 1), shorten=True))
            row.is_score_row = True
            self.ranking_rows.add_widget(row)
        self.resize_score_rows()

    def resize_score_rows(self, *args):
        height = max(dp(36), min(dp(64), self.ranking_viewport.height / 10 - dp(10)))
        for row in self.ranking_rows.children:
            if getattr(row, 'is_score_row', False):
                row.height = height

    def on_pre_enter(self, *args):
        self.game_panel.start()
        self.leaderboard_panel.start()
        if self.current_game:
            self.refresh_leaderboard()
        self.start_video()

    def on_leave(self, *args):
        self.game_panel.stop()
        self.leaderboard_panel.stop()
        self.stop_video()

    def _video_texture_changed(self, video, texture):
        video.opacity = 1 if texture else 0


    def start_video(self):
        path = (self.current_game or {}).get('details_video_path', '')
        self.stop_video()
        if not path or not os.path.isfile(path):
            return
        try:
            self.game_video.source = path
            self.game_video.state = 'play'
        except Exception as error:
            print('Details video failed, showing image:', error)
            self.stop_video()
            self.game_image.opacity = 1
            self.show_poster()

    def stop_video(self):
        try:
            self.game_video.state = 'stop'
            self.game_video.unload()
            # Clear the source: re-assigning the same path later would not
            # trigger a reload, so the clip would never play a second time.
            self.game_video.source = ''
        except Exception:
            pass
        self.game_video.opacity = 0

    def has_video(self, game_info):
        path = (game_info or {}).get('details_video_path', '')
        return bool(path) and os.path.isfile(path)

    def show_poster(self):
        """Old details image/GIF; only used when a game has no video."""
        image_path = game_artwork_path(self.current_game or {}, details=True)
        if image_path:
            self.game_image.source = image_path
            self.game_image.reload()
        else:
            self.game_image.source = ''
        self.game_image.opacity = 1 if image_path else 0

    # --------------------------------------------------------
    # DISPLAY GAME INFORMATION
    # --------------------------------------------------------

    def show_game(self, game_info):

        self.current_game = game_info
        self.refresh_leaderboard()

        self.game_title.text = game_info.get(
            "name",
            "Unknown Game",
        )

        self.game_description.text = game_info.get(
            "description",
            "",
        )

        # Games with a preview clip skip the old image/GIF entirely (the
        # files stay on disk; remove "details_video" to use them again).
        # An Image with no texture draws a solid white box, so hide it
        # whenever the video is what we are showing.
        if self.has_video(game_info):
            self.game_image.source = ""
            self.game_image.opacity = 0
        else:
            self.game_image.opacity = 1
            self.show_poster()

    def update_description_text(self, label, size):

        label.text_size = (
            label.width,
            None,
        )

    def go_back(self, button):
        manager = self.manager
        if manager.transition.is_active:
            return
        previous = manager.transition
        transition = BubbleZoomTransition(reverse=True, duration=.48)

        def restore(*args):
            transition.unbind(on_complete=restore)
            if manager.transition is transition:
                manager.transition = previous

        transition.bind(on_complete=restore)
        manager.transition = transition
        manager.current = 'home'

    # --------------------------------------------------------
    # LAUNCH GAME
    # --------------------------------------------------------

    def play_game(self, button):
        """Collect visitor analytics before launching the selected game."""

        if self.game_running:
            print("A game is already running.")
            return

        if not self.current_game:
            print("No game selected.")
            return

        game_name = self.current_game.get("name", "Unknown Game")
        executable_name = self.current_game.get("executable", "")
        game_folder = self.current_game.get("folder", "")

        if not executable_name:
            print("No executable listed for:", game_name)
            return

        executable_path = os.path.join(game_folder, executable_name)

        if not os.path.isfile(executable_path):
            print("Game executable not found:", executable_path)
            return

        # Windows .exe games cannot run natively on macOS/Linux.
        if not IS_WINDOWS and executable_path.lower().endswith(".exe"):
            print("Cannot launch this game on macOS/Linux:", executable_path)
            print(
                "This game requires Windows or a compatible "
                "build for your operating system."
            )
            return

        self.show_player_info_popup()

    def show_player_info_popup(self):
        """Ask for minimal player analytics before starting a game."""

        MUTED = (0.72, 0.86, 0.85, 1)
        ACCENT = OptionButton.ACCENT
        FIELD = (0.04, 0.07, 0.09, 0.95)
        ERROR = (1.0, 0.45, 0.42, 1)

        # Card the popup content sits on (the Popup chrome itself is hidden).
        content = BoxLayout(
            orientation="vertical",
            spacing=dp(14),
            padding=(dp(32), dp(28), dp(32), dp(28)),
        )
        add_rounded_background(content, (0.06, 0.15, 0.18, 0.98), radius=dp(28))

        def small_caption(text):
            caption = Label(
                text=text,
                font_size=dp(13),
                bold=True,
                color=MUTED,
                halign="left",
                valign="bottom",
                size_hint_y=None,
                height=dp(22),
            )
            caption.bind(size=lambda lbl, size: setattr(lbl, "text_size", size))
            return caption

        # ---- Header ----
        title = Label(
            text="Ready to play?",
            font_size=dp(30),
            bold=True,
            size_hint_y=None,
            height=dp(44),
        )
        subtitle = Label(
            text="Tell us a little about this session.",
            font_size=dp(17),
            color=MUTED,
            size_hint_y=None,
            height=dp(26),
        )
        content.add_widget(title)
        content.add_widget(subtitle)
        content.add_widget(Widget(size_hint_y=None, height=dp(4)))

        # ---- Child / Adult choice ----
        content.add_widget(small_caption("WHO IS PLAYING?"))
        choice_row = BoxLayout(
            spacing=dp(14), size_hint_y=None, height=dp(64)
        )
        child_button = OptionButton(
            text="Child", font_size=dp(22), bold=True, radius=dp(32)
        )
        adult_button = OptionButton(
            text="Adult", font_size=dp(22), bold=True, radius=dp(32)
        )
        choice_row.add_widget(child_button)
        choice_row.add_widget(adult_button)
        content.add_widget(choice_row)

        selection = {"category": None}

        def choose(category):
            selection["category"] = category
            child_button.set_selected(category == "child")
            adult_button.set_selected(category == "adult")
            status.text = ""

        child_button.bind(on_release=lambda *_: choose("child"))
        adult_button.bind(on_release=lambda *_: choose("adult"))

        # ---- Three-letter name ----
        keyboard_state = {"popup": None}

        def open_player_keyboard():
            existing = keyboard_state["popup"]
            if existing is not None:
                if not existing.parent:
                    existing.open()
                return

            # Keyboard
            key_rows = [
                list("QWERTYUIOP"),
                list("ASDFGHJKL"),
                list("ZXCVBNM"),
            ]

            KEYBOARD_CARD = (0.06, 0.15, 0.18, 0.98)
            KEYBOARD_FIELD = (0.04, 0.07, 0.09, 0.98)
            KEYBOARD_KEY = (0.10, 0.22, 0.25, 1)
            KEYBOARD_KEY_DOWN = (0.15, 0.34, 0.36, 1)
            KEYBOARD_MUTED = (0.72, 0.86, 0.85, 1)
            KEYBOARD_ACCENT = OptionButton.ACCENT

            keyboard_content = BoxLayout(
                orientation="vertical",
                padding=(dp(20), dp(18), dp(20), dp(18)),
                spacing=dp(10),
            )
            add_rounded_background(
                keyboard_content, KEYBOARD_CARD, radius=dp(26)
            )

            keyboard_heading = Label(
                text="PLAYER NAME",
                font_size=dp(26),
                bold=True,
                color=KEYBOARD_MUTED,
                size_hint_y=None,
                height=dp(24),
            )
            keyboard_content.add_widget(keyboard_heading)

            name_wrap = BoxLayout(
                size_hint_y=None, height=dp(62), padding=(dp(8), dp(4))
            )
            add_rounded_background(
                name_wrap, KEYBOARD_FIELD, radius=dp(18)
            )
            name_display = Label(
                text=code_input.text or "___",
                font_size=dp(34),
                bold=True,
                color=(1, 1, 1, 1),
            )
            name_wrap.add_widget(name_display)
            keyboard_content.add_widget(name_wrap)
            code_input.bind(
                text=lambda instance, value: setattr(name_display, "text", value or "___")
            )

            keyboard = BoxLayout(
                orientation="vertical",
                spacing=dp(8),
            )

            class KeyboardKeyButton(Button):

                def __init__(self, accent=False, **kwargs):
                    kwargs.setdefault("background_normal", "")
                    kwargs.setdefault("background_down", "")
                    kwargs.setdefault("background_color", (0, 0, 0, 0))
                    kwargs.setdefault("color", (1, 1, 1, 1))
                    kwargs.setdefault("bold", True)
                    super().__init__(**kwargs)
                    self.accent = accent
                    normal = KEYBOARD_ACCENT if accent else KEYBOARD_KEY
                    pressed = (0.30, 0.80, 0.78, 1) if accent else KEYBOARD_KEY_DOWN
                    self._key_color = add_rounded_background(
                        self, normal, radius=dp(12)
                    )
                    self.bind(
                        on_press=lambda *_: setattr(self._key_color, "rgba", pressed),
                        on_release=lambda *_: setattr(self._key_color, "rgba", normal),
                    )

            def add_player_letter(char):
                if char.isalpha() and char.isascii() and len(code_input.text) < 3:
                    code_input.text = (code_input.text + char).upper()
                code_input.cursor = (len(code_input.text), 0)

            def add_key(char):
                if char.isalpha():
                    add_player_letter(char)

            for row_index, row_keys in enumerate(key_rows):
                row = BoxLayout(
                    spacing=dp(7),
                    size_hint_y=(.62),
                    padding=(dp(2), dp(1)),
                )

                if row_index == 1:
                    row.padding = (dp(15), dp(1))
                elif row_index == 2:
                    row.padding = (dp(42), dp(1))

                for key in row_keys:
                    key_button = KeyboardKeyButton(
                        text=key,
                        font_size=dp(27),
                    )
                    key_button.bind(
                        on_release=lambda button: add_key(button.text)
                    )
                    row.add_widget(key_button)
                keyboard.add_widget(row)

            control_row = BoxLayout(
                spacing=dp(8),
                size_hint_y=(.62),
            )

            back_button = KeyboardKeyButton(
                text="Delete", font_size=dp(16)
            )
            clear_button = KeyboardKeyButton(
                text="Clear", font_size=dp(16)
            )

            def delete_player_letter(*args):
                code_input.text = code_input.text[:-1]

            def clear_player_name(*args):
                code_input.text = ""

            back_button.bind(on_release=delete_player_letter)
            clear_button.bind(on_release=clear_player_name)

            for widget in (back_button, clear_button):
                control_row.add_widget(widget)

            keyboard.add_widget(control_row)
            keyboard_content.add_widget(keyboard)

            action_row = BoxLayout(
                size_hint_y=None,
                height=dp(58),
                spacing=dp(12),
            )
            cancel_button = KeyboardKeyButton(
                text="Cancel", font_size=dp(18)
            )
            done_button = KeyboardKeyButton(
                text="Done", font_size=dp(18), accent=True
            )
            cancel_button.bind(
                on_release=lambda *_: keyboard_state["popup"].dismiss()
            )
            done_button.bind(
                on_release=lambda *_: keyboard_state["popup"].dismiss()
            )
            action_row.add_widget(cancel_button)
            action_row.add_widget(done_button)
            keyboard_content.add_widget(action_row)

            keyboard_popup = Popup(
                title="",
                separator_height=0,
                content=keyboard_content,
                size_hint=(0.70, 0.60),
                auto_dismiss=False,
                background="",
                background_color=(0, 0, 0, 0),
            )
            keyboard_state["popup"] = keyboard_popup
            keyboard_popup.open()

        class PlayerNameInput(TextInput):
            def __init__(self, on_tap, **kwargs):
                super().__init__(**kwargs)
                self.on_tap = on_tap

            def on_touch_down(self, touch):
                if self.collide_point(*touch.pos):
                    self.on_tap()
                    return True
                return super().on_touch_down(touch)

        content.add_widget(small_caption("PLAYER NAME  (3 LETTERS)"))
        field_wrap = BoxLayout(size_hint_y=None, height=dp(72))
        field_color = add_rounded_background(field_wrap, FIELD, radius=dp(20))
        code_input = PlayerNameInput(
            on_tap=open_player_keyboard,
            hint_text="ABC",
            multiline=False,
            readonly=True,
            font_size=dp(34),
            halign="center",
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(1, 1, 1, 0.25),
            cursor_color=ACCENT,
            padding=(dp(12), dp(10), dp(12), dp(10)),
        )

        def center_text(instance, height):
            instance.padding = (dp(12), dp(10), dp(12), dp(8))

        code_input.bind(height=center_text)
        code_input.bind(
            text=lambda instance, value: setattr(
                instance, "text", "".join(
                    character for character in value.upper()
                    if 'A' <= character <= 'Z'
                )[:3]
            )
        )
        code_input.bind(
            focus=lambda instance, focused: setattr(
                field_color, "rgba", (0.08, 0.20, 0.23, 1) if focused else FIELD
            )
        )
        field_wrap.add_widget(code_input)
        content.add_widget(field_wrap)

        # ---- Validation message ----
        status = Label(
            text="",
            font_size=dp(15),
            color=ERROR,
            size_hint_y=None,
            height=dp(26),
        )
        content.add_widget(status)

        # ---- Actions ----
        actions = BoxLayout(
            size_hint_y=None, height=dp(60), spacing=dp(14)
        )
        cancel_button = PanelButton(
            text="Cancel", font_size=dp(19), radius=dp(30), size_hint_x=.38
        )
        submit_button = Button(
            text="Continue to Game",
            font_size=dp(20),
            bold=True,
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            color=(0.02, 0.10, 0.12, 1),
            size_hint_x=.62,
        )
        submit_color = add_rounded_background(
            submit_button, ACCENT, radius=dp(30)
        )
        submit_button.bind(
            on_press=lambda *_: setattr(submit_color, "rgba", (0.30, 0.80, 0.78, 1)),
            on_release=lambda *_: setattr(submit_color, "rgba", ACCENT),
        )
        actions.add_widget(cancel_button)
        actions.add_widget(submit_button)
        content.add_widget(actions)

        popup = Popup(
            title="",
            separator_height=0,
            content=content,
            size_hint=(None, None),
            size=(
                min(dp(560), Window.width * 0.92),
                min(dp(600), Window.height * 0.92),
            ),
            auto_dismiss=False,
            background="",
            background_color=(0, 0, 0, 0),
        )

        def cancel_session(instance):
            if keyboard_state["popup"] is not None:
                keyboard_state["popup"].dismiss()
            popup.dismiss()

        def submit_session(instance):
            code = code_input.text.strip().upper()
            category = selection["category"]
            if category not in ('child', 'adult'):
                status.text = 'Please choose Child or Adult.'
                return
            if len(code) != 3 or not code.isascii() or not code.isalpha():
                status.text = 'Please enter exactly three letters for the player name.'
                return
            if is_name_blocked(code):
                status.text = 'That name is not allowed. Please choose another.'
                return
            if keyboard_state["popup"] is not None:
                keyboard_state["popup"].dismiss()
            popup.dismiss()
            self.launch_game_with_player_info(
                player_type=category,
                player_code=code,
            )

        cancel_button.bind(on_release=cancel_session)
        submit_button.bind(on_release=submit_session)
        code_input.bind(on_text_validate=submit_session)
        popup.open()

    def launch_game_with_player_info(self, player_type, player_code):
        """Launch the selected game after the visitor form is valid."""

        game_name = self.current_game.get("name", "Unknown Game")
        executable_name = self.current_game.get("executable", "")
        game_folder = self.current_game.get("folder", "")
        executable_path = os.path.join(game_folder, executable_name)

        play_session_id = uuid.uuid4().hex
        result_context = prepare_session(game_folder, player_code=player_code,
                                         player_type=player_type, session_id=play_session_id)
        start_time = datetime.now()

        print("Launching game:", game_name)
        print("Session started:", start_time)

        self.loading_overlay.show(game_name)

        try:
            # Run the game from its own folder.
            # Optional per-game command-line flags from game.json,
            # e.g. "launch_args": ["-popupwindow"] for Unity borderless.
            extra_args = self.current_game.get("launch_args")
            if not isinstance(extra_args, list):
                extra_args = []
            extra_args = [a for a in extra_args if isinstance(a, str) and a]
            # {screen_width}/{screen_height} = primary monitor size in pixels.
            if IS_WINDOWS:
                sizes = {"{screen_width}": str(user32.GetSystemMetrics(0)),
                         "{screen_height}": str(user32.GetSystemMetrics(1))}
                for token, value in sizes.items():
                    extra_args = [a.replace(token, value) for a in extra_args]

            game_process = subprocess.Popen(
                [executable_path] + extra_args,
                cwd=game_folder,
                env=session_environment(result_context),
            )

        except Exception as error:
            self.loading_overlay.hide()
            print("Could not launch game:", error)
            return

        self.game_running = True
        self.game_process = game_process
        self.front_attempts = 0
        self.game_launch_time = time.time()
        self.game_window_seen = None
        self.front_went_home = False
        self.settle_attempts = 0

        if IS_WINDOWS:
            try:
                user32.AllowSetForegroundWindow(game_process.pid)
            except Exception as error:
                print("Could not allow game to take focus:", error)

            # Never run two copies of these timers.
            Clock.unschedule(self.bring_game_to_front)
            Clock.unschedule(self.check_game_inactivity)

            Clock.schedule_interval(
                self.bring_game_to_front,
                BRING_TO_FRONT_INTERVAL,
            )
            Clock.schedule_interval(
                self.check_game_inactivity,
                GAME_IDLE_CHECK_INTERVAL,
            )
        else:
            self.loading_overlay.hide()
            self.manager.transition.direction = "right"
            self.manager.current = "home"

        if (
            IS_WINDOWS
            and self.current_game.get("needsExitOverlay", False) is True
        ):
            Clock.schedule_once(
                self.start_exit_overlay,
                SHOW_EXIT_BUTTON_DELAY,
            )

        watch_thread = threading.Thread(
            target=self.watch_game,
            args=(
                game_process,
                game_name,
                start_time,
                player_type,
                player_code,
                result_context,
                play_session_id,
            ),
            daemon=True,
        )
        watch_thread.start()

    # --------------------------------------------------------
    # KEEP GAME WINDOW IN FRONT (WINDOWS)
    # --------------------------------------------------------

    def bring_game_to_front(self, dt):
        """Raise the game's window on Windows."""

        if not IS_WINDOWS:
            return False

        if (
            self.game_process is None
            or self.game_process.poll() is not None
        ):
            return False

        self.front_attempts += 1
        in_front = False

        try:
            hwnd = find_window_for_pid(
                self.game_process.pid,
            )

            if hwnd is not None:
                if self.game_window_seen is None:
                    # The game's window now exists; the idle timer starts here.
                    self.game_window_seen = time.time()

                if user32.GetForegroundWindow() != hwnd:
                    raise_window(hwnd)

                in_front = (
                    user32.GetForegroundWindow() == hwnd
                )
                if in_front:
                    self.loading_overlay.hide()

        except Exception as error:
            print(
                "Could not raise game window:",
                error,
            )

        # Show the home screen under the game once it is in front (or we gave up waiting).
        if (
            (in_front or self.front_attempts >= MAX_FRONT_ATTEMPTS)
            and not self.front_went_home
        ):
            self.front_went_home = True
            self.loading_overlay.hide()
            self.manager.transition.direction = "right"
            self.manager.current = "home"

        # After the window first appears, keep re-raising for a few more
        # seconds: games often swap a splash window for the real one.
        if self.game_window_seen is not None:
            self.settle_attempts += 1

            if self.settle_attempts >= FRONT_SETTLE_ATTEMPTS:
                return False

        return self.front_attempts < MAX_FRONT_ATTEMPTS

    # --------------------------------------------------------
    # CLOSE GAME AFTER INACTIVITY (WINDOWS)
    # --------------------------------------------------------

    def check_game_inactivity(self, dt):
        """Close the running game after GAME_INACTIVITY_TIMEOUT idle seconds."""

        if (
            self.game_process is None
            or self.game_process.poll() is not None
        ):
            return False

        # Loading time does not count as idle: measure from when the game's
        # window appeared. If it never matched (e.g. a launcher that starts
        # another process), start counting once the wait for it has ended.
        started = self.game_window_seen
        if started is None:
            started = self.game_launch_time + (
                MAX_FRONT_ATTEMPTS * BRING_TO_FRONT_INTERVAL
            )

        idle = min(
            seconds_since_last_input(),
            time.time() - started,
        )

        if idle < GAME_INACTIVITY_TIMEOUT:
            return True

        print("Game idle too long; closing it.")

        try:
            # /T also ends child processes if the exe is a launcher.
            # watch_game() sees the exit, saves the session and returns to the hub.
            subprocess.Popen(
                [
                    "taskkill",
                    "/PID",
                    str(self.game_process.pid),
                    "/T",
                    "/F",
                ],
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except Exception as error:
            print("Could not close idle game:", error)
            return True

        return False

    # --------------------------------------------------------
    # EXIT GAME OVERLAY (WINDOWS)
    # --------------------------------------------------------

    def start_exit_overlay(self, dt):

        if not IS_WINDOWS:
            return

        if (
            self.game_process is None
            or self.game_process.poll() is not None
        ):
            return

        if not os.path.isfile(EXIT_OVERLAY_SCRIPT):
            print(
                "Exit overlay script not found:",
                EXIT_OVERLAY_SCRIPT,
            )
            return

        try:
            self.overlay_process = subprocess.Popen(
                [
                    sys.executable,
                    EXIT_OVERLAY_SCRIPT,
                    str(self.game_process.pid),
                ]
            )

        except Exception as error:
            print(
                "Could not start exit overlay:",
                error,
            )

    # --------------------------------------------------------
    # TRACK GAME SESSION
    # --------------------------------------------------------

    def watch_game(
        self,
        game_process,
        game_name,
        start_time,
        player_type,
        player_code,
        result_context=None,
        play_session_id=None,
    ):

        game_process.wait()

        end_time = datetime.now()

        duration_seconds = int(
            (end_time - start_time).total_seconds()
        )

        print("Game closed:", game_name)
        print(
            "Session duration:",
            duration_seconds,
            "seconds",
        )

        try:
            save_game_session(
                game_name,
                start_time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                end_time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                duration_seconds,
                player_type=player_type,
                player_code=player_code,
                session_id=play_session_id,
            )

        except Exception as error:
            print(
                "Could not save game session:",
                error,
            )

        # Return only after saving the session so Analytics can read it immediately.
        Clock.schedule_once(self.return_to_hub, 0)

        # Result collection is separate from visitor analytics and cannot block launch.
        collect_result(result_context)
        Clock.schedule_once(self.refresh_ranger_health, 0)

    def refresh_ranger_health(self, dt):
        if self.manager.has_screen('settings'):
            self.manager.get_screen('settings').refresh()
        if self.manager.has_screen('admin'):
            self.manager.get_screen('admin').refresh_library_preview()

    def show_leaderboard(self, button=None):
        self.refresh_leaderboard()

    # --------------------------------------------------------
    # RETURN TO GAME HUB
    # --------------------------------------------------------

    def return_to_hub(self, dt):

        print("Returning to Game Hub.")
        self.loading_overlay.hide()

        Clock.unschedule(self.bring_game_to_front)
        Clock.unschedule(self.check_game_inactivity)
        Clock.unschedule(self.start_exit_overlay)

        # Close the exit overlay if it is still running.
        if (
            self.overlay_process is not None
            and self.overlay_process.poll() is None
        ):
            try:
                self.overlay_process.terminate()
            except Exception as error:
                print(
                    "Could not close exit overlay:",
                    error,
                )

        self.overlay_process = None
        self.game_process = None
        self.game_running = False
        self.game_window_seen = None
        self.front_went_home = False
        self.settle_attempts = 0

        # Restore the hub window.
        Window.show()
        Window.raise_window()

        self.manager.transition.direction = "right"
        self.manager.current = "home"
