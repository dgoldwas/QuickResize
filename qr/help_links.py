"""The web pages the Help menu, the Help window, and About open."""

from __future__ import annotations

from urllib.parse import quote

from PySide6.QtCore import QSysInfo, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QWidget

from . import APP_NAME, APP_VERSION, updates
from .glass import ask

REPOSITORY = f"https://github.com/{updates.REPOSITORY}"
CHANGELOG = f"{REPOSITORY}/blob/main/CHANGELOG.md"
NEW_ISSUE = f"{REPOSITORY}/issues/new"
WARM_BUTTER = "https://warmbutter.com"


def open_page(parent: QWidget, url: str, shown: str = "", note: str = "") -> None:
    """Open a page in the browser. If that fails, show its address, or the shorter `shown`."""
    if not QDesktopServices.openUrl(QUrl(url)):
        text = f"You can open this address yourself:\n\n{shown or url}" + (f"\n\n{note}" if note else "")
        ask(parent, f"{APP_NAME} couldn't open your web browser", text, selectable=True)


def versions() -> str:
    """What a problem report needs to know about this computer, and nothing more."""
    return f"{APP_NAME} {APP_VERSION} · {QSysInfo.prettyProductName()} ({QSysInfo.kernelVersion()}) · {QSysInfo.currentCpuArchitecture()}"


def report_problem(parent: QWidget) -> None:
    """Open a new GitHub issue with the versions filled in. The person reads and submits it."""
    body = (
        "**What happened**\n\n\n**What you expected to happen**\n\n\n"
        f"**How to make it happen**\n\n1. \n\n---\n{versions()}"
    )
    open_page(parent, f"{NEW_ISSUE}?body={quote(body, safe='')}", NEW_ISSUE, f"Please include this in your report: {versions()}")


def open_changelog(parent: QWidget) -> None:
    open_page(parent, CHANGELOG)


def open_repository(parent: QWidget) -> None:
    open_page(parent, REPOSITORY)


def open_website(parent: QWidget) -> None:
    open_page(parent, WARM_BUTTER)
