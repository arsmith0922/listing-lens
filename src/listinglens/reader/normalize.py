from __future__ import annotations

from collections import Counter
from html.parser import HTMLParser
from typing import Final, NamedTuple

# The text rules (D81), version 1: one parser for HTML and XML forms, html.parser with our own
# text builder, so no DTD entity is ever expanded. Entities are decoded; comments, declarations,
# processing instructions, CDATA sections, script and style are dropped; every run of whitespace,
# the no-break space among them, is one space; a block (p, div, br, li, tr, h1 to h6, table, and
# every element of an XML form) ends a line, a table cell ends with a tab, lines are trimmed and
# empty lines dropped. html.parser lowercases tag names. Offsets count characters of the text.
# Time and memory grow with the document's size, however many of its elements never close: an
# element holds its parent and not its path, and no tag or text looks through the open elements.
TEXT_RULES: Final = "1"
_BLOCKS: Final = frozenset(
    {"p", "div", "br", "li", "tr", "table", "h1", "h2", "h3", "h4", "h5", "h6"}
)
_CELLS: Final = frozenset({"td", "th"})
_DROPPED: Final = frozenset({"script", "style"})
_VOID: Final = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "wbr"}
)
LINE: Final = -1  # the owner of a line end
CELL: Final = -2  # the owner of a cell's tab
DOCUMENT: Final = 0  # the owner of text outside every element
Span = tuple[int, int]


class Element(NamedTuple):
    """One element: its tag, and the index of the element it is in, DOCUMENT when it is in none."""

    tag: str
    parent: int


NO_ELEMENT: Final = Element("", -1)  # what DOCUMENT is the index of: it has no tag and no parent


class Normalized(NamedTuple):
    """A document's text, and for each character the element it came from: an index into elements,
    DOCUMENT outside every element, or LINE or CELL for a line end or a cell's tab."""

    text: str
    owners: tuple[int, ...]
    elements: tuple[Element, ...]  # in the order they start; elements[0] is NO_ELEMENT


class _Builder(HTMLParser):
    def __init__(self, xml: bool) -> None:
        super().__init__(convert_charrefs=True)
        self._xml = xml
        self._open: list[int] = [DOCUMENT]  # the open elements' indexes, the innermost last
        self._held: Counter[str] = Counter()  # how many elements of each tag are open
        self.elements: list[Element] = [NO_ELEMENT]
        self.marks: list[tuple[str, int]] = []  # each character with its owner, in order

    def _element(self, tag: str) -> int:
        self.elements.append(Element(tag, self._open[-1]))
        return len(self.elements) - 1

    def _ends_line(self, tag: str) -> bool:
        return self._xml or tag in _BLOCKS

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        index = self._element(tag)
        if self._ends_line(tag):
            self.marks.append(("\n", LINE))
        if self._xml or tag not in _VOID:
            self._open.append(index)
            self._held[tag] += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._element(tag)
        if self._ends_line(tag):
            self.marks.append(("\n", LINE))

    def handle_endtag(self, tag: str) -> None:
        if self._held[tag]:
            closed = ""
            while closed != tag:  # closes what the tag left open
                closed = self.elements[self._open.pop()].tag
                self._held[closed] -= 1
        if tag in _CELLS:
            self.marks.append(("\t", CELL))
        if self._ends_line(tag):
            self.marks.append(("\n", LINE))

    def handle_data(self, data: str) -> None:
        if any(self._held[tag] for tag in _DROPPED):
            return
        owner = self._open[-1]
        self.marks.extend((char, owner) for char in data)


def _gap(run: list[tuple[str, int]]) -> tuple[str, int]:
    """A run of whitespace as one character: a tab if it holds a cell's end, else a space."""
    return ("\t", CELL) if any(owner == CELL for _, owner in run) else (" ", run[0][1])


def _line(marks: list[tuple[str, int]]) -> list[tuple[str, int]]:
    kept: list[tuple[str, int]] = []
    run: list[tuple[str, int]] = []
    for char, owner in marks:
        if owner == CELL or char.isspace():
            run.append((char, owner))
            continue
        if run and kept:
            kept.append(_gap(run))
        run = []
        kept.append((char, owner))
    return kept  # whitespace before the first character and after the last is dropped


def normalize(markup: str, *, xml: bool) -> Normalized:
    """The document's text under the text rules, version 1."""
    builder = _Builder(xml)
    builder.feed(markup)
    builder.close()
    lines: list[list[tuple[str, int]]] = [[]]
    for char, owner in builder.marks:
        if owner == LINE:
            lines.append([])
        else:
            lines[-1].append((char, owner))
    chars: list[tuple[str, int]] = []
    for line in filter(None, map(_line, lines)):
        chars += [("\n", LINE)] if chars else []
        chars += line
    return Normalized(
        "".join(char for char, _ in chars),
        tuple(owner for _, owner in chars),
        tuple(builder.elements),
    )


def strip(text: str, start: int, end: int) -> Span | None:
    """The span without whitespace at either end, or None when nothing else is in it."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return (start, end) if start < end else None


def element_path(normalized: Normalized, index: int) -> tuple[str, ...]:
    """The tags from the root to the element, its own last: () for DOCUMENT."""
    tags: list[str] = []
    while index != DOCUMENT:
        tag, index = normalized.elements[index]
        tags.append(tag)
    return tuple(reversed(tags))


def _is_at(normalized: Normalized, index: int, path: tuple[str, ...]) -> bool:
    """Whether the element's path is exactly this one, by no more parents than it has names."""
    for tag in reversed(path):
        if normalized.elements[index].tag != tag:
            return False
        index = normalized.elements[index].parent
    return index == DOCUMENT


def elements_at(normalized: Normalized, path: tuple[str, ...]) -> list[int]:
    """The index of every element at exactly this path, in order."""
    return [index for index in range(len(normalized.elements)) if _is_at(normalized, index, path)]


def element_span(normalized: Normalized, path: tuple[str, ...]) -> Span | None:
    """The text of the one element at exactly this path, or None unless there is exactly one and
    its text is one unbroken stretch of the text."""
    found = elements_at(normalized, path)
    if len(found) != 1:
        return None
    at = [i for i, owner in enumerate(normalized.owners) if owner == found[0]]
    if not at or at[-1] - at[0] + 1 != len(at):
        return None
    return strip(normalized.text, at[0], at[-1] + 1)


def runs(normalized: Normalized, start: int, end: int) -> list[Span]:
    """The stretches of the span that each come from one element, without whitespace at their
    ends; a stretch that is only whitespace is left out."""
    found: list[Span] = []
    at = start
    while at < end:
        stop = at
        while stop < end and normalized.owners[stop] == normalized.owners[at]:
            stop += 1
        stripped = strip(normalized.text, at, stop)
        if stripped is not None:
            found.append(stripped)
        at = stop
    return found
