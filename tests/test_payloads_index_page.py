"""The index-page parser (D95): the 39 recorded pages against hand-copied rows, the reading rules
on hand-made pages, and every refusal on a hand-made page that breaks one rule."""

from __future__ import annotations

import json

import pytest

from listinglens.core.errors import MalformedPayload
from listinglens.domain.filing import ListedDocument
from listinglens.domain.identifiers import AccessionNumber
from listinglens.ingestion.payloads.index_page import index_page_name, parse_index_page
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.index_page_oracles import AMPERSANDS, ATA, DATA_FILES, FEES, FIRST, FORMS, PAGES, Row

URL = "https://www.sec.gov/Archives/edgar/data/1234567/000123456726000001/x-index.htm"
ACC = "0001234567-26-000001"
FORMAT, DATA = "Document Format Files", "Data Files"
HEAD = ("Seq", "Description", "Document", "Type", "Size")
# The filings whose index.json was never recorded: D97's, but for the 11 that D86 recorded.
NO_JSON = {
    "cgl_0001493152-26-011571",
    "cgl_0001493152-26-017168",
    "cnfinance_0001193125-18-314099",
    "fitness_fanatics_0001493152-26-038172",
    "fitness_fanatics_0001493152-26-043668",
    "fitness_fanatics_0001493152-26-049736",
    "fitness_fanatics_0001493152-26-053883",
}


def _recorded(key: str) -> tuple[ListedDocument, ...]:
    accession = key.rsplit("_", 1)[1]
    body = (EDGAR_FIXTURES_DIR / PAGES[key]).read_bytes()
    return parse_index_page(body, URL, AccessionNumber.parse(accession))


def _rows(listed: tuple[ListedDocument, ...]) -> list[Row]:
    return [Row(d.sequence, d.document_type, d.filename, d.description) for d in listed]


def test_the_page_name_is_the_accession_with_index_htm() -> None:
    assert index_page_name(AccessionNumber.parse(ACC)) == f"{ACC}-index.htm"


@pytest.mark.parametrize("key", sorted(FORMS))
def test_each_recorded_page_gives_its_numbered_rows(key: str) -> None:
    listed = _rows(_recorded(key))
    accession = key.rsplit("_", 1)[1]
    assert len(listed) == FORMS[key][1]
    assert listed[0] == FIRST[key]
    assert not {f"{accession}.txt", f"{accession}.zip"} & {row.filename for row in listed}


def test_ata_2008_page_gives_every_row() -> None:
    assert _rows(_recorded("aacg_0001145549-08-000165")) == list(ATA)


@pytest.mark.parametrize("key", sorted(DATA_FILES))
def test_a_data_files_row_is_read_last_with_its_bold_word_joined(key: str) -> None:
    assert _rows(_recorded(key))[-1] == DATA_FILES[key]


@pytest.mark.parametrize("key", sorted(FEES))
def test_a_fee_exhibit_is_named_by_its_link_alone(key: str) -> None:
    row = FEES[key]
    assert _rows(_recorded(key))[row.sequence - 1] == row


@pytest.mark.parametrize("row", AMPERSANDS, ids=lambda row: str(row.sequence))
def test_an_encoded_ampersand_is_decoded(row: Row) -> None:
    listed = _rows(_recorded("hacker_interstellar_0001213900-26-015852"))
    assert listed[row.sequence - 1] == row


@pytest.mark.parametrize("key", sorted(FORMS.keys() - NO_JSON))
def test_every_parsed_name_is_listed_in_the_filings_index_json(key: str) -> None:
    """E2: the SEC's JSON listing of the same filing, as recorded, names every parsed file."""
    found = EDGAR_FIXTURES_DIR / f"reading_index_{key}.json"
    path = found if found.exists() else EDGAR_FIXTURES_DIR / f"settling_index_{key}.json"
    listing = {item["name"] for item in json.loads(path.read_bytes())["directory"]["item"]}
    assert {row.filename for row in _rows(_recorded(key))} <= listing


