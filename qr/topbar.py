"""The top bar shared with Spreadshot and WBTunes.

First row, 40 high: icon, name chip, what is open, the gear for Preferences, and the window buttons.
Second row, 32 high: the menus. Only the first row drags the window; frame.WindowChrome sees to that.

To reuse it in another app, copy this file and frame.py, _TOP_BAR and the colors it uses from theme.py,
and the menu bar part of glass.FocusRing.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenuBar, QPushButton, QVBoxLayout, QWidget

from . import theme
from .widgets import ElidedLabel, IconLabel, button

TITLE_ROW, MENU_ROW = 40, 32
MENU_OFFSET = QPoint(-4, 4)  # Where a menu opens, from the bottom left of its button.
LIGHT = "'Segoe UI Variable Text Light', 'Segoe UI Light'"  # Qt lists the light weight as a font of its own.
# Segoe Fluent Icons, which Windows 10 has as Segoe MDL2 Assets.
GEAR, MINIMIZE, MAXIMIZE, RESTORE, CLOSE = "\ue713", "\ue921", "\ue922", "\ue923", "\ue8bb"


class Wordmark(QLabel):
    """The app's name on a chip that is dark in both themes, its second half in the chosen accent."""

    def __init__(self, first: str, second: str):
        super().__init__()
        self._halves = first, second
        self.setObjectName("Wordmark")
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setAccessibleName(first + second)
        self.setFixedHeight(21)
        self._color()

    def _color(self) -> None:
        first, second = self._halves
        self.setText(
            f'<span style="font-family:{LIGHT}; font-weight:300; white-space:pre">{first}</span>'
            f'<span style="font-weight:700; color:{theme.colors.WORDMARK_ACCENT}">{second}</span>'
        )

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange:
            self._color()


class TopBar(QWidget):
    """Goes at the top of a window without Windows' own title bar. The buttons act on that window."""

    preferences_clicked = Signal()

    def __init__(self, name: tuple[str, str], icon: QIcon, menu_bar: QMenuBar, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedHeight(TITLE_ROW + MENU_ROW)
        rows = QVBoxLayout(self)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(0)

        self.title_row = QWidget()
        self.title_row.setFixedHeight(TITLE_ROW)
        rows.addWidget(self.title_row)
        row = QHBoxLayout(self.title_row)
        row.setContentsMargins(14, 0, 0, 0)
        row.setSpacing(0)
        self.icon = IconLabel(lambda: icon, 20)
        self.wordmark = Wordmark(*name)
        self.open_name = ElidedLabel("openName", Qt.TextElideMode.ElideRight)
        self.gear = button(GEAR, "gear", tooltip="Preferences (Ctrl+,)")
        self.gear.setAccessibleName("Preferences")
        self.gear.clicked.connect(self.preferences_clicked)
        self.minimize = self._window_button(MINIMIZE, "caption", "Minimize", lambda: self.window().showMinimized())
        self.maximize = self._window_button(MAXIMIZE, "caption", "Maximize", self.toggle_maximized)
        self.close_button = self._window_button(CLOSE, "close", "Close", lambda: self.window().close())
        row.addWidget(self.icon)
        row.addSpacing(8)
        row.addWidget(self.wordmark)
        row.addSpacing(8)
        row.addWidget(self.open_name, 1)
        row.addSpacing(12)
        row.addWidget(self.gear)
        row.addSpacing(6)
        for widget in (self.minimize, self.maximize, self.close_button):
            row.addWidget(widget)

        self.menu_bar = menu_bar
        menu_bar.setNativeMenuBar(False)
        menus = QHBoxLayout()
        menus.setContentsMargins(8, 0, 8, 0)  # A menu bar puts its spacing before the first item too, which makes 10.
        menus.addWidget(menu_bar, 0, Qt.AlignmentFlag.AlignTop)  # Its own height, 26, leaves 6 below.
        rows.addLayout(menus, 1)
        for action in menu_bar.actions():
            action.menu().installEventFilter(self)

    @staticmethod
    def _window_button(glyph: str, kind: str, name: str, act) -> QPushButton:
        widget = button(glyph, kind, tooltip=name)
        widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        widget.setCursor(Qt.CursorShape.ArrowCursor)
        widget.clicked.connect(act)
        return widget

    def set_open_name(self, name: str) -> None:
        """Say what is open, or nothing."""
        self.open_name.setText(f"— {name}" if name else "")

    def toggle_maximized(self) -> None:
        window = self.window()
        window.showNormal() if window.isMaximized() else window.showMaximized()

    def show_window_state(self) -> None:
        """Call when the window's state changes."""
        maximized = self.window().isMaximized()
        name = "Restore down" if maximized else "Maximize"
        self.maximize.setText(RESTORE if maximized else MAXIMIZE)
        self.maximize.setToolTip(name)
        self.maximize.setAccessibleName(name)

    def eventFilter(self, menu: QObject, event: QEvent) -> bool:
        # Qt places a menu against its button, and above it when there is no room below.
        if event.type() == QEvent.Type.Show and menu.y() >= self.menu_bar.mapToGlobal(QPoint()).y():
            menu.move(menu.pos() + MENU_OFFSET)
        return False
