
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
from datetime import datetime

from kivy.clock import Clock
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

from analytics import save_game_session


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

        # Information about the currently running game.
        self.game_running = False
        self.game_process = None
        self.overlay_process = None
        self.front_attempts = 0

        # Blurred background image (same style as the home screen).
        if os.path.isfile(BACKGROUND_FILE):
            self.add_widget(
                Image(
                    source=BACKGROUND_FILE,
                    fit_mode="cover",
                    size_hint=(1, 1),
                    pos_hint={"x": 0, "y": 0},
                )
            )

        main_layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10,
        )

        # Top navigation bar.
        top_bar = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=55,
        )

        back_button = PanelButton(
            text="< Back",
            size_hint=(None, None),
            size=(150, 50),
            font_size=20,
        )

        back_button.bind(on_release=self.go_back)

        top_bar.add_widget(back_button)
        top_bar.add_widget(Label())
        main_layout.add_widget(top_bar)

        # Game title.
        self.game_title = Label(
            text="Game Name",
            font_size=32,
            color=(1, 1, 1, 1),
            size_hint_y=None,
            height=60,
        )

        main_layout.add_widget(self.game_title)

        # Game image or GIF.
        self.game_image = AsyncImage(
            fit_mode="contain",
        )

        image_frame = BoxLayout(
            padding=10,
            size_hint_x=0.5,
            pos_hint={"center_x": 0.5},
        )
        add_rounded_background(image_frame, PANEL_COLOR)
        image_frame.add_widget(self.game_image)

        main_layout.add_widget(image_frame)

        # Game description.
        self.game_description = Label(
            text="Game description",
            font_size=30,
            color=(1, 1, 1, 1),
            size_hint_y=None,
            height=40,
            halign="center",
            valign="middle",
        )

        self.game_description.bind(
            size=self.update_description_text,
        )

        self.game_description.bind(
            texture_size=lambda label, size: setattr(
                label,
                "height",
                max(20, size[1]),
                
            ),
        )

        description_scroll = ScrollView(
            size_hint_y=1,
            do_scroll_x=False,
        )

        description_scroll.add_widget(
            self.game_description,
        )

        description_frame = BoxLayout(
            size_hint=(0.5, 0.25),
            pos_hint={"center_x": 0.5},
            padding=30,
        )
        add_rounded_background(description_frame, PANEL_COLOR)
        description_frame.add_widget(description_scroll)

        main_layout.add_widget(description_frame)

        # Play button.
        play_button = PanelButton(
            text="PLAY GAME",
            size_hint=(0.2, None),
            height=75,
            pos_hint={"center_x": 0.5},
            font_size=26,
        )

        play_button.bind(on_release=self.play_game)
        main_layout.add_widget(play_button)

        # Leaderboard placeholder.
        self.leaderboard = Label(
            text=(
                "HIGH SCORES\n"
                "Leaderboard information will appear here."
            ),
            font_size=18,
            color=(1, 1, 1, 1),
            size_hint_y=None,
            height=100,
            halign="center",
        )

        leaderboard_frame = BoxLayout(
            size_hint=(0.3, None),
            height=100,
            pos_hint={"center_x": 0.5},
        )
        add_rounded_background(leaderboard_frame, PANEL_COLOR)
        leaderboard_frame.add_widget(self.leaderboard)

        #main_layout.add_widget(leaderboard_frame)

        self.add_widget(main_layout)

    # --------------------------------------------------------
    # DISPLAY GAME INFORMATION
    # --------------------------------------------------------

    def show_game(self, game_info):

        self.current_game = game_info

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

        self.manager.transition.direction = "right"
        self.manager.current = "home"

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
            text="Age in years",
            size_hint_y=None,
            height=28,
        ))
        age_input = TextInput(
            hint_text="Enter age",
            multiline=False,
            input_filter="int",
            size_hint_y=None,
            height=48,
            font_size=20,
        )
        content.add_widget(age_input)

        content.add_widget(Label(
            text="Three-letter player code (not your full name)",
            size_hint_y=None,
            height=32,
        ))
        code_input = TextInput(
            hint_text="ABC",
            multiline=False,
            max_length=3,
            size_hint_y=None,
            height=48,
            font_size=20,
        )
        code_input.bind(
            text=lambda instance, value: setattr(
                instance, "text", "".join(
                    character for character in value.upper()
                    if character.isalpha()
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
            age_text = age_input.text.strip()
            code = code_input.text.strip().upper()
            category = player_type.text.lower()

            if not age_text:
                status.text = "Please enter an age."
                return

            age = int(age_text)
            if age < 1 or age > 120:
                status.text = "Please enter an age from 1 to 120."
                return

            if len(code) != 3 or not code.isalpha():
                status.text = "Please enter exactly three letters."
                return

            # Use 18 as the adult/child cutoff. Change this if the
            # project sponsor defines the categories differently.
            expected_category = "adult" if age >= 18 else "child"
            if category.lower() != expected_category:
                status.text = (
                    "Please check the age and player category. "
                    "Under 18 is Child; 18+ is Adult."
                )
                return

            popup.dismiss()
            self.launch_game_with_player_info(
                player_type=category,
                age=age,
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

        start_time = datetime.now()

        print("Launching game:", game_name)
        print("Session started:", start_time)

        try:
            # Run the game from its own folder.
            game_process = subprocess.Popen(
                [executable_path],
                cwd=game_folder,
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
            )

        except Exception as error:
            print(
                "Could not save game session:",
                error,
            )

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
