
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
import uuid
from datetime import datetime

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.image import AsyncImage, Image
from kivy.uix.scrollview import ScrollView

from game_details_effects import BubblePanel, BubbleZoomTransition
from analytics import save_game_session
from leaderboard import prepare_session, session_environment, collect_result, rankings


# ------------------------------------------------------------
# PLATFORM SETTINGS
# ------------------------------------------------------------

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"

# exit_overlay.py is located in the Hub folder.
EXIT_OVERLAY_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "exit_overlay.py",
)

HUB_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)
BACKGROUND_FILE = os.path.join(
    HUB_DIR, "assets", "temp_background_blur.png"
)

# Same look as the home screen buttons and panels.
PANEL_COLOR = (0.10, 0.11, 0.13, 0.80)
PANEL_COLOR_DOWN = (0.25, 0.27, 0.31, 0.90)
PANEL_RADIUS = 8

SHOW_EXIT_BUTTON_DELAY = 5
BRING_TO_FRONT_INTERVAL = 1.0
MAX_FRONT_ATTEMPTS = 20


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

    user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    user32.ShowWindow.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
    ]
    user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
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


def raise_window(hwnd):
    """Bring a game window to the front on Windows."""

    if not IS_WINDOWS or hwnd is None:
        return

    user32.ShowWindow(hwnd, SW_SHOW)

    user32.SetWindowPos(
        hwnd,
        HWND_TOP,
        0,
        0,
        0,
        0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
    )

    user32.SetForegroundWindow(hwnd)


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

        self.game_image = AsyncImage(fit_mode='contain', size_hint_y=.65)
        self.game_panel.add_widget(self.game_image)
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
            player = str(score.get('player_code') or '---')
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

    def on_leave(self, *args):
        self.game_panel.stop()
        self.leaderboard_panel.stop()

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

        image_path = game_info.get(
            "details_image_path",
            "",
        )

        if image_path and os.path.isfile(image_path):

            print("Loading details image:", image_path)

            self.game_image.source = image_path
            self.game_image.reload()

        else:
            self.game_image.source = ""

            print(
                "Details image not found:",
                image_path,
            )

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

        content = BoxLayout(
            orientation="vertical",
            spacing=12,
            padding=18,
        )

        content.add_widget(Label(
            text="Before you play, tell us a little about this session.",
            font_size=18,
            size_hint_y=None,
            height=48,
        ))

        content.add_widget(Label(
            text="Player category",
            size_hint_y=None,
            height=28,
        ))
        player_type = Spinner(
            text="Child",
            values=("Child", "Adult"),
            size_hint_y=None,
            height=48,
        )
        content.add_widget(player_type)

        content.add_widget(Label(
            text="Player Name (three letters)",
            size_hint_y=None,
            height=32,
        ))
        code_input = TextInput(
            hint_text="ABC",
            multiline=False,
            size_hint_y=None,
            height=48,
            font_size=20,
        )
        code_input.bind(
            text=lambda instance, value: setattr(
                instance, "text", "".join(
                    character for character in value.upper()
                    if 'A' <= character <= 'Z'
                )[:3]
            )
        )
        content.add_widget(code_input)

        status = Label(
            text="",
            color=(0.7, 0.1, 0.1, 1),
            size_hint_y=None,
            height=32,
        )
        content.add_widget(status)

        actions = BoxLayout(
            size_hint_y=None,
            height=54,
            spacing=12,
        )
        popup = Popup(
            title="Visitor Information",
            content=content,
            size_hint=(0.8, 0.8),
            auto_dismiss=False,
        )

        cancel_button = Button(text="Cancel", font_size=18)
        submit_button = Button(text="Continue to Game", font_size=18)

        def cancel_session(instance):
            popup.dismiss()

        def submit_session(instance):
            code = code_input.text.strip().upper()
            category = player_type.text.strip().lower()
            if len(code) != 3 or not code.isascii() or not code.isalpha():
                status.text = 'Please enter exactly three letters for the player name.'
                return
            if category not in ('child', 'adult'):
                status.text = 'Please choose Child or Adult.'
                return

            popup.dismiss()
            self.launch_game_with_player_info(
                player_type=category,
                age="",
                player_code=code,
            )

        cancel_button.bind(on_release=cancel_session)
        submit_button.bind(on_release=submit_session)
        actions.add_widget(cancel_button)
        actions.add_widget(submit_button)
        content.add_widget(actions)
        popup.open()

    def launch_game_with_player_info(self, player_type, age, player_code):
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

        try:
            # Run the game from its own folder.
            game_process = subprocess.Popen(
                [executable_path],
                cwd=game_folder,
                env=session_environment(result_context),
            )

        except Exception as error:
            print("Could not launch game:", error)
            return

        self.game_running = True
        self.game_process = game_process
        self.front_attempts = 0

        if IS_WINDOWS:
            try:
                user32.AllowSetForegroundWindow(game_process.pid)
            except Exception as error:
                print("Could not allow game to take focus:", error)

            Clock.schedule_interval(
                self.bring_game_to_front,
                BRING_TO_FRONT_INTERVAL,
            )
        else:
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
                age,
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

                if user32.GetForegroundWindow() != hwnd:
                    raise_window(hwnd)

                in_front = (
                    user32.GetForegroundWindow() == hwnd
                )

        except Exception as error:
            print(
                "Could not raise game window:",
                error,
            )

        if (
            in_front
            or self.front_attempts >= MAX_FRONT_ATTEMPTS
        ):
            self.manager.transition.direction = "right"
            self.manager.current = "home"
            return False

        return True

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
        age,
        player_code,
        result_context=None,
        play_session_id=None,
    ):

        game_process.wait()

        end_time = datetime.now()

        duration_seconds = int(
            (end_time - start_time).total_seconds()
        )

        # Kivy interface changes must run on its main thread.
        Clock.schedule_once(
            self.return_to_hub,
            0,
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
                age=age,
                player_code=player_code,
                session_id=play_session_id,
            )

        except Exception as error:
            print(
                "Could not save game session:",
                error,
            )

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

        Clock.unschedule(self.bring_game_to_front)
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

        # Restore the hub window.
        Window.show()
        Window.raise_window()

        self.manager.transition.direction = "right"
        self.manager.current = "home"
