"""The recorded-document oracle for a quote's link (D88, commit 5c, rulings 1 to 3, 7 and 8): each
of the 45 quote links on the nine v2 pages is read off the page, its document opened from the
recorded fixtures, and its text fragment matched the way a browser shows the document. The text is
extracted here, independently of the reader: tags dropped, character references decoded, script and
style left out, a block break at each block element, whitespace (a no-break space included) read as
one space. Each term must match within one block, case-insensitive, at word boundaries, the closing
term after the opening one, and the highlight must be exactly the quote, from its first part of five
words (so AGM Group's four auditor quotes start at "On", after "(i)" in its own table cell). The
fragment is from the quote as the tool gave it: the documents hold the curly marks the fold
straightens. This file imports nothing of listinglens itself, so no reader code is in the oracle."""

from __future__ import annotations

import ast
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Final
from urllib.parse import unquote

import pytest

from tests.render_v2_support import LABELS, facts_v2
from tests.test_memo_page_v2 import page_v2

EDGAR: Final = Path(__file__).parent / "fixtures" / "edgar"
BLOCKS: Final = frozenset(
    re.findall(
        r"\w+",
        "address article blockquote body br center dd div dl dt footer h1 h2 h3 h4 h5 h6 header hr"
        " html li ol p pre section table tbody td tfoot th thead title tr ul",
    )
)
SPACES: Final = re.compile("[ \t\n\r\f\xa0]+")
LINK: Final = re.compile(
    r'href="(https://www\.sec\.gov/Archives/edgar/data/[^"#]+)#:~:text=([^"]+)"'
)
Found = tuple[int, int, int]  # a block, and where the term starts and ends in it


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.hidden += tag in ("script", "style")
        if tag in BLOCKS:
            self.parts.append("\x00")

    def handle_endtag(self, tag: str) -> None:
        self.hidden -= tag in ("script", "style")
        if tag in BLOCKS:
            self.parts.append("\x00")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def blocks_of(path: Path) -> list[str]:
    raw = path.read_bytes()
    try:
        markup = raw.decode("utf-8")
    except UnicodeDecodeError:
        markup = raw.decode("cp1252")
    parser = _Text()
    parser.feed(markup)
    parser.close()
    shown = (
        SPACES.sub(" ", block).strip().lower() for block in "".join(parser.parts).split("\x00")
    )
    return [block for block in shown if block]


def find(blocks: list[str], term: str, after: tuple[int, int] = (0, 0)) -> Found | None:
    """The first match of the term within one block, at word boundaries, from a place on."""
    for index in range(after[0], len(blocks)):
        block = blocks[index]
        at = block.find(term, after[1] if index == after[0] else 0)
        while at >= 0:
            end = at + len(term)
            if (at == 0 or not block[at - 1].isalnum()) and (
                end == len(block) or not block[end].isalnum()
            ):
                return (index, at, end)
            at = block.find(term, at + 1)
    return None


def highlight(blocks: list[str], fragment: str) -> str | None:
    terms = [unquote(term).lower() for term in fragment.split(",")]
    start = find(blocks, terms[0])
    if start is None or len(terms) == 1:
        return None if start is None else blocks[start[0]][start[1] : start[2]]
    end = find(blocks, terms[1], (start[0], start[2]))
    if end is None:
        return None
    if start[0] == end[0]:
        return blocks[start[0]][start[1] : end[2]]
    middle = blocks[start[0] + 1 : end[0]]
    return " ".join([blocks[start[0]][start[1] :], *middle, blocks[end[0]][: end[2]]])


def expected(quote: str) -> str:
    """The quote from its first part of five words through its last, as a browser shows it."""
    parts = [SPACES.sub(" ", part).strip() for part in re.split("[\t\n\r]", quote)]
    parts = [part for part in parts if part]
    long = [i for i, part in enumerate(parts) if len(part.split(" ")) >= 5]
    return " ".join(parts[long[0] : long[-1] + 1]).lower()


def address(cik: str, accession: str, document: str) -> str:
    folder = f"{int(cik)}/{accession.replace('-', '')}"
    return f"https://www.sec.gov/Archives/edgar/data/{folder}/{document}"


def test_each_of_the_45_quotes_has_its_document_recorded_and_its_link_on_its_page() -> None:
    recorded = 0
    linked = 0
    for label in LABELS:
        quotes = facts_v2(label).quotes.values()
        for quote in quotes:
            recorded += len(list(EDGAR.glob(f"*_{quote.accession_no}_{quote.document_name}"))) == 1
        links = dict(LINK.findall(page_v2(label)))
        wanted = {address(q.cik, q.accession_no, q.document_name) for q in quotes}
        assert set(links) == wanted, label
        linked += len(links)
    assert (recorded, linked) == (45, 45)


@pytest.mark.parametrize("label", LABELS)
def test_each_quote_links_highlight_lands_on_exactly_its_quote_in_its_document(label: str) -> None:
    links = dict(LINK.findall(page_v2(label)))
    missed = []
    for quote in facts_v2(label).quotes.values():
        fragment = links[address(quote.cik, quote.accession_no, quote.document_name)]
        (path,) = EDGAR.glob(f"*_{quote.accession_no}_{quote.document_name}")
        shown = highlight(blocks_of(path), fragment)
        if shown != expected(quote.anchor_text):
            missed.append((quote.accession_no, shown))
    assert missed == []


def test_the_oracle_imports_nothing_of_listinglens_so_no_reader_code() -> None:
    tree = ast.parse(Path(__file__).read_text("utf-8"))
    names = {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)} | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert not any(name.startswith("listinglens") for name in names)
    assert {name for name in names if name.startswith("tests")} == {
        "tests.render_v2_support",
        "tests.test_memo_page_v2",
    }
