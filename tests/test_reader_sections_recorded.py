"""The sections of the recorded documents (D97). Each of the 13 whole prospectuses gives the
entries, the kinds, the lengths and the first words copied by hand from it, and every byte of it is
in exactly one section. The five recorded amendments that hold no prospectus have no linked
contents, and neither have ATA's and AGM Group's earlier statements, whose contents are printed
without links. One document says that a second prospectus's page begins in it."""

from __future__ import annotations

import lzma
from typing import NamedTuple

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.statement import AlternatePage, StatementSections
from listinglens.reader.exhibit_only import lone_lines
from listinglens.reader.quotes import passage_text
from listinglens.reader.sections import read_sections, section_text
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.statement_oracles import STATEMENTS, Statement

ACC = AccessionNumber.parse("0001234567-26-000002")
CIK = Cik.parse(1234567)
JINGRUI = "jingrui_wang_pu_0001104659-26-125497_tm2611036d2_f1a.htm"
AMENDMENTS = (
    "settling_lcaa_0001047469-21-000542_a2243025zs-1a.htm",
    "statement_cgl_0001493152-26-011571_formf-1a.htm",
    "statement_cgl_0001493152-26-017168_formf-1a.htm",
    "statement_cnfinance_0001193125-18-317180_d544187df1a.htm",
    "statement_fitness_fanatics_0001493152-26-053883_formf-1a.htm",
)
UNLINKED = (
    "settling_aacg_0001145549-08-000147_h00839a2fv1za.htm",
    "settling_agmh_0001213900-17-012457_ff12017a7_agmgroup.htm",
)


class Whole(NamedTuple):
    name: str
    body: bytes
    read: StatementSections
    oracle: Statement


def sections_of(body: bytes, name: str) -> StatementSections:
    return read_sections(body, name, cik=CIK, accession=ACC)


@pytest.fixture(scope="module", params=list(STATEMENTS))
def whole(request: pytest.FixtureRequest) -> Whole:
    """One whole prospectus, read once for all of its tests."""
    name = str(request.param)
    body = lzma.decompress((EDGAR_FIXTURES_DIR / f"whole_{name}.xz").read_bytes())
    return Whole(name, body, sections_of(body, name), STATEMENTS[name])


def test_no_whole_prospectus_is_left_out() -> None:
    recorded = {path.name for path in EDGAR_FIXTURES_DIR.glob("whole_*")}
    assert recorded == {f"whole_{name}.xz" for name in STATEMENTS}


def test_a_whole_prospectus_has_the_entries_of_its_contents(whole: Whole) -> None:
    read, oracle = whole.read, whole.oracle
    assert read.not_read is None and len(read.sections) == oracle.entries + 1
    first, last = read.sections[1], read.sections[-1]
    assert (first.label, first.byte_start) == oracle.first
    assert (last.label, last.byte_start) == oracle.last
    assert read.ends_at_financial_statements
    assert (read.alternate_page is not None) == (whole.name == JINGRUI)
    assert (read.cik, read.accession_no, read.document_name) == (CIK, ACC, whole.name)


def test_each_kind_has_its_length_and_its_first_words(whole: Whole) -> None:
    oracle = whole.oracle
    kinds = [section.kind for section in whole.read.sections if section.kind is not None]
    assert kinds == list(oracle.held)  # in the document's order, and none twice
    assert not set(oracle.missing) & set(kinds) and len(oracle.missing) + len(kinds) == 10
    for section in whole.read.sections:
        if section.kind is not None:
            text = section_text(whole.body, section)
            size, words = oracle.held[section.kind]
            assert text is not None and len(text) == size, section.kind
            assert " ".join(text.split()).startswith(words), section.kind


def test_every_byte_is_in_exactly_one_section(whole: Whole) -> None:
    pieces = [whole.body[one.byte_start : one.byte_end] for one in whole.read.sections]
    assert b"".join(pieces) == whole.body and whole.read.document_size == len(whole.body)
    assert all(piece.startswith(b"<") for piece in pieces[1:])  # each cut is at its target's tag


@pytest.mark.parametrize("name", AMENDMENTS)
def test_an_amendment_with_no_prospectus_has_no_linked_contents(name: str) -> None:
    read = sections_of((EDGAR_FIXTURES_DIR / name).read_bytes(), name)
    assert (read.not_read, read.sections, read.alternate_page) == ("contents_not_linked", (), None)


@pytest.mark.parametrize("name", UNLINKED)
def test_contents_printed_without_links_give_no_sections(name: str) -> None:
    body = (EDGAR_FIXTURES_DIR / name).read_bytes()
    text = passage_text(body, 0, len(body))
    assert text is not None and "TABLE OF CONTENTS" in text and lone_lines(text) >= 1
    read = sections_of(body, name)
    assert (read.not_read, read.sections) == ("contents_not_linked", ())


def test_the_alternate_page_is_the_one_the_document_marks() -> None:
    body = lzma.decompress((EDGAR_FIXTURES_DIR / f"whole_{JINGRUI}.xz").read_bytes())
    mark = b"[Alternative Page for Resale Prospectus]"
    assert (body.count(mark), body.find(mark)) == (1, 2_808_161)
    found = sections_of(body, JINGRUI).alternate_page
    assert found == AlternatePage(byte_start=2_808_161, words="[Alternative Page")
