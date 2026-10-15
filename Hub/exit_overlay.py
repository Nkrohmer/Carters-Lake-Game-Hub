"""Always-on-top Exit Game button shown over games with no exit of their own.

Usage: python exit_overlay.py <game_pid>

The hub starts this alongside the game and terminates it when the game
closes. It also quits on its own if the game's process disappears.
"""

import ctypes
import subprocess
import sys
import tkinter as tk

# Match real pixel coordinates on scaled (high-DPI) displays.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

BUTTON_HEIGHT = 70
MARGIN = 20
CHECK_INTERVAL_MS = 1000

SYNCHRONIZE = 0x00100000
WAIT_TIMEOUT = 0x00000102
SM_CYSCREEN = 1


def process_is_running(pid):
    """True while the game's process still exists."""
    handle = ctypes.windll.kernel32.OpenProcess(
        SYNCHRONIZE, False, pid
    )

    if not handle:
        return False

    try:
        return (
            ctypes.windll.kernel32.WaitForSingleObject(handle, 0)
            == WAIT_TIMEOUT
        )
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def main():
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit("Usage: exit_overlay.py <game_pid>")

    pid = int(sys.argv[1])

    root = tk.Tk()

    # Stay hidden until the size and position are set, so the
    # window never appears in the top left corner first.
    root.withdraw()

    root.overrideredirect(True)          # no title bar or border
    root.attributes("-topmost", True)
    root.attributes("-alpha", 0.8)

    def quit_game():
        # The hub is already open underneath the game, so closing the
        # game reveals it with no desktop in between.
        # /T also ends child processes if the exe is a launcher.
        subprocess.Popen(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        root.destroy()

    button = tk.Button(
        root,
        text="Exit Game",
        font=("Segoe UI", 16, "bold"),
        bg="#b00020",
        fg="white",
        activebackground="#8a0019",
        activeforeground="white",
        padx=30,
        command=quit_game,
    )
    button.pack(fill="both", expand=True)

    # Size the window to the button's text so nothing is clipped.
    root.update_idletasks()
    width = root.winfo_reqwidth()

    # Ask Windows for the screen height directly.
    screen_height = ctypes.windll.user32.GetSystemMetrics(SM_CYSCREEN)
    y = screen_height - BUTTON_HEIGHT - MARGIN

    geometry = f"{width}x{BUTTON_HEIGHT}+{MARGIN}+{y}"

    def place():
        root.geometry(geometry)

    place()
    root.deiconify()
    place()

    def keep_alive():
        if not process_is_running(pid):
            root.destroy()
            return

        # Games can cover topmost windows after focus changes, and
        # the position is reasserted in case Windows moved it.
        place()
        root.lift()
        root.attributes("-topmost", True)
        root.after(CHECK_INTERVAL_MS, keep_alive)

    keep_alive()
    root.mainloop()


if __name__ == "__main__":
    main()