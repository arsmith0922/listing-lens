"""A filing's own document list (D97): each of the 40 recorded index pages through the repository
against its hand-read rows, from one request at the exact URL Austin's run fetched, under the
company's own CIK and never the index.json. A page that is missing, cannot be read or fails is an
error, never an empty list."""

from __future__ import annotations

import json
from typing import Final

import pytest

from listinglens.core.errors import FilingNotFound, MalformedPayload, UpstreamError
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import AccessionNumber, Cik
from tests.conftest import EDGAR_FIXTURES_DIR, RepositoryFactory
from tests.index_page_oracles import FIRST, FORMS, Row
from tests.index_page_oracles import PAGES as ORACLE_PAGES

# Each company's CIK, as its submissions record gives it. CGL's is as its own two pages give it,
# since no record of CGL is recorded.
CIKS: Final = {
    "aacg": 1420529,
    "agmh": 1705402,
    "aixi": 1935172,
    "amplitude": 1866692,
    "cgl": 1934387,
    "cnfinance": 1733868,
    "coinbase": 1679788,
    "ddc": 1808110,
    "fitness_fanatics": 2065232,
    "guitar_group": 2127447,
    "hacker_interstellar": 2070237,
    "jingrui_wang_pu": 1998284,
    "lafayette_energy": 1936031,
    "luckin": 1767582,
    "spotify": 1639920,
    "trans_american": 1990446,
}
# Lafayette Energy's page (D96), read by hand: its first row at line 102, and its last numbered
# row, 90, at line 725.
LAFAYETTE: Final = "lafayette_energy_0001654954-25-003034"
LAFAYETTE_FORM: Final = ("S-1/A", 90)
LAFAYETTE_FIRST: Final = Row(1, "S-1/A", "lafa_s1a.htm", "FORM S-1/A")
PAGES: Final = {**ORACLE_PAGES, LAFAYETTE: f"abandonment_indexpage_{LAFAYETTE}.htm"}
ATA, AGM_GROUP = "aacg_0001145549-08-000165", "agmh_0001213900-18-002113"
# The staff action's one document is typed ORDER, so its page types nothing as its form.
STAFF_ACTION: Final = "jingrui_wang_pu_9999999997-26-001188"


def _asked(key: str) -> tuple[ResolvedCompany, AccessionNumber]:
    stem, number = key.rsplit("_", 1)
    cik = Cik.parse(CIKS[stem])
    company = ResolvedCompany(cik=cik, issuer_name=stem, ref=CompanyRef(cik=cik))
    return company, AccessionNumber.parse(number)


def _url(key: str) -> str:
    """The URL the manifest says the page was fetched from."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    (url,) = [entry["url"] for entry in manifest if entry["file"] == PAGES[key]]
    return str(url)


def _page(key: str) -> bytes:
    return (EDGAR_FIXTURES_DIR / PAGES[key]).read_bytes()


@pytest.mark.parametrize("key", sorted(PAGES))
def test_each_recorded_page_gives_its_documents_from_one_request(
    repository_factory: RepositoryFactory, key: str
) -> None:
    form, count = LAFAYETTE_FORM if key == LAFAYETTE else FORMS[key]
    first = LAFAYETTE_FIRST if key == LAFAYETTE else FIRST[key]
    repository, routed = repository_factory({_url(key): _page(key)})
    listed = repository.filing_documents(*_asked(key))
    assert routed.requested == [_url(key)]
    rows = [Row(d.sequence, d.document_type, d.filename, d.description) for d in listed]
    assert (rows[0], len(rows)) == (first, count)
    # The filing types exactly one file as its form, its first.
    assert [row for row in rows if row.document_type == form] == (
        [] if key == STAFF_ACTION else [first]
    )


def test_a_page_that_is_not_there_is_filing_not_found(
    repository_factory: RepositoryFactory,
) -> None:
    repository, routed = repository_factory({})
    with pytest.raises(FilingNotFound) as missing:
        repository.filing_documents(*_asked(ATA))
    found = (missing.value.identifier, missing.value.identifier_kind)
    assert found == ("0001145549-08-000165", "accession_no")
    assert routed.requested == [_url(ATA)]


def test_another_filing_s_page_is_malformed(repository_factory: RepositoryFactory) -> None:
    repository, routed = repository_factory({_url(ATA): _page(AGM_GROUP)})
    with pytest.raises(MalformedPayload) as refused:
        repository.filing_documents(*_asked(ATA))
    assert (refused.value.field, refused.value.url) == ("index_page", _url(ATA))
    assert routed.requested == [_url(ATA)]


def test_a_request_that_fails_is_never_a_missing_filing(
    repository_factory: RepositoryFactory,
) -> None:
    repository, routed = repository_factory({_url(ATA): (400, b"no")})
    with pytest.raises(UpstreamError) as failed:
        repository.filing_documents(*_asked(ATA))
    assert (failed.value.status_code, routed.requested) == (400, [_url(ATA)])
