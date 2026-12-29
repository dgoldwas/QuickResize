"""File, Edit, and Help commands shared by the menu and keyboard. Help has the same items in every Warm Butter app."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QGridLayout, QMenu, QMenuBar

from . import APP_NAME, APP_VERSION, help_links, theme
from .glass import GlassDialog
from .help_content import FAQ
from .widgets import label

if TYPE_CHECKING:
    from .window import MainWindow


class AppMenu(QMenuBar):
    def __init__(self, window: MainWindow):
        super().__init__(window)
        self.main_window = window
        file = self.addMenu("&File")
        self.add_files = self._command(file, "Add &files…", window.choose_files, "Ctrl+O")
        self.add_folder = self._command(file, "Add f&older…", window.choose_folder, "Ctrl+Shift+O")
        file.addSeparator()
        self.output_folder = self._command(file, "Choose o&utput folder…", window.choose_destination)
        self.resize_batch = self._command(file, "&Resize files", window.start_or_cancel, "Ctrl+Return")
        file.addSeparator()
        self._command(file, "E&xit\tAlt+F4", window.close)

        edit = self.addMenu("&Edit")
        self.undo = self._command(edit, "&Undo removal", window.undo, "Ctrl+Z")
        edit.addSeparator()
        self.remove = self._command(edit, "&Remove selected\tDel", window.remove_selected)
        self.up = self._command(edit, "Move &up\tAlt+Up", lambda: window.move_selected(-1))
        self.down = self._command(edit, "Move &down\tAlt+Down", lambda: window.move_selected(1))
        self.pages = self._command(edit, "Choose &PDF pages…\tEnter", window.edit_selected_pdf)
        self.clear = self._command(edit, "&Clear list", window.clear_all)
        edit.addSeparator()
        self.preferences = self._command(edit, "&Preferences…", window.show_preferences, "Ctrl+,")

        help_menu = self.addMenu("&Help")
        self._command(help_menu, f"{APP_NAME} &Help", window.show_help, "F1")
        self._command(help_menu, "&Frequently asked questions", lambda: window.show_help(FAQ))
        self._command(help_menu, "&Keyboard shortcuts", self.show_shortcuts)
        help_menu.addSeparator()
        self._command(help_menu, "&Report a problem…", lambda: help_links.report_problem(window))
        self._command(help_menu, "&What's new", lambda: help_links.open_changelog(window))
        self._command(help_menu, f"{APP_NAME} on &GitHub", lambda: help_links.open_repository(window))
        self._command(help_menu, "Warm &Butter Design website", lambda: help_links.open_website(window))
        help_menu.addSeparator()
        self.update_action = help_menu.addAction("Check for Updates…")
        self._command(help_menu, "&About QuickResize", self.show_about)

    @staticmethod
    def _command(menu: QMenu, text: str, callback: Callable, shortcut: str = "") -> QAction:
        action = menu.addAction(text)
        action.triggered.connect(callback)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        return action

    def show_shortcuts(self) -> None:
        dialog = GlassDialog(self.main_window, "Keyboard shortcuts")
        layout = QGridLayout()
        dialog.body.addLayout(layout)
        layout.setVerticalSpacing(8)
        layout.setHorizontalSpacing(24)
        layout.setColumnStretch(0, 1)
        shortcuts = (
            ("Add files", "Ctrl+O"),
            ("Add folder", "Ctrl+Shift+O"),
            ("Select all queued files", "Ctrl+A"),
            ("Remove selected", "Delete"),
            ("Undo a removal", "Ctrl+Z"),
            ("Move selected", "Alt+Up / Alt+Down"),
            ("Choose pages for the selected PDF", "Enter"),
            ("Start or cancel resizing", "Ctrl+Enter"),
            ("Cancel resizing", "Esc"),
            ("Preferences", "Ctrl+,"),
            (f"{APP_NAME} Help", "F1"),
        )
        for row, (name, keys) in enumerate(shortcuts):
            layout.addWidget(label(name, "dialogBody"), row, 0)
            layout.addWidget(label(keys, "value"), row, 1, Qt.AlignmentFlag.AlignRight)
        dialog.add_button("OK", "primary")
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def show_about(self) -> None:
        dialog = GlassDialog(self.main_window, f"About {APP_NAME}")
        dialog.add_text(
            f"{APP_NAME} {APP_VERSION}\nWarm Butter Design\n\n"
            "Resizes and converts photos, camera RAW files, PDFs, and Photoshop documents, many at a time.\n\n"
            "Copyright © 2026 Warm Butter Design."
        )
        pages = (help_links.WARM_BUTTER, help_links.REPOSITORY)
        color = theme.colors.ACCENT_TEXT
        links = label("<br>".join(f'<a style="color:{color}; text-decoration:none" href="{url}">{url}</a>' for url in pages), "dialogBody")
        links.setTextFormat(Qt.TextFormat.RichText)
        links.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
        links.setAccessibleName("\n".join(pages))
        links.linkActivated.connect(lambda url: help_links.open_page(dialog, url))
        dialog.body.addWidget(links)
        dialog.add_button("OK", "primary")
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
