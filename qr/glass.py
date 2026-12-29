"""The WBTunes-style parts a stylesheet cannot draw: focus ring, dialogs, toasts, and side tabs.

This module depends only on theme.py and the button and label helpers, so it can be
reused by the other PySide6 apps together with theme.py's _CONTROLS block.
"""

from __future__ import annotations

import html

from PySide6.QtCore import QEvent, QObject, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QApplication,
    QButtonGroup,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QMenuBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from . import theme
from .widgets import IconLabel, button, label

# ---------------------------------------------------------------- keyboard focus


class _RingOverlay(QWidget):
    """Draws the ring above a window's content, where no container can clip or cover it."""

    def __init__(self, window: QWidget):
        super().__init__(window)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.radius = 9.0
        self.visible_part = QRect()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(self.visible_part)
        painter.setPen(QPen(QColor(theme.colors.ACCENT_TEXT), 2))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), self.radius, self.radius)


class FocusRing(QObject):
    """A 2 px accent ring just outside the button, slider, or menu bar item reached with the keyboard.

    Create one per application. Fields and dropdowns show focus on their own border, and
    a widget can opt out with the property focusRing = False.
    """

    # Controls that mark focus themselves.
    BORDER_KINDS = {"picker", "presetItem", "presetAction"}

    def __init__(self, app: QApplication):
        super().__init__(app)
        self._target: QWidget | None = None
        self._watched: list[QWidget] = []
        self._overlay: _RingOverlay | None = None
        app.focusChanged.connect(self._focus_changed)

    def _wants_ring(self, widget: QWidget | None) -> bool:
        if isinstance(widget, QMenuBar):
            return True  # Only the keyboard moves focus there.
        return (
            isinstance(widget, (QPushButton, QSlider))
            and widget.property("focusRing") is not False
            and widget.property("kind") not in self.BORDER_KINDS
            # Qt sets this on Tab and shortcuts, and clears it on a mouse press.
            and widget.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
        )

    def _focus_changed(self, _old: QWidget | None, new: QWidget | None) -> None:
        for widget in self._watched:
            if isValid(widget):
                widget.removeEventFilter(self)
                if isinstance(widget, QMenuBar):
                    widget.hovered.disconnect(self._place)
        self._watched = []
        if self._overlay is not None and isValid(self._overlay):
            self._overlay.hide()
        self._target = new if self._wants_ring(new) else None
        if self._target is None:
            return
        window = new.window()
        self._overlay = next((child for child in window.children() if isinstance(child, _RingOverlay)), None) or _RingOverlay(window)
        # The target moves when any ancestor does, such as a scrolled page.
        widget = new
        while widget is not None:
            widget.installEventFilter(self)
            self._watched.append(widget)
            widget = None if widget is window else widget.parentWidget()
        if isinstance(new, QMenuBar):
            new.hovered.connect(self._place)  # The arrow keys move between its items without moving the focus.
        self._place()

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide):
            self._place()
        return False

    def _place(self) -> None:
        target, overlay = self._target, self._overlay
        if target is None or overlay is None or not isValid(target) or not isValid(overlay):
            return
        window = target.window()
        item = target.activeAction() if isinstance(target, QMenuBar) else None
        part = target.actionGeometry(item) if item is not None else target.rect()
        area = QRect(target.mapTo(window, part.topLeft()), part.size()).adjusted(-2, -2, 2, 2)
        shown = window.rect()
        parent = target.parentWidget()
        while parent is not None and parent is not window:
            if isinstance(parent, QAbstractScrollArea):
                view = parent.viewport()
                shown &= QRect(view.mapTo(window, view.rect().topLeft()), view.size()).adjusted(-2, -2, 2, 2)
            parent = parent.parentWidget()
        overlay.radius = float(target.property("ringRadius") or 9)
        overlay.setGeometry(area)
        overlay.visible_part = (area & shown).translated(-area.topLeft())
        overlay.setVisible(target.isVisible() and not overlay.visible_part.isEmpty())
        overlay.raise_()
        overlay.update()


# ---------------------------------------------------------------- dialogs

SHADOW = 18
CARD_MARGIN = 24


