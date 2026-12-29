"""The two-row top bar shared with Spreadshot and WBTunes."""

from __future__ import annotations

from ctypes import wintypes

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QAccessible, QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qr import frame, glass, theme
from test_ui import add, app, images, settings_file, use_preferences, wait, window  # noqa: F401


def place(win, widget) -> QRect:
    return QRect(widget.mapTo(win, QPoint()), widget.size())


def menu_items(win) -> list[QRect]:
    bar = win.menu
    return [bar.actionGeometry(action).translated(bar.mapTo(win, QPoint())) for action in bar.actions()]


@pytest.mark.parametrize("size", [(1120, 760), (860, 600)])
def test_the_rows_have_the_shared_sizes_and_nothing_overlaps(window, size):  # noqa: F811
    window.top_bar.set_open_name("W" * 300 + ".jpg")
    window.resize(*size)
    QApplication.processEvents()
    top = window.top_bar
    parts = [place(window, item) for item in (top.icon, top.wordmark, top.open_name, top.gear, top.minimize, top.maximize, top.close_button)]
    icon, chip, name, gear, *buttons = parts
    assert all(left.right() < right.left() for left, right in zip(parts, parts[1:]))
    assert place(window, top) == QRect(0, 0, window.width(), 72) and top.title_row.height() == 40
    assert icon == QRect(14, 10, 20, 20) and chip.left() - icon.right() - 1 == 8 and name.left() - chip.right() - 1 == 8
    assert gear.size().toTuple() == (36, 32) and buttons[0].left() - gear.right() - 1 == 6
    assert [item.size().toTuple() for item in buttons] == [(46, 40)] * 3 and buttons[-1].right() == window.width() - 1
    menus = menu_items(window)
    assert len(menus) == 3 and menus[0].left() == 10 and all(b.left() - a.right() - 1 == 2 for a, b in zip(menus, menus[1:]))
    assert all(item.top() == 40 and item.bottom() < 72 for item in menus)  # 26 high in the real font.


def test_it_names_the_queued_files_in_list_order(window, tmp_path):  # noqa: F811
    shown = window.top_bar.open_name.text
    assert shown() == ""
    paths = images(tmp_path / "s")
    add(window, paths[:1])
    assert shown() == "— p0.png"
    add(window, paths)
    assert shown() == "— p0.png and 2 more"
    window.file_list.setCurrentRow(1)
    window.move_selected(-1)
    assert shown() == "— p1.png and 2 more"
    window.clear_all()
    assert shown() == ""
    window.undo()
    assert shown() == "— p1.png and 2 more"


def test_only_the_first_row_drags_and_its_buttons_do_not(window):  # noqa: F811
    top = window.top_bar
    chrome = frame.WindowChrome(window, top.title_row, top.maximize)
    chrome.user32 = type("Stub", (), {"ScreenToClient": staticmethod(lambda _hwnd, _point: True)})()

    def hit(point: QPoint) -> int:
        msg = wintypes.MSG()
        msg.lParam = point.y() << 16 | point.x()
        return chrome._hit_test(msg)

    def middle(widget) -> int:
        return hit(place(window, widget).center())

    assert [middle(item) for item in (top.icon, top.wordmark, top.open_name)] == [frame.HTCAPTION] * 3
    assert [middle(item) for item in (top.gear, top.minimize, top.close_button)] == [frame.HTCLIENT] * 3
    assert middle(top.maximize) == frame.HTMAXBUTTON
    assert hit(QPoint(500, 39)) == frame.HTCAPTION and hit(QPoint(500, 40)) == frame.HTCLIENT
    assert hit(menu_items(window)[0].center()) == frame.HTCLIENT
    assert hit(QPoint(500, 2)) == frame.HTTOP and hit(QPoint(2, 300)) == frame.HTLEFT


def test_a_point_left_of_the_main_monitor_is_negative():
    assert frame._point((-5 & 0xFFFF) << 16 | (-2560 & 0xFFFF)) == (-2560, -5)


def test_the_window_buttons_work_and_are_named(window):  # noqa: F811
    top = window.top_bar

    def spoken(widget) -> str:
        return QAccessible.queryAccessibleInterface(widget).text(QAccessible.Text.Name)

    assert [spoken(item) for item in (top.wordmark, top.gear, top.minimize, top.maximize, top.close_button)] == ["QuickResize", "Preferences", "Minimize", "Maximize", "Close"]
    assert top.gear.toolTip() == "Preferences (Ctrl+,)"
    top.maximize.click()
    assert window.isMaximized() and spoken(top.maximize) == top.maximize.toolTip() == "Restore down"
    top.maximize.click()
    assert not window.isMaximized() and spoken(top.maximize) == top.maximize.toolTip() == "Maximize"
    top.minimize.click()
    assert window.isMinimized()
    window.showNormal()
    top.close_button.click()
    assert not window.isVisible()


