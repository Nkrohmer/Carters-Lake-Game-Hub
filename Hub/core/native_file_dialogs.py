"""Native OS file dialogs. Call from Kivy's main UI thread."""
from pathlib import Path
from threading import current_thread, main_thread


def _choose(title, initial, image=False):
    if current_thread() is not main_thread():
        raise RuntimeError('File selection must run on the main UI thread.')
    root = None
    try:
        import tkinter as tk
        from tkinter import filedialog
        start = Path(initial).expanduser() if initial else Path.home()
        if start.is_file():
            start = start.parent
        if not start.is_dir():
            start = Path.home()
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        root.update_idletasks()
        options = dict(parent=root, title=title, initialdir=str(start))
        if image:
            result = filedialog.askopenfilename(
                filetypes=[('Images', '*.png *.jpg *.jpeg *.gif *.bmp'), ('All files', '*.*')], **options)
            if result and not Path(result).is_file():
                raise ValueError('The selected file is no longer available.')
        else:
            result = filedialog.askdirectory(mustexist=True, **options)
            if result and not Path(result).is_dir():
                raise ValueError('The selected folder is no longer available.')
        return str(Path(result)) if result else ''
    except ImportError as error:
        raise RuntimeError('Native file selection requires Tcl/Tk support in your Python installation.') from error
    finally:
        if root is not None:
            try:
                root.destroy()
            except Exception:
                pass
        try:
            from kivy.core.window import Window
            Window.raise_window()
        except Exception:
            pass


def choose_directory(initial=None, title='Choose folder'):
    return _choose(title, initial)


def choose_image_file(initial=None, title='Choose image or GIF'):
    return _choose(title, initial, image=True)
