"""Windows reopen where they were, and always where they can be reached."""

from __future__ import annotations

import json

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QMainWindow

from qr.placement import Monitor, Placement, fit, from_json, to_json, with_title_bar
from qr.settings import Settings, load_placement, load_settings, save_placement, save_settings
from qr.window import MainWindow
from test_ui import app, pump, settings_file, use_preferences, wait, window  # noqa: F401

MAIN = Monitor("DEL|U27|A|1", QRect(0, 0, 1920, 1080), QRect(0, 0, 1920, 1040))
LEFT = Monitor("LG|C|B|2", QRect(-2560, -200, 2560, 1440), QRect(-2560, -200, 2560, 1400))
ABOVE = Monitor("AOC|D|C|3", QRect(300, -1080, 1280, 1080), QRect(300, -1080, 1280, 1040))


def placed(x, y, width, height, monitor=MAIN, **kwargs):
    return Placement(QRect(x, y, width, height), screen=monitor.name, offset=QPoint(x, y) - monitor.area.topLeft(), **kwargs)


@pytest.mark.parametrize("saved", [placed(100, 100, 900, 700), placed(-2400, -150, 1000, 700, LEFT), placed(320, -1000, 900, 700, ABOVE)])
def test_a_visible_place_is_kept_exactly(saved):
    monitor = next(item for item in (MAIN, LEFT, ABOVE) if item.name == saved.screen)
    assert fit(saved, [MAIN, LEFT, ABOVE]) == (saved.rect, monitor)


def test_a_window_across_two_monitors_stays_there():
    saved = placed(-300, 100, 900, 700)
    assert fit(saved, [MAIN, LEFT])[0] == saved.rect


@pytest.mark.parametrize("saved", [placed(-2400, -150, 1000, 700, LEFT), placed(-2560, -168, 2560, 1368, LEFT), placed(320, -1000, 900, 700, ABOVE)])
def test_a_removed_monitor_moves_the_window_onto_the_main_one(saved):
    rect, monitor = fit(saved, [MAIN])
    assert monitor is MAIN and MAIN.work.adjusted(0, 32, 0, 0).contains(rect)
    assert rect.size() == saved.rect.size().boundedTo(MAIN.work.adjusted(0, 32, 0, 0).size())


@pytest.mark.parametrize(("x", "y"), [(5000, 5000), (-9000, 100), (1800, 1000), (100, -400), (100, 0)])
def test_an_off_screen_window_comes_back_with_its_title_bar(x, y):
    rect, _monitor = fit(placed(x, y, 900, 700), [MAIN])
    assert MAIN.work.contains(rect.adjusted(0, -32, 0, 0)) and rect.size() == placed(x, y, 900, 700).rect.size()


def test_a_monitor_is_followed_when_it_moves_or_is_renumbered():
    saved = placed(-2400, -150, 1000, 700, LEFT)
    moved = Monitor("LG|C|B|1", QRect(1920, 0, 2560, 1440), QRect(1920, 0, 2560, 1400))
    assert fit(saved, [MAIN, moved]) == (QRect(2080, 50, 1000, 700), moved)


def test_a_new_display_scale_shrinks_the_window_to_its_monitor():
    saved = placed(-1500, 100, 1400, 1000, LEFT)
    scaled = Monitor(LEFT.name, QRect(-2560, -200, 1280, 720), QRect(-2560, -200, 1280, 680))
    rect, monitor = fit(saved, [MAIN, scaled])
    assert monitor is scaled and rect == QRect(-2560, -168, 1280, 648)


def test_a_window_with_its_own_title_bar_can_touch_the_top():
    saved = placed(100, 0, 900, 1040)
    assert fit(saved, [MAIN], 0)[0] == saved.rect
    assert fit(placed(100, -300, 900, 1400), [MAIN], 0)[0] == QRect(100, 0, 900, 1040)


def test_a_place_saved_with_windows_title_bar_keeps_the_same_outline():
    saved = with_title_bar(placed(-2400, -169, 1000, 700, LEFT, maximized=True))
    assert saved == placed(-2400, -200, 1000, 731, LEFT, maximized=True, own_title_bar=True)
    assert fit(saved, [MAIN, LEFT], 0) == (saved.rect, LEFT) and from_json(to_json(saved)) == saved


def test_saved_form_round_trips_and_damage_is_ignored():
    saved = placed(-2400, -150, 1000, 700, LEFT, maximized=True)
    assert from_json(json.loads(json.dumps(to_json(saved)))) == saved
    good = to_json(saved)
    for damage in ({"x": "9"}, {"width": 0}, {"height": -5}, {"y": None}, {"width": True}, {"x": 10**12}, {"height": 7.5}):
        assert from_json({**good, **damage}) is None
    for value in (None, [], "x", 4, {}):
        assert from_json(value) is None
    assert from_json({**good, "screen": 5, "screen_x": "?", "maximized": "yes"}) == Placement(saved.rect)


