"""Lyrics out of a Genius song page, read the way lyricsgenius reads them, with the standard library only.

The page holds the lyrics in every `div[data-lyrics-container="true"]`: `<br>` is a line break, a child marked
`data-exclude-from-selection` (the contributors header) is not part of the text, and `LyricsHeader` blocks are
dropped whole. With no containers, the lyrics come from the state the page embeds for its own script:
`window.__PRELOADED_STATE__ = JSON.parse('...')` -> songPage.lyricsData.body.html, where the newlines of the
HTML are only formatting and the breaks are again `<br>`. The old `div.lyrics` block is the last resort.
"""

import json
import re
from html.parser import HTMLParser
from typing import Any

VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}

_STATE = re.compile(r"window\.__PRELOADED_STATE__\s*=\s*JSON\.parse\('((?:[^'\\]|\\.)*)'\)", re.S)

_JS_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _js_string(literal: str) -> str:
    """The single-quoted JS string inside JSON.parse('...') as plain text."""

    def unescape(match: re.Match[str]) -> str:
        code = match.group(1)
        if code.startswith("u"):
            return chr(int(code[1:], 16))
        if code.startswith("x"):
            return chr(int(code[1:], 16))
        return _JS_ESCAPES.get(code, code)

    return re.sub(r"\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)", unescape, literal, flags=re.S)


class _Reader(HTMLParser):
    """Streams the text of the lyrics containers: `br` becomes a newline, excluded subtrees stay silent.

    `mode` picks what counts as a container: the modern attribute, the old `div.lyrics`, or the whole
    fragment (the embedded state), where everything is lyrics and nothing is excluded.
    """

    def __init__(self, mode: str):
        super().__init__(convert_charrefs=True)
        self.mode = mode
        self.out: list[str] = []
        self.stack: list[list[Any]] = []  # [tag, kind, has content]; kind: container | skip | None
        if mode == "fragment":
            self.stack.append(["#fragment", "container", False])

    def _innermost(self, kind: str) -> list[Any] | None:
        for index in range(len(self.stack) - 1, -1, -1):
            entry = self.stack[index]
            if entry[1] == kind:
                return entry
        return None

    def _touch(self) -> None:
        container = self._innermost("container")
        if container is not None:
            container[2] = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        inside = self._innermost("container") is not None
        skipping = self._innermost("skip") is not None
        if tag in VOID:
            if tag == "br" and inside and not skipping:
                self.out.append("\n")
                self._touch()
            return
        kind = None
        classes = (attributes.get("class") or "").split()
        if (self.mode != "fragment" and "LyricsHeader" in " ".join(classes)) or (
            self.mode == "modern"
            and attributes.get("data-exclude-from-selection") == "true"
            and self.stack
            and self.stack[-1][1] == "container"
        ):
            kind = "skip"
        elif (
            self.mode == "modern"
            and tag == "div"
            and attributes.get("data-lyrics-container") == "true"
        ) or (self.mode == "legacy" and tag == "div" and "lyrics" in classes):
            kind = "container"
        if (
            kind != "skip"
        ):  # a dropped header is not content: the library decomposes it before reading
            self._touch()  # the node about to open is content of the container around it, not of itself
        self.stack.append([tag, kind, False])

    def handle_data(self, data: str) -> None:
        if self._innermost("skip") is not None:
            return
        if self._innermost("container") is not None:
            self.out.append(data)
            self._touch()

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                entry = self.stack[index]
                if entry[1] == "container" and not entry[2]:
                    self.out.append("\n")  # an empty container still separates what follows
                del self.stack[index:]
                return


def _read(html: str, mode: str) -> str:
    reader = _Reader(mode)
    reader.feed(html)
    reader.close()
    return "".join(reader.out)


def _preloaded_html(page: str) -> str | None:
    match = _STATE.search(page)
    if not match:
        return None
    try:
        state = json.loads(_js_string(match.group(1)))
        html = state["songPage"]["lyricsData"]["body"]["html"]
    except ValueError, KeyError, TypeError:
        return None
    return html if isinstance(html, str) else None


def lyrics_from_html(page: str) -> str | None:
    """The lyrics of a song page as plain text in Genius's own shape, or None when the page has none."""
    for mode in ("modern", "legacy"):
        text = _read(page, mode)
        if text.strip():
            return text.strip("\n")
    html = _preloaded_html(page)
    if html:
        # The newlines of the embedded HTML are formatting; only <br> breaks a line.
        text = _read(html.replace("\n", ""), "fragment")
        if text.strip():
            return text.strip("\n")
    return None


def remove_section_headers(text: str) -> str:
    """Drops the [Verse], [Chorus] ... names and the gaps they left, as the library's option does."""
    return re.sub(r"\n{2,}", "\n", re.sub(r"\[.*?\]", "", text)).strip("\n")