def test_the_gear_opens_preferences(window, monkeypatch):  # noqa: F811
    seen = []
    use_preferences(monkeypatch, lambda dialog: seen.append(dialog.windowTitle()) or dialog.reject())
    window.top_bar.gear.click()
    assert seen == ["Preferences"]


def test_menus_work_from_the_keyboard_with_a_ring_that_fits_between_them(window):  # noqa: F811
    def ring() -> list[QRect]:
        return [child.geometry() for child in window.children() if isinstance(child, glass._RingOverlay) and child.isVisible()]

    window.activateWindow()
    wait(window.isActiveWindow, 5)
    file, edit, _help = menu_items(window)
    window.menu.setFocus()
    window.menu.setActiveAction(window.menu.actions()[0])
    QApplication.activePopupWidget().close()
    window.menu.setActiveAction(window.menu.actions()[0])
    assert ring() == [file.adjusted(-2, -2, 2, 2)]
    QTest.keyClick(window.menu, Qt.Key.Key_Right)
    assert ring() == [edit.adjusted(-2, -2, 2, 2)] and not ring()[0].intersects(file)
    window.centralWidget().setFocus()
    assert ring() == []
    QTest.keyClick(window, Qt.Key.Key_E, Qt.KeyboardModifier.AltModifier)
    menu = QApplication.activePopupWidget()
    assert menu is window.menu.actions()[1].menu()
    assert menu.pos() == window.mapToGlobal(edit.bottomLeft() + QPoint(0, 1)) + QPoint(-4, 4)
    menu.close()


@pytest.mark.parametrize("mode", ["Dark", "Light"])
def test_the_name_follows_the_accent_and_stays_readable(window, mode):  # noqa: F811
    for name, accent in theme.ACCENTS.items():
        window._show_appearance(mode, name)
        assert accent.dark in window.top_bar.wordmark.text()
        behind = QColor(theme.colors.PANEL)
        chip = [round(over * 0.72 + under * 0.28) for over, under in zip((13, 15, 19), behind.getRgb())]
        for color in ("#F2F4F8", accent.dark):
            assert theme._contrast(color, QColor(*chip).name()) >= 3, name


@pytest.mark.parametrize(
    ("proposed", "work", "hidden_taskbar", "seen"),
    [
        ((-8, -8, 1928, 1048), (0, 0, 1920, 1040), None, (0, 0, 1920, 1040)),  # Maximized by Windows, past the edges.
        ((0, 0, 1920, 1040), (0, 0, 1920, 1040), None, (0, 0, 1920, 1040)),  # By Qt, exactly on them.
        ((-2568, -208, 8, 1208), (-2560, -200, 0, 1200), None, (-2560, -200, 0, 1200)),  # A monitor to the left.
        ((-8, -8, 1928, 1088), (0, 0, 1920, 1080), 3, (0, 0, 1920, 1078)),
        ((-8, -8, 1928, 1088), (0, 0, 1920, 1080), 0, (2, 0, 1920, 1080)),
    ],
)
def test_a_maximized_window_shows_all_of_itself(window, proposed, work, hidden_taskbar, seen):  # noqa: F811
    chrome = frame.WindowChrome(window, window.top_bar.title_row, window.top_bar.maximize)

    def monitor_info(_monitor, info):
        info._obj.rcWork = info._obj.rcMonitor = wintypes.RECT(*work)
        return True

    chrome.user32 = type("Stub", (), {"MonitorFromRect": staticmethod(lambda *_: 1), "GetMonitorInfoW": staticmethod(monitor_info)})()
    chrome.shell32 = type("Stub", (), {"SHAppBarMessage": staticmethod(lambda _message, data: data._obj.uEdge == hidden_taskbar)})()
    rect = wintypes.RECT(*proposed)
    chrome._keep_on_screen(rect)
    assert (rect.left, rect.top, rect.right, rect.bottom) == seen


@pytest.mark.parametrize(("mode", "hover"), [("Dark", (255, 0.12)), ("Light", (0, 0.09))])
def test_the_buttons_light_up_under_the_pointer(window, mode, hover):  # noqa: F811
    window._show_appearance(mode, "Butter")
    window.activateWindow()
    wait(window.isActiveWindow, 5)
    top, (over, share) = window.top_bar, hover
    expected = [round(over * share + under * (1 - share)) for under in QColor(theme.colors.PANEL).getRgb()[:3]]
    for widget, color in ((top.gear, expected), (top.minimize, expected), (top.close_button, [0xC4, 0x2B, 0x1C])):
        QTest.mouseMove(widget, QPoint(18, 6))
        QApplication.processEvents()
        shown = window.grab().toImage().pixelColor(widget.mapTo(window, QPoint(18, 6))).getRgb()[:3]
        assert all(abs(a - b) <= 2 for a, b in zip(shown, color)), (widget.accessibleName(), shown, color)