def _cells(tag: str, cells: tuple[str, ...]) -> str:
    return "<tr>" + "".join(f"<{tag}>{cell}</{tag}>" for cell in cells) + "</tr>"


def _doc(sequence: str, about: str, name: str, kind: str) -> str:
    return _cells("td", (sequence, about, f'<a href="/d/{name}">{name}</a>', kind, "100"))


def _table(summary: str | None, *rows: str, head: tuple[str, ...] = HEAD) -> str:
    named = "" if summary is None else f' summary="{summary}"'
    return f'<table class="tableFile"{named}>{_cells("th", head)}{"".join(rows)}</table>'


def _page(*tables: str, named: str = ACC) -> bytes:
    block = f'<div id="secNum"><strong>SEC Accession No.</strong> {named}</div>'
    return f"<html><body>{block}{''.join(tables)}</body></html>".encode()


MAIN = _doc("1", "FORM F-1", "main.htm", "F-1")
TEXT = _doc("&nbsp;", "Complete submission text file", f"{ACC}.txt", "&nbsp;")
ARCHIVE = _doc("&nbsp;", "Complete submission archive", f"{ACC}.zip", "&nbsp;")


def _parsed(body: bytes) -> list[Row]:
    return _rows(parse_index_page(body, URL, AccessionNumber.parse(ACC)))


def test_both_tables_are_read_in_order_and_the_two_known_rows_left_out() -> None:
    extra = _doc("2", "<b>EXTRACTED</b>\n   XBRL  DATA", "main_htm.xml", "XML")
    body = _page(_table(FORMAT, MAIN, TEXT, ARCHIVE), _table(DATA, extra))
    assert _parsed(body) == [
        Row(1, "F-1", "main.htm", "FORM F-1"),
        Row(2, "XML", "main_htm.xml", "EXTRACTED XBRL DATA"),
    ]


@pytest.mark.parametrize("blank", ["", "&nbsp;", "  \n ", "&nbsp; &nbsp;"])
def test_a_blank_description_is_none(blank: str) -> None:
    assert _parsed(_page(_table(FORMAT, _doc("1", blank, "a.htm", "F-1"))))[0].description is None


def test_a_file_name_is_its_link_text_stripped_at_both_ends() -> None:
    row = _cells(
        "td", ("1", "F-1", '<a href="/d">\n  main.htm </a> &nbsp;<span>iXBRL</span>', "F-1", "1")
    )
    assert _parsed(_page(_table(FORMAT, row)))[0].filename == "main.htm"


def _swapped() -> str:
    head = ("Seq", "Description", "Type", "Document", "Size")
    return _table(FORMAT, MAIN, head=head)


