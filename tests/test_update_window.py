"""Check for updates answers in one window, against a release source on this computer."""

from __future__ import annotations

import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from qr import APP_VERSION, updates
from qr.update_ui import _with_advice
from test_ui import app, pump, settings_file, wait, window  # noqa: F401

NEW = "2099.01.01.1"
NOTES = f"https://github.com/dgoldwas/QuickResize/releases/tag/v{NEW}"
SETUP = b"not a real installer" * 30000


class Source:
    """A stand-in for GitHub. Answers wait halfway until `go` is set."""

    def __init__(self):
        source = self
        self.status, self.version, self.setup, self.requests = 200, NEW, SETUP, []
        self.go = threading.Event()
        self.go.set()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                source.requests.append(self.path)
                body = source.release() if self.path == "/latest" else source.setup
                if self.path == "/latest":
                    source.go.wait(20)
                self.send_response(source.status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body[: len(body) // 2])
                    source.go.wait(20)
                    self.wfile.write(body[len(body) // 2 :])
                except OSError:
                    pass  # Canceled.

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def release(self) -> bytes:
        asset = {"name": f"QuickResize-{self.version}-Setup.exe", "browser_download_url": f"{self.url}/setup", "size": 52 * 1048576, "digest": "sha256:" + hashlib.sha256(SETUP).hexdigest()}
        return json.dumps({"tag_name": f"v{self.version}", "html_url": NOTES, "assets": [asset]}).encode()


@pytest.fixture
def source(monkeypatch):
    source = Source()
    monkeypatch.setattr(updates, "LATEST_API", f"{source.url}/latest")
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    monkeypatch.setattr("qr.glass.QDialog.exec", lambda self: pytest.fail(f"a message box: {self.windowTitle()}"))
    yield source
    source.go.set()
    source.server.shutdown()
    source.server.server_close()


@pytest.fixture
def opened(monkeypatch):
    urls = []
    monkeypatch.setattr("qr.update_ui.QDesktopServices.openUrl", lambda url: urls.append(url.toString()) or True)
    return urls


@pytest.fixture
def launched(monkeypatch):
    calls = []
    monkeypatch.setattr(updates, "launch_installer_after_exit", lambda *args: calls.append(args))
    return calls


def dialogs():
    return [widget for widget in QApplication.topLevelWidgets() if isinstance(widget, QDialog) and widget.isVisible()]


def shown():
    """The one open window's title, heading, text, and buttons from left to right with the accent one starred."""
    (dialog,) = dialogs()
    row = sorted(dialog.buttons.values(), key=lambda item: item.x())
    return dialog.windowTitle(), dialog.heading.text(), dialog.body.text(), [item.text() + "*" * (item.property("kind") == "primary") for item in row]


def ask(window):  # noqa: F811
    window.menu.update_action.trigger()


def wait_for(heading):
    wait(lambda: dialogs() and shown()[1] == heading, 10)


def click(name):
    dialogs()[0].buttons[name].click()


def ready(window, source):  # noqa: F811
    ask(window)
    wait_for("A new version is available")
    click("Download and install")
    wait_for("The update is ready")


def test_up_to_date(window, source, opened):  # noqa: F811
    source.version = APP_VERSION
    ask(window)
    wait_for("QuickResize is up to date")
    assert shown() == ("Check for Updates", "QuickResize is up to date", f"You have QuickResize {APP_VERSION}.", ["Release notes", "Close"])
    dialog = dialogs()[0]
    assert dialog.isModal() and dialog.parentWidget() is window and dialog.focusWidget() is dialog.buttons["Close"]
    assert (dialog.frameGeometry().center() - window.frameGeometry().center()).manhattanLength() <= 4
    click("Release notes")
    assert opened == [updates.RELEASES_URL] and dialogs() == [dialog]
    click("Close")
    assert dialogs() == [] and window.toasts.toasts == []


def test_a_new_version_for_an_installed_copy(window, source, opened):  # noqa: F811
    ask(window)
    wait_for("A new version is available")
    assert shown() == (
        "Update available", "A new version is available",
        f"QuickResize {NEW} is available. You have {APP_VERSION}.\n\n"
        "Download the installer (52 MB) while you keep working. QuickResize will ask before closing to install it and reopen.",
        ["Release notes", "Later", "Download and install*"],
    )
    click("Release notes")
    assert opened == [NOTES]
    click("Later")
    assert dialogs() == [] and window.menu.update_action.text() == f"Update to {NEW}" and window.toasts.toasts == []
    ask(window)  # The menu item now opens the same window without asking GitHub again.
    assert shown()[1] == "A new version is available" and source.requests == ["/latest"]
    QTest.keyClick(dialogs()[0], Qt.Key.Key_Escape)
    assert dialogs() == [] and source.requests == ["/latest"]


def test_the_window_fits_each_text(window, source):  # noqa: F811
    ask(window)
    wait_for("A new version is available")
    dialog = dialogs()[0]
    tall, center = dialog.height(), dialog.frameGeometry().center()
    dialog.set_text("One line.")
    pump()
    assert dialog.body.height() < 25 and dialog.height() < tall
    assert (dialog.frameGeometry().center() - center).manhattanLength() <= 4


def test_a_portable_copy_says_it_cannot_update_itself(window, source, opened, monkeypatch):  # noqa: F811
    monkeypatch.setattr(updates, "is_installed", lambda: False)
    ask(window)
    wait_for("A new version is available")
    title, _heading, text, buttons = shown()
    assert title == "Update available" and "This copy is portable, so it can't update itself." in text and "Download the installer" not in text
    assert buttons == ["Release notes", "Later", "Open download page*"]
    click("Open download page")
    assert opened == [NOTES] and dialogs() == []


def test_a_failed_check_says_why(window, source):  # noqa: F811
    source.status = 403
    ask(window)
    wait_for("QuickResize couldn't check for updates")
    title, _heading, text, buttons = shown()
    assert title == "Check for Updates" and buttons == ["Close"] and text.startswith("GitHub is limiting how often this computer can ask.")
    QTest.keyClick(dialogs()[0], Qt.Key.Key_Escape)
    assert dialogs() == [] and window.toasts.toasts == []


def test_offline_says_why(window, source, monkeypatch):  # noqa: F811
    monkeypatch.setattr(updates, "LATEST_API", "http://127.0.0.1:1/latest")
    ask(window)
    wait_for("QuickResize couldn't check for updates")
    assert shown()[2] == "GitHub couldn't be reached. Check the internet connection and try again."


def test_checking_can_be_canceled_and_a_second_check_brings_the_window_forward(window, source, monkeypatch):  # noqa: F811
    source.go.clear()
    ask(window)
    ask(window)
    assert dialogs() == []  # Not for an answer that comes at once.
    wait_for("Checking for updates…")
    assert shown() == ("Check for Updates", "Checking for updates…", "", ["Cancel"])
    assert dialogs()[0].progress.isVisible() and dialogs()[0].progress.maximum() == 0
    first, raised = dialogs()[0], []
    monkeypatch.setattr(type(first), "raise_", lambda self: raised.append(self))
    ask(window)
    assert dialogs() == [first] and raised == [first]
    click("Cancel")
    ask(window)  # Waits for the answer already on its way.
    wait_for("Checking for updates…")
    assert len(source.requests) == 1
    click("Cancel")
    source.go.set()
    wait(lambda: window.updater.available is not None, 10)
    pump()
    assert dialogs() == [] and window.toasts.toasts == []


@pytest.mark.parametrize(("status", "version"), [(200, APP_VERSION), (200, NEW), (500, NEW)])
def test_an_automatic_check_stays_quiet(window, source, status, version):  # noqa: F811
    source.status, source.version = status, version
    window.updater.check(manual=False)
    wait(lambda: source.requests and not window.updater.checking, 10)
    pump()
    assert dialogs() == [] and window.toasts.toasts == []
    assert window.menu.update_action.text() == (f"Update to {NEW}" if (status, version) == (200, NEW) else "Check for Updates…")


def test_a_check_joins_the_automatic_one_under_way(window, source):  # noqa: F811
    source.go.clear()
    window.updater.check(manual=False)
    wait(lambda: source.requests, 10)
    ask(window)
    source.go.set()
    wait_for("A new version is available")
    assert source.requests == ["/latest"]


def test_a_download_asks_before_closing(window, source, launched):  # noqa: F811
    ready(window, source)
    assert shown() == ("Update ready", "The update is ready", f"QuickResize will close, install {NEW} and reopen. Windows will ask for permission.", ["Later", "Install now*"])
    click("Later")
    assert window.isVisible() and window.menu.update_action.text() == "Install update"
    ask(window)
    click("Install now")
    assert not window.isVisible() and dialogs() == []
    ((path, version),) = launched
    assert version == NEW and path.read_bytes() == SETUP


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Space])
def test_a_stray_key_does_not_install(window, source, launched, key):  # noqa: F811
    ready(window, source)
    dialog = dialogs()[0]
    assert dialog.focusWidget() is dialog.buttons["Later"] and dialog.buttons["Install now"].property("kind") == "primary"
    QTest.keyClick(dialog.focusWidget(), key)
    assert dialogs() == [] and window.isVisible() and launched == []
    ask(window)
    assert dialogs()[0].focusWidget() is dialogs()[0].buttons["Later"]
    click("Later")


def test_later_means_closing_afterward_does_not_install(window, source, launched):  # noqa: F811
    ready(window, source)
    QTest.keyClick(dialogs()[0], Qt.Key.Key_Escape)
    window.close()
    assert not window.isVisible() and launched == []


def test_a_download_shows_progress_and_can_be_canceled(window, source):  # noqa: F811
    ask(window)
    wait_for("A new version is available")
    source.go.clear()
    click("Download and install")
    assert dialogs() == []
    wait(lambda: window.updater._fraction > 0, 10)
    assert window.menu.update_action.text().startswith("Downloading… ") and window.menu.update_action.isEnabled()
    ask(window)
    title, heading, text, buttons = shown()
    assert (title, heading, buttons) == ("Update available", "Downloading the update", ["Cancel download", "Close"])
    assert text in ("22 MB of 52 MB. You can keep working.", "23 MB of 52 MB. You can keep working.", "26 MB of 52 MB. You can keep working.")
    assert dialogs()[0].progress.isVisible() and 400 < dialogs()[0].progress.value() <= 500
    click("Cancel download")
    source.go.set()
    wait(lambda: not window.updater.downloading, 10)
    pump()
    assert dialogs() == [] and window.toasts.toasts == [] and window.menu.update_action.text() == f"Update to {NEW}"
    assert not list(updates.work_folder().iterdir())


def test_a_failed_download_says_why(window, source):  # noqa: F811
    source.setup = b"something else"
    ask(window)
    wait_for("A new version is available")
    click("Download and install")
    wait_for("The update couldn't be downloaded")
    assert shown()[0] == "Update available" and shown()[2:] == ("The downloaded installer is damaged. Try again.", ["Close"])
    click("Close")
    assert window.toasts.toasts == [] and window.menu.update_action.text() == f"Update to {NEW}"


@pytest.mark.parametrize("later", [True, False])
def test_the_question_waits_for_a_batch(window, source, later):  # noqa: F811
    window.updater._free_timer.setInterval(20)
    ask(window)
    wait_for("A new version is available")
    window.is_running = True
    try:
        click("Download and install")
        wait(lambda: window.updater.pending_setup is not None, 10)
        pump(100)
        assert dialogs() == []
        ask(window)
        assert shown()[2:] == (f"QuickResize will close, install {NEW} and reopen. Finish or cancel the batch first. Windows will ask for permission.", ["Later", "Install now*"])
        assert not dialogs()[0].buttons["Install now"].isEnabled()
        if later:
            click("Later")
    finally:
        window.is_running = False
    wait(lambda: dialogs() and dialogs()[0].buttons["Install now"].isEnabled(), 10)
    assert shown()[2] == f"QuickResize will close, install {NEW} and reopen. Windows will ask for permission."


def test_a_check_answers_during_a_batch(window, source):  # noqa: F811
    window.is_running = True
    try:
        ask(window)
        wait_for("A new version is available")
    finally:
        window.is_running = False


@pytest.mark.parametrize(("reason", "text"), [("GitHub answered 500 Error.", "GitHub answered 500 Error. Try again later."), ("The download is damaged. Try again.", "The download is damaged. Try again.")])
def test_a_failure_always_says_what_to_do(reason, text):
    assert _with_advice(reason) == text


def test_an_installer_that_cannot_start_is_reported_in_the_window(window, source, monkeypatch):  # noqa: F811
    seen = []
    monkeypatch.setattr(updates, "launch_installer_after_exit", lambda *_args: (_ for _ in ()).throw(OSError("No PowerShell")))
    ready(window, source)
    monkeypatch.setattr("qr.update_window.UpdateWindow.exec", lambda self: seen.append((self.windowTitle(), self.heading.text(), self.body.text())))
    click("Install now")
    ((title, heading, text),) = seen
    assert (title, heading) == ("Update ready", "The update couldn't be started") and text.startswith("No PowerShell.\n\nTo install the update yourself, run ")

