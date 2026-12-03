# PyInstaller spec for the Carters Lake Game Hub (Windows, onedir).
# Build with build_installer.ps1; do not run directly.
import os
from kivy.tools.packaging.pyinstaller_hooks import (
    get_deps_all, hookspath, runtime_hooks,
)

PKG = os.path.abspath(SPECPATH)
ROOT = os.path.dirname(PKG)
HUB = os.path.join(ROOT, "Hub")

# Keep the Hub's own layout: with onedir, __file__ resolves inside
# <install>\_internal, so HUB_DIR = _internal, Hub.exe sits in <install>,
# and the Games folder = <install>\Games.

# Version stamp (set by build_installer.ps1) shown in Hub.exe > Properties > Details.
from PyInstaller.utils.win32.versioninfo import (
    VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct,
    VarFileInfo, VarStruct,
)
VERSION = os.environ.get("HUB_VERSION", "0.1.0")
BUILD = os.environ.get("HUB_BUILD", "unknown")
DISPLAY = "%s (updated %s)" % (VERSION, BUILD)
_nums = tuple(int(x) for x in (VERSION.split(".") + ["0"] * 4)[:4])
_vi = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_nums, prodvers=_nums, mask=0x3F, flags=0x0,
                      OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", "Carters Lake Capstone"),
            StringStruct("FileDescription", "Carters Lake Game Hub"),
            StringStruct("FileVersion", DISPLAY),
            StringStruct("OriginalFilename", "Hub.exe"),
            StringStruct("ProductName", "Carters Lake Game Hub"),
            StringStruct("ProductVersion", DISPLAY),
        ])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)
os.makedirs(os.path.join(PKG, "build"), exist_ok=True)
VERSION_FILE = os.path.join(PKG, "build", "version_info.txt")
with open(VERSION_FILE, "w", encoding="utf-8") as _f:
    _f.write(str(_vi))
datas = [
    (os.path.join(HUB, "assets"), "assets"),
    (os.path.join(HUB, "exit_overlay.py"), "."),
    (os.path.join(HUB, "admin_panel_password.txt"), "."),
]

# SDL2/GLEW/ANGLE DLLs live in <base python>\share\<dep>\bin. kivy_deps
# looks under the venv prefix and finds nothing, so search both.
import sys
binaries = []
_prefixes = {sys.prefix, sys.base_prefix}
if os.environ.get("HUB_HOST_PREFIX"):
    _prefixes.add(os.environ["HUB_HOST_PREFIX"])  # the project .venv that holds Kivy
for prefix in _prefixes:
    for dep in ("sdl2", "glew", "angle"):
        folder = os.path.join(prefix, "share", dep, "bin")
        if os.path.isdir(folder):
            for name in os.listdir(folder):
                if name.lower().endswith(".dll"):
                    binaries.append((os.path.join(folder, name), "."))
# ffpyplayer (video previews) keeps its ffmpeg DLLs in share\ffpyplayer\ffmpeg\bin
# and its own SDL in share\ffpyplayer\sdl\bin. Without the ffmpeg DLLs the exe
# logs "DLL load failed while importing player" and no clip plays.
_have = {os.path.basename(src).lower() for src, _ in binaries}
for prefix in _prefixes:
    for sub in (("ffmpeg", "bin"), ("sdl", "bin")):
        folder = os.path.join(prefix, "share", "ffpyplayer", *sub)
        if os.path.isdir(folder):
            for name in os.listdir(folder):
                # keep Kivy's own SDL2 DLLs when the names clash
                if name.lower().endswith(".dll") and name.lower() not in _have:
                    binaries.append((os.path.join(folder, name), "."))
                    _have.add(name.lower())
binaries = list(dict.fromkeys(binaries))

kivy_deps = get_deps_all()

# Preview clips: pull in everything ffpyplayer needs (its ffmpeg DLLs, .pyd
# modules) explicitly instead of relying on hook discovery, which can miss
# them when the package lives in a different venv than the build env.
from PyInstaller.utils.hooks import collect_all
_ff_datas, _ff_binaries, _ff_hidden = collect_all("ffpyplayer")

a = Analysis(
    [os.path.join(HUB, "main.py")],
    pathex=[HUB],
    binaries=binaries + kivy_deps["binaries"] + _ff_binaries,
    datas=datas + _ff_datas,
    hiddenimports=kivy_deps["hiddenimports"] + _ff_hidden + [
        "exit_overlay", "tkinter", "tkinter.filedialog",
        "pypdfium2", "reportlab", "PIL", "ffpyplayer",
        "kivy.core.video.video_ffpyplayer",
        # Cython modules ffpyplayer imports at runtime; PyInstaller can't see
        # them ("No module named 'ffpyplayer.player.queue'" otherwise).
        "ffpyplayer.pic", "ffpyplayer.threading", "ffpyplayer.tools",
        "ffpyplayer.writer", "ffpyplayer.player.player",
        "ffpyplayer.player.clock", "ffpyplayer.player.core",
        "ffpyplayer.player.decoder", "ffpyplayer.player.frame_queue",
        "ffpyplayer.player.queue",
    ],
    hookspath=hookspath(),
    runtime_hooks=runtime_hooks() + [os.path.join(PKG, "rthook_overlay.py")],
    # numpy is only lazily imported by PIL (fromarray) and Android/picamera camera code; the Hub uses none.
    excludes=kivy_deps["excludes"] + ["numpy"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Hub",
    version=VERSION_FILE,
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Hub", upx=False)
