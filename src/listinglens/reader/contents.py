from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from html.parser import HTMLParser
from typing import Final, NamedTuple

from listinglens.domain.statement import SectionsUnread
from listinglens.reader import section_words as w
from listinglens.reader.quotes import passage_text

# A prospectus's contents (D97), found by their own links and never guessed from a heading. A link
# here is one to a place in the same document. The contents are the first run of links whose
# targets rise and that all stand before the first of those targets, with at least MIN_ENTRIES
# entries and the required title exactly once. Links in a row to one target are one entry. Then
# nothing may be left out: every link between the first entry and the first target must be in the
# run, but for the links back to the contents and for a page number that points to the place of an
# entry (D98), which the contents hold already. Pure and total: a document without such a run, or
# whose run leaves a link out, gives its reason and no entries. Every place is counted in the
# document's raw bytes, at the "<" of its tag. Links and places are read in one pass, by the parser
# the text rules use, so a page of nothing but links is read in time that grows with its size.
MIN_ENTRIES: Final = 10  # the fewest seen in a prospectus is 24
Attributes = list[tuple[str, str | None]]


class Link(NamedTuple):
    """One link: where it starts, its target's place, and its text with single spaces. The place is
    None when the target is missing, held twice or not after the link."""

    start: int
    place: int | None
    title: str


class Entry(NamedTuple):
    """One entry of the contents: where its first link starts, its target's place, the text of its
    first link that holds a letter, or nothing, and how many links in a row it has."""

    start: int
    place: int
    title: str
    links: int


class Contents(NamedTuple):
    """The entries in order, or none and the reason."""

    entries: tuple[Entry, ...]
    why: SectionsUnread | None


class _Markup(HTMLParser):
    """Every link to a place in the document, with its start, its end and the name it links to, and
    the place of every name, or None for a name held twice. All in characters of the markup."""

    def __init__(self, markup: str) -> None:
        super().__init__(convert_charrefs=True)
        self._lines = [0, *(end.end() for end in re.finditer("\n", markup))]
        self._open: tuple[int, str] | None = None
        self.links: list[tuple[int, int, str]] = []
        self.places: dict[str, int | None] = {}
        self.feed(markup)
        self.close()
        self._end_link(len(markup))

    def _at(self) -> int:
        line, column = self.getpos()
        return self._lines[line - 1] + column

    def _end_link(self, at: int) -> None:
        if self._open is not None:
            start, name = self._open
            self.links.append((start, at, name))
            self._open = None

    def handle_starttag(self, tag: str, attrs: Attributes) -> None:
        at = self._at()
        held = dict(reversed(attrs))  # the first of an attribute given twice, as in a browser
        for name in {held.get("id"), held.get("name") if tag == "a" else None}:
            if name:
                self.places[name] = None if name in self.places else at
        if tag == "a":  # and a link ends where the next one starts
            self._end_link(at)
            target = (held.get("href") or "").strip()
            if target.startswith("#"):
                self._open = (at, target[1:])

    def handle_startendtag(self, tag: str, attrs: Attributes) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            self._end_link(self._at())


def _in_bytes(markup: str, places: Iterable[int]) -> dict[int, int]:
    """Each place in the markup's characters as its place in the document's bytes."""
    found: dict[int, int] = {}
    done = size = 0
    for place in sorted(set(places)):
        size += len(markup[done:place].encode("utf-8"))
        found[place], done = size, place
    return found


def _links(body: bytes, markup: str) -> list[Link]:
    read = _Markup(markup)
    raw = [(start, end, read.places.get(name)) for start, end, name in read.links]
    at = _in_bytes(markup, (place for link in raw for place in link if place is not None))
    return [
        Link(
            start=at[start],
            place=at[place] if place is not None and place > start else None,
            title=" ".join((passage_text(body, at[start], at[end]) or "").split()),
        )
        for start, end, place in raw
    ]


def _runs(links: Iterable[Link]) -> list[list[Entry]]:
    """The links with a place as runs of entries: each starts before its run's first target, and
    the targets rise."""
    runs: list[list[Entry]] = []
    for start, place, title in links:
        if place is None:
            continue
        lettered = title if any(char.isalpha() for char in title) else ""
        last = runs[-1][-1] if runs and start < runs[-1][0].place else None
        if last is not None and place == last.place:
            runs[-1][-1] = last._replace(title=last.title or lettered, links=last.links + 1)
        elif last is not None and place > last.place:
            runs[-1].append(Entry(start, place, lettered, 1))
        else:
            runs.append([Entry(start, place, lettered, 1)])
    return runs


def _is_contents(run: Sequence[Entry]) -> bool:
    titled = sum(1 for entry in run if w.plain(entry.title) == w.REQUIRED)
    return len(run) >= MIN_ENTRIES and titled == 1


def _leaves_out(run: Sequence[Entry], links: Sequence[Link]) -> bool:
    """Whether a link between the first entry and the first target is not in the run and is more
    than a page number for an entry. The run is links in a row, so its own are the first ones that
    have a place."""
    between = [link for link in links if run[0].start <= link.start < run[0].place]
    placed = [link for link in between if link.place is not None]
    places = {entry.place for entry in run}
    others = placed[sum(entry.links for entry in run) :]
    return len(placed) < len(between) or not all(
        link.place in places and w.PAGE_NUMBER.fullmatch(link.title) for link in others
    )


def read_contents(body: bytes) -> Contents:
    """The entries of the document's own contents, or the reason there are none."""
    try:
        markup = body.decode("utf-8")
    except UnicodeDecodeError:
        return Contents((), "not_utf8")
    links = [link for link in _links(body, markup) if w.plain(link.title) != w.FURNITURE]
    run = next(filter(_is_contents, _runs(links)), None)
    if run is None:
        return Contents((), "contents_not_linked")
    if _leaves_out(run, links) or not all(entry.title for entry in run):
        return Contents((), "contents_broken")
    return Contents(tuple(run), None)
