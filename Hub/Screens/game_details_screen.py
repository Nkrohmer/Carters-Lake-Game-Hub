# ============================================================
# GAME DETAILS SCREEN
# Shows game information, launches games, and tracks sessions.
# ============================================================

import ctypes
import os
import subprocess
import sys
import threading
from datetime import datetime

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.image import AsyncImage
from kivy.uix.scrollview import ScrollView

from analytics import save_game_session

# exit_overlay.py lives in Hub/, one level above Screens/.
EXIT_OVERLAY_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "exit_overlay.py",
)

# Seconds to wait after launch before the Exit Game button appears,
# so it doesn't float over the hub while the game is still loading.
SHOW_EXIT_BUTTON_DELAY = 5

# The hub stays open under the game. Once a second it checks that the
# game's window is in front, raising it if needed, for up to
# MAX_FRONT_ATTEMPTS tries.
BRING_TO_FRONT_INTERVAL = 1.0
MAX_FRONT_ATTEMPTS = 20

# Win32 constants used to raise the game's window.
SW_SHOW = 5
HWND_TOP = 0
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_SHOWWINDOW = 0x0040

user32 = ctypes.windll.user32

user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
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
    """Return a visible top-level window handle owned by pid, or None."""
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


class GameDetailsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.current_game = None

        # State for the game that is currently running.
        self.game_running = False
        self.game_process = None
        self.overlay_process = None
        self.front_attempts = 0

        main_layout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10,
        )

        top_bar = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=55,
        )

        back_button = Button(
            text="< Back",
            size_hint=(None, None),
            size=(150, 50),
            font_size=20,
        )
        back_button.bind(on_release=self.go_back)

        top_bar.add_widget(back_button)
        top_bar.add_widget(Label())
        main_layout.add_widget(top_bar)

        self.game_title = Label(
            text="Game Name",
            font_size=32,
            size_hint_y=None,
            height=60,
        )
        main_layout.add_widget(self.game_title)

        self.game_image = AsyncImage(
            fit_mode="contain"
        )
        main_layout.add_widget(self.game_image)

        self.game_description = Label(
            text="Game description",
            font_size=20,
            size_hint_y=None,
            height=60,
            halign="center",
            valign="middle",
        )

        self.game_description.bind(
            size=self.update_description_text
        )
        self.game_description.bind(
            texture_size=lambda label, size: setattr(
                label,
                "height",
                max(60, size[1]),
            )
        )

        # Longer descriptions remain readable by scrolling.
        description_scroll = ScrollView(
            size_hint_y=0.3,
            do_scroll_x=False,
        )
        description_scroll.add_widget(
            self.game_description
        )
        main_layout.add_widget(description_scroll)

        play_button = Button(
            text="PLAY GAME",
            size_hint=(0.55, None),
            height=75,
            pos_hint={"center_x": 0.5},
            font_size=26,
        )
        play_button.bind(on_release=self.play_game)
        main_layout.add_widget(play_button)

        self.leaderboard = Label(
            text=(
                "HIGH SCORES\n"
                "Leaderboard information will appear here."
            ),
            font_size=18,
            size_hint_y=None,
            height=100,
            halign="center",
        )
        main_layout.add_widget(self.leaderboard)

        self.add_widget(main_layout)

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

        if os.path.isfile(image_path):
            print(
                "Loading details image:",
                image_path,
            )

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

    def play_game(self, button):
        # Ignore extra taps while a game is already starting or running.
        if self.game_running:
            print("A game is already running.")
            return

        if not self.current_game:
            print("No game selected.")
            return

        game_name = self.current_game.get(
            "name",
            "Unknown Game",
        )

        executable_name = self.current_game.get(
            "executable",
            "",
        )

        game_folder = self.current_game.get(
            "folder",
            "",
        )

        if not executable_name:
            print(
                "No executable listed for:",
                game_name,
            )
            return

        executable_path = os.path.join(
            game_folder,
            executable_name,
        )

        if not os.path.isfile(executable_path):
            print(
                "Game executable not found:",
                executable_path,
            )
            return

        start_time = datetime.now()

        print(
            "Launching game:",
            game_name,
        )
        print(
            "Session started:",
            start_time,
        )

        try:
            # Keep the game's supporting files relative to its folder.
            game_process = subprocess.Popen(
                [executable_path],
                cwd=game_folder,
            )

        except Exception as error:
            print(
                "Could not launch game:",
                error,
            )
            return

        self.game_running = True
        self.game_process = game_process
        self.front_attempts = 0

        # The hub is the foreground app right now, so it can explicitly
        # let the game take the foreground when its window appears.
        try:
            user32.AllowSetForegroundWindow(game_process.pid)
        except Exception as error:
            print(
                "Could not allow game to take focus:",
                error,
            )

        # The hub stays open underneath. Keep nudging the game's
        # window to the front until it is there.
        Clock.schedule_interval(
            self.bring_game_to_front,
            BRING_TO_FRONT_INTERVAL,
        )

        # Delay the exit button so it doesn't float over the hub
        # while the game is still loading.
        if self.current_game.get("needsExitOverlay", False) is True:
            Clock.schedule_once(
                self.start_exit_overlay,
                SHOW_EXIT_BUTTON_DELAY,
            )

        # Wait on a separate thread so Kivy remains responsive.
        watch_thread = threading.Thread(
            target=self.watch_game,
            args=(
                game_process,
                game_name,
                start_time,
            ),
            daemon=True,
        )
        watch_thread.start()

    def bring_game_to_front(self, dt):
        """Raise the game's window above the hub. Returns False to stop."""
        if (
            self.game_process is None
            or self.game_process.poll() is not None
        ):
            return False

        self.front_attempts += 1
        in_front = False

        try:
            hwnd = find_window_for_pid(self.game_process.pid)

            if hwnd is not None:
                if user32.GetForegroundWindow() != hwnd:
                    raise_window(hwnd)

                in_front = user32.GetForegroundWindow() == hwnd

        except Exception as error:
            print(
                "Could not raise game window:",
                error,
            )

        if in_front or self.front_attempts >= MAX_FRONT_ATTEMPTS:
            # Land on the game list now, so the hub is already there
            # when the game exits.
            self.manager.transition.direction = "right"
            self.manager.current = "home"
            return False

        return True

    def start_exit_overlay(self, dt):
        if (
            self.game_process is None
            or self.game_process.poll() is not None
        ):
            return

        # A failure here must never affect the running game.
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

    def watch_game(
        self,
        game_process,
        game_name,
        start_time,
    ):
        game_process.wait()

        end_time = datetime.now()
        duration_seconds = int(
            (end_time - start_time).total_seconds()
        )

        # Window changes must run on Kivy's main thread.
        Clock.schedule_once(
            self.return_to_hub,
            0,
        )

        # Bookkeeping happens afterward so it can't delay the hub.
        print(
            "Game closed:",
            game_name,
        )
        print(
            "Session duration:",
            duration_seconds,
            "seconds",
        )

        save_game_session(
            game_name,
            start_time.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            end_time.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            duration_seconds,
        )

    def return_to_hub(self, dt):
        print("Returning to Game Hub.")

        # Cancel anything still waiting on the launch timers.
        Clock.unschedule(self.bring_game_to_front)
        Clock.unschedule(self.start_exit_overlay)

        # The game is gone, so the exit button is no longer needed.
        if (
            self.overlay_process is not None
            and self.overlay_process.poll() is None
        ):
            self.overlay_process.terminate()

        self.overlay_process = None
        self.game_process = None
        self.game_running = False

        # The hub was never hidden, but make sure it is in front
        # and on the game list.
        Window.show()
        Window.raise_window()

        self.manager.current = "home"