_NESTED = _doc("1", "<table><tr><td>x</td></tr></table>", "a.htm", "F-1")
_TWO = _cells("td", ("1", "F-1", '<a href="/a">a.htm</a><a href="/b">b.htm</a>', "F-1", "1"))
_NONE = _cells("td", ("1", "F-1", "a.htm", "F-1", "1"))
_OTHER = "0001234567-26-000002"
_UNOPENED = _doc("2", "EX-1", "b.htm", "EX-1").removeprefix("<tr>")  # its <tr> start is missing
_AFTER = _doc("2", "FORM F-1", "b.htm", "F-1").removeprefix("<tr>").removesuffix("</tr>")
REFUSED: list[tuple[str, bytes, str]] = [
    (
        "not_utf8",
        _page(_table(FORMAT, MAIN)).replace(b"FORM F-1", b"FORM \xff"),
        "the page is not UTF-8",
    ),
    ("other_accession", _page(_table(FORMAT, MAIN), named=_OTHER), f"the page does not name {ACC}"),
    ("no_accession", _page(_table(FORMAT, MAIN), named=""), f"the page does not name {ACC}"),
    (
        "another_then_this",
        _page(_table(FORMAT, MAIN), named=f"{_OTHER} {ACC}"),
        f"the page does not name {ACC}",
    ),
]
_LAYOUT = "not one Document Format Files table and at most one Data Files table"
REFUSED += [
    (f"layout_{name}", _page(*tables), _LAYOUT)
    for name, tables in (
        ("none", ()),
        ("two_format", (_table(FORMAT, MAIN), _table(FORMAT, MAIN))),
        ("third", (_table(FORMAT, MAIN), _table("Other Files", MAIN))),
        ("data_first", (_table(DATA, MAIN), _table(FORMAT, MAIN))),
        ("no_summary", (_table(None, MAIN),)),
    )
]
_SEQ = "a sequence that is not a whole number from 1"
_UNNUMBERED = "an unnumbered row that is not the submission's text or archive"
REFUSED += [
    ("nested", _page(_table(FORMAT, _NESTED)), "a table inside a document table"),
    ("row_unopened", _page(_table(FORMAT, MAIN, _UNOPENED, TEXT)), "a cell outside a row"),
    ("cells_after_rows", _page(_table(FORMAT, MAIN, TEXT, _AFTER)), "a cell outside a row"),
    (
        "columns",
        _page(_swapped()),
        "a table whose columns are not Seq, Description, Document, Type, Size",
    ),
    (
        "four_cells",
        _page(_table(FORMAT, _cells("td", ("1", "F-1", "a", "F-1")))),
        "a row of 4 cells",
    ),
    *[
        (f"sequence_{name}", _page(_table(FORMAT, _doc(seq, "F-1", "a.htm", "F-1"))), _SEQ)
        for name, seq in (
            ("1a", "1a"),
            ("0", "0"),
            ("01", "01"),
            ("arabic", "\u0661"),
            ("1_2", "1 2"),
        )
    ],
    (
        "unnumbered",
        _page(_table(FORMAT, MAIN, _doc("&nbsp;", "x", "x.htm", "&nbsp;"))),
        _UNNUMBERED,
    ),
    (
        "other_text",
        _page(_table(FORMAT, MAIN, _doc("&nbsp;", "t", f"{_OTHER}.txt", ""))),
        _UNNUMBERED,
    ),
    ("data_text", _page(_table(FORMAT, MAIN), _table(DATA, TEXT)), _UNNUMBERED),
    ("no_link", _page(_table(FORMAT, _NONE)), "a document cell with 0 links"),
    ("two_links", _page(_table(FORMAT, _TWO)), "a document cell with 2 links"),
    *[
        (
            f"type_{name}",
            _page(_table(FORMAT, _doc("1", "F-1", "a.htm", kind))),
            "a document with no type",
        )
        for name, kind in (("nbsp", "&nbsp;"), ("space", "  "), ("empty", ""))
    ],
    *[
        (
            f"name_{name}",
            _page(_table(FORMAT, _doc("1", "F-1", file, "F-1"))),
            "a file name that cannot be a document's",
        )
        for name, file in (("parent", "../x.htm"), ("space", "a b.htm"), ("dot", ".x.htm"))
    ],
    (
        "twice_sequence",
        _page(_table(FORMAT, MAIN, _doc("1", "x", "b.htm", "EX-1"))),
        "a sequence or a file name listed twice",
    ),
    (
        "twice_name",
        _page(_table(FORMAT, MAIN), _table(DATA, _doc("2", "x", "main.htm", "XML"))),
        "a sequence or a file name listed twice",
    ),
    ("only_text", _page(_table(FORMAT, TEXT, ARCHIVE)), "the page lists no document"),
    ("only_head", _page(_table(FORMAT)), "the page lists no document"),
]


@pytest.mark.parametrize(
    ("body", "detail"), [(b, d) for _, b, d in REFUSED], ids=[i for i, _, _ in REFUSED]
)
def test_a_page_it_cannot_read_is_refused(body: bytes, detail: str) -> None:
    with pytest.raises(MalformedPayload) as refused:
        parse_index_page(body, URL, AccessionNumber.parse(ACC))
    assert (refused.value.url, refused.value.field, refused.value.detail) == (
        URL,
        "index_page",
        detail,
    )
