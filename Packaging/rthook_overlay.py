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
