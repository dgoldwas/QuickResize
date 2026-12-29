"""The window that reports about updates, the same in every Warm Butter app.

It copies the "Update available" window of WBTunes: a normal title bar, a large heading,
the text, and buttons at the bottom right. One open window goes from state to state.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent
from PySide6.QtWidgets import QDialog, QHBoxLayout, QProgressBar, QPushButton, QVBoxLayout, QWidget

from .widgets import button, label

MARGIN = 24
TEXT_WIDTH = 456


@dataclass(frozen=True)
class Choice:
    """A button. It closes the window first, unless `keep_open`."""

    text: str
    action: Callable[[], object] | None = None
    primary: bool = False
    keep_open: bool = False
    enabled: bool = True
    focus: bool = False  # Instead of the last one.
    tooltip: str = ""


class UpdateWindow(QDialog):
    def __init__(self, parent: QWidget | None):
        super().__init__(parent)
        self.setObjectName("UpdateWindow")
        self.setModal(True)
        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        layout.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
        layout.setSpacing(0)
        self.heading = label(role="updateHeading", wrap=True)
        self.body = label(role="updateBody", wrap=True)
        for text in (self.heading, self.body):
            text.setTextFormat(Qt.TextFormat.PlainText)
            text.setFixedWidth(TEXT_WIDTH)
        layout.addWidget(self.heading)
        layout.addSpacing(12)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Progress")
        self._progress_row = QWidget()
        row = QVBoxLayout(self._progress_row)
        row.setContentsMargins(0, 6, 0, 8)
        row.addWidget(self.progress)
        layout.addWidget(self._progress_row)
        layout.addWidget(self.body)
        layout.addSpacing(20)
        self._footer = QHBoxLayout()
        self._footer.setSpacing(8)
        self._footer.addStretch(1)
        layout.addLayout(self._footer)
        self.buttons: dict[str, QPushButton] = {}

    def show_state(self, title: str, heading: str, text: str, choices: tuple[Choice, ...], progress: float | None = None) -> None:
        """Replace what the window says. The last button that can be used gets the focus, unless a choice asks for it.

        `progress` shows a bar, from 0 to 1, or below 0 while the end is unknown.
        """
        self.setWindowTitle(title)
        self.heading.setText(heading)
        for old in self.buttons.values():
            old.hide()
            self._footer.removeWidget(old)
            old.deleteLater()  # It may be the button being clicked.
        self.buttons = {}
        for choice in choices:
            widget = button(choice.text, "primary" if choice.primary else None, tooltip=choice.tooltip)
            widget.setAccessibleName(choice.text)
            widget.setAutoDefault(True)  # Enter presses the focused button.
            widget.setEnabled(choice.enabled)
            widget.clicked.connect(lambda _checked=False, choice=choice: self._choose(choice))
            self._footer.addWidget(widget)
            widget.show()  # Only a shown button can take the focus.
            self.buttons[choice.text] = widget
        self.set_text(text, progress)
        chosen = next((choice for choice in choices if choice.focus), [choice for choice in choices if choice.enabled][-1])
        self.buttons[chosen.text].setDefault(True)  # What Enter presses.
        self.buttons[chosen.text].setFocus()
        QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, f"{heading}. {text}"))

    def set_text(self, text: str, progress: float | None = None) -> None:
        self.body.setText(text)
        self.body.setVisible(bool(text))
        self._progress_row.setVisible(progress is not None)
        if progress is not None:
            self.progress.setRange(0, 0 if progress < 0 else 1000)
            self.progress.setValue(round(progress * 1000))
        self.setAccessibleDescription(f"{self.heading.text()}. {text}")
        for widget in (self.heading, self.body):  # A layout only guesses the height of wrapped text.
            widget.ensurePolished()
            widget.setMinimumHeight(0)  # The answer is never less than this.
            widget.setFixedHeight(widget.heightForWidth(TEXT_WIDTH))
        if self.isVisible():
            center = self.frameGeometry().center()
            self.layout().activate()
            self._center_on(center)

    def _choose(self, choice: Choice) -> None:
        if not choice.keep_open:
            self.accept()
        if choice.action is not None:
            choice.action()

    def bring_forward(self) -> None:
        self.raise_()
        self.activateWindow()

    def showEvent(self, event: object) -> None:
        super().showEvent(event)
        if self.parentWidget() is not None and not event.spontaneous():
            self._center_on(self.parentWidget().window().frameGeometry().center())

    def _center_on(self, point: object) -> None:
        place = self.frameGeometry()
        place.moveCenter(point)
        work = self.screen().availableGeometry()
        self.move(
            max(work.left(), min(place.left(), work.right() + 1 - place.width())),
            max(work.top(), min(place.top(), work.bottom() + 1 - place.height())),
        )
