"""Drives the real widgets offscreen: clicks, drags, drops, and whole batches."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QCoreApplication, QEvent, QMargins, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton

from qr import core, glass, settings as settings_module, theme
from qr.pdf_picker import PdfPagePicker
from qr.preferences import PreferencesDialog
from qr.settings import Settings, load_settings
from qr.window import MainWindow

import quickresize


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or quickresize.create_application(["test"])


@pytest.fixture
def settings_file(tmp_path, monkeypatch):
    path = tmp_path / "appdata" / "settings.json"
    monkeypatch.setattr(settings_module, "settings_path", lambda: path)
    yield path
    settings_module.finish_saving()  # A save still under way would land in the next test's file.


@pytest.fixture
def window(app, tmp_path, settings_file):
    win = MainWindow(Settings(destination=str(tmp_path / "out")))
    win.resize(1100, 720)
    win.show()
    yield win
    wait(lambda: not win.is_running)
    win.close()
    win.deleteLater()  # Closed windows would still be restyled by every later theme change.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def wait(condition, timeout=20.0):
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "timed out"
        QApplication.processEvents()
        time.sleep(0.002)


def pump(ms=30):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QApplication.processEvents()


def images(folder: Path, count=3, size=(300, 200)) -> list[Path]:
    folder.mkdir(exist_ok=True)
    paths = []
    for index in range(count):
        path = folder / f"p{index}.png"
        Image.new("RGB", size, (index * 40, 90, 120)).save(path)
        paths.append(path)
    return paths


def add(win, paths):
    win.add_paths(paths)
    wait(lambda: not win.is_scanning)
    pump()


def names(win):
    return [entry.path.name for entry in win.file_list.ordered_entries()]


def row_center(win, row) -> QPoint:
    return win.file_list.visualRect(win.file_list.model().index(row, 0)).center()


def run_to_end(win):
    win.resize_button.click()
    assert win.is_running
    wait(lambda: not win.is_running)
    pump()


# --- First run and validation ------------------------------------------------------


def test_starts_empty_with_action_disabled(window):
    assert window.stack.currentIndex() == 0
    assert not window.resize_button.isEnabled() and window.resize_button.text() == "Add files to start"


def test_invalid_size_blocks_start_and_explains_why(window, tmp_path):
    add(window, images(tmp_path / "s"))
    assert window.resize_button.isEnabled()
    window.width_input.setText("abc")
    assert not window.resize_button.isEnabled()
    assert window.width_input.property("invalid") is True
    assert "width and height" in window.summary_label.text()
    window.width_input.setText("800")
    assert window.resize_button.isEnabled() and window.width_input.property("invalid") is False


@pytest.mark.parametrize("value", ["0", "-5", "99999999", "\u00b2", "1.5", " "])
def test_bad_dimensions_are_rejected(window, value):
    window.height_input.setText(value)
    assert window._box() is None


def test_relative_destination_is_rejected(window, tmp_path):
    add(window, images(tmp_path / "s", 1))
    window.destination_input.setText("just/a/name")
    assert not window.resize_button.isEnabled() and "full folder path" in window.summary_label.text()


def test_destination_ignored_when_saving_beside_originals(window, tmp_path):
    add(window, images(tmp_path / "s", 1))
    window.destination_input.setText("")
    assert not window.resize_button.isEnabled()
    window.destination_choice.segment("beside").click()
    assert window.resize_button.isEnabled() and not window.folder_area.isVisibleTo(window.folder_area.parentWidget())


def open_presets(window):
    window.size_picker.click()
    pump()
    popup = window.size_picker.popup
    assert popup is not None and popup.isVisible()
    return popup


def choose_preset(window, label):
    popup = open_presets(window)
    next(item for item in popup.items if item.preset.label() == label).click()
    pump()


def test_presets_set_both_sizes_and_show_the_match(window):
    assert [p.width for p in window.size_picker.presets] == [3000, 1920, 1080, 900]
    assert window.size_picker.match() is None  # 1600 is not a saved size.
    choose_preset(window, "Small")
    assert window.width_input.text() == window.height_input.text() == "900"
    assert window.size_picker.match().name == "Small" and window.size_picker.popup is None
    popup = open_presets(window)
    assert [item.active for item in popup.items] == [False, False, False, True]
    popup.close()
    window.width_input.setText("901")
    assert window.size_picker.match() is None


def test_presets_can_be_added_edited_and_removed(window, settings_file):
    window.width_input.setText("1200")
    window.height_input.setText("800")
    popup = open_presets(window)
    assert popup.add_button.text().strip() == "Save 1200 \u00d7 800"
    popup.add_button.click()
    editor = popup.editor
    assert (editor.width_input.text(), editor.height_input.text()) == ("1200", "800")
    editor.name_input.setText("Blog")
    editor.submit()
    pump()
    assert window.size_picker.match().name == "Blog" and popup.isVisible()
    saved = json.loads(settings_file.read_text())["presets"]
    assert saved[-1] == {"name": "Blog", "width": 1200, "height": 800}

    popup.items[0].edit_requested.emit()
    popup.editor.width_input.setText("0")
    assert not popup.editor.save_button.isEnabled()
    popup.editor.width_input.setText("2500")
    popup.editor.name_input.setText("")
    popup.editor.submit()
    assert window.size_picker.presets[0].label() == "2500 \u00d7 3000"

    popup.items[1].remove_requested.emit()
    assert [p.label() for p in window.size_picker.presets] == ["2500 \u00d7 3000", "Medium", "Small", "Blog"]
    popup.close()
    assert [p.label() for p in load_settings(settings_file).presets] == ["2500 \u00d7 3000", "Medium", "Small", "Blog"]


def test_preset_escape_cancels_edit_then_closes(window):
    popup = open_presets(window)
    popup.items[0].edit_requested.emit()
    assert popup.editor is not None
    QTest.keyClick(popup.editor.name_input, Qt.Key.Key_Escape)
    assert popup.editor is None and popup.isVisible()
    QTest.keyClick(popup.items[0], Qt.Key.Key_Escape)
    pump()
    assert window.size_picker.popup is None


def test_presets_load_defaults_and_skip_damaged_entries(tmp_path):
    path = tmp_path / "settings.json"
    assert [p.width for p in load_settings(path).presets] == [3000, 1920, 1080, 900]
    path.write_text(json.dumps({"presets": [{"name": "A", "width": 10, "height": "20"}, {"width": 0, "height": 5}, "x"]}))
    assert [(p.name, p.width, p.height) for p in load_settings(path).presets] == [("A", 10, 20)]
    path.write_text(json.dumps({"presets": []}))
    assert load_settings(path).presets == []


def test_quality_only_shown_for_lossy_formats(window):
    parent = window.quality_area.parentWidget()
    assert window.quality_area.isVisibleTo(parent)
    window.format_choice.segment("PNG").click()
    assert not window.quality_area.isVisibleTo(parent)
    window.format_choice.segment("WEBP").click()
    assert window.quality_area.isVisibleTo(parent)


# --- Adding ---------------------------------------------------------------------------


def test_add_reports_counts_and_skips_duplicates(window, tmp_path):
    paths = images(tmp_path / "s")
    (tmp_path / "notes.txt").write_text("x")
    add(window, paths + [tmp_path / "notes.txt"])
    assert window.stack.currentIndex() == 1 and window.count_label.text() == "3 files"
    assert "Added 3 files" in window.message_label.text() and "1 unsupported" in window.message_label.text()
    add(window, paths[:2])
    assert window.file_list.count() == 3 and "2 already in the list" in window.message_label.text()


def test_add_folder_recurses(window, tmp_path):
    images(tmp_path / "s", 2)
    images(tmp_path / "s" / "deep", 2)
    add(window, [tmp_path / "s"])
    assert window.file_list.count() == 4


def test_thumbnail_fills_in_dimensions_and_shows_target_size(window, tmp_path):
    paths = images(tmp_path / "s", 1, size=(3000, 2000))
    add(window, paths)
    entry = window.file_list.ordered_entries()[0]
    wait(lambda: entry.dimensions == (3000, 2000))
    assert "3000 \u00d7 2000 \u2192 1600 \u00d7 1067" in window.delegate.describe(entry)
    choose_preset(window, "Small")
    assert "\u2192 900 \u00d7 600" in window.delegate.describe(entry)
    window.width_input.setText("5000")
    window.height_input.setText("5000")
    assert "(kept)" in window.delegate.describe(entry)


_live_mime: list[QMimeData] = []  # Qt events do not own their mime data.


def drop_event(paths, event_class=QDropEvent):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    _live_mime.append(mime)
    if event_class is QDropEvent:
        return QDropEvent(QPointF(50, 50), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    return QDragEnterEvent(QPoint(50, 50), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)


@pytest.mark.parametrize("target", ["window", "list"])
def test_file_drop_anywhere_shows_overlay_and_adds(window, tmp_path, target):
    add(window, images(tmp_path / "first", 1))
    paths = images(tmp_path / "s", 2)
    widget = window if target == "window" else window.file_list
    enter = drop_event(paths, QDragEnterEvent)
    widget.dragEnterEvent(enter)
    assert enter.isAccepted() and window.overlay.isVisible()
    widget.dropEvent(drop_event(paths))
    assert not window.overlay.isVisible()
    wait(lambda: not window.is_scanning)
    assert window.file_list.count() == 3


def test_drops_refused_during_a_run(window, tmp_path, monkeypatch):
    add(window, images(tmp_path / "s", 1))
    window.is_running = True
    enter = drop_event([tmp_path / "s"], QDragEnterEvent)
    window.dragEnterEvent(enter)
    assert not enter.isAccepted() and not window.overlay.isVisible()
    window.dropEvent(drop_event(images(tmp_path / "t", 1)))
    pump()
    window.is_running = False
    assert window.file_list.count() == 1


def test_scan_does_not_block_the_window(window, tmp_path, monkeypatch):
    gate = threading.Event()
    original = core.collect_inputs

    def slow(paths):
        gate.wait(5)
        return original(paths)

    monkeypatch.setattr("qr.window.collect_inputs", slow)
    window.add_paths(images(tmp_path / "s", 1))
    pump()  # We get here while the scan is still parked, so the event loop is alive.
    assert window.is_scanning and "Looking" in window.message_label.text()
    assert not window._can_accept_files()
    gate.set()
    wait(lambda: not window.is_scanning)
    assert window.file_list.count() == 1


# --- Editing the list -----------------------------------------------------------------


def test_remove_and_undo(window, tmp_path):
    add(window, images(tmp_path / "s"))
    window.file_list.setCurrentRow(1)
    window.remove_button.click()
    assert names(window) == ["p0.png", "p2.png"] and window.undo_button.isVisible()
    assert window.file_list.currentRow() == 1  # Delete, Delete, Delete keeps working.
    window.undo_button.click()
    assert names(window) == ["p0.png", "p1.png", "p2.png"] and not window.undo_button.isVisible()


def test_clear_all_needs_no_dialog_because_it_can_be_undone(window, tmp_path):
    add(window, images(tmp_path / "s", 10))
    window.clear_button.click()
    assert window.file_list.count() == 0 and window.stack.currentIndex() == 0
    assert window.entries == {} and window.resize_button.text() == "Add files to start"
    window.undo()
    assert window.file_list.count() == 10 and window.stack.currentIndex() == 1


def test_undo_expires_when_list_grows(window, tmp_path):
    add(window, images(tmp_path / "s", 2))
    window.clear_all()
    add(window, images(tmp_path / "t", 1))
    window.undo()
    assert window.file_list.count() == 1


def test_delete_key_removes_multiple(window, tmp_path):
    add(window, images(tmp_path / "s", 4))
    window.file_list.item(0).setSelected(True)
    window.file_list.item(2).setSelected(True)
    window.file_list.setFocus()
    QTest.keyClick(window.file_list, Qt.Key.Key_Delete)
    assert names(window) == ["p1.png", "p3.png"]
    assert "Removed 2 files" in window.message_label.text()


def test_move_buttons_and_alt_arrows(window, tmp_path):
    add(window, images(tmp_path / "s"))
    window.file_list.setCurrentRow(0)
    assert not window.up_button.isEnabled() and window.down_button.isEnabled()
    window.down_button.click()
    assert names(window) == ["p1.png", "p0.png", "p2.png"]
    assert [window.file_list.item(r).isSelected() for r in range(3)] == [False, True, False]
    QTest.keyClick(window.file_list, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert names(window) == ["p1.png", "p2.png", "p0.png"]
    assert not window.down_button.isEnabled()
    QTest.keyClick(window.file_list, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
    assert names(window) == ["p1.png", "p0.png", "p2.png"]


def drag(win, start_row, end_row):
    viewport = win.file_list.viewport()
    start, end = row_center(win, start_row), row_center(win, end_row)
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    for step in range(1, 7):
        point = start + (end - start) * (step / 6)
        QTest.mouseMove(viewport, point)
        # QTest.mouseMove does not carry the button state on every platform.
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QEvent

        event = QMouseEvent(QEvent.Type.MouseMove, QPointF(point), QPointF(viewport.mapToGlobal(point)), Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        win.file_list.mouseMoveEvent(event)
        pump(5)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
    pump()


def test_drag_reorders_down_and_up(window, tmp_path):
    add(window, images(tmp_path / "s", 5))
    drag(window, 0, 3)
    assert names(window) == ["p1.png", "p2.png", "p3.png", "p0.png", "p4.png"]
    drag(window, 4, 1)
    assert names(window) == ["p1.png", "p4.png", "p2.png", "p3.png", "p0.png"]
    # A plain click after dragging must still work normally.
    QTest.mouseClick(window.file_list.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, row_center(window, 2))
    assert window.file_list.selected_rows() == [2]


def test_drag_keeps_multi_selection_together(window, tmp_path):
    add(window, images(tmp_path / "s", 5))
    window.file_list.item(0).setSelected(True)
    window.file_list.item(1).setSelected(True)
    drag(window, 1, 3)
    assert names(window) == ["p2.png", "p3.png", "p0.png", "p1.png", "p4.png"]
    assert window.file_list.selected_rows() == [2, 3]


def test_plain_click_narrows_a_multi_selection(window, tmp_path):
    add(window, images(tmp_path / "s", 4))
    window.file_list.selectAll()
    QTest.mouseClick(window.file_list.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, row_center(window, 2))
    assert window.file_list.selected_rows() == [2]


def test_row_remove_button(window, tmp_path):
    add(window, images(tmp_path / "s"))
    index = window.file_list.model().index(1, 0)
    rect = window.file_list.visualRect(index).adjusted(0, 2, -2, -2)
    entry = window.file_list.entry_at(1)
    zone = window.delegate.zones(rect, entry)["remove"]
    QTest.mouseClick(window.file_list.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, zone.center())
    assert names(window) == ["p0.png", "p2.png"]


def test_list_stays_fast_with_many_files(window, tmp_path):
    source = images(tmp_path / "s", 1)[0]
    started = time.perf_counter()
    window.file_list.setUpdatesEnabled(False)
    for index in range(5000):
        window._append_entry(source.with_name(f"f{index}.png"), 10)
    window.file_list.setUpdatesEnabled(True)
    window._refresh()
    pump()
    assert time.perf_counter() - started < 3
    started = time.perf_counter()
    window.file_list.selectAll()
    window.remove_selected()
    assert window.file_list.count() == 0 and time.perf_counter() - started < 1


# --- Running ------------------------------------------------------------------------------


def test_full_run_saves_and_reports(window, tmp_path):
    add(window, images(tmp_path / "s", 3, size=(1000, 500)))
    window.width_input.setText("200")
    window.height_input.setText("200")
    assert window.resize_button.text() == "Resize 3 images"
    run_to_end(window)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["p0.jpg", "p1.jpg", "p2.jpg"]
    assert Image.open(tmp_path / "out" / "p0.jpg").size == (200, 100)
    assert all(entry.status == "done" for entry in window.entries.values())
    assert window.result_title.text() == "Saved 3 images" and window.result_card.isVisible()
    assert window.open_button.isVisible() and window.result_clear_button.isVisible() and not window.retry_button.isVisible()
    assert not window.progress_bar.isVisible() and window.settings_area.isEnabled()
    assert window.resize_button.property("kind") == "primary"


def test_controls_lock_during_a_run_and_button_becomes_cancel(window, tmp_path, monkeypatch):
    gate = threading.Event()
    original = core.process_job
    monkeypatch.setattr(core, "process_job", lambda job, options: (gate.wait(10), original(job, options))[1])
    add(window, images(tmp_path / "s", 3))
    window.resize_button.click()
    assert window.resize_button.text() == "Cancel" and window.resize_button.isEnabled()
    assert not window.settings_area.isEnabled() and not window.top_add_files.isEnabled()
    assert window.progress_bar.isVisible()
    window.remove_selected()
    window.clear_all()
    assert window.file_list.count() == 3
    gate.set()
    wait(lambda: not window.is_running)


def test_cancel_stops_and_clears_waiting_rows(window, tmp_path, monkeypatch):
    gate = threading.Event()
    original = core.process_job
    monkeypatch.setattr(core, "process_job", lambda job, options: (gate.wait(10), original(job, options))[1])
    monkeypatch.setattr(core, "default_workers", lambda: 1)
    add(window, images(tmp_path / "s", 4))
    window.resize_button.click()
    wait(lambda: window._total_jobs == 4)
    window.resize_button.click()
    assert window.resize_button.text() == "Stopping\u2026" and not window.resize_button.isEnabled()
    gate.set()
    wait(lambda: not window.is_running)
    pump()
    assert window.result_title.text().startswith("Stopped after")
    assert window.result_card.property("tone") == "warn"
    assert all(entry.status in ("", "done") for entry in window.entries.values())
    assert window.resize_button.isEnabled() and window.resize_button.text() == "Resize 4 images"


def test_failure_is_explained_on_the_row_and_can_be_retried(window, tmp_path):
    paths = images(tmp_path / "s", 2)
    bad = tmp_path / "s" / "bad.jpg"
    bad.write_bytes(b"not an image")
    add(window, paths + [bad])
    run_to_end(window)
    entry = next(e for e in window.entries.values() if e.path == bad)
    assert entry.status == "failed" and entry.message == "Not a readable image. The file may be damaged."
    assert window.result_title.text() == "Saved 2 images, 1 failed"
    assert window.retry_button.isVisible() and not window.result_clear_button.isVisible()
    assert entry.message in window.file_list.item(2).toolTip()

    Image.new("RGB", (40, 40)).save(bad, format="JPEG")
    window.retry_button.click()
    assert window.is_running
    wait(lambda: not window.is_running)
    pump()
    assert entry.status == "done" and entry.message == ""
    assert window.result_title.text() == "Saved 1 image"
    # Only the failed file ran, so the others were not written a second time.
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["bad.jpg", "p0.jpg", "p1.jpg"]
    assert entry.message == "" and "\n" not in window.file_list.item(2).toolTip()


def test_retry_in_replace_mode_preserves_other_queued_originals(window, tmp_path):
    source = tmp_path / "photo.png"
    source.write_bytes(b"not an image")
    original = tmp_path / "photo.jpg"
    Image.new("RGB", (40, 40), "blue").save(original)
    original_bytes = original.read_bytes()
    window.destination_choice.segment("beside").click()
    window.exists_choice.segment("replace").click()
    add(window, [source, original])
    run_to_end(window)
    assert window.retry_button.isVisible()

    Image.new("RGB", (40, 40), "red").save(source)
    window.retry_button.click()
    wait(lambda: not window.is_running)
    assert window.result_title.text() == "Saved 1 image"
    assert original.read_bytes() == original_bytes
    assert (tmp_path / "photo_2.jpg").is_file()


def test_large_scan_inserts_in_chunks_in_order(window, tmp_path):
    files = [core.ScannedFile(tmp_path / f"photo{i}.jpg", 1) for i in range(1500)]
    window.is_scanning = True
    window._on_scanned(core.ScanResult(files=files))
    assert window.is_scanning
    assert 0 < window.file_list.count() < len(files)
    assert not window.resize_button.isEnabled()
    wait(lambda: not window.is_scanning)
    assert names(window) == [item.path.name for item in files]
    assert window.resize_button.isEnabled()


def test_unusable_destination_returns_to_ready(window, tmp_path):
    add(window, images(tmp_path / "s", 1))
    blocker = tmp_path / "file"
    blocker.write_text("x")
    window.destination_input.setText(str(blocker / "sub"))
    run_to_end(window)
    assert window.result_title.text() == "Nothing was saved"
    assert "Destination folder" in window.result_body.text()
    assert window.resize_button.isEnabled() and not window.open_button.isVisible()


def test_close_during_run_asks_then_waits_for_workers(window, tmp_path, monkeypatch):
    gate = threading.Event()
    original = core.process_job
    monkeypatch.setattr(core, "process_job", lambda job, options: (gate.wait(10), original(job, options))[1])
    add(window, images(tmp_path / "s", 2))
    window.resize_button.click()
    monkeypatch.setattr("qr.window.ask", lambda *_a, **_k: "No")
    window.close()
    assert window.isVisible() and window.is_running and not window._cancel.is_set()
    monkeypatch.setattr("qr.window.ask", lambda *_a, **_k: "Yes")
    quit_calls = []
    monkeypatch.setattr(QApplication, "quit", lambda: quit_calls.append(True))
    window.close()
    assert not window.isVisible() and window._cancel.is_set() and window.is_running
    gate.set()
    wait(lambda: not window.is_running)
    pump()
    assert quit_calls == [True]
    assert not list((tmp_path / "out").glob("*.tmp")) if (tmp_path / "out").exists() else True


# --- PDF --------------------------------------------------------------------------------


@pytest.fixture
def pdf(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    path = tmp_path / "doc.pdf"
    document = pymupdf.open()
    for _ in range(6):
        document.new_page(width=300, height=400)
    document.save(path)
    document.close()
    yield path
    core.close_pdf_cache()


def click_page(picker, page, modifier=Qt.KeyboardModifier.NoModifier):
    point = picker.grid.visualItemRect(picker.grid.item(page)).center()
    QTest.mouseClick(picker.grid.viewport(), Qt.MouseButton.LeftButton, modifier, point)


@pytest.fixture
def picker(app, window, pdf):
    dialog = PdfPagePicker(pdf, 6, window.thumbnails, parent=window)
    dialog.show()
    pump()
    yield dialog
    dialog.reject()


def test_picker_starts_empty_and_cannot_be_accepted(picker):
    assert picker.selected_pages() == [] and not picker.accept_button.isEnabled()


def test_picker_click_toggles_and_shift_selects_a_run(picker):
    click_page(picker, 1)
    assert picker.selected_pages() == [1] and picker.accept_button.text() == "Use 1 page"
    click_page(picker, 1)
    assert picker.selected_pages() == []
    click_page(picker, 1)
    changes = []
    picker.grid.itemSelectionChanged.connect(lambda: changes.append(True))
    click_page(picker, 4, Qt.KeyboardModifier.ShiftModifier)
    assert picker.selected_pages() == [1, 2, 3, 4] and picker.accept_button.text() == "Use 4 pages"
    assert changes == [True]


def test_picker_range_all_and_clear(picker):
    picker.range_input.setText("1-2, 6")
    QTest.keyClick(picker.range_input, Qt.Key.Key_Return)
    assert picker.selected_pages() == [0, 1, 5] and picker.isVisible()  # Enter must not accept.
    picker.range_input.setText("99")
    picker.range_button.click()
    assert picker.range_input.property("invalid") is True and "1 to 6" in picker.range_error.text()
    assert picker.selected_pages() == [0, 1, 5]
    picker.range_input.setText("2")
    assert picker.range_error.text() == ""
    picker.all_button.click()
    assert len(picker.selected_pages()) == 6
    picker.none_button.click()
    assert picker.selected_pages() == []


def test_picker_repeated_close_is_safe(picker):
    picker.reject()
    picker.reject()


def test_pdf_flow_through_the_window(window, tmp_path, pdf, monkeypatch):
    seen = {}

    def choose(self):
        seen["initial"] = self.selected_pages()
        for page in self._choice:
            self.grid.item(page).setSelected(True)
        self.grid.clearSelection() if not self._choice else None
        return PdfPagePicker.DialogCode.Accepted

    monkeypatch.setattr(PdfPagePicker, "exec", choose)
    monkeypatch.setattr(PdfPagePicker, "_choice", [0, 2], raising=False)
    window.format_choice.segment("PNG").click()
    add(window, [pdf])
    rows = window.file_list.ordered_entries()
    assert [entry.pages for entry in rows] == [[0], [2]] and rows[0].page_count == 6
    assert window.resize_button.text() == "Resize 2 images"
    assert window.delegate.describe(rows[1]).startswith("PDF  \N{MIDDLE DOT}  Page 3 of 6")
    assert window.count_label.text() == "1 file  \N{MIDDLE DOT}  2 PDF pages"

    # Editing starts from the queued pages, and a new page joins next to its neighbors.
    monkeypatch.setattr(PdfPagePicker, "_choice", [3], raising=False)
    window.file_list.pages_requested.emit(rows[0].id)
    assert seen["initial"] == [0, 2]
    assert [entry.pages for entry in window.file_list.ordered_entries()] == [[0], [2], [3]]
    assert window.resize_button.text() == "Resize 3 images"
    run_to_end(window)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["doc_page_001.png", "doc_page_003.png", "doc_page_004.png"]
    assert all(entry.status == "done" for entry in window.file_list.ordered_entries())
    wait(lambda: not core._pdf_document)
    pdf.unlink()  # Nothing is left holding the file open.


def test_pdf_pages_are_separate_rows_that_can_be_removed(window, pdf, monkeypatch):
    def choose(self):
        self.grid.clearSelection()
        for page in self._choice:
            self.grid.item(page).setSelected(True)
        return PdfPagePicker.DialogCode.Accepted

    monkeypatch.setattr(PdfPagePicker, "exec", choose)
    monkeypatch.setattr(PdfPagePicker, "_choice", [0, 1, 4], raising=False)
    add(window, [pdf])
    rows = window.file_list.ordered_entries()
    window.file_list.remove_requested.emit(rows[1].id)
    assert [entry.pages for entry in window.file_list.ordered_entries()] == [[0], [4]]
    assert "Removed page 2 of doc.pdf" in window.message_label.text()
    window.undo()
    assert [entry.pages for entry in window.file_list.ordered_entries()] == [[0], [1], [4]]

    # Choosing pages again drops the rows that were deselected and keeps the rest in place.
    window.file_list.move_block([2], 0)
    monkeypatch.setattr(PdfPagePicker, "_choice", [1, 2, 4], raising=False)
    window.file_list.pages_requested.emit(window.file_list.ordered_entries()[0].id)
    assert [entry.pages for entry in window.file_list.ordered_entries()] == [[4], [1], [2]]

    # Adding the same PDF again changes its pages instead of duplicating them.
    monkeypatch.setattr(PdfPagePicker, "_choice", [1, 2, 4, 5], raising=False)
    add(window, [pdf])
    assert [entry.pages for entry in window.file_list.ordered_entries()] == [[4], [5], [1], [2]]
    assert "Updated 1 PDF selection" in window.message_label.text()


def test_cancelled_pdf_is_skipped_with_a_note(window, pdf, monkeypatch):
    monkeypatch.setattr(PdfPagePicker, "exec", lambda self: PdfPagePicker.DialogCode.Rejected)
    add(window, [pdf])
    assert window.file_list.count() == 0 and "no pages selected" in window.message_label.text()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert window.findChildren(PdfPagePicker) == []


def test_unreadable_pdf_is_reported(window, tmp_path):
    pytest.importorskip("pymupdf")
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"this is not a pdf")
    add(window, [bad])
    toast, = window.toasts.toasts
    assert toast.text == "Could not open bad.pdf. The file may be damaged or not a PDF." and toast.warning and window.file_list.count() == 0
    assert not toast.timer.isActive()  # A warning waits to be dismissed.
    toast.close_button.click()
    assert window.toasts.toasts == []


# --- Persistence ------------------------------------------------------------------------


def test_appearance_is_backward_compatible_and_validates_saved_choices(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"theme": "sepia", "accent": 17, "quality": 84}))
    settings = load_settings(path)
    assert (settings.theme_mode, settings.accent, settings.quality) == ("Dark", "Butter", 84)
    path.write_text(json.dumps({"theme": "light", "accent": "sKy"}))
    settings = load_settings(path)
    assert (settings.theme_mode, settings.accent) == ("Light", "Sky")
    path.write_text(json.dumps({"dark_mode": False}))
    assert load_settings(path).theme_mode == "Light"


def use_preferences(monkeypatch, act):
    """Run `act` with the open dialog in place of waiting for a person."""

    def run(dialog):
        dialog.show()
        act(dialog)
        return dialog.result()

    monkeypatch.setattr(PreferencesDialog, "exec", run)


def export_file(tmp_path, **changes) -> Path:
    path = tmp_path / "backup.json"
    path.write_text(json.dumps({"kind": "QuickResize settings", "settings": changes}))
    return path


def everything(win):
    return win._collect_settings()


def test_ctrl_comma_previews_and_ok_saves_appearance(window, settings_file, monkeypatch):
    seen = []

    def act(dialog):
        assert dialog.windowTitle() == "Preferences" and [tab.text() for tab in dialog.tabs.tabs] == ["Appearance", "Back up"]
        assert dialog.mode.value() == "Dark" and dialog.accent() == "Butter"
        old_icon = window.empty_add_files.icon().cacheKey()
        QTest.mouseClick(dialog.mode.segment("Light"), Qt.MouseButton.LeftButton)
        QTest.mouseClick(dialog.accents["Graphite"], Qt.MouseButton.LeftButton)
        assert theme.colors.BG == theme.LIGHT.BG
        assert theme.colors.ACCENT == theme.ACCENTS["Graphite"].light
        assert theme.colors.ON_ACCENT == "#FFFFFF"
        assert window.empty_add_files.icon().cacheKey() != old_icon
        window.save_now()  # Something else saving meanwhile must not keep the preview.
        saved = load_settings(settings_file)
        seen.append((saved.theme_mode, saved.accent))
        QTest.keyClick(dialog, Qt.Key.Key_Return)
        assert not dialog.isVisible()

    use_preferences(monkeypatch, act)
    assert window.menu.preferences.text() == "&Preferences\u2026"
    window.activateWindow()
    wait(window.isActiveWindow)
    QTest.keyClick(window, Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
    assert seen == [("Dark", "Butter")]
    saved = load_settings(settings_file)
    assert (saved.theme_mode, saved.accent) == ("Light", "Graphite")
    assert theme.colors.BG == theme.LIGHT.BG and window.preferences is None


@pytest.mark.parametrize("cancel", ["button", "escape"])
def test_preferences_cancel_restores_every_setting(window, settings_file, tmp_path, monkeypatch, cancel):
    folder = tmp_path / "elsewhere"
    folder.mkdir()
    backup = export_file(
        tmp_path, width="640", height="480", format="PNG", quality=33, collision="overwrite", save_beside=True,
        theme="Light", accent="Rose", destination=str(folder), presets=[{"name": "New", "width": 7, "height": 9}],
    )
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(backup), ""))
    window.save_now()
    before, saved = everything(window), load_settings(settings_file)

    def act(dialog):
        dialog.import_button.click()
        assert dialog.has_changes() and theme.colors.BG == theme.LIGHT.BG
        assert theme.colors.ACCENT == theme.ACCENTS["Rose"].light
        assert everything(window) == before  # Only the look previews.
        if cancel == "button":
            dialog.cancel_button.click()
        else:
            QTest.keyClick(dialog, Qt.Key.Key_Escape)
        assert not dialog.isVisible()

    use_preferences(monkeypatch, act)
    window.show_preferences()
    assert everything(window) == before and load_settings(settings_file) == saved
    assert theme.colors.BG == theme.DARK.BG and theme.colors.ACCENT == theme.ACCENTS["Butter"].dark


def test_preferences_ok_saves_every_setting(window, settings_file, tmp_path, monkeypatch):
    folder = tmp_path / "elsewhere"
    folder.mkdir()
    backup = export_file(
        tmp_path, width="640", height="480", format="PNG", quality=33, collision="overwrite", save_beside=True,
        theme="Light", accent="Rose", destination=str(folder), presets=[{"name": "New", "width": 7, "height": 9}],
    )
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(backup), ""))
    use_preferences(monkeypatch, lambda dialog: (dialog.import_button.click(), dialog.ok_button.click()))
    window.show_preferences()
    for current in (window._collect_settings(), load_settings(settings_file)):
        assert (current.width, current.height, current.fmt, current.quality) == ("640", "480", "PNG", 33)
        assert current.replace and current.save_beside and current.destination == str(folder)
        assert (current.theme_mode, current.accent, current.presets[-1].name) == ("Light", "Rose", "New")


def test_enter_presses_a_focused_cancel_button(window, settings_file, monkeypatch):
    def act(dialog):
        dialog.accents["Sky"].click()
        dialog.activateWindow()
        dialog.cancel_button.setFocus()
        QTest.keyClick(dialog.cancel_button, Qt.Key.Key_Return)
        assert not dialog.isVisible()

    use_preferences(monkeypatch, act)
    window.show_preferences()
    assert window.settings.accent == "Butter" and theme.colors.ACCENT == theme.ACCENTS["Butter"].dark


def test_preferences_tabs_change_with_arrow_keys(window):
    dialog = PreferencesDialog(window._collect_settings(), window)
    dialog.show()
    QTest.keyClick(dialog.tabs.tabs[0], Qt.Key.Key_Down)
    assert dialog.tabs.tabs[1].isChecked() and dialog.tabs.pages.currentIndex() == 1
    QTest.keyClick(dialog.tabs.tabs[1], Qt.Key.Key_Down)
    assert dialog.tabs.pages.currentIndex() == 0
    dialog.reject()
    dialog.deleteLater()


@pytest.mark.parametrize(("answer", "closes", "accent"), [("Cancel", False, "Butter"), (None, False, "Butter"), ("Don't save", True, "Butter"), ("Save", True, "Sky")])
def test_closing_asks_about_unsaved_preferences(window, settings_file, monkeypatch, answer, closes, accent):
    asked = []
    monkeypatch.setattr("qr.window.ask", lambda _parent, title, *_a, **_k: asked.append(title) or answer)

    def act(dialog):
        dialog.accents["Sky"].click()
        window.close()
        assert asked == ["Save your Preferences changes?"]
        assert window.isVisible() is not closes and dialog.isVisible() is not closes
        if not closes:
            assert dialog.has_changes()
            dialog.reject()

    use_preferences(monkeypatch, act)
    window.show_preferences()
    assert window.settings.accent == accent
    if closes:
        assert load_settings(settings_file).accent == accent


def test_closing_with_unchanged_preferences_does_not_ask(window, monkeypatch):
    monkeypatch.setattr("qr.window.ask", lambda *_a, **_k: pytest.fail("asked"))
    use_preferences(monkeypatch, lambda dialog: window.close())
    window.show_preferences()
    assert not window.isVisible()


# --- Dialogs, toasts, and focus ---------------------------------------------------------


@pytest.mark.parametrize(("key", "result"), [(Qt.Key.Key_Return, "OK"), (Qt.Key.Key_Escape, None)])
def test_dialog_buttons_and_keys(window, monkeypatch, key, result):
    seen = []

    def run(dialog):
        dialog.show()
        row = sorted(dialog.findChildren(QPushButton), key=lambda item: item.x())
        seen.extend((item.text(), item.property("kind"), item.height()) for item in row)
        QTest.keyClick(dialog, key)

    monkeypatch.setattr(glass.GlassDialog, "exec", run)
    assert glass.ask(window, "Title", "Words", ("Cancel", "OK")) == result
    assert seen == [("Cancel", None, 32), ("OK", "primary", 32)]


def test_toasts_stack_time_out_and_do_not_repeat(window):
    assert glass.notice_ms("Short") == 8000 and glass.notice_ms("x" * 90) == 12000 and glass.notice_ms("x" * 900) == 30000
    window.notify("First")
    window.notify("Second")
    window.notify("First")
    first, second = window.toasts.toasts
    area = first.parentWidget()
    assert first.width() == 380 and area.width() - second.geometry().right() - 1 == 16
    assert area.height() - second.geometry().bottom() - 1 == 44 and second.y() - first.geometry().bottom() - 1 == 8
    first.timer.timeout.emit()
    assert window.toasts.toasts == [second]


def test_focus_ring_is_for_the_keyboard(window):
    def ring():
        return [child for child in window.children() if isinstance(child, glass._RingOverlay) and child.isVisible()]

    window.activateWindow()
    wait(window.isActiveWindow)
    window.top_add_files.setFocus()
    window.empty_add_files.setFocus()
    assert ring() == []
    QTest.keyClick(window.empty_add_files, Qt.Key.Key_Tab)
    QTest.keyClick(window.empty_add_folder, Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier)
    overlay, = ring()
    target = window.empty_add_files
    assert overlay.geometry().size() == target.size().grownBy(QMargins(2, 2, 2, 2))
    assert overlay.geometry().center() == target.mapTo(window, target.rect().center())
    window.width_input.setFocus(Qt.FocusReason.TabFocusReason)
    assert ring() == []  # A field shows focus on its own border.


def test_standard_control_sizes(window):
    pump()
    for control in (window.empty_add_files, window.empty_add_folder, window.resize_button, window.destination_button, window.width_input, window.size_picker, window.format_choice, window.exists_choice):
        assert control.height() == 32, control
    assert window.destination_button.width() == 32


def test_file_and_edit_menu_actions_share_queue_commands(window, tmp_path, monkeypatch):
    path = images(tmp_path / "s", 1)[0]
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *args: ([str(path)], ""))
    assert not window.menu.resize_batch.isEnabled()
    window.activateWindow()
    wait(window.isActiveWindow)
    QTest.keyClick(window, Qt.Key.Key_O, Qt.KeyboardModifier.ControlModifier)
    wait(lambda: not window.is_scanning)
    assert names(window) == [path.name] and window.menu.resize_batch.isEnabled()
    assert not window.menu.remove.isEnabled()
    window.file_list.setCurrentRow(0)
    assert window.menu.remove.isEnabled()
    window.menu.remove.trigger()
    assert names(window) == [] and window.menu.undo.isEnabled()
    window.menu.undo.trigger()
    assert names(window) == [path.name] and not window.menu.undo.isEnabled()


def test_system_theme_follows_qt_color_scheme_notifications(window, monkeypatch):
    hints = QApplication.styleHints()
    scheme = Qt.ColorScheme.Light
    monkeypatch.setattr(type(hints), "colorScheme", lambda _self: scheme)
    window._show_appearance("System", "Violet")
    assert theme.colors.BG == theme.LIGHT.BG
    assert theme.colors.ACCENT == theme.ACCENTS["Violet"].light
    scheme = Qt.ColorScheme.Dark
    hints.colorSchemeChanged.emit(scheme)
    wait(lambda: theme.colors.BG == theme.DARK.BG)
    assert theme.colors.ACCENT == theme.ACCENTS["Violet"].dark


def test_help_update_action_routes_to_the_existing_update_check(window, monkeypatch):
    requests = []
    monkeypatch.setattr(window.updater, "check", lambda manual: requests.append(manual))
    window.menu.update_action.trigger()
    assert requests == [True]


def test_settings_persist_across_sessions(app, tmp_path, settings_file):
    first = MainWindow(Settings(destination=str(tmp_path)))
    first.width_input.setText("777")
    first.format_choice.segment("WEBP").click()
    first.quality_slider.setValue(55)
    first.destination_choice.segment("beside").click()
    first.exists_choice.segment("replace").click()
    first.show()
    first.close()
    second = MainWindow(load_settings())
    assert second.width_input.text() == "777" and second.format_choice.value() == "WEBP"
    assert second.quality_slider.value() == 55
    assert second.destination_choice.value() == "beside" and second.exists_choice.value() == "replace"
    second.close()


def test_old_settings_file_opens_correctly(app, settings_file):
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text('{"destination": "C:/Users/x/Desktop", "width": "3000", "height": "900", "format": "PNG", "quality": 80, "collision": "beside", "theme": "dark"}')
    win = MainWindow(load_settings())
    assert (win.width_input.text(), win.height_input.text()) == ("3000", "900")
    assert win.format_choice.value() == "PNG" and win.destination_choice.value() == "beside"
    assert win.exists_choice.value() == "keep" and win.destination_input.text() == "C:/Users/x/Desktop"
    win.close()
    assert '"theme"' in settings_file.read_text()


def test_minimum_window_fits_all_primary_controls(window):
    window.resize(window.minimumSize())
    pump()
    assert window.height() <= 600 and window.resize_button.isVisible()
    assert window.resize_button.visibleRegion().boundingRect().height() >= 30


@pytest.fixture
def preferences(window):
    dialog = PreferencesDialog(window._collect_settings(), window)
    yield dialog
    dialog.deleteLater()


def test_settings_export_and_import_merge_without_duplicates(window, tmp_path, monkeypatch, settings_file):
    exported = tmp_path / "backup.json"
    window.format_choice.segment("PNG").click()
    window.size_picker.set_presets([*window.size_picker.presets, settings_module.SizePreset("Blog", 1200, 800)])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(exported), ""))
    use_preferences(monkeypatch, lambda dialog: (dialog.export_button.click(), dialog.reject()))
    window.show_preferences()
    data = json.loads(exported.read_text())
    assert data["kind"] == "QuickResize settings" and "geometry" not in data["settings"]
    assert data["settings"]["format"] == "PNG" and len(data["settings"]["presets"]) == 5

    # Change things, then import: preferences come back, and sizes merge by dimensions.
    data["settings"]["presets"].append({"name": "Banner", "width": 2400, "height": 600})
    data["settings"]["presets"].append({"name": "Other name", "width": 1200, "height": 800})
    data["settings"]["accent"] = "Sky"
    exported.write_text(json.dumps(data))
    window.format_choice.segment("JPG").click()
    window.size_picker.set_presets([settings_module.SizePreset("Mine", 640, 480), settings_module.SizePreset("", 1200, 800)])
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(exported), ""))

    def act(dialog):
        dialog.import_file()
        assert "adds 5 saved sizes, 2 were already saved" in dialog.import_note.text() and dialog.accent() == "Sky"
        assert "Your save folder stays the same" in dialog.import_note.text()  # The exported folder does not exist yet.
        dialog.import_file()  # Importing again adds nothing.
        assert len(dialog.settings.presets) == 7
        dialog.accept()

    use_preferences(monkeypatch, act)
    window.show_preferences()
    labels = [preset.label() for preset in window.size_picker.presets]
    assert labels == ["Mine", "1200 \N{MULTIPLICATION SIGN} 800", "Large", "Screen", "Medium", "Small", "Banner"]
    assert window.format_choice.value() == "PNG" and window.settings.accent == "Sky"
    assert window.destination_input.text() == str(tmp_path / "out")
    assert len(load_settings(settings_file).presets) == 7


def test_import_rejects_other_files(preferences, tmp_path, monkeypatch):
    other = tmp_path / "other.json"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(other), ""))
    for content in (json.dumps({"hello": 1}), "not json"):
        other.write_text(content)
        preferences.import_file()
        assert "does not hold QuickResize preferences" in preferences.import_note.text()
        assert not preferences.has_changes() and not preferences.imported


def test_import_uses_the_save_folder_only_when_it_exists(preferences, tmp_path, monkeypatch):
    current = preferences.settings.destination
    there = tmp_path / "Exports"
    there.mkdir()
    backup = export_file(tmp_path, destination=str(tmp_path / "Missing"), quality=70)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(backup), ""))
    preferences.import_file()
    assert preferences.settings.destination == current and preferences.settings.quality == 70
    assert "stays the same" in preferences.import_note.text()

    export_file(tmp_path, destination=str(there))
    preferences.import_file()
    assert preferences.settings.destination == str(there) and "stays the same" not in preferences.import_note.text()


def test_psb_files_get_one_message_and_the_rest_are_added(window, tmp_path, monkeypatch):
    folder = tmp_path / "s"
    images(folder, 2)
    for index in range(5):
        (folder / f"big{index}.psb").write_bytes(b"8BPS")
    window.open_paths([folder])  # What a drop on the icon and the command line use.
    wait(lambda: not window.is_scanning)
    assert names(window) == ["p0.png", "p1.png"]
    (toast,) = window.toasts.toasts
    assert toast.warning and "PSB" in toast.text and "big0.psb" in toast.text and "2 more" in toast.text
    assert window.message_label.text() == "Added 2 files · Skipped 5 PSB files"
    add(window, [folder / "big1.psb"])
    assert "big1.psb was not added" in window.toasts.toasts[-1].text and len(names(window)) == 2

    filters = []
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *args: filters.append(args[3]) or ([], ""))
    window.choose_files()
    assert "*.psd" in filters[0] and "psb" not in filters[0]
