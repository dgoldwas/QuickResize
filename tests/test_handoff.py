"""Files dropped on the EXE or a shortcut, which Windows passes as arguments."""

from __future__ import annotations

import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QDialog

from qr.handoff import Receiver, paths_from_arguments, send_to_running
from test_ui import app, images, names, pump, settings_file, wait, window  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Uses Windows messages")


@pytest.fixture
def channel():
    return f"QuickResize.Test.{uuid.uuid4().hex}"


def send_from_another_process(paths, channel):
    code = (
        "import sys; from qr.handoff import *; "
        "sys.exit(0 if send_to_running(paths_from_arguments(sys.argv[2:]), sys.argv[1]) else 3)"
    )
    return subprocess.Popen([sys.executable, "-c", code, channel, *map(str, paths)], cwd=ROOT)


def test_arguments_become_absolute_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert paths_from_arguments(["a.png", "", str(tmp_path / "b")]) == [tmp_path / "a.png", tmp_path / "b"]


def test_nothing_is_sent_without_files_or_a_running_copy(tmp_path, channel):
    assert not send_to_running([], channel)
    assert not send_to_running([tmp_path / "a.png"], channel)


@windows_only
def test_another_process_adds_to_the_open_window(window, tmp_path, channel):  # noqa: F811
    paths = images(tmp_path / "s \u00e9\u65e5\u672c", 2)
    receiver = Receiver(window.receive_paths, channel)
    window.closed.connect(receiver.close)
    process = send_from_another_process(paths, channel)
    wait(lambda: process.poll() is not None)
    assert process.returncode == 0
    wait(lambda: window.file_list.count() == 2)
    assert names(window) == ["p0.png", "p1.png"]

    window.close()
    assert not send_to_running(paths, channel)


@windows_only
def test_a_window_that_is_quitting_turns_files_away(window, tmp_path, channel):  # noqa: F811
    receiver = Receiver(window.receive_paths, channel)
    window._close_after_run = True
    assert not send_to_running([tmp_path], channel)
    window._close_after_run = False
    receiver.close()


def test_files_wait_for_a_running_batch(window, tmp_path):  # noqa: F811
    window.is_running = True
    window.open_paths(images(tmp_path / "s", 1))
    window.open_paths(images(tmp_path / "t", 2)[1:])
    pump(300)
    assert window.file_list.count() == 0 and "when this batch finishes" in window.message_label.text()
    window.is_running = False
    wait(lambda: window.file_list.count() == 2)
    assert not window._waiting_timer.isActive()


def test_files_wait_for_an_open_dialog(window, tmp_path):  # noqa: F811
    dialog = QDialog(window)
    dialog.open()
    assert QApplication.activeModalWidget() is dialog
    window.open_paths(images(tmp_path / "s", 1))
    pump(300)
    assert window.file_list.count() == 0
    dialog.close()
    wait(lambda: window.file_list.count() == 1)
