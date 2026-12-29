"""The Preferences window. Choices preview at once, and are kept only with OK."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QEventLoop, Qt, Signal
from PySide6.QtWidgets import QApplication, QButtonGroup, QDialog, QFileDialog, QHBoxLayout, QVBoxLayout, QWidget

from . import theme
from .glass import SideTabs, Swatch, field_grid
from .settings import Settings, export_settings, import_settings, save_later
from .widgets import Segmented, button, label, repolish

IMPORT_NOTE = "Adds only the saved sizes you don’t have. Nothing changes until you choose OK."


class PreferencesDialog(QDialog):
    """Edits a copy of the settings. The window applies `settings` when it is accepted."""

    previewed = Signal(str, str)

    def __init__(self, settings: Settings, parent: QWidget):
        super().__init__(parent)
        self._original = replace(settings, presets=list(settings.presets))
        self.settings = replace(settings, presets=list(settings.presets))
        self.imported = False
        self.setObjectName("Preferences")
        self.setWindowTitle("Preferences")
        self.setMinimumSize(720, 440)
        self.resize(760, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(0)
        layout.addWidget(label("Preferences", "title"))
        layout.addSpacing(14)
        self.tabs = SideTabs()
        layout.addWidget(self.tabs, 1)
        self._fill_appearance(self.tabs.add_page("Appearance", "palette"))
        self._fill_backup(self.tabs.add_page("Back up", "archive"))

        layout.addSpacing(16)
        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.cancel_button = button("Cancel")
        self.cancel_button.clicked.connect(self.reject)
        self.ok_button = button("OK", "primary")
        self.ok_button.clicked.connect(self.accept)
        for widget in (self.cancel_button, self.ok_button):
            widget.setMinimumWidth(84)
            footer.addWidget(widget)
        layout.addLayout(footer)
        for widget in (self.cancel_button, self.export_button, self.import_button):
            widget.setAutoDefault(True)  # Enter presses one of these when it has focus. Otherwise it is OK.
        self.ok_button.setDefault(True)
        self.tabs.tabs[0].setFocus()

    # ---------------------------------------------------------------- pages

    def _fill_appearance(self, page: QVBoxLayout) -> None:
        grid = field_grid()
        self.mode = Segmented(
            [(name, name) for name in theme.MODES],
            icons={"System": "monitor", "Light": "sun", "Dark": "moon"},
        )
        self.mode.setFixedWidth(280)
        self.mode.setAccessibleName("Theme")
        for name in theme.MODES:
            self.mode.segment(name).setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        theme_name = label("Theme", "field")
        theme_name.setFixedHeight(32)
        grid.addWidget(theme_name, 0, 0, Qt.AlignmentFlag.AlignTop)
        theme_column = QVBoxLayout()
        theme_column.setSpacing(6)
        theme_column.addWidget(self.mode, 0, Qt.AlignmentFlag.AlignLeft)
        theme_column.addWidget(label("System follows Windows’ app mode.", "hint", wrap=True))
        grid.addLayout(theme_column, 0, 1)

        swatches = QHBoxLayout()
        swatches.setSpacing(8)
        group = QButtonGroup(self)
        group.setExclusive(True)
        self.accents: dict[str, Swatch] = {}
        for name, tint in theme.ACCENTS.items():
            swatch = Swatch(name, tint)
            group.addButton(swatch)
            self.accents[name] = swatch
            swatches.addWidget(swatch)
        self.accent_name = label("", "dialogBody")
        swatches.addSpacing(2)
        swatches.addWidget(self.accent_name)
        swatches.addStretch(1)
        grid.addWidget(label("Accent", "field"), 1, 0)
        grid.addLayout(swatches, 1, 1)
        page.addLayout(grid)

        self._show_look()
        self.mode.changed.connect(self._look_chosen)
        group.buttonClicked.connect(self._look_chosen)

    def _fill_backup(self, page: QVBoxLayout) -> None:
        page.setContentsMargins(0, 6, 0, 0)  # Lines the first heading up with the first tab.

        def section(title: str, text: str, action: str, icon_name: str) -> tuple:
            page.addWidget(label(title, "heading"))
            page.addWidget(label(text, "hint", wrap=True))
            row = QHBoxLayout()
            widget = button(action, icon_name=icon_name)
            widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            row.addWidget(widget)
            row.addStretch(1)
            page.addLayout(row)
            note = label("", "hint", wrap=True)
            note.hide()
            page.addWidget(note)
            return widget, note

        self.export_button, self.export_note = section(
            "Export",
            "Writes your format, quality, destination, theme, and saved sizes to a file right away, whether or not you choose OK.",
            "Export…",
            "download",
        )
        self.export_button.clicked.connect(self.export_file)
        page.addSpacing(14)
        self.import_button, self.import_note = section("Import", IMPORT_NOTE, "Import…", "upload")
        self.import_button.clicked.connect(self.import_file)

    # ---------------------------------------------------------------- look

    def accent(self) -> str:
        return next(name for name, swatch in self.accents.items() if swatch.isChecked())

    def _look_chosen(self, *_args: object) -> None:
        self.settings.theme_mode, self.settings.accent = self.mode.value(), self.accent()
        self.accent_name.setText(self.settings.accent)
        self.previewed.emit(self.settings.theme_mode, self.settings.accent)

    def _show_look(self) -> None:
        self.mode.set_value(self.settings.theme_mode)
        self.accents[self.settings.accent].setChecked(True)
        self.accent_name.setText(self.settings.accent)

    def has_changes(self) -> bool:
        return self.settings != self._original

    # ---------------------------------------------------------------- export and import

    @staticmethod
    def _note(note: QWidget, text: str, tone: str | None = None) -> None:
        note.setText(text)
        note.setProperty("tone", tone)
        repolish(note)
        note.show()

    def export_file(self) -> None:
        start = str(Path.home() / "Documents" / "QuickResize preferences.json")
        name, _ = QFileDialog.getSaveFileName(self, "Export preferences", start, "Preferences (*.json)")
        if not name:
            return
        try:
            saving = save_later(export_settings, self.settings, Path(name))
            while not saving.done():  # Another program may hold the file being replaced for a moment.
                QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents, 20)
            saving.result()
        except OSError as exc:
            self._note(self.export_note, f"Could not export: {exc.strerror or exc}", "error")
            return
        count = len(self.settings.presets)
        self._note(self.export_note, f"Exported preferences and {count} saved size{'s' if count != 1 else ''} to {Path(name).name}.")

    def import_file(self) -> None:
        start = str(Path.home() / "Documents")
        name, _ = QFileDialog.getOpenFileName(self, "Import preferences", start, "Preferences (*.json);;All files (*)")
        if not name:
            return
        try:
            result = import_settings(Path(name), self.settings)
        except (OSError, ValueError) as exc:
            reason = exc.strerror if isinstance(exc, OSError) and exc.strerror else exc
            self._note(self.import_note, f"Could not import {Path(name).name}: {reason}", "error")
            return
        self.settings = result.settings
        self.imported = True
        self._show_look()
        self.previewed.emit(self.settings.theme_mode, self.settings.accent)
        parts = []
        if result.added_sizes:
            parts.append(f"adds {result.added_sizes} saved size{'s' if result.added_sizes != 1 else ''}")
        if result.existing_sizes:
            parts.append(f"{result.existing_sizes} {'was' if result.existing_sizes == 1 else 'were'} already saved")
        text = f"Read {Path(name).name}" + (f": {', '.join(parts)}." if parts else ".")
        if result.missing_destination:
            text += f" Your save folder stays the same, because {result.missing_destination} doesn't exist on this PC."
        self._note(self.import_note, text + " Choose OK to keep these preferences.", "warn" if result.missing_destination else None)
