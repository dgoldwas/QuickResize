"""The Help menu's update action checks at startup and every six hours, and installs on request."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import QApplication

from . import APP_NAME, APP_VERSION, updates
from .update_window import Choice, UpdateWindow

if TYPE_CHECKING:
    from .window import MainWindow

CHECK_INTERVAL_MS = 6 * 60 * 60 * 1000
FIRST_CHECK_DELAY_MS = 5000
FREE_CHECK_MS = 1000


class UpdateController(QObject):
    """Everything a person starts, and every question, is answered in one UpdateWindow."""

    # Emitted from worker threads; Qt delivers them on the UI thread.
    _checked = Signal(object)
    _check_failed = Signal(str)
    _progress = Signal(float)
    _downloaded = Signal(object)
    _download_failed = Signal(str)

    def __init__(self, window: MainWindow, action: QAction, automatic: bool):
        super().__init__(window)
        self.window = window
        self.action = action
        self.dialog: UpdateWindow | None = None
        self.available: updates.AvailableUpdate | None = None
        self._chosen: updates.AvailableUpdate | None = None  # The one being downloaded, or ready.
        self.pending_setup: Path | None = None
        self.checking = False
        self.downloading = False
        self._asked = False  # Someone is waiting for the check in the open window.
        self._fraction = 0.0
        self._install_on_close = False
        self._cancel = threading.Event()
        self._waiting: Callable[[], None] | None = None

        self._checked.connect(self._on_checked)
        self._check_failed.connect(self._on_check_failed)
        self._progress.connect(self._on_progress)
        self._downloaded.connect(self._on_downloaded)
        self._download_failed.connect(self._on_download_failed)
        action.triggered.connect(self.on_click)

        self._free_timer = QTimer(self)
        self._free_timer.setInterval(FREE_CHECK_MS)
        self._free_timer.timeout.connect(self._show_waiting)
        self._timer = QTimer(self)
        self._timer.setInterval(CHECK_INTERVAL_MS)
        self._timer.timeout.connect(lambda: self.check(manual=False))
        if automatic:
            # Let the window open first; the check is one small request.
            QTimer.singleShot(FIRST_CHECK_DELAY_MS, self, lambda: self.check(manual=False))
            self._timer.start()
        self.show_state()

    # ---------------------------------------------------------------- menu item

    def show_state(self) -> None:
        action = self.action
        action.setEnabled(not (self.downloading and self._cancel.is_set()))
        if self.downloading:
            action.setText("Canceling…" if self._cancel.is_set() else f"Downloading… {self._fraction:.0%}")
        elif self.pending_setup is not None:
            action.setText("Install update")
        elif self.available is not None:
            action.setText(f"Update to {self.available.version}")
            action.setToolTip(f"{APP_NAME} {self.available.version} is available (you have {APP_VERSION}).")
        else:
            action.setText("Check for updates")
            action.setToolTip(f"{APP_NAME} {APP_VERSION}: check for updates")

    def report_last_result(self) -> None:
        """Say how the update that closed the previous session went."""
        result = updates.take_last_result()
        if not result:
            return
        if result.lower().startswith("failed"):
            detail = result.split(":", 1)[1].strip() if ":" in result else result
            self.window.notify(f"The last update didn't install ({detail}). Try Help → Check for updates.", warning=True)
        elif result.lower().startswith("installed"):
            self.window.notify(f"Updated to {APP_NAME} {APP_VERSION}.")

    def shutdown(self) -> None:
        self._cancel.set()
        self._timer.stop()
        self._stop_waiting()
        if self.dialog is not None:
            self.dialog.reject()

    def _run(self, work: Callable[[], None]) -> None:
        def guarded() -> None:
            try:
                work()
            except RuntimeError:
                pass  # The window closed while the thread ran.

        threading.Thread(target=guarded, name="QuickResize update", daemon=True).start()

    # ---------------------------------------------------------------- the window

    def _show(self, title: str, heading: str, text: str, *choices: Choice) -> None:
        """Show a state in the open window, or in a new one."""
        self._asked = False
        self._stop_waiting()
        if self.dialog is None:
            self.dialog = UpdateWindow(self.window)
            self.dialog.finished.connect(self._closed)
        self.dialog.show_state(title, heading, text, choices)
        self.dialog.show()

    def _closed(self) -> None:
        dialog, self.dialog = self.dialog, None
        self._asked = False
        dialog.deleteLater()

    def _report(self, show: Callable[[], None]) -> None:
        """Tell how a download ended: at once in the open window, or else when nothing is in the way."""
        if self.dialog is not None:
            show()
        else:
            self._show_when_free(show)

    def _show_when_free(self, show: Callable[[], None]) -> None:
        """Show news that arrives by itself, but not on top of a batch, Preferences, or an open menu."""
        self._waiting = show
        self._free_timer.start()
        self._show_waiting()

    def _show_waiting(self) -> None:
        window = self.window
        busy = window.is_running or not window.isVisible() or window.isMinimized() or QApplication.activePopupWidget() is not None
        if self._waiting is not None and not busy and QApplication.activeModalWidget() in (None, self.dialog):
            self._waiting()

    def _stop_waiting(self) -> None:
        self._waiting = None
        self._free_timer.stop()

    def _release_notes(self, url: str = updates.RELEASES_URL) -> Choice:
        if not url.startswith("https://github.com/"):
            url = updates.RELEASES_URL
        return Choice("Release notes", lambda: self._browse(url), keep_open=True, tooltip="Open the release notes in your browser")

    def _browse(self, url: str) -> None:
        if not QDesktopServices.openUrl(QUrl(url)) and self.dialog is not None:
            self.dialog.set_text(f"Your browser could not be opened. The page is at {url}")

    # ---------------------------------------------------------------- checking

    def on_click(self) -> None:
        if self.dialog is not None:
            self.dialog.bring_forward()
        elif self.downloading:
            if not self._cancel.is_set():
                self._show_downloading()
        elif self.pending_setup is not None:
            self._show_ready()
        elif self.available is not None:
            self._show_available()
        else:
            self.check(manual=True)

    def check(self, manual: bool) -> None:
        if self.downloading or self.pending_setup is not None:
            return
        if manual:
            if self.dialog is not None:
                self.dialog.bring_forward()
                return
            self._show("Check for Updates", "Checking for updates…", "Asking GitHub for the latest version.", Choice("Cancel"))
            self._asked = True
        if self.checking:
            return  # Its answer goes to the window if one is waiting.
        self.checking = True

        def work() -> None:
            try:
                found = updates.check()
            except updates.UpdateError as error:
                self._check_failed.emit(str(error))
            else:
                self._checked.emit(found)

        self._run(work)

    def _on_checked(self, found: updates.AvailableUpdate | None) -> None:
        self.checking = False
        self.available = found
        self.show_state()
        if not self._asked:
            return
        if found is None:
            self._show("Check for Updates", f"{APP_NAME} is up to date", f"You have {APP_NAME} {APP_VERSION}.", self._release_notes(), Choice("Close"))
        else:
            self._show_available()

    def _on_check_failed(self, message: str) -> None:
        # Automatic checks fail quietly when offline and try again later.
        self.checking = False
        if self._asked:
            self._show("Check for Updates", f"{APP_NAME} couldn't check for updates", message, Choice("Close"))

    # ---------------------------------------------------------------- downloading

    def _show_available(self) -> None:
        update = self.available
        text = f"{APP_NAME} {update.version} is available. You have {APP_VERSION}.\n\n"
        if updates.is_installed():
            size = f" ({update.size / 1048576:.0f} MB)" if update.size else ""
            text += f"Download the installer{size} while you keep working. {APP_NAME} will ask before closing to install it and reopen."
            main = Choice("Download and install", lambda: self._download(update), primary=True)
        else:
            text += "This copy is portable, so it can't update itself. Get the new version from the download page."
            main = Choice("Open download page", lambda: self._open_download_page(update), primary=True, keep_open=True)
        self._show("Update available", "A new version is available", text, self._release_notes(update.release_url), Choice("Later"), main)

    def _open_download_page(self, update: updates.AvailableUpdate) -> None:
        if QDesktopServices.openUrl(QUrl(update.release_url)):
            self.dialog.accept()
        else:
            self.dialog.set_text(f"Your browser could not be opened. The page is at {update.release_url}")

    def _download(self, update: updates.AvailableUpdate) -> None:
        self.downloading = True
        self._chosen = update
        self._fraction = 0.0
        self._cancel = cancel = threading.Event()
        self.show_state()

        def work() -> None:
            try:
                path = updates.download(update, self._progress.emit, cancel)
            except updates.UpdateError as error:
                self._download_failed.emit(str(error))
            else:
                self._downloaded.emit(path)

        self._run(work)

    def _downloading_text(self) -> str:
        return f"{APP_NAME} is already downloading an update ({self._fraction:.0%}). You can keep working. {APP_NAME} will ask before closing to install it."

    def _show_downloading(self) -> None:
        self._show("Check for Updates", "Downloading the update", self._downloading_text(), Choice("Cancel download", self._cancel_download), Choice("Close"))

    def _cancel_download(self) -> None:
        if self.downloading:
            self._cancel.set()  # The thread notices at its next piece, and reports that it stopped.
            self.show_state()

    def _on_progress(self, fraction: float) -> None:
        self._fraction = fraction
        if self.downloading:
            self.show_state()
            if self.dialog is not None:
                self.dialog.set_text(self._downloading_text())

    def _on_download_failed(self, message: str) -> None:
        self.downloading = False
        self.show_state()
        if not self._cancel.is_set():
            self._report(lambda: self._show("Update available", "The update couldn't be downloaded", message, Choice("Close")))

    def _on_downloaded(self, path: Path) -> None:
        self.downloading = False
        if self._cancel.is_set():
            self.show_state()
            return
        self.pending_setup = path
        self.show_state()
        self._report(self._show_ready)

    # ---------------------------------------------------------------- installing

    def _show_ready(self) -> None:
        version = self._chosen.version
        if self.window.is_running:
            self._show("Update ready", "The update is ready", f"Finish or cancel the batch before updating {APP_NAME}.", Choice("Close"))
            self._show_when_free(self._show_ready)
            return
        kept = "\n\nThe list of files is not kept." if self.window.entries else ""
        self._show(
            "Update ready", "The update is ready",
            f"{APP_NAME} {version} is ready. Close {APP_NAME} to install it and reopen?{kept}",
            Choice("No"), Choice("Yes", self._install, primary=True),
        )

    def _install(self) -> None:
        if self.window.is_running:
            self._show_ready()
            return
        # The window's closeEvent hands the installer to the helper, unless something keeps the window open.
        self._install_on_close = True
        self._install_on_close = self.window.close()

    def launch_pending(self) -> None:
        """Called as the window closes: start the helper that installs the update, if the answer was Yes."""
        if not self._install_on_close or self.pending_setup is None:
            return
        try:
            updates.launch_installer_after_exit(self.pending_setup, self._chosen.version)
        except OSError as error:
            dialog = UpdateWindow(None)
            dialog.show_state("Update ready", "The update couldn't be started", f"{error}\n\nRun {self.pending_setup} to install it.", (Choice("Close"),))
            dialog.exec()
