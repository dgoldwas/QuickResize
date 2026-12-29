"""Files that another program holds open while they are being replaced or read."""

from __future__ import annotations

import ctypes
import json
import os
import stat
import subprocess
import threading
import time
from ctypes import wintypes
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QRect

from qr import updates
from qr.core import ResizeOptions, plan_jobs, run_batch
from qr.placement import Placement
from qr.settings import Settings, export_settings, finish_saving, load_placement, load_settings, save_placement, save_settings
from test_ui import app, pump, settings_file, wait, window  # noqa: F401

READ, NOTHING = 1, 0  # What the other program lets others do meanwhile.

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_kernel32.CreateFileW.restype = ctypes.c_void_p
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]


class Hold:
    """Opens a file the way a virus scanner does, and lets go after a while or at the end of the block."""

    def __init__(self, path: Path, share: int, seconds: float | None = None):
        self.handle = _kernel32.CreateFileW(str(path), 0x80000000, share, None, 3, 0, None)
        assert self.handle != ctypes.c_void_p(-1).value
        self.timer = threading.Timer(seconds, self.release) if seconds else None

    def release(self) -> None:
        handle, self.handle = self.handle, None
        if handle:
            _kernel32.CloseHandle(handle)

    def __enter__(self) -> Hold:
        if self.timer:
            self.timer.start()
        return self

    def __exit__(self, *_args: object) -> None:
        if self.timer:
            self.timer.join()
        self.release()


def replacing(folder: Path, names=("a", "b", "c")):
    """Jobs that replace existing old files, and the folder those are in."""
    out = folder / "out"
    out.mkdir()
    for name in names:
        Image.new("RGB", (40, 30)).save(folder / f"{name}.png")
        (out / f"{name}.jpg").write_bytes(b"old " + name.encode())
    options = ResizeOptions(20, 20, destination=out, replace=True)
    return plan_jobs([(name, folder / f"{name}.png", None) for name in names], options), options, out


def leftovers(folder: Path) -> list[str]:
    return [path.name for path in folder.iterdir() if path.suffix == ".tmp"]


@pytest.mark.parametrize("share", [READ, NOTHING])
def test_an_image_held_for_a_moment_is_replaced(tmp_path, share):
    jobs, options, out = replacing(tmp_path)
    with Hold(out / "b.jpg", share, 0.25):
        summary = run_batch(jobs, options, threading.Event())
    assert summary.errors == [] and summary.saved == 3
    assert all(Image.open(out / f"{name}.jpg").size == (20, 15) for name in "abc") and leftovers(out) == []


def test_an_image_held_too_long_is_kept_and_named_while_the_rest_goes_on(tmp_path):
    jobs, options, out = replacing(tmp_path)
    with Hold(out / "b.jpg", READ):
        summary = run_batch(jobs, options, threading.Event())
        assert (out / "b.jpg").read_bytes() == b"old b"
    assert summary.saved == 2 and leftovers(out) == []
    assert summary.errors == ["b.png: b.jpg could not be replaced because another program is using it. The old file was kept."]


def test_the_old_image_can_be_read_whole_all_the_while(tmp_path):
    jobs, options, out = replacing(tmp_path, ("a",))
    seen = set()
    with Hold(out / "a.jpg", READ, 0.25):
        worker = threading.Thread(target=run_batch, args=(jobs, options, threading.Event()))
        worker.start()
        while worker.is_alive():
            try:
                seen.add((out / "a.jpg").read_bytes())
            except PermissionError:
                pass  # The instant it is swapped.
            time.sleep(0.01)  # Reading without a pause would itself hold the file all the time.
    seen.add((out / "a.jpg").read_bytes())
    assert len(seen) == 2 and b"old a" in seen


@pytest.fixture
def denied():
    """Takes permissions away from everyone, and gives them back."""
    changed = []

    def deny(path: Path, rights: str) -> None:
        subprocess.run(["icacls", str(path), "/deny", f"*S-1-1-0:({rights})"], check=True, capture_output=True)
        changed.append(path)

    yield deny
    for path in changed:
        subprocess.run(["icacls", str(path), "/remove:d", "*S-1-1-0"], check=True, capture_output=True)


def timed_error(jobs, options) -> str:
    started = time.perf_counter()
    summary = run_batch(jobs, options, threading.Event())
    assert time.perf_counter() - started < 0.4 and summary.saved == 0
    return summary.errors[0]


def test_a_folder_without_write_permission_fails_at_once(tmp_path, denied):
    jobs, options, out = replacing(tmp_path, ("a",))
    denied(out, "WD")
    assert timed_error(jobs, options) == f"a.png: You don't have permission to save in {out}."
    assert (out / "a.jpg").read_bytes() == b"old a" and leftovers(out) == []


def test_a_file_without_permission_or_read_only_fails_at_once(tmp_path, denied):
    jobs, options, out = replacing(tmp_path, ("a",))
    os.chmod(out / "a.jpg", stat.S_IREAD)
    assert "a.jpg could not be replaced because it is read-only." in timed_error(jobs, options)
    os.chmod(out / "a.jpg", stat.S_IWRITE)
    denied(out, "DC")
    denied(out / "a.jpg", "DE")
    assert "a.jpg could not be replaced because you don't have permission to change it." in timed_error(jobs, options)
    assert (out / "a.jpg").read_bytes() == b"old a" and leftovers(out) == []


