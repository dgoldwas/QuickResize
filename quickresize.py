"""QuickResize - lightweight Windows bulk image resizer.

Run with: python quickresize.py
Install dependencies with: pip install -r requirements.txt
"""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from qr import APP_NAME, APP_VERSION, theme
from qr.glass import FocusRing
from qr.handoff import Receiver, paths_from_arguments, send_to_running
from qr.settings import finish_saving
from qr.window import MainWindow, asset_path


def create_application(argv: list[str]) -> QApplication:
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")
    app.setFont(theme.ui_font(10))
    FocusRing(app)
    app.setWindowIcon(QIcon(str(asset_path("QuickResize.ico"))))
    return app


def main() -> int:
    # Files dropped on the EXE or a shortcut arrive as arguments.
    paths = paths_from_arguments(sys.argv[1:])
    if send_to_running(paths):
        return 0
    if sys.platform == "win32":
        # Group the window under the app's own taskbar icon when run from source.
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("QuickResize.App")
        except (AttributeError, OSError):
            pass
    app = create_application(sys.argv)
    window = MainWindow()
    window.show()
    receiver = Receiver(window.receive_paths)
    window.closed.connect(receiver.close)
    window.open_paths(paths)
    code = app.exec()
    finish_saving()
    return code


if __name__ == "__main__":
    sys.exit(main())
