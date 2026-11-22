"""Single source of truth for Hub file locations.

This file must stay at the Hub root. Every other module imports its paths from
here instead of building them from its own ``__file__``, so moving modules into
section folders cannot change where data, assets or reports are found.

Under PyInstaller (onedir) this file's ``__file__`` resolves inside
``<install>\\_internal``, so HUB_DIR is ``_internal`` and the Games folder is
``<install>\\Games`` -- the same layout the installer already expects.
"""
import sys
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent

ASSETS_DIR = HUB_DIR / "assets"
DATA_DIR = HUB_DIR / "data"
LEADERBOARD_DIR = DATA_DIR / "leaderboards"
REPORTS_DIR = DATA_DIR / "reports"
DEFAULT_IMAGES_DIR = ASSETS_DIR / "Default Images"
DEFAULT_GAMES_DIR = HUB_DIR.parent / "Games"

SETTINGS_FILE = DATA_DIR / "hub_settings.json"
LOCKOUT_FILE = DATA_DIR / "admin_lockout.json"
ANALYTICS_FILE = DATA_DIR / "analytics.csv"
# Installed (PyInstaller) copy sits next to Hub.exe, one level above _internal,
# so a Ranger can find and edit it straight from the install folder. In the
# source tree it stays beside this file.
PASSWORD_FILE = (
    HUB_DIR.parent if getattr(sys, "frozen", False) else HUB_DIR
) / "admin_panel_password.txt"
EXIT_OVERLAY_SCRIPT = HUB_DIR / "exit_overlay.py"

LOGO_FILE = ASSETS_DIR / "usace_logo.png"
HOME_BACKGROUND = ASSETS_DIR / "home_background.png"
TEMP_BACKGROUND = ASSETS_DIR / "temp_background.png"
TEMP_BACKGROUND_BLUR = ASSETS_DIR / "temp_background_blur.png"
