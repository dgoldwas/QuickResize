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
CHECKING_DELAY_MS = 500  # A quicker answer shows at once, without a flash of this window.


def _with_advice(reason: str) -> str:
    """Say what to do when the reason doesn't."""
    return reason if "again" in reason else f"{reason} Try again later."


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
        self._asked = False  # Someone is waiting for the check's answer.
        self._fraction = 0.0
        self._install_on_close = False
        self._cancel = threading.Event()
        self._waiting: Callable[[], None] | None = None
        self._waits_for_batch = True

        self._checked.connect(self._on_checked)
        self._check_failed.connect(self._on_check_failed)
        self._progress.connect(self._on_progress)
        self._downloaded.connect(self._on_downloaded)
        self._download_failed.connect(self._on_download_failed)
        action.triggered.connect(self.on_click)

        self._free_timer = QTimer(self)
        self._free_timer.setInterval(FREE_CHECK_MS)
        self._free_timer.timeout.connect(self._show_waiting)
        self._checking_timer = QTimer(self)
        self._checking_timer.setSingleShot(True)
        self._checking_timer.setInterval(CHECKING_DELAY_MS)
        self._checking_timer.timeout.connect(lambda: self._report(self._show_checking, during_batch=True))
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
            action.setText("Check for Updates…")
            action.setToolTip(f"{APP_NAME} {APP_VERSION}: check for updates")

    def report_last_result(self) -> None:
        """Say how the update that closed the previous session went."""
        result = updates.take_last_result()
        if not result:
            return
        if result.lower().startswith("failed"):
            detail = result.split(":", 1)[1].strip() if ":" in result else result
            self.window.notify(f"The last update didn't install ({detail}). Try Help → Check for Updates…", warning=True)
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

    def _show(self, title: str, heading: str, text: str, *choices: Choice, progress: float | None = None) -> None:
        """Show a state in the open window, or in a new one."""
        self._asked = False
        self._stop_waiting()
        if self.dialog is None:
            self.dialog = UpdateWindow(self.window)
            self.dialog.finished.connect(self._closed)
        self.dialog.show_state(title, heading, text, choices, progress)
        self.dialog.show()

    def _closed(self) -> None:
        dialog, self.dialog = self.dialog, None
        self._asked = False
        dialog.deleteLater()

    def _report(self, show: Callable[[], None], during_batch: bool = False) -> None:
        """Show news at once in the open window, or else when nothing is in the way."""
        if self.dialog is not None:
            show()
        else:
            self._show_when_free(show, during_batch)

    def _show_when_free(self, show: Callable[[], None], during_batch: bool = False) -> None:
        """Not on top of Preferences or an open menu, nor during a batch unless a person just asked."""
        self._waiting = show
        self._waits_for_batch = not during_batch
        self._free_timer.start()
        self._show_waiting()

    def _show_waiting(self) -> None:
        window = self.window
        busy = (window.is_running and self._waits_for_batch) or not window.isVisible() or window.isMinimized() or QApplication.activePopupWidget() is not None
        if self._waiting is not None and not busy and QApplication.activeModalWidget() in (None, self.dialog):
            self._waiting()

    def _stop_waiting(self) -> None:
        self._waiting = None
        self._free_timer.stop()
        self._checking_timer.stop()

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
            if self._asked:
                return  # The window is about to open.
            self._stop_waiting()
            self._asked = True
            self._checking_timer.start()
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

    def _show_checking(self) -> None:
        self._show("Check for Updates", "Checking for updates…", "", Choice("Cancel"), progress=-1)
        self._asked = True

    def _on_checked(self, found: updates.AvailableUpdate | None) -> None:
        self.checking = False
        self.available = found
        self.show_state()
        if not self._asked:
            return
        self._asked = False
        self._checking_timer.stop()
        self._report(self._show_up_to_date if found is None else self._show_available, during_batch=True)

    def _show_up_to_date(self) -> None:
        self._show("Check for Updates", f"{APP_NAME} is up to date", f"You have {APP_NAME} {APP_VERSION}.", self._release_notes(), Choice("Close"))

    def _on_check_failed(self, message: str) -> None:
        # Automatic checks fail quietly when offline and try again later.
        self.checking = False
        if self._asked:
            self._asked = False
            self._checking_timer.stop()
            text = _with_advice(message)
            self._report(lambda: self._show("Check for Updates", f"{APP_NAME} couldn't check for updates", text, Choice("Close")), during_batch=True)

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
        total = self._chosen.size / 1048576
        done = f"{total * self._fraction:.0f} MB of {total:.0f} MB" if total else f"{self._fraction:.0%} done"
        return f"{done}. You can keep working."

    def _show_downloading(self) -> None:
        self._show(
            "Update available", "Downloading the update", self._downloading_text(),
            Choice("Cancel download", self._cancel_download), Choice("Close"), progress=self._fraction,
        )

    def _cancel_download(self) -> None:
        if self.downloading:
            self._cancel.set()  # The thread notices at its next piece, and reports that it stopped.
            self.show_state()

    def _on_progress(self, fraction: float) -> None:
        self._fraction = fraction
        if self.downloading:
            self.show_state()
            if self.dialog is not None:
                self.dialog.set_text(self._downloading_text(), fraction)

    def _on_download_failed(self, message: str) -> None:
        self.downloading = False
        self.show_state()
        if not self._cancel.is_set():
            text = _with_advice(message)
            self._report(lambda: self._show("Update available", "The update couldn't be downloaded", text, Choice("Close")))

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
        # It can open by itself, so a stray Enter or Space must not close the app.
        running = self.window.is_running
        text = f"{APP_NAME} will close, install {self._chosen.version} and reopen."
        if running:
            text += " Finish or cancel the batch first."
        elif self.window.entries:
            text += " The list of files is not kept."
        text += " Windows will ask for permission."
        self._show("Update ready", "The update is ready", text, Choice("Later", focus=True), Choice("Install now", self._install, primary=True, enabled=not running))
        if running:
            self._show_when_free(self._show_ready)  # Asks again, or allows it in the open window, once the batch is done.

    def _install(self) -> None:
        if self.window.is_running:
            self._show_ready()
            return
        # The window's closeEvent hands the installer to the helper, unless something keeps the window open.
        self._install_on_close = True
        self._install_on_close = self.window.close()

    def launch_pending(self) -> None:
        """Called as the window closes: start the helper that installs the update, if the answer was Install now."""
        if not self._install_on_close or self.pending_setup is None:
            return
        try:
            updates.launch_installer_after_exit(self.pending_setup, self._chosen.version)
        except OSError as error:
            dialog = UpdateWindow(None)
            dialog.show_state("Update ready", "The update couldn't be started", f"{(error.strerror or str(error)).rstrip('.')}.\n\nTo install the update yourself, run {self.pending_setup}", (Choice("Close"),))
            dialog.exec()