class GlassDialog(QDialog):
    """One rounded card: a title, a body, and buttons at the bottom right with the main one last."""

    def __init__(self, parent: QWidget | None, title: str, width: int = 460, icon: str | None = None):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setObjectName("GlassDialog")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.text_width = width - CARD_MARGIN * 2
        self.choice: str | None = None
        self.buttons: dict[str, QPushButton] = {}

        outer = QVBoxLayout(self)
        outer.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        outer.setContentsMargins(SHADOW + CARD_MARGIN, SHADOW + 22, SHADOW + CARD_MARGIN, SHADOW + 22)
        outer.setSpacing(0)
        heading = QHBoxLayout()
        heading.setSpacing(10)
        title_width = self.text_width
        if icon:
            role = "DANGER" if icon == "alert" else "MUTED"
            heading.addWidget(IconLabel(lambda: theme.icon(icon, getattr(theme.colors, role)), 18), 0, Qt.AlignmentFlag.AlignTop)
            title_width -= 28
        self.title_label = label(title, "dialogTitle", wrap=True)
        self.title_label.setTextFormat(Qt.TextFormat.PlainText)
        self._fit(self.title_label, title_width)
        heading.addWidget(self.title_label)
        outer.addLayout(heading)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 8, 0, 0)
        self.body.setSpacing(8)
        outer.addLayout(self.body)
        self._footer = QHBoxLayout()
        self._footer.setContentsMargins(0, 22, 0, 0)
        self._footer.setSpacing(8)
        self._footer.addStretch(1)
        outer.addLayout(self._footer)

    @staticmethod
    def _fit(widget: QWidget, width: int) -> None:
        """Give wrapped text its real height, which a layout otherwise only guesses."""
        widget.setFixedWidth(width)
        widget.ensurePolished()
        widget.setFixedHeight(widget.heightForWidth(width))

    def add_text(self, text: str, selectable: bool = False) -> None:
        paragraphs = "".join(
            f'<p style="margin:{0 if index == 0 else 10}px 0 0 0; line-height:20px">{html.escape(part).replace(chr(10), "<br>")}</p>'
            for index, part in enumerate(text.split("\n\n"))
        )
        body = label(paragraphs, "dialogBody", wrap=True)
        body.setTextFormat(Qt.TextFormat.RichText)
        body.setAccessibleName(text)
        if selectable:
            body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._fit(body, self.text_width)
        self.body.addWidget(body)

    def add_button(self, text: str, kind: str | None = None) -> QPushButton:
        """Add from left to right. The main button comes last, with kind "primary" or "danger"."""
        widget = button(text, kind)
        widget.setMinimumWidth(84)
        widget.setAutoDefault(True)  # Enter presses the focused button.
        widget.clicked.connect(lambda: self._choose(text))
        self._footer.addWidget(widget)
        self.buttons[text] = widget
        if kind in ("primary", "danger"):
            widget.setDefault(kind == "primary")
            widget.setFocus()
        return widget

    def _choose(self, text: str) -> None:
        self.choice = text
        self.accept()

    def showEvent(self, event: object) -> None:
        super().showEvent(event)
        owner = self.parentWidget()
        if owner is None or event.spontaneous():
            return
        # Qt allows for a title bar this card doesn't have, so it would sit off center.
        place = self.rect()
        place.moveCenter(owner.window().frameGeometry().center())
        work = owner.screen().availableGeometry()
        self.move(
            max(work.left(), min(place.left(), work.right() + 1 - place.width())),
            max(work.top(), min(place.top(), work.bottom() + 1 - place.height())),
        )

    def mousePressEvent(self, event: QMouseEvent) -> None:
        # There is no title bar, so the card moves from any empty part.
        if event.button() == Qt.MouseButton.LeftButton and self.windowHandle() is not None:
            self.windowHandle().startSystemMove()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QRectF(self.rect()).adjusted(SHADOW, SHADOW, -SHADOW, -SHADOW)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 7 if theme.is_dark() else 3))
        for spread in range(SHADOW - 4, 0, -1):
            painter.drawRoundedRect(card.adjusted(-spread, -spread + 4, spread, spread + 4), 12 + spread, 12 + spread)
        painter.setBrush(QColor(theme.colors.PANEL))
        painter.drawRoundedRect(card, 12, 12)
        painter.setPen(QPen(QColor(theme.colors.DIALOG_BORDER), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(card.adjusted(0.5, 0.5, -0.5, -0.5), 11.5, 11.5)


def ask(parent: QWidget | None, title: str, text: str, choices: tuple[str, ...] = ("OK",), *, danger: bool = False, icon: str | None = None, selectable: bool = False) -> str | None:
    """Show a message and return the chosen button's text, or None when closed with Esc.

    Choices run from left to right, so the main one is last: ("Cancel", "OK").
    """
    dialog = GlassDialog(parent, title, icon=icon)
    if text:
        dialog.add_text(text, selectable)
    for choice in choices:
        kind = ("danger" if danger else "primary") if choice == choices[-1] else None
        dialog.add_button(choice, kind)
    try:
        dialog.exec()
        return dialog.choice
    finally:
        dialog.deleteLater()


# ---------------------------------------------------------------- toasts


def notice_ms(text: str) -> int:
    """Time to read a notice: 6 s plus 1 s per 15 characters, from 8 to 30 s."""
    return round(min(30.0, max(8.0, 6 + len(text) / 15)) * 1000)


class Toast(QFrame):
    dismissed = Signal(object)

    def __init__(self, text: str, warning: bool, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.text, self.warning = text, warning
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 11, 8, 11)
        row.setSpacing(0)
        role = "DANGER" if warning else "MUTED"
        symbol = "alert" if warning else "info"
        row.addWidget(IconLabel(lambda: theme.icon(symbol, getattr(theme.colors, role), 16), 16), 0, Qt.AlignmentFlag.AlignVCenter)
        row.addSpacing(10)
        message = label(text, wrap=True)
        message.setTextFormat(Qt.TextFormat.PlainText)
        row.addWidget(message, 1)
        row.addSpacing(6)
        self.close_button = button("", "toastClose", "close", "MUTED", "Dismiss")
        self.close_button.setIconSize(QSize(13, 13))
        self.close_button.clicked.connect(self.dismiss)
        row.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._time_up)
        self.restart()

    def restart(self) -> None:
        if not self.warning:  # A warning stays until dismissed.
            self.timer.start(notice_ms(self.text))

    def _time_up(self) -> None:
        if self.underMouse():
            self.timer.start(4000)  # Still being read.
        else:
            self.dismiss()

    def dismiss(self) -> None:
        self.timer.stop()
        self.dismissed.emit(self)


class ToastStack(QObject):
    """Short news at the bottom right of `area`, newest at the bottom. Gaps let clicks through."""

    WIDTH, RIGHT, BOTTOM, GAP = 380, 16, 44, 8

    def __init__(self, area: QWidget):
        super().__init__(area)
        self._area = area
        self.toasts: list[Toast] = []
        area.installEventFilter(self)

    def show(self, text: str, warning: bool = False) -> Toast:
        same = next((toast for toast in self.toasts if (toast.text, toast.warning) == (text, warning)), None)
        if same is not None:  # The same news is not shown twice.
            same.restart()
            return same
        toast = Toast(text, warning, self._area)
        toast.dismissed.connect(self._remove)
        self.toasts.append(toast)
        toast.show()
        self._place()
        return toast

    def _remove(self, toast: Toast) -> None:
        if toast in self.toasts:
            self.toasts.remove(toast)
            toast.hide()
            toast.deleteLater()
            self._place()

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize:
            self._place()
        return False

    def _place(self) -> None:
        width = min(self.WIDTH, self._area.width() - self.RIGHT * 2)
        bottom = self._area.height() - self.BOTTOM
        for toast in reversed(self.toasts):
            toast.ensurePolished()
            height = max(toast.heightForWidth(width), 48)
            toast.setGeometry(self._area.width() - self.RIGHT - width, bottom - height, width, height)
            toast.raise_()
            bottom -= height + self.GAP


# ---------------------------------------------------------------- preferences tabs


class SideTab(QPushButton):
    """A row like the WBTunes sidebar's: icon, label, and a short bar when selected."""

    def __init__(self, text: str, icon_name: str, parent: QWidget | None = None):
        super().__init__(text, parent)
        self._icon_name = icon_name
        self.setCheckable(True)
        self.setAutoDefault(False)
        self.setFixedHeight(32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(text)

    def enterEvent(self, event: object) -> None:
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event: object) -> None:
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        colors = theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        middle = self.height() / 2
        if self.isChecked() or self.underMouse():
            painter.setBrush(QColor(colors.SELECTED if self.isChecked() else colors.HOVER))
            painter.drawRoundedRect(QRectF(self.rect()), 7, 7)
        if self.isChecked():
            painter.setBrush(QColor(colors.SELECTION_MARK))
            painter.drawRoundedRect(QRectF(0, middle - 7, 3, 14), 1.5, 1.5)
        theme.icon(self._icon_name, colors.MUTED, 16).paint(painter, QRect(10, round(middle) - 8, 16, 16))
        font = self.font()
        font.setWeight(theme.QFont.Weight.DemiBold if self.isChecked() else theme.QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor(colors.TEXT))
        painter.drawText(self.rect().adjusted(35, 0, -10, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


class SideTabs(QWidget):
    """Vertical tabs on the left and their pages on the right. Each page scrolls by itself."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(20)
        column = QWidget()
        column.setFixedWidth(180)
        self._column = QVBoxLayout(column)
        self._column.setContentsMargins(0, 1, 0, 0)
        self._column.setSpacing(2)
        self._column.addStretch(1)
        layout.addWidget(column)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._group.idToggled.connect(self._toggled)
        self.tabs: list[SideTab] = []

    def add_page(self, text: str, icon_name: str) -> QVBoxLayout:
        """Add a tab and return its page's layout to fill, top down."""
        tab = SideTab(text, icon_name)
        tab.installEventFilter(self)
        index = len(self.tabs)
        self.tabs.append(tab)
        self._group.addButton(tab, index)
        self._column.insertWidget(index, tab)
        scroll = QScrollArea()
        scroll.setObjectName("PageScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        page = QWidget()
        page.setObjectName("Page")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(2, 2, 14, 2)  # Room for focus rings and the scroll bar.
        content = QVBoxLayout()
        content.setSpacing(8)
        outer.addLayout(content)
        outer.addStretch(1)
        scroll.setWidget(page)
        self.pages.addWidget(scroll)
        if index == 0:
            tab.setChecked(True)
        return content

    def select(self, index: int) -> None:
        self.tabs[index].setChecked(True)

    def _toggled(self, index: int, checked: bool) -> None:
        if checked:
            self.pages.setCurrentIndex(index)
            for position, tab in enumerate(self.tabs):  # Tab enters the list once; arrows move within it.
                tab.setFocusPolicy(Qt.FocusPolicy.StrongFocus if position == index else Qt.FocusPolicy.ClickFocus)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress and watched in self.tabs:
            current = self.tabs.index(watched)
            target = {
                Qt.Key.Key_Up: (current - 1) % len(self.tabs),
                Qt.Key.Key_Down: (current + 1) % len(self.tabs),
                Qt.Key.Key_Home: 0,
                Qt.Key.Key_End: len(self.tabs) - 1,
            }.get(QKeyEvent.key(event))
            if target is not None:
                self.window().setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
                self.select(target)
                self.tabs[target].setFocus(Qt.FocusReason.TabFocusReason)
                return True
        return False


class Swatch(QPushButton):
    """A round tint choice with a ring around the selected one."""

    def __init__(self, name: str, tint: theme.Accent, parent: QWidget | None = None):
        super().__init__(parent)
        self._tint = tint
        self.setCheckable(True)
        self.setAutoDefault(False)
        self.setFixedSize(30, 30)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip(name)
        self.setAccessibleName(name)
        self.setProperty("ringRadius", 16)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.isChecked():
            painter.setPen(QPen(QColor(theme.colors.TEXT), 2))
            painter.drawEllipse(QRectF(1, 1, 28, 28))
        painter.setPen(Qt.PenStyle.NoPen)
        # Each swatch shows the tint as the current theme draws it.
        painter.setBrush(QColor(self._tint.dark if theme.is_dark() else self._tint.light))
        painter.drawEllipse(QRectF(5, 5, 20, 20))


def field_grid() -> QGridLayout:
    """Preference rows: a label column 120 wide, then the control."""
    grid = QGridLayout()
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(0)
    grid.setVerticalSpacing(16)
    grid.setColumnMinimumWidth(0, 120)
    grid.setColumnStretch(1, 1)
    return grid
