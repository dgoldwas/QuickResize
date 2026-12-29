"""The help document as topics, and its Markdown as HTML that Qt can show.

docs/HELP.md is built into the app, so Help works offline and says the same as GitHub.
In it, `#` starts a group of topics and `##` starts a topic. Everything above the first
topic introduces the page on GitHub and is left out here.
"""

from __future__ import annotations

import html
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import theme

FAQ = "faq"  # The first topic of the Questions group.
_QUESTIONS = "Questions"
_HEADING = re.compile(r"(#{1,6})\s+(.*)")
_ITEM = re.compile(r"(-|\d+\.)\s+(.*)")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_INLINE = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|" + _LINK.pattern)


@dataclass(frozen=True)
class Topic:
    group: str
    title: str
    body: str

    @property
    def anchors(self) -> list[str]:
        """The names GitHub gives the topic's own heading and the headings inside it."""
        inside = [match[2] for line in self.body.splitlines() if (match := _HEADING.fullmatch(line))]
        return [slug(text) for text in (self.title, *inside)]

    @property
    def search_text(self) -> str:
        text = _LINK.sub(r"\1", f"{self.title}\n{self.body}")
        return re.sub(r"\*\*|`|\||^#+ ", "", text, flags=re.MULTILINE).casefold()


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def help_file() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    return (Path(base) if base else Path(__file__).resolve().parent.parent) / "docs" / "HELP.md"


def parse(markdown: str) -> list[Topic]:
    topics: list[Topic] = []
    group, title, body = "", "", []

    def finish() -> None:
        if title:
            topics.append(Topic(group, title, "\n".join(body).strip()))

    for line in markdown.splitlines():
        match = _HEADING.fullmatch(line)
        if match and len(match[1]) <= 2:
            finish()
            body = []
            if len(match[1]) == 1:
                group, title = match[2], ""
            else:
                title = match[2]
        else:
            body.append(line)
    finish()
    return topics


@lru_cache(maxsize=1)
def topics() -> tuple[Topic, ...]:
    try:
        return tuple(parse(help_file().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return ()


def find(anchor: str, among: tuple[Topic, ...]) -> Topic | None:
    anchor = anchor.lstrip("#").lower()
    if anchor == FAQ:
        return next((topic for topic in among if topic.group == _QUESTIONS), None)
    return next((topic for topic in among if anchor in topic.anchors), None)


# ---------------------------------------------------------------- drawing


def _inline(text: str) -> str:
    result, end = [], 0
    for match in _INLINE.finditer(text):
        result.append(html.escape(text[end:match.start()]))
        end = match.end()
        code, bold, link, target = match.groups()
        if code:
            result.append(f"<code>&nbsp;{html.escape(code)}&nbsp;</code>")
        elif bold:
            result.append(f"<b>{_inline(bold)}</b>")
        else:
            result.append(f'<a href="{html.escape(target)}">{_inline(link)}</a>')
    return "".join(result) + html.escape(text[end:])


def _table(rows: list[str]) -> str:
    cells = [[cell.strip() for cell in row.strip().strip("|").split("|")] for row in rows]
    head = "".join(f'<th align="left">{_inline(cell)}</th>' for cell in cells[0])
    body = "".join("<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>" for row in cells[2:])
    return f'<table width="100%" cellspacing="0" cellpadding="7"><tr>{head}</tr>{body}</table>'


def to_html(topic: Topic) -> str:
    """Headings, paragraphs, flat lists, tables, bold, code, and links: what HELP.md uses."""
    parts = [f"<h1>{_inline(topic.title)}</h1>"]
    for block in re.split(r"\n\s*\n", topic.body):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        heading, item = _HEADING.fullmatch(lines[0]), _ITEM.fullmatch(lines[0])
        if heading:
            parts.append(f'<h3><a name="{slug(heading[2])}"></a>{_inline(heading[2])}</h3>')
        elif item:
            kind = "ul" if item[1] == "-" else "ol"
            parts.append(f"<{kind}>" + "".join(f"<li>{_inline(_ITEM.fullmatch(line)[2])}</li>" for line in lines) + f"</{kind}>")
        elif lines[0].startswith("|"):
            parts.append(_table(lines))
        else:
            parts.append(f"<p>{_inline(' '.join(lines))}</p>")
    return "".join(parts)


def style() -> str:
    colors = theme.colors
    return f"""
        body, p, li, td, th {{ color: {colors.TEXT_BODY}; font-size: 14px; }}
        p, li {{ line-height: 112%; }}
        p {{ margin: 0 0 11px 0; }}
        li {{ margin: 0 0 6px 0; }}
        ul, ol {{ margin: 0 0 11px 0; -qt-list-indent: 1; }}
        h1 {{ color: {colors.TEXT}; font-size: 24px; font-weight: 600; margin: 0 0 14px 0; }}
        h3 {{ color: {colors.TEXT}; font-size: 16px; font-weight: 600; margin: 18px 0 6px 0; }}
        b {{ color: {colors.TEXT}; font-weight: 600; }}
        a {{ color: {colors.ACCENT_TEXT}; text-decoration: none; }}
        code {{ color: {colors.TEXT}; background-color: {colors.SURFACE_HOVER}; font-family: Consolas; font-size: 13px; }}
        table {{ border-collapse: collapse; border-style: solid; border-width: 1px; border-color: {colors.BORDER}; margin: 10px 0 14px 0; }}
        th {{ color: {colors.MUTED}; font-weight: 600; }}
        td, th {{ border-style: solid; border-width: 1px; border-color: {colors.BORDER}; }}
    """
