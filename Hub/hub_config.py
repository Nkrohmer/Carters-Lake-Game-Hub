"""Local directory preferences and password changes."""

import hashlib
import hmac
import json
import math
import os
import string
import tempfile
import time
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent
DEFAULT_GAMES_DIR = HUB_DIR.parent / "Games"

SETTINGS_FILE = HUB_DIR / "data" / "hub_settings.json"
PASSWORD_FILE = HUB_DIR / "admin_panel_password.txt"
LOCKOUT_FILE = HUB_DIR / "data" / "admin_lockout.json"

HASH_PREFIX = "pbkdf2_sha256"
HASH_ITERATIONS = 600000


def atomic_text(path, text):
    """Finish writing a temporary file before replacing existing data."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent,
        prefix=".hub-",
        suffix=".tmp",
    )

    try:
        with os.fdopen(
            descriptor,
            "w",
            encoding="utf-8",
        ) as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary, path)

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_preferences():
    try:
        with SETTINGS_FILE.open(encoding="utf-8") as file:
            data = json.load(file)

    except FileNotFoundError:
        return {}

    if not isinstance(data, dict):
        raise ValueError(
            "Settings file is invalid. "
            "Use Reset to Default to repair it."
        )

    return data


def get_games_directory():
    selected = read_preferences().get("games_directory")

    if selected is None:
        return DEFAULT_GAMES_DIR.resolve()

    if (
        not isinstance(selected, str)
        or not selected
        or not Path(selected).is_absolute()
    ):
        raise ValueError(
            "Saved games directory is invalid. "
            "Use Reset to Default."
        )

    return Path(selected).resolve()


def validate_directory(value):
    path = Path(value).expanduser()

    if not path.is_absolute():
        raise ValueError("Choose an absolute folder path.")

    path = path.resolve()

    if not path.is_dir():
        raise ValueError("The selected folder does not exist.")

    if (
        path == Path(path.anchor)
        or path in (
            HUB_DIR.resolve(),
            HUB_DIR.parent.resolve(),
        )
    ):
        raise ValueError(
            "Choose a dedicated games folder, "
            "not the drive or project root."
        )

    # Check that this user can read the directory.
    with os.scandir(path) as entries:
        next(entries, None)

    return path


def set_games_directory(value=None):
    # None means default. No game folders are moved or deleted.
    selected = (
        None
        if value is None
        else str(validate_directory(value))
    )

    try:
        data = read_preferences()

    except (OSError, ValueError):
        if value is not None:
            raise ValueError(
                "Settings cannot be read. "
                "Use Reset to Default first."
            )

        data = {}

    data["games_directory"] = selected

    atomic_text(
        SETTINGS_FILE,
        json.dumps(data, indent=4) + "\n",
    )


def verify_password_entry(entry, stored):
    if not isinstance(stored, str) or not stored:
        return False

    if not stored.startswith(HASH_PREFIX + "$"):
        # Accept the existing plaintext password until it is changed.
        return hmac.compare_digest(
            entry.encode("utf-8"),
            stored.encode("utf-8"),
        )

    try:
        prefix, count, salt, expected = stored.split("$")
        iterations = int(count)

        if not 100000 <= iterations <= 2000000:
            return False

        salt_bytes = bytes.fromhex(salt)
        expected_bytes = bytes.fromhex(expected)

        if len(salt_bytes) != 16 or len(expected_bytes) != 32:
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            entry.encode("utf-8"),
            salt_bytes,
            iterations,
        )

        return hmac.compare_digest(
            actual,
            expected_bytes,
        )

    except (ValueError, TypeError, OverflowError):
        return False


def change_password(current, new, confirmation):
    # Share the existing Home login lockout.
    try:
        with LOCKOUT_FILE.open(encoding="utf-8") as file:
            state = json.load(file)

        failed = int(state["failed"])
        locked_until = float(state["locked_until"])

        if (
            not math.isfinite(locked_until)
            or not 0 <= failed <= 3
        ):
            raise ValueError("Invalid lockout state.")

    except FileNotFoundError:
        failed, locked_until = 0, 0

    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError(
            "Could not read login lockout state. "
            "Password was not changed."
        )

    if time.time() < locked_until:
        raise ValueError(
            "Login is locked. Wait for the lockout "
            "to expire before changing the password."
        )

    if (
        not 4 <= len(new) <= 64
        or "\n" in new
        or "\r" in new
        or not new.strip()
    ):
        raise ValueError(
            "Use 4-64 characters with no line breaks."
        )

    # Avoid setting a password the Home touchscreen keyboard cannot enter.
    allowed = set(
        string.ascii_letters
        + string.digits
        + " .-_!@#$%^&*(),"
    )

    if any(character not in allowed for character in new):
        raise ValueError(
            "Use letters, digits, spaces, or .-_!@#$%^&*(), "
            "so the Home keyboard can enter it."
        )

    if new != confirmation:
        raise ValueError("The new passwords do not match.")

    if new == current:
        raise ValueError("Choose a different new password.")

    try:
        stored = PASSWORD_FILE.read_text(
            encoding="utf-8"
        ).strip("\r\n")

    except OSError:
        raise ValueError(
            "The current password file cannot be read."
        )

    if not verify_password_entry(current, stored):
        failed += 1

        locked_until = (
            time.time() + 300
            if failed >= 3
            else 0
        )

        atomic_text(
            LOCKOUT_FILE,
            json.dumps(
                {
                    "failed": 0 if failed >= 3 else failed,
                    "locked_until": locked_until,
                }
            ),
        )

        raise ValueError(
            "Current password is incorrect."
            + (
                " Locked for five minutes."
                if locked_until
                else ""
            )
        )

    salt = os.urandom(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        new.encode("utf-8"),
        salt,
        HASH_ITERATIONS,
    )

    record = "$".join(
        (
            HASH_PREFIX,
            str(HASH_ITERATIONS),
            salt.hex(),
            digest.hex(),
        )
    )

    # Only the salted hash is written. Never log the entered passwords.
    atomic_text(
        PASSWORD_FILE,
        record + "\n",
    )