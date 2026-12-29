"""The Help window: topics and search on the left, the page on the right, as in WBTunes."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, APP_VERSION, help_links, theme
from .help_content import Topic, find, style, to_html, topics
from .widgets import button, label

SIDE_WIDTH = 270
TOPIC_ROLE = Qt.ItemDataRole.UserRole
MISSING = Topic("", "Help is missing", f"This copy of {APP_NAME} was built without its help. Read it on [GitHub]({help_links.REPOSITORY}/blob/main/docs/HELP.md).")


def _panel(name: str) -> tuple[QFrame, QVBoxLayout]:
    panel = QFrame()
    panel.setObjectName(name)
    layout = QVBoxLayout(panel)
    layout.setSpacing(0)
    return panel, layout


class HelpWindow(QDialog):
    """Stays open beside the main window. Links between topics stay in it; others open the browser."""

    def __init__(self, parent: QWidget):
        kind = Qt.WindowType
        super().__init__(parent, kind.Window | kind.WindowTitleHint | kind.WindowSystemMenuHint | kind.WindowMinMaxButtonsHint | kind.WindowCloseButtonHint)
        self.setObjectName("HelpWindow")
        self.setWindowTitle(f"{APP_NAME} Help")
        self.setMinimumSize(700, 420)
        self.resize(1040, 740)
        self._topics = topics()
        self._topic = MISSING
        self._marks: list[str] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        layout.addWidget(self._build_side())
        page, page_layout = _panel("HelpPage")
        page_layout.setContentsMargins(2, 2, 2, 2)
        self.page = QTextBrowser()
        self.page.setObjectName("HelpText")
        self.page.setAccessibleName("Help page")
        self.page.setOpenLinks(False)
        self.page.anchorClicked.connect(self._open_link)
        self.page.document().setDocumentMargin(24)
        page_layout.addWidget(self.page)
        layout.addWidget(page, 1)

        self._fill([])
        if not self._topics:
            self._show_topic(MISSING)
        self.search.setFocus()

    def _build_side(self) -> QWidget:
        side, layout = _panel("HelpSide")
        side.setFixedWidth(SIDE_WIDTH)
        layout.setContentsMargins(10, 12, 10, 10)
        heading = QHBoxLayout()
        heading.setContentsMargins(4, 0, 0, 0)
        heading.setSpacing(8)
        heading.addWidget(label(f"{APP_NAME} Help", "title"))
        heading.addWidget(label(APP_VERSION, "caption"), 1, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(heading)
        layout.addSpacing(12)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search help")  # Qt shows this until something is typed, focused or not.
        self.search.setAccessibleName("Search help")
        self.search.textChanged.connect(self._search)
        self.search.installEventFilter(self)
        layout.addWidget(self.search)
        layout.addSpacing(6)

        self.topic_list = QListWidget()
        self.topic_list.setObjectName("HelpTopics")
        self.topic_list.setAccessibleName("Help topics")
        self.topic_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.topic_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.topic_list.setMouseTracking(True)
        self.topic_list.currentItemChanged.connect(self._item_chosen)
        layout.addWidget(self.topic_list, 1)
        self.no_match: QLabel = label("No topic mentions that.", "hint")
        self.no_match.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.no_match.setContentsMargins(0, 18, 0, 0)
        self.no_match.hide()
        layout.addWidget(self.no_match, 1)
        layout.addSpacing(8)

        self.links = {}
        for text, act, tip in (
            ("Report a problem…", help_links.report_problem, f"Open a new issue on GitHub, with your {APP_NAME} and Windows versions filled in"),
            ("What's new", help_links.open_changelog, "The changes in each version, on GitHub"),
            (f"{APP_NAME} on GitHub", help_links.open_repository, help_links.REPOSITORY),
            ("Warm Butter Design", help_links.open_website, help_links.WARM_BUTTER),
        ):
            link = button(text, "link", tooltip=tip)
            link.setAccessibleName(text)
            link.clicked.connect(lambda _checked=False, act=act: act(self))
            self.links[text] = link
            layout.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)
        return side

    # ---------------------------------------------------------------- topics

    def _fill(self, words: list[str]) -> None:
        """List the topics that have every word, and show the first unless the open one is among them."""
        matching = [topic for topic in self._topics if all(word in topic.search_text for word in words)]
        self.topic_list.blockSignals(True)
        self.topic_list.clear()
        group = None
        for topic in matching:
            if topic.group != group:
                group = topic.group
                header = QListWidgetItem(group)
                header.setFlags(Qt.ItemFlag.NoItemFlags)
                header.setFont(theme.ui_font(8.5, theme.QFont.Weight.DemiBold))
                header.setSizeHint(QSize(0, 32))
                header.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
                self.topic_list.addItem(header)
            item = QListWidgetItem(topic.title)
            item.setData(TOPIC_ROLE, topic)
            item.setSizeHint(QSize(0, 30))
            item.setToolTip(topic.title)
            self.topic_list.addItem(item)
        self.topic_list.blockSignals(False)
        self.topic_list.setVisible(bool(matching) or not self._topics)
        self.no_match.setVisible(not matching and bool(self._topics))
        if matching:
            self._select(self._topic if self._topic in matching else matching[0])

    def _items(self) -> list[QListWidgetItem]:
        rows = (self.topic_list.item(row) for row in range(self.topic_list.count()))
        return [item for item in rows if item.data(TOPIC_ROLE) is not None]

    def _select(self, topic: Topic) -> None:
        item = next(item for item in self._items() if item.data(TOPIC_ROLE) == topic)
        self.topic_list.blockSignals(True)
        self.topic_list.setCurrentItem(item)
        self.topic_list.blockSignals(False)
        self.topic_list.scrollToItem(self.topic_list.item(0) if item is self._items()[0] else item)
        self._show_topic(topic)

    def _item_chosen(self, item: QListWidgetItem | None) -> None:
        if item is not None and item.data(TOPIC_ROLE) is not None:
            self._show_topic(item.data(TOPIC_ROLE))

    def show_topic(self, anchor: str) -> bool:
        """Show the topic, or the part of one, that `anchor` names."""
        topic = find(anchor, self._topics)
        if topic is None:
            return False
        if all(item.data(TOPIC_ROLE) != topic for item in self._items()):
            self.search.clear()
        self._select(topic)
        if topic.anchors[0] != anchor.lstrip("#"):
            self.page.scrollToAnchor(anchor.lstrip("#"))
        return True

    # ---------------------------------------------------------------- page

    def _show_topic(self, topic: Topic) -> None:
        self._topic = topic
        self.page.document().setDefaultStyleSheet(style())
        self.page.setHtml(to_html(topic))
        self._mark()

    def _mark(self) -> None:
        """Color what was searched for, and scroll to the first place that has it."""
        found = []
        tint = theme.with_alpha(theme.colors.ACCENT, 80)
        for text in self._marks:
            cursor = self.page.document().find(text)
            while not cursor.isNull():
                selection = QTextEdit.ExtraSelection()
                selection.cursor = cursor
                selection.format.setBackground(tint)
                selection.format.setForeground(QColor(theme.colors.TEXT))
                found.append(selection)
                cursor = self.page.document().find(text, cursor)
        self.page.setExtraSelections(found)
        if found:
            first = min(found, key=lambda item: item.cursor.selectionStart()).cursor
            place = QTextCursor(self.page.document())
            place.setPosition(first.selectionStart())
            below = self.page.cursorRect(place).bottom() - self.page.viewport().height()
            if below > 0:
                self.page.verticalScrollBar().setValue(below + self.page.viewport().height() // 2)

    def _open_link(self, url: QUrl) -> None:
        target = url.toString()
        if target.startswith("#"):
            self.show_topic(target)
        else:
            help_links.open_page(self, target)

    # ---------------------------------------------------------------- search

    def _search(self, text: str) -> None:
        words = [word for word in text.split() if len(word) > 1]
        # What was typed as a whole, and its longer words: marking "in" would color half the page.
        self._marks = list(dict.fromkeys(word for word in (" ".join(words), *words) if len(word) > 2))
        self._fill([word.casefold() for word in words])

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.search and event.type() == QEvent.Type.KeyPress:
            key = QKeyEvent.key(event)
            if key == Qt.Key.Key_Escape and self.search.text():
                self.search.clear()
                return True
            if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                items = self._items()
                if items:
                    current = items.index(self.topic_list.currentItem())
                    self._select(items[max(0, min(current + (1 if key == Qt.Key.Key_Down else -1), len(items) - 1))].data(TOPIC_ROLE))
                return True
        return super().eventFilter(watched, event)

    # ---------------------------------------------------------------- window

    def bring_forward(self) -> None:
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange and hasattr(self, "page"):  # The theme or accent changed.
            place = self.page.verticalScrollBar().value()
            self._show_topic(self._topic)
            self.page.verticalScrollBar().setValue(place)
