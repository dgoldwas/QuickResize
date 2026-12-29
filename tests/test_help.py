"""The Help menu, the Help window, and the help document."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from PySide6.QtCore import QPoint, QRect, Qt, QUrl
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from qr import APP_VERSION, core, glass, help_content, help_links, settings, theme
from qr.help_window import HelpWindow
from qr.settings import Settings
from qr.window import FORMAT_NOTES, MainWindow
from test_ui import app, pump, settings_file, wait, window  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def opened(monkeypatch):
    urls = []
    monkeypatch.setattr(help_links.QDesktopServices, "openUrl", lambda url: urls.append(url) or True)
    return urls


@pytest.fixture
def messages(monkeypatch):
    """The title and text of each dialog that would have waited for a person."""
    seen = []

    def run(dialog):
        seen.append((dialog.windowTitle(), "\n".join(item.accessibleName() or item.text() for item in dialog.findChildren(QLabel))))
        return 0

    monkeypatch.setattr(glass.GlassDialog, "exec", run)
    return seen


def menu(win, index=-1):
    return win.menu.actions()[index].menu()


def item(win, text):
    return next(action for action in menu(win).actions() if action.text().replace("&", "") == text)


def titles(help_window):
    return [entry.text() for entry in help_window._items()]


def test_help_is_last_and_has_the_shared_items_in_order(window):  # noqa: F811
    assert window.menu.actions()[-1].text() == "&Help"
    assert [action.text().replace("&", "") for action in menu(window).actions()] == [
        "QuickResize Help", "Frequently asked questions", "Keyboard shortcuts", "",
        "Report a problem…", "What's new", "QuickResize on GitHub", "Warm Butter Design website", "",
        "Check for Updates…", "About QuickResize",
    ]
    everything = [action for top in window.menu.actions() for action in top.menu().actions()]
    assert [action.text() for action in everything if "update" in action.text().lower()] == ["Check for Updates…"]
    assert [action.text() for action in everything if action.shortcut() == QKeySequence("F1")] == ["QuickResize &Help"]
    assert item(window, "Keyboard shortcuts").shortcut().isEmpty()
    letters = [action.text()[action.text().index("&") + 1].lower() for action in menu(window).actions() if "&" in action.text()]
    assert len(letters) == len(set(letters))


def test_f1_opens_one_help_window_that_leaves_the_app_usable(window):  # noqa: F811
    window.activateWindow()
    wait(window.isActiveWindow, 5)
    QTest.keyClick(window, Qt.Key.Key_F1)
    first = window.help
    assert first.isVisible() and not first.isModal() and first.windowTitle() == "QuickResize Help"
    assert first._topic.title == "Getting started"
    item(window, "Frequently asked questions").trigger()
    assert window.help is first and first._topic.title == "Pictures and sizes"
    first.close()
    assert window.help is None


def test_closing_the_app_closes_help(app, tmp_path, settings_file):  # noqa: F811
    win = MainWindow(Settings(destination=str(tmp_path)))
    win.show()
    win.show_help()
    shown = win.help
    win.close()
    assert not shown.isVisible() and win.help is None
    win.deleteLater()


def test_the_shortcuts_window_stays(window, messages):  # noqa: F811
    item(window, "Keyboard shortcuts").trigger()
    ((title, text),) = messages
    assert title == "Keyboard shortcuts" and "QuickResize Help\nF1" in text


def test_the_web_items_open_their_pages(window, opened):  # noqa: F811
    for text in ("What's new", "QuickResize on GitHub", "Warm Butter Design website"):
        item(window, text).trigger()
    assert [url.toString() for url in opened] == [
        "https://github.com/dgoldwas/QuickResize/blob/main/CHANGELOG.md",
        "https://github.com/dgoldwas/QuickResize",
        "https://warmbutter.com",
    ]
    assert (ROOT / "CHANGELOG.md").is_file()


def test_a_report_has_the_versions_and_nothing_private(window, opened):  # noqa: F811
    item(window, "Report a problem…").trigger()
    address = urlsplit(bytes(opened[0].toEncoded()).decode())
    assert f"{address.scheme}://{address.netloc}{address.path}" == "https://github.com/dgoldwas/QuickResize/issues/new"
    query = parse_qs(address.query)
    assert list(query) == ["body"]
    body = query["body"][0]
    assert body.startswith("**What happened**") and "**How to make it happen**" in body
    assert re.search(rf"---\nQuickResize {re.escape(APP_VERSION)} · Windows \S.* \(\d+\.\d+\.\d+\) · (x86_64|arm64)$", body)
    assert Path.home().name.lower() not in body.lower()


@pytest.mark.parametrize("name", ["What's new", "Report a problem…"])
def test_a_browser_that_cannot_open_leaves_the_address(window, monkeypatch, messages, name):  # noqa: F811
    monkeypatch.setattr(help_links.QDesktopServices, "openUrl", lambda _url: False)
    item(window, name).trigger()
    ((title, text),) = messages
    assert title == "QuickResize couldn't open your web browser"
    if name == "What's new":
        assert help_links.CHANGELOG in text
    else:
        assert f"{help_links.NEW_ISSUE}\n" in text and "?body" not in text and help_links.versions() in text


def test_about_says_who_made_it_and_names_no_license(window, messages):  # noqa: F811
    item(window, "About QuickResize").trigger()
    ((title, text),) = messages
    assert title == "About QuickResize"
    for part in (f"QuickResize {APP_VERSION}", "Warm Butter Design", "Copyright © 2026", help_links.WARM_BUTTER, help_links.REPOSITORY):
        assert part in text
    assert "license" not in text.lower() and not list(ROOT.glob("LICENSE*"))


# ---------------------------------------------------------------- the window


@pytest.fixture
def help_window(window):  # noqa: F811
    window.show_help()
    yield window.help
    if window.help is not None:
        window.help.close()


def test_every_topic_draws_and_every_link_leads_somewhere(help_window, opened):
    assert len(help_window._topics) > 12
    for topic in help_window._topics:
        help_window._show_topic(topic)
        text = help_window.page.toPlainText()
        assert text.startswith(topic.title) and not re.search(r"\*\*|`|\]\(|^\||^#", text, re.MULTILINE), topic.title
        for target in re.findall(r"\]\(([^)]+)\)", topic.body):
            if target.startswith("#"):
                assert help_content.find(target, help_window._topics), target
            else:
                assert target.startswith("https://github.com/dgoldwas/QuickResize"), target
    help_window._open_link(QUrl("#updates"))
    assert help_window._topic.title == "Updates" and opened == []
    help_window._open_link(QUrl("https://github.com/dgoldwas/QuickResize/releases"))
    assert len(opened) == 1


def test_search_needs_every_word_marks_them_and_can_be_cleared(help_window):
    everything = titles(help_window)
    help_window.search.setFocus()
    QTest.keyClicks(help_window.search, "PASSWORD pdf")
    found = titles(help_window)
    assert "Supported files" in found and "Troubleshooting" in found and len(found) < len(everything)
    assert help_window._topic.title == found[0] and help_window.page.extraSelections()
    QTest.keyClick(help_window.search, Qt.Key.Key_Down)
    assert help_window._topic.title == found[1]
    help_window.search.setText("zebra")
    assert titles(help_window) == [] and help_window.no_match.isVisible() and not help_window.topic_list.isVisible()
    QTest.keyClick(help_window.search, Qt.Key.Key_Down)
    QTest.keyClick(help_window.search, Qt.Key.Key_Escape)
    assert help_window.isVisible() and titles(help_window) == everything and help_window.page.extraSelections() == []
    QTest.keyClick(help_window.search, Qt.Key.Key_Escape)
    assert not help_window.isVisible()


def test_a_topic_outside_the_search_clears_it(help_window):
    help_window.search.setText("exif zebra")
    assert help_window.show_topic("an-update-didnt-install") and help_window.search.text() == ""
    assert help_window._topic.title == "Troubleshooting" and help_window.page.verticalScrollBar().value() > 0


def test_the_search_hint_shows_while_focused_and_empty(help_window):
    field = help_window.search
    help_window.activateWindow()
    field.setFocus()
    wait(field.hasFocus, 5)

    def without_caret():
        image = field.grab().toImage()
        return image.copy(QRect(16, 0, image.width() - 16, image.height()))

    shown = without_caret()
    field.setPlaceholderText("")
    assert without_caret() != shown


def test_the_links_are_at_the_bottom_left(help_window, opened):
    assert list(help_window.links) == ["Report a problem…", "What's new", "QuickResize on GitHub", "Warm Butter Design"]
    for link in help_window.links.values():
        assert link.mapTo(help_window, QPoint()).y() > help_window.topic_list.geometry().bottom() and link.mapTo(help_window, QPoint()).x() < 60
        link.click()
    assert len(opened) == 4


def test_colors_follow_the_theme_while_open(window, help_window):  # noqa: F811
    for mode in ("Light", "Dark"):
        window._show_appearance(mode, "Sky")
        pump()
        help_window.show_topic("installing-quickresize")
        assert theme.colors.ACCENT_TEXT.lower() in help_window.page.toHtml().lower()
        assert theme.colors.TEXT.lower() in help_window.page.toHtml().lower()


def test_help_comes_back_where_it_was(window):  # noqa: F811
    window.show_help()
    window.help.setGeometry(40, 60, 720, 440)
    pump()
    window.help.close()
    window.show_help()
    assert window.help.geometry() == QRect(40, 60, 720, 440)
    window.help.showMaximized()
    pump()
    window.help.close()
    window.show_help()
    assert window.help.isMaximized()
    window.help.showNormal()
    window.help.close()
    settings.finish_saving()
    settings.save_placement("help", settings.Placement(QRect(9000, 9000, 5000, 5000), screen="gone"))
    window.show_help()
    screen = window.screen().availableGeometry()
    assert screen.contains(window.help.geometry())


def test_a_copy_without_the_document_says_so(window, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(help_content, "help_file", lambda: tmp_path / "missing.md")
    help_content.topics.cache_clear()
    try:
        window.show_help(help_content.FAQ)
        assert "Help is missing" in window.help.page.toPlainText()
        window.help.close()
    finally:
        help_content.topics.cache_clear()


# ---------------------------------------------------------------- the document


def test_the_document_agrees_with_the_app(window):  # noqa: F811
    text = help_content.help_file().read_text(encoding="utf-8")
    plain = {action.text().replace("&", "").split("\t")[0] for top in window.menu.actions() for action in top.menu().actions()}
    for name in re.findall(r"\*\*(?:File|Edit|Help) → ([^*]+)\*\*", text):
        assert name in plain, name
    shortcuts = {action.shortcut().toString() for top in window.menu.actions() for action in top.menu().actions()} - {""}
    keys = next(topic.body for topic in help_content.topics() if topic.title == "Keyboard shortcuts")
    for shortcut in shortcuts:
        assert f"| {shortcut.replace('Return', 'Enter')} |" in keys, shortcut
    for preset in settings.DEFAULT_PRESETS:
        assert f"{preset.name} ({preset.width})" in text
    for name in FORMAT_NOTES:
        assert f"| {name} |" in text
    for name in set(core.TYPE_LABELS.values()):
        assert name in text
    defaults = Settings()
    assert f"{defaults.width} × {defaults.height}" in text and f"starts at {defaults.quality}" in text
    assert f"1 to {core.MAX_DIMENSION}" in text and f"up to {settings.MAX_PRESETS} sizes" in text
    assert "docs\", \"HELP.md" in (ROOT / "packaging" / "QuickResize.spec").read_text(encoding="utf-8")


def test_only_the_first_picture_of_an_animated_file_is_used(tmp_path):
    from PIL import Image

    frames = [Image.new("RGB", (20, 20), color) for color in ("red", "blue")]
    for name in ("a.gif", "a.tiff"):
        frames[0].save(tmp_path / name, save_all=True, append_images=frames[1:])
        assert core.load_resized(tmp_path / name, None, (10, 10)).convert("RGB").getpixel((5, 5)) == (255, 0, 0)
