"""The five prospectuses recorded for D98 after its rules were frozen, and their filing pages. Each
file is the one its manifest entry records, and each compressed document gives back its whole. Each
document gives the entries, the kinds, the lengths and the first words copied by hand from it, and
every byte of it is in exactly one section. SpaceX's gave no sections under version 1 of the
section rules, which refused a page number that points to an entry's place. No other recorded
document reads differently for it."""

from __future__ import annotations

import hashlib
import json
import lzma
import re
from typing import NamedTuple

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.statement import StatementSections
from listinglens.reader import section_words as w
from listinglens.reader.contents import read_contents
from listinglens.reader.sections import read_sections, section_text
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.fresh_oracles import FRESH, SPACEX, XIANGTAI
from tests.statement_oracles import STATEMENTS, Statement

ACC = AccessionNumber.parse("0001234567-26-000002")
CIK = Cik.parse(1234567)
MANIFEST: dict[str, dict[str, str | int]] = {
    entry["file"]: entry
    for entry in json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
}


class Fresh(NamedTuple):
    name: str
    body: bytes
    read: StatementSections
    oracle: Statement


def page_of(name: str) -> str:
    """The filing's own page: the document's name up to the end of its filing's number."""
    return f"fresh_indexpage_{name[: name.index('_', name.index('-'))]}.htm"


def whole(name: str) -> bytes:
    return lzma.decompress((EDGAR_FIXTURES_DIR / name).read_bytes(), format=lzma.FORMAT_XZ)


def read_as(body: bytes, name: str) -> StatementSections:
    return read_sections(body, name, cik=CIK, accession=ACC)


@pytest.fixture(scope="module", params=list(FRESH))
def fresh(request: pytest.FixtureRequest) -> Fresh:
    """One of the five, read once for all of its tests."""
    name = str(request.param)
    body = whole(f"fresh_{name}.xz")
    return Fresh(name, body, read_as(body, name), FRESH[name])


def test_the_ten_files_are_the_five_documents_and_their_pages() -> None:
    files = {file for name in FRESH for file in (f"fresh_{name}.xz", page_of(name))}
    assert len(files) == 10 and {name for name in MANIFEST if name.startswith("fresh_")} == files
    assert {path.name for path in EDGAR_FIXTURES_DIR.glob("fresh_*")} == files
    for file in files:
        digest = hashlib.sha256((EDGAR_FIXTURES_DIR / file).read_bytes()).hexdigest()
        assert MANIFEST[file]["sha256"] == digest, file


def test_each_compressed_document_gives_back_its_whole(fresh: Fresh) -> None:
    entry = MANIFEST[f"fresh_{fresh.name}.xz"]
    assert (entry["compression"], entry["whole_size"], entry["whole_sha256"]) == (
        "xz",
        len(fresh.body),
        hashlib.sha256(fresh.body).hexdigest(),
    )


def test_each_page_is_of_the_same_filing_and_lists_its_document(fresh: Fresh) -> None:
    page, document = (
        str(MANIFEST[f]["url"]) for f in (page_of(fresh.name), f"fresh_{fresh.name}.xz")
    )
    folder, _, raw = document.rpartition("/")
    assert page.startswith(f"{folder}/") and fresh.name.endswith(f"_{raw}")
    held = (EDGAR_FIXTURES_DIR / page_of(fresh.name)).read_bytes()
    link = f'<a href="{document.removeprefix("https://www.sec.gov")}">'
    assert held.count(link.encode()) == 1 and b"<strong>Form 424B4</strong>" in held


def test_each_document_has_the_entries_of_its_contents(fresh: Fresh) -> None:
    read, oracle = fresh.read, fresh.oracle
    assert read.not_read is None and len(read.sections) == oracle.entries + 1
    first, last = read.sections[1], read.sections[-1]
    assert (first.label, first.byte_start) == oracle.first
    assert (last.label, last.byte_start) == oracle.last
    # The other three go on after their financial statements, or never list them by that title.
    assert read.ends_at_financial_statements == (fresh.name in (XIANGTAI, SPACEX))
    assert read.alternate_page is None
    assert (read.text_rules, read.reading_rules) == ("1", "2")


def test_each_kind_has_its_length_and_its_first_words(fresh: Fresh) -> None:
    oracle = fresh.oracle
    kinds = [section.kind for section in fresh.read.sections if section.kind is not None]
    assert kinds == list(oracle.held)  # in the document's order, and none twice
    assert not set(oracle.missing) & set(kinds) and len(oracle.missing) + len(kinds) == 10
    for section in fresh.read.sections:
        if section.kind is not None:
            text = section_text(fresh.body, section)
            size, words = oracle.held[section.kind]
            assert text is not None and len(text) == size, section.kind
            assert " ".join(text.split()).startswith(words), section.kind


def test_every_byte_is_in_exactly_one_section(fresh: Fresh) -> None:
    pieces = [fresh.body[one.byte_start : one.byte_end] for one in fresh.read.sections]
    assert b"".join(pieces) == fresh.body and fresh.read.document_size == len(fresh.body)
    assert all(piece.startswith(b"<") for piece in pieces[1:])  # each cut is at its target's tag


def test_only_spacex_needed_the_page_number_rule(
    fresh: Fresh, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its cover says "beginning on page iv of this prospectus", with a link to the glossary, which
    is the first entry of its contents."""
    monkeypatch.setattr(w, "PAGE_NUMBER", re.compile(r"(?!)"))  # which no text meets
    before = read_as(fresh.body, fresh.name)
    if fresh.name != SPACEX:
        assert before == fresh.read
        return
    assert (before.not_read, before.sections) == ("contents_broken", ())
    assert fresh.body.count(b">iv</a>") == 2  # the contents' own and the cover's
    glossary = fresh.read.sections[1]
    target = re.match(rb'<div id="(\w+)"', fresh.body[glossary.byte_start :])
    assert target is not None and glossary.label == "GLOSSARY OF TERMS"
    assert b'href="#' + target[1] + b'">iv</a>' in fresh.body[: glossary.byte_start]


def test_no_other_recorded_document_is_read_or_has_broken_contents() -> None:
    """Beside the five and the 13 whole prospectuses, whose cuts their own oracles pin, every
    recorded page still says that its contents are not linked, as it did before the rule."""
    read = {f"fresh_{name}.xz" for name in FRESH} | {f"whole_{name}.xz" for name in STATEMENTS}
    pages = [path for path in EDGAR_FIXTURES_DIR.iterdir() if path.suffix in (".htm", ".html")]
    wholes = {path.name for path in EDGAR_FIXTURES_DIR.iterdir() if path.suffix == ".xz"}
    assert wholes == read and len(pages) >= 250
    assert {read_contents(path.read_bytes()).why for path in pages} == {"contents_not_linked"}
