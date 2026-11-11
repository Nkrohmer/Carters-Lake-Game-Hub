"""PyInstaller runtime hook (packaging only, no repo source changed).

The Hub starts the Exit Game button with:
    [sys.executable, ".../exit_overlay.py", "<game pid>"]
When frozen, sys.executable is Hub.exe, which would open a second Hub.
Catch that call here, run exit_overlay instead, and exit.
"""
import os
import runpy
import sys

if getattr(sys, "frozen", False):
    # Use ANGLE (Direct3D) instead of native OpenGL. VMs and machines with
    # no OpenGL driver only expose Microsoft's GL 1.1 "GDI Generic" renderer,
    # which Kivy rejects (needs 2.0+). ANGLE works on any D3D11/WARP system.
    os.environ.setdefault("KIVY_GL_BACKEND", "angle_sdl2")

if (
    getattr(sys, "frozen", False)
    and len(sys.argv) >= 3
    and os.path.basename(sys.argv[1]).lower() == "exit_overlay.py"
):
    sys.argv = [sys.argv[0], sys.argv[2]]
    runpy.run_module("exit_overlay", run_name="__main__")
    sys.exit(0)


def _setup_debug_log():
    """Write everything the Hub prints or crashes with to Logs\\hub.log.

    Hub.exe has no console window, so without this a startup failure is
    completely silent. Log is next to Hub.exe (falls back to %TEMP%).
    """
    import datetime
    import faulthandler
    import platform
    import traceback

    log_file = None
    for folder in (
        os.path.join(os.path.dirname(sys.executable), "Logs"),
        os.path.join(os.environ.get("TEMP", "."), "CartersLakeHubLogs"),
    ):
        try:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "hub.log")
            # keep the log small: start fresh once it passes ~2 MB
            if os.path.exists(path) and os.path.getsize(path) > 2_000_000:
                os.replace(path, os.path.join(folder, "hub.old.log"))
            log_file = open(path, "a", buffering=1, encoding="utf-8", errors="replace")
            break
        except OSError:
            continue
    if log_file is None:
        return

    sys.stdout = log_file
    sys.stderr = log_file
    faulthandler.enable(log_file)  # native crashes (DLL / GL / SDL)

    def _excepthook(exc_type, exc, tb):
        log_file.write("\n=== UNHANDLED EXCEPTION ===\n")
        log_file.write("".join(traceback.format_exception(exc_type, exc, tb)))
        log_file.flush()

    sys.excepthook = _excepthook

    print("\n" + "=" * 60)
    print("Hub start", datetime.datetime.now().isoformat(timespec="seconds"))
    print("exe:", sys.executable)
    print("cwd:", os.getcwd())
    print("python:", sys.version.split()[0], "|", platform.platform())
    print("KIVY_GL_BACKEND:", os.environ.get("KIVY_GL_BACKEND"))
    print("=" * 60)


if getattr(sys, "frozen", False):
    try:
        _setup_debug_log()
    except Exception:
        pass  # logging must never stop the Hub from starting
