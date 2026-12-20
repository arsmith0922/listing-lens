from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Final

from pydantic import ValidationError

from listinglens.core.errors import MalformedPayload
from listinglens.domain.filing import ListedDocument
from listinglens.domain.identifiers import AccessionNumber

# A filing's own list of its documents (D95), read from its index page {accession}-index.htm: the
# numbered rows of its Document Format Files table and then of its Data Files table, in page
# order, each as the page gives its sequence, type, file name and description. The page must name
# exactly this filing. The complete submission's text file and archive, unnumbered in the first
# table, are left out. A page whose tables, columns or rows are not of that shape is refused, never
# guessed.
_FORMAT: Final = "Document Format Files"
_DATA: Final = "Data Files"
_LAYOUTS: Final = ((_FORMAT,), (_FORMAT, _DATA))
_COLUMNS: Final = ("Seq", "Description", "Document", "Type", "Size")
_SEQUENCE: Final = re.compile(r"[1-9][0-9]*")


def index_page_name(accession: AccessionNumber) -> str:
    return f"{accession.dashed}-index.htm"


def _refused(url: str, detail: str) -> MalformedPayload:
    return MalformedPayload(url=url, field="index_page", detail=detail)


def _text(pieces: list[str]) -> str:
    """The pieces joined, every run of whitespace (the no-break space among it) one space, both
    ends stripped: a cell of nothing else is blank."""
    return " ".join("".join(pieces).split())


class _Cell:
    def __init__(self) -> None:
        self.text: list[str] = []
        self.links: list[list[str]] = []


class _Table:
    def __init__(self, summary: str | None) -> None:
        self.summary = summary
        self.rows: list[list[_Cell]] = []


class _Page(HTMLParser):
    """Each tableFile table with its rows, cells and the text of each link in a cell, and the text
    of the secNum block. A row or a cell is kept when it opens, so a missing end tag drops none. A
    cell that opens in a tableFile table while no row is open (a row whose start tag is missing,
    or cells after the table's last row) is not kept: it marks the page, which is refused."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[_Table] = []
        self.nested = False
        self.loose = False  # a cell opened in a tableFile table outside every row
        self.named: list[str] = []
        self._table: _Table | None = None
        self._inner = 0  # tables open inside the current tableFile
        self._row: list[_Cell] | None = None
        self._cell: _Cell | None = None
        self._link: list[str] | None = None
        self._named = 0  # divs open inside the secNum block

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        if tag == "div" and (self._named or found.get("id") == "secNum"):
            self._named += 1
        if tag == "table":
            if self._table is not None:
                self.nested = True
                self._inner += 1
            elif found.get("class") == "tableFile":
                self._table = _Table(found.get("summary"))
                self.tables.append(self._table)
        elif self._table is None:
            return
        elif tag == "tr":
            self._row = []
            self._table.rows.append(self._row)
            self._cell = self._link = None
        elif tag in ("td", "th"):
            if self._row is None:
                self.loose = True
                return
            self._cell = _Cell()
            self._row.append(self._cell)
            self._link = None
        elif tag == "a" and self._cell is not None:
            self._link = []
            self._cell.links.append(self._link)

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self._named:
            self._named -= 1
        if self._table is None:
            return
        if tag == "table":
            if self._inner:
                self._inner -= 1
            else:
                self._table = None
                self._row = self._cell = self._link = None
        elif tag == "tr":
            self._row = self._cell = self._link = None
        elif tag in ("td", "th"):
            self._cell = self._link = None
        elif tag == "a":
            self._link = None

    def handle_data(self, data: str) -> None:
        if self._named:
            self.named.append(data)
        if self._cell is not None:
            self._cell.text.append(data)
        if self._link is not None:
            self._link.append(data)


def _rows(table: _Table, url: str, accession: AccessionNumber) -> list[ListedDocument]:
    """The table's numbered rows. An unnumbered row is left out only when it is the complete
    submission's text file or archive in the Document Format Files table."""
    if not table.rows or tuple(_text(cell.text) for cell in table.rows[0]) != _COLUMNS:
        raise _refused(url, "a table whose columns are not Seq, Description, Document, Type, Size")
    known = {f"{accession.dashed}.txt", f"{accession.dashed}.zip"}
    found: list[ListedDocument] = []
    for row in table.rows[1:]:
        if len(row) != len(_COLUMNS):
            raise _refused(url, f"a row of {len(row)} cells")
        number, about, document, kind, _ = row
        sequence = _text(number.text)
        names = ["".join(link).strip() for link in document.links]  # a file name, never collapsed
        if not sequence:
            if table.summary != _FORMAT or len(names) != 1 or names[0] not in known:
                raise _refused(
                    url, "an unnumbered row that is not the submission's text or archive"
                )
            continue
        if _SEQUENCE.fullmatch(sequence) is None:
            raise _refused(url, "a sequence that is not a whole number from 1")
        if len(names) != 1:
            raise _refused(url, f"a document cell with {len(names)} links")
        if not _text(kind.text):
            raise _refused(url, "a document with no type")
        try:
            found.append(
                ListedDocument(
                    sequence=int(sequence),
                    document_type=_text(kind.text),
                    filename=names[0],
                    description=_text(about.text) or None,
                )
            )
        except ValidationError as exc:
            raise _refused(url, "a file name that cannot be a document's") from exc
    return found


def parse_index_page(
    body: bytes, url: str, accession: AccessionNumber
) -> tuple[ListedDocument, ...]:
    """The documents the filing's index page lists, in page order, refused (MalformedPayload)
    unless the page is UTF-8, names exactly this accession and holds one Document Format Files
    table and at most one Data Files table after it, each of the five columns, every cell in a row,
    with at least one numbered row and no sequence or file name twice."""
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        raise _refused(url, "the page is not UTF-8") from None
    page = _Page()
    page.feed(text)
    page.close()
    if page.nested:
        raise _refused(url, "a table inside a document table")
    if page.loose:
        raise _refused(url, "a cell outside a row")
    if _text(page.named) != f"SEC Accession No. {accession.dashed}":
        raise _refused(url, f"the page does not name {accession.dashed}")
    if tuple(table.summary for table in page.tables) not in _LAYOUTS:
        raise _refused(url, "not one Document Format Files table and at most one Data Files table")
    listed = [document for table in page.tables for document in _rows(table, url, accession)]
    if not listed:
        raise _refused(url, "the page lists no document")
    sequences = {document.sequence for document in listed}
    names = {document.filename for document in listed}
    if len(sequences) != len(listed) or len(names) != len(listed):
        raise _refused(url, "a sequence or a file name listed twice")
    return tuple(listed)
