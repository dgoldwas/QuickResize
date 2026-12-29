"""Remembering where each window was, on which monitor, and whether it was maximized.

Placements live under "windows" in settings.json, one per window. They are separate from
the preferences, so canceling Preferences still remembers where that window was. All
positions are Qt's display-scale independent units, measured without the title bar
Windows draws. The main window draws its own, so it has none.
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable
from dataclasses import dataclass, replace

from PySide6.QtCore import QByteArray, QDataStream, QEvent, QIODevice, QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QScreen
from PySide6.QtWidgets import QWidget

from . import frame

TITLE_BAR = 32  # Windows' own title bar, kept on screen above a window so it can always be dragged.
SAVE_DELAY_MS = 500
OLD_TITLE_BAR = 31  # What Windows drew above the main window in versions before it had its own top bar.
LIMIT = 100_000


@dataclass(frozen=True)
class Placement:
    rect: QRect  # The normal place, also while maximized.
    maximized: bool = False
    screen: str = ""
    offset: QPoint | None = None  # From the monitor's corner, in case the monitors were rearranged.
    own_title_bar: bool = False  # The rect includes a title bar the window draws itself.


@dataclass(frozen=True)
class Monitor:
    name: str
    area: QRect
    work: QRect  # Without the taskbar.


def _monitor(screen: QScreen) -> Monitor:
    # Windows can renumber displays, so the maker's details identify a monitor along with its number.
    name = "|".join((screen.manufacturer(), screen.model(), screen.serialNumber(), screen.name()))
    return Monitor(name, screen.geometry(), screen.availableGeometry())


def monitors() -> list[Monitor]:
    """Every connected monitor, the main one first."""
    primary = QGuiApplication.primaryScreen()
    return [_monitor(screen) for screen in sorted(QGuiApplication.screens(), key=lambda item: item is not primary)]


def _overlap(first: QRect, second: QRect) -> int:
    shared = first & second
    return max(shared.width(), 0) * max(shared.height(), 0)


def _same_monitor(name: str, connected: list[Monitor]) -> Monitor | None:
    exact = next((monitor for monitor in connected if monitor.name == name), None)
    if exact is not None or not name:
        return exact
    hardware = name.rpartition("|")[0]
    alike = [monitor for monitor in connected if monitor.name.rpartition("|")[0] == hardware]
    return alike[0] if len(alike) == 1 and hardware.strip("|") else None


def fit(placement: Placement, connected: list[Monitor], title_bar: int = TITLE_BAR) -> tuple[QRect, Monitor]:
    """Return where to open the window now, and on which monitor.

    A place that is still fully visible is used as it is. Otherwise the window is moved,
    and shrunk if needed, onto its own monitor, or the nearest match when that is gone.
    """
    rect = QRect(placement.rect)
    monitor = _same_monitor(placement.screen, connected)
    if monitor is not None and placement.offset is not None:
        rect.moveTopLeft(monitor.area.topLeft() + placement.offset)
    if monitor is None:
        monitor = max(connected, key=lambda item: _overlap(rect, item.work))  # The main one wins a tie.
    framed = rect.adjusted(0, -title_bar, 0, 0)
    if sum(_overlap(framed, item.work) for item in connected) == framed.width() * framed.height():
        return rect, monitor
    work = monitor.work.adjusted(0, title_bar, 0, 0)
    rect.setSize(rect.size().boundedTo(work.size()))
    rect.moveLeft(max(work.left(), min(rect.left(), work.right() + 1 - rect.width())))
    rect.moveTop(max(work.top(), min(rect.top(), work.bottom() + 1 - rect.height())))
    return rect, monitor


# ---------------------------------------------------------------- saved form


def to_json(placement: Placement) -> dict[str, object]:
    rect, offset = placement.rect, placement.offset or QPoint()
    return {
        "x": rect.x(), "y": rect.y(), "width": rect.width(), "height": rect.height(),
        "maximized": placement.maximized, "screen": placement.screen,
        "screen_x": offset.x(), "screen_y": offset.y(),
        **({"own_title_bar": True} if placement.own_title_bar else {}),
    }


def from_json(value: object) -> Placement | None:
    """Read a saved placement, or None when it is missing or damaged."""
    if not isinstance(value, dict):
        return None

    def number(key: str) -> int | None:
        item = value.get(key)
        return item if isinstance(item, int) and not isinstance(item, bool) and abs(item) < LIMIT else None

    x, y, width, height = (number(key) for key in ("x", "y", "width", "height"))
    if x is None or y is None or not width or not height or width < 0 or height < 0:
        return None
    screen, screen_x, screen_y = value.get("screen"), number("screen_x"), number("screen_y")
    offset = QPoint(screen_x, screen_y) if screen_x is not None and screen_y is not None else None
    return Placement(QRect(x, y, width, height), value.get("maximized") is True, screen if isinstance(screen, str) else "", offset, value.get("own_title_bar") is True)


def with_title_bar(placement: Placement) -> Placement:
    """Take in the title bar Windows used to draw, so the window reopens with the same outline."""
    up = QPoint(0, -OLD_TITLE_BAR)
    offset = placement.offset + up if placement.offset is not None else None
    return replace(placement, rect=placement.rect.adjusted(0, -OLD_TITLE_BAR, 0, 0), offset=offset, own_title_bar=True)


def from_qt_geometry(text: object) -> Placement | None:
    """Read the main window's place as versions before this one saved it, with Qt's saveGeometry."""
    if not isinstance(text, str) or not text:
        return None
    stream = QDataStream(QByteArray.fromHex(text.encode("ascii", "ignore")), QIODevice.OpenModeFlag.ReadOnly)
    stream.setVersion(QDataStream.Version.Qt_4_0)
    if stream.readUInt32() != 0x1D9D0CB or stream.readUInt16() not in (1, 2, 3):
        return None
    stream.readUInt16()
    _frame, normal = ([stream.readInt32() for _ in range(4)] for _ in range(2))
    stream.readInt32()  # A screen number, which says nothing once monitors change.
    maximized = stream.readUInt8() != 0
    left, top, right, bottom = normal
    if stream.status() != QDataStream.Status.Ok:
        return None
    return from_json({"x": left, "y": top, "width": right - left + 1, "height": bottom - top + 1, "maximized": maximized})


# ---------------------------------------------------------------- following a window


class WindowPlacement(QObject):
    """Restores a window's place, then saves it shortly after each move and when it closes.

    Create it once the window has its default size and before it is shown. `load` returns
    the saved placement, if any, and `save` stores one. When `load` raises OSError, the
    place the window opens in is not saved, only where it is moved to afterwards.
    """

    def __init__(self, window: QWidget, load: Callable[[], Placement | None], save: Callable[[Placement], None]):
        super().__init__(window)
        self._window = window
        self._title_bar = 0 if window.windowFlags() & Qt.WindowType.FramelessWindowHint else TITLE_BAR
        self._save = save
        self._normal: tuple[QRect, QPoint] | None = None  # The last place when not maximized, and its monitor's corner.
        self._latest: Placement | None = None
        self._saved: Placement | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SAVE_DELAY_MS)
        self._timer.timeout.connect(self.save_now)
        self._unread = False  # The saved place is still in the file, but could not be read.
        try:
            saved = load()
        except OSError:
            saved, self._unread = None, True
        if saved is not None:
            self._restore(saved)
        elif window.parentWidget() is None:  # A dialog with nothing saved is centered on its owner by Qt.
            work = window.screen().availableGeometry()
            size = window.size().boundedTo(work.adjusted(0, self._title_bar, 0, 0).size())
            place = QRect(QPoint(), size)
            place.moveCenter(work.center() + QPoint(0, self._title_bar // 2))
            window.setGeometry(place)
        window.installEventFilter(self)

    def _restore(self, saved: Placement) -> None:
        if not self._title_bar and not saved.own_title_bar:
            saved = with_title_bar(saved)
        rect, monitor = fit(saved, monitors(), self._title_bar)
        screen = next((item for item in QGuiApplication.screens() if _monitor(item).name == monitor.name), None)
        if screen is not None:
            self._window.setScreen(screen)
        self._window.setGeometry(rect)
        self._normal = rect, monitor.area.topLeft()
        if saved.maximized:
            self._window.setWindowState(Qt.WindowState.WindowMaximized)

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:
        kind = event.type()
        if kind in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.WindowStateChange, QEvent.Type.Show):
            if self._window.isVisible():
                self._note()
                self._timer.start()
        elif kind in (QEvent.Type.Close, QEvent.Type.Hide):
            self._note()
            self.save_now()
        return False

    def _note(self) -> None:
        window = self._window
        if window.isMinimized() or not window.isVisible():
            return  # The place before it was minimized still stands.
        monitor = _monitor(window.screen())
        corner = monitor.area.topLeft()
        maximized = window.isMaximized() or window.isFullScreen()
        if not maximized:
            if self._is_zoomed():
                return  # Windows has maximized it, and Qt is about to say so.
            self._normal = window.geometry(), corner
        if self._normal is None:
            return
        # Not normalGeometry(): Qt makes it a little smaller each time for a window without Windows' title bar.
        rect, old_corner = self._normal
        rect = rect.translated(corner - old_corner)  # Maximized, it may have been sent to another monitor.
        self._latest = Placement(rect, maximized, monitor.name, rect.topLeft() - corner, own_title_bar=not self._title_bar)

    def _is_zoomed(self) -> bool:
        return frame.supported() and bool(ctypes.windll.user32.IsZoomed(ctypes.c_void_p(int(self._window.winId()))))

    def save_now(self) -> None:
        self._timer.stop()
        self._note()
        if self._unread and self._latest is not None:
            self._unread, self._saved = False, self._latest
        if self._latest is not None and self._latest != self._saved:
            self._saved = self._latest
            self._save(self._latest)
