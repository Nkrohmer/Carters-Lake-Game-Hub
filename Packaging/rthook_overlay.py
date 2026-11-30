"""PyInstaller runtime hook (packaging only, no repo source changed).

The Hub starts the Exit Game button with:
    [sys.executable, ".../exit_overlay.py", "<game pid>"]
When frozen, sys.executable is Hub.exe, which would open a second Hub.
Catch that call here, run exit_overlay instead, and exit.
"""
import os
import runpy
import sys

def _native_opengl_ok():
    """True if this machine has a real OpenGL 2.0+ driver (not GDI Generic).

    Creates a throwaway hidden window + GL context and reads GL_VERSION.
    Any failure returns False so we fall back to ANGLE.
    """
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        opengl32 = ctypes.windll.opengl32

        user32.CreateWindowExW.restype = wintypes.HWND
        user32.CreateWindowExW.argtypes = [
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
        ]
        user32.GetDC.restype = wintypes.HDC
        user32.GetDC.argtypes = [wintypes.HWND]
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        user32.DestroyWindow.argtypes = [wintypes.HWND]
        gdi32.ChoosePixelFormat.argtypes = [wintypes.HDC, ctypes.c_void_p]
        gdi32.SetPixelFormat.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_void_p]
        opengl32.wglCreateContext.restype = wintypes.HANDLE
        opengl32.wglCreateContext.argtypes = [wintypes.HDC]
        opengl32.wglMakeCurrent.argtypes = [wintypes.HDC, wintypes.HANDLE]
        opengl32.wglDeleteContext.argtypes = [wintypes.HANDLE]
        opengl32.glGetString.restype = ctypes.c_char_p
        opengl32.glGetString.argtypes = [ctypes.c_uint]

        class PIXELFORMATDESCRIPTOR(ctypes.Structure):
            _fields_ = [
                ("nSize", wintypes.WORD), ("nVersion", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("iPixelType", ctypes.c_ubyte),
                ("cColorBits", ctypes.c_ubyte), ("cRedBits", ctypes.c_ubyte),
                ("cRedShift", ctypes.c_ubyte), ("cGreenBits", ctypes.c_ubyte),
                ("cGreenShift", ctypes.c_ubyte), ("cBlueBits", ctypes.c_ubyte),
                ("cBlueShift", ctypes.c_ubyte), ("cAlphaBits", ctypes.c_ubyte),
                ("cAlphaShift", ctypes.c_ubyte), ("cAccumBits", ctypes.c_ubyte),
                ("cAccumRedBits", ctypes.c_ubyte), ("cAccumGreenBits", ctypes.c_ubyte),
                ("cAccumBlueBits", ctypes.c_ubyte), ("cAccumAlphaBits", ctypes.c_ubyte),
                ("cDepthBits", ctypes.c_ubyte), ("cStencilBits", ctypes.c_ubyte),
                ("cAuxBuffers", ctypes.c_ubyte), ("iLayerType", ctypes.c_ubyte),
                ("bReserved", ctypes.c_ubyte), ("dwLayerMask", wintypes.DWORD),
                ("dwVisibleMask", wintypes.DWORD), ("dwDamageMask", wintypes.DWORD),
            ]

        hwnd = user32.CreateWindowExW(0, "STATIC", "glprobe", 0, 0, 0, 1, 1,
                                      None, None, None, None)
        if not hwnd:
            return False
        hdc = user32.GetDC(hwnd)
        ctx = None
        try:
            pfd = PIXELFORMATDESCRIPTOR()
            pfd.nSize = ctypes.sizeof(PIXELFORMATDESCRIPTOR)
            pfd.nVersion = 1
            pfd.dwFlags = 0x25  # PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER
            pfd.cColorBits = 32
            pfd.cDepthBits = 24
            fmt = gdi32.ChoosePixelFormat(hdc, ctypes.byref(pfd))
            if not fmt or not gdi32.SetPixelFormat(hdc, fmt, ctypes.byref(pfd)):
                return False
            ctx = opengl32.wglCreateContext(hdc)
            if not ctx or not opengl32.wglMakeCurrent(hdc, ctx):
                return False
            version = (opengl32.glGetString(0x1F02) or b"").decode("ascii", "ignore")
            renderer = (opengl32.glGetString(0x1F01) or b"").decode("ascii", "ignore")
            if "gdi generic" in renderer.lower():
                return False
            return int(version.split(".")[0]) >= 2
        finally:
            opengl32.wglMakeCurrent(None, None)
            if ctx:
                opengl32.wglDeleteContext(ctx)
            user32.ReleaseDC(hwnd, hdc)
            user32.DestroyWindow(hwnd)
    except Exception:
        return False


if getattr(sys, "frozen", False):
    # Prefer native OpenGL (looks correct on real hardware). VMs and machines
    # with no OpenGL driver only expose Microsoft's GL 1.1 "GDI Generic"
    # renderer, which Kivy rejects (needs 2.0+), so fall back to ANGLE
    # (Direct3D) there. Set KIVY_GL_BACKEND yourself to override either way.
    if "KIVY_GL_BACKEND" not in os.environ and not _native_opengl_ok():
        os.environ["KIVY_GL_BACKEND"] = "angle_sdl2"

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
