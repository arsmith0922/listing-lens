"""The exhibit 1.1 signal on the recorded statements (D86): which list an EX-1.1, an underwriting
agreement, among their documents. No tool reads or shows it, because it is missing from AGM Group's
own role statement, and unknown for ATA, whose three SEC header pages answered 404. The page's body
is read here only: D78's parser never reads it."""

from __future__ import annotations

import html
import re

import pytest

from tests.conftest import EDGAR_FIXTURES_DIR
from tests.settling_oracles import COMPANIES, DIRECT, DOCUMENTS

# Each entry's statements, first to last, and whether each lists an EX-1.1, written by hand.
STATEMENTS: dict[str, tuple[tuple[str, bool], ...]] = {
    "agmh": (
        ("0001213900-17-005283", False),
        ("0001213900-17-007838", False),
        ("0001213900-17-009280", False),
        ("0001213900-17-009838", True),
        ("0001213900-17-010073", False),
        ("0001213900-17-010505", False),
        ("0001213900-17-011891", True),
        ("0001213900-17-012457", False),
    ),
    "aixi": (
        ("0001213900-22-081122", False),
        ("0001213900-23-010711", True),
        ("0001213900-23-017726", True),
    ),
    "luckin": (("0001047469-19-002450", False), ("0001047469-19-002872", True)),
    "trans_american": (
        ("0001683168-23-005880", False),
        ("0001683168-23-006974", False),
        ("0001683168-23-008679", False),
        ("0001683168-24-000447", False),
        ("0001683168-24-000829", False),
    ),
    "coinbase": (
        ("0001628280-21-003168", False),
        ("0001628280-21-004939", False),
        ("0001628280-21-005373", False),
    ),
    "spotify": (
        ("0001193125-18-063434", False),
        ("0001193125-18-082592", False),
        ("0001193125-18-089087", False),
        ("0001193125-18-092759", False),
    ),
    "amplitude": (("0001193125-21-260696", False), ("0001193125-21-271522", False)),
}
ATA = ("0001145549-08-000023", "0001145549-08-000077", "0001145549-08-000147")
EVERY = [(stem, *row) for stem, rows in STATEMENTS.items() for row in rows]


def document_types(page: str) -> list[str]:
    """Each document's TYPE, from the escaped copy in the page's body. Refused unless the body has
    as many documents as the header's PUBLIC-DOCUMENT-COUNT."""
    head, _, body = page.partition("-->")
    (count,) = re.findall(r"^<PUBLIC-DOCUMENT-COUNT>(\d+)$", head, re.MULTILINE)
    text = html.unescape(re.sub(r"<[^>]*>", "", body))
    types = re.findall(r"^<DOCUMENT>\n<TYPE>(.+)$", text, re.MULTILINE)
    if len(types) != int(count):
        raise ValueError(f"{len(types)} documents, not {count}")
    return types


def page_of(stem: str, accession: str) -> str:
    path = EDGAR_FIXTURES_DIR / f"settling_header_{stem}_{accession}.html"
    return path.read_bytes().decode("latin-1").replace("\r\n", "\n")


def test_every_recorded_header_page_is_in_the_table_and_ata_has_none() -> None:
    recorded = {path.name for path in EDGAR_FIXTURES_DIR.glob("settling_header_*")}
    assert recorded == {f"settling_header_{stem}_{filing}.html" for stem, filing, _ in EVERY}
    assert len(recorded) == 27
    for filing in ATA:  # its statements' indexes are recorded, and each lists the page
        index = EDGAR_FIXTURES_DIR / f"settling_index_aacg_{filing}.json"
        assert f"{filing}-index-headers.html" in index.read_text(encoding="utf-8")


@pytest.mark.parametrize(("stem", "accession", "listed"), EVERY)
def test_each_statement_lists_an_ex_1_1_or_not(stem: str, accession: str, listed: bool) -> None:
    types = document_types(page_of(stem, accession))
    assert types.count("EX-1.1") == int(listed)


def test_no_direct_listing_s_statement_lists_one_but_a_role_statement_can_miss_it() -> None:
    direct = [stem for stem, ruled in COMPANIES.items() if ruled.route == DIRECT]
    assert sorted(direct) == ["amplitude", "coinbase", "spotify"]
    assert not any(listed for stem in direct for _, listed in STATEMENTS[stem])
    # The role statement is the last before effectiveness: AGM Group's lists none.
    last = {stem: rows[-1] for stem, rows in STATEMENTS.items()}
    roles = {document.filing for document in DOCUMENTS}
    assert all(filing in roles for filing, _ in last.values())
    assert {stem for stem, (_, listed) in last.items() if listed} == {"aixi", "luckin"}


def test_a_page_whose_documents_do_not_match_its_count_is_refused() -> None:
    page = page_of("luckin", "0001047469-19-002872")
    assert len(document_types(page)) == 24
    with pytest.raises(ValueError, match="24 documents, not 25"):
        document_types(page.replace("COUNT>24", "COUNT>25"))