# --- Real windows -----------------------------------------------------------------------


def reopen(tmp_path):
    second = MainWindow(Settings(destination=str(tmp_path)))
    second.show()
    pump()
    return second


@pytest.fixture
def small(monkeypatch):
    """The offscreen test display is 800 x 800, smaller than the window's usual minimum."""
    monkeypatch.setattr(MainWindow, "setMinimumSize", lambda self, *_a: QMainWindow.setMinimumSize(self, 200, 200))


def test_main_window_reopens_in_place(small, app, tmp_path, settings_file):  # noqa: F811
    first = reopen(tmp_path)
    first.setGeometry(40, 60, 700, 600)
    pump()
    first.close()
    second = reopen(tmp_path)
    assert second.geometry() == QRect(40, 60, 700, 600) and not second.isMaximized()
    second.close()


def test_a_move_is_saved_without_closing_and_kept_when_minimized(small, app, tmp_path, settings_file):  # noqa: F811
    first = reopen(tmp_path)
    first.setGeometry(50, 70, 710, 610)
    wait(lambda: (place := load_placement("main")) is not None and place.rect == QRect(50, 70, 710, 610))
    first.showMinimized()
    pump()
    first.close()
    assert load_placement("main").rect == QRect(50, 70, 710, 610)
    second = reopen(tmp_path)
    assert not second.isMinimized() and second.geometry() == QRect(50, 70, 710, 610)
    second.close()


def test_maximized_reopens_maximized_and_restores_to_the_normal_place(small, app, tmp_path, settings_file):  # noqa: F811
    first = reopen(tmp_path)
    first.setGeometry(40, 60, 700, 600)
    pump()
    first.showMaximized()
    pump()
    first.close()
    second = reopen(tmp_path)
    assert second.isMaximized() and load_placement("main").maximized
    second.showNormal()
    pump()
    assert second.geometry() == QRect(40, 60, 700, 600)
    second.close()
    assert not load_placement("main").maximized


@pytest.mark.parametrize("content", ["not json", '{"windows": 5}', '{"windows": {"main": {"x": "left"}}, "geometry": "zz"}', '{"geometry": "01d9d0cb0003"}', '{"geometry": 7}'])
def test_damaged_placement_opens_centered(small, app, tmp_path, settings_file, content):  # noqa: F811
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text(content)
    opened = reopen(tmp_path)
    work = opened.screen().availableGeometry()
    offset = opened.geometry().center() - work.center()
    assert opened.width() <= work.width() and opened.height() <= work.height() - 32
    assert abs(offset.x()) <= 3 and 0 <= offset.y() <= 20  # Lower by half a title bar, and the test display's frame is 2 wide.
    opened.close()


@pytest.mark.parametrize("maximized", [False, True])
def test_a_place_saved_by_an_earlier_version_is_used(small, app, tmp_path, settings_file, maximized):  # noqa: F811
    old = QMainWindow()
    old.setGeometry(33, 77, 640, 580)
    old.showMaximized() if maximized else old.show()
    pump()
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text(json.dumps({"geometry": bytes(old.saveGeometry().toHex().data()).decode(), "quality": 70}))
    old.close()
    assert load_placement("main") == Placement(QRect(33, 77, 640, 580), maximized)
    opened = reopen(tmp_path)
    assert opened.isMaximized() is maximized and (maximized or opened.geometry() == QRect(33, 46, 640, 611))  # Grown up over the old title bar.
    opened.close()
    again = reopen(tmp_path)  # And only once.
    assert load_placement("main") == Placement(QRect(33, 46, 640, 611), maximized, load_placement("main").screen, QPoint(33, 46), True)
    again.close()


def test_preferences_remembers_its_place_even_when_canceled(window, settings_file, monkeypatch):  # noqa: F811
    place = QRect(30, 80, 740, 470)

    def move(dialog):
        dialog.setGeometry(place)
        pump()
        dialog.accents["Sky"].click()
        dialog.reject()

    use_preferences(monkeypatch, move)
    window.show_preferences()
    assert load_placement("preferences").rect == place and load_settings(settings_file).accent == "Butter"
    seen = []
    use_preferences(monkeypatch, lambda dialog: seen.append(dialog.geometry()) or dialog.reject())
    window.show_preferences()
    assert seen == [place]


def test_preferences_and_placements_do_not_overwrite_each_other(settings_file):  # noqa: F811
    save_placement("main", placed(1, 40, 900, 700))
    save_placement("pdf_pages", placed(5, 50, 800, 600))
    save_settings(Settings(quality=61, destination="C:/x"))
    save_placement("main", placed(2, 40, 900, 700))
    assert load_placement("main").rect.x() == 2 and load_placement("pdf_pages").rect.x() == 5
    assert load_settings().quality == 61