@pytest.mark.parametrize("share", [READ, NOTHING])
def test_settings_held_for_a_moment_are_saved_with_everything_else_in_them(settings_file, share):  # noqa: F811
    save_settings(Settings(quality=50, destination="C:/x"))
    save_placement("pdf_pages", Placement(QRect(1, 40, 900, 700)))
    with Hold(settings_file, share, 0.25):
        save_settings(Settings(quality=61, destination="C:/x"))
    with Hold(settings_file, share, 0.25):
        save_placement("main", Placement(QRect(2, 40, 900, 700)))
    assert load_settings().quality == 61
    assert load_placement("main").rect.x() == 2 and load_placement("pdf_pages").rect.x() == 1
    assert leftovers(settings_file.parent) == []


def test_settings_held_too_long_stay_as_they_were(settings_file):  # noqa: F811
    save_settings(Settings(quality=50, destination="C:/x"))
    before = settings_file.read_bytes()
    for share in (READ, NOTHING):
        with Hold(settings_file, share):
            save_settings(Settings(quality=61, destination="C:/x"))
        assert settings_file.read_bytes() == before and leftovers(settings_file.parent) == []


def test_settings_held_while_opening_are_still_read(settings_file):  # noqa: F811
    save_settings(Settings(quality=50, destination="C:/x"))
    with Hold(settings_file, NOTHING, 0.25):
        assert load_settings().quality == 50


def test_an_export_held_too_long_says_so(tmp_path):
    target = tmp_path / "mine.json"
    target.write_text("old")
    with Hold(target, READ), pytest.raises(OSError) as error:
        export_settings(Settings(), target)
    assert "mine.json could not be replaced because another program is using it" in error.value.strerror
    assert target.read_text() == "old" and leftovers(tmp_path) == []


def test_the_window_does_not_wait_for_a_held_file(window, settings_file):  # noqa: F811
    window.save_now()
    assert load_settings().quality == 92
    window.quality_slider.setValue(61)
    with Hold(settings_file, READ, 0.3):
        started = time.perf_counter()
        window.save_now()
        assert time.perf_counter() - started < 0.1
        wait(lambda: json.loads(settings_file.read_text())["quality"] == 61)


def test_a_downloaded_update_held_for_a_moment_is_kept(tmp_path, monkeypatch):
    class Response:
        headers: dict[str, str] = {}
        parts = [b"setup", b""]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def read(self, _size):
            return self.parts.pop(0)

    monkeypatch.setattr(updates, "work_folder", lambda: tmp_path)
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda *_args, **_kwargs: Response())
    (tmp_path / "x-Setup.exe").write_bytes(b"old")
    update = updates.AvailableUpdate("1", "", "", "x-Setup.exe", "https://example.com/x", 5, None)
    with Hold(tmp_path / "x-Setup.exe", READ, 0.25):
        assert updates.download(update).read_bytes() == b"setup"
    assert [path.name for path in tmp_path.iterdir()] == ["x-Setup.exe"]


def test_originals_are_never_the_file_being_replaced(tmp_path):
    source = tmp_path / "a.jpg"
    Image.new("RGB", (40, 30)).save(source)
    before = source.read_bytes()
    options = ResizeOptions(20, 20, destination=None, replace=True)
    summary = run_batch(plan_jobs([(0, source, None)], options), options, threading.Event())
    assert summary.saved == 1 and source.read_bytes() == before


def test_a_secondary_window_can_read_its_place_during_a_short_hold(settings_file):
    save_placement("preferences", Placement(QRect(7, 40, 900, 700)))
    with Hold(settings_file, NOTHING, 0.06):
        assert load_placement("preferences").rect.x() == 7


def test_a_place_that_could_not_be_read_is_kept_until_the_window_is_moved(window, settings_file):  # noqa: F811
    def saved():
        finish_saving()
        return json.loads(settings_file.read_text())["windows"]["help"]

    save_placement("help", Placement(QRect(7, 40, 900, 700)))
    before = saved()
    with Hold(settings_file, NOTHING):
        window.show_help()
    pump(700)  # Longer than the pause before a place is saved.
    assert saved() == before
    window.help.close()
    assert saved() == before

    with Hold(settings_file, NOTHING):
        window.show_help()
    pump(700)
    window.help.move(60, 90)
    moved = window.help.geometry()
    window.help.close()
    assert (saved()["x"], saved()["y"]) == (moved.x(), moved.y())


def test_failed_startup_read_cannot_replace_settings(settings_file, app, monkeypatch):
    save_settings(Settings(quality=51, destination="C:/x"))
    from qr.window import MainWindow

    before = settings_file.read_bytes()
    notices = []
    notify = MainWindow.notify

    def record(self, text, warning=False):
        notices.append((text, warning))
        notify(self, text, warning)

    monkeypatch.setattr(MainWindow, "notify", record)
    with Hold(settings_file, NOTHING):
        win = MainWindow()
    win.show()
    win.settings = Settings()  # Importing fresh settings during this session must still leave the file alone.
    win.save_now()
    win.hide()
    win.show()
    app.processEvents()
    assert any(toast.warning and toast.isVisible() for toast in win.toasts.toasts)
    win.close()
    win.deleteLater()
    finish_saving()
    assert len(notices) == 1 and notices[0][1] and "restart" in notices[0][0]
    assert settings_file.read_bytes() == before
