"""A filing's primary document by the name its submissions record gives (D81): the raw XML behind
an XML form's rendering, one request under the company's own CIK and never the index, returned as
the exact bytes. A name that cannot be one is MalformedPayload and asks for nothing; a 404 is
FilingNotFound."""

from __future__ import annotations

import pytest

from listinglens.core.errors import FilingNotFound, InputValidationError, MalformedPayload
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url, raw_document_name
from tests.conftest import EDGAR_FIXTURES_DIR, RepositoryFactory
from tests.form25_oracles import ORACLES
from tests.issuer_support import RECORDED, record_of

# Each recorded Form 25, by the company whose record lists it.
LISTED_BY = {
    "lucid_25": "lucid",
    "lucid_25nse": "lucid",
    "lcaa_25nse": "lcaa",
    "luckin_25nse": "luckin",
    "puda_25nse": "puda",
    "credit_suisse_25nse": "credit_suisse",
}


def _company(cik: Cik) -> ResolvedCompany:
    return ResolvedCompany(cik=cik, issuer_name="recorded", ref=CompanyRef(cik=cik))


@pytest.mark.parametrize(
    ("listed", "raw"),
    [
        ("tm2120294d7_25.htm", "tm2120294d7_25.htm"),
        ("xslF25X02/primary_doc.xml", "primary_doc.xml"),
        ("xslFormDX01/primary_doc.xml", "primary_doc.xml"),
    ],
)
def test_the_raw_document_is_the_name_or_the_name_after_one_xsl_prefix(
    listed: str, raw: str
) -> None:
    assert raw_document_name(listed) == raw


@pytest.mark.parametrize(
    "listed",
    [
        "",
        "../primary_doc.xml",
        "xslF25X02/xslF25X02/primary_doc.xml",
        "xsl/primary_doc.xml",
        "other/primary_doc.xml",
        "xslF25X02/",
        ".hidden.xml",
    ],
)
def test_any_other_name_is_refused(listed: str) -> None:
    with pytest.raises(InputValidationError):
        raw_document_name(listed)


@pytest.mark.parametrize("stem", list(ORACLES))
def test_each_recorded_form_25_is_fetched_by_its_record_s_name_as_exact_bytes(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    oracle = ORACLES[stem]
    row = next(
        ref
        for ref in record_of(repository_factory, LISTED_BY[stem]).filings
        if ref.accession_no == oracle.accession
    )
    assert row.primary_document is not None
    url = filing_document_url(oracle.cik, oracle.accession, oracle.document)
    body = (EDGAR_FIXTURES_DIR / oracle.fixture).read_bytes()
    repository, routed = repository_factory({url: body})
    fetched = repository.primary_document(
        _company(oracle.cik), oracle.accession, row.primary_document
    )
    assert routed.requested == [url]  # one request, never the index or the rendering
    assert (fetched.document_name, fetched.url, fetched.content) == (oracle.document, url, body)
    assert fetched.accession_no == oracle.accession
    assert f"/data/{Cik.parse(RECORDED[LISTED_BY[stem]]).bare}/" in url


def test_a_document_that_is_not_there_is_filing_not_found(
    repository_factory: RepositoryFactory,
) -> None:
    oracle = ORACLES["puda_25nse"]
    repository, routed = repository_factory({})
    with pytest.raises(FilingNotFound) as missing:
        repository.primary_document(
            _company(oracle.cik), oracle.accession, "xslF25X02/primary_doc.xml"
        )
    assert (missing.value.identifier, missing.value.identifier_kind) == (
        "primary_doc.xml",
        "document",
    )
    assert routed.requested == [
        filing_document_url(oracle.cik, oracle.accession, "primary_doc.xml")
    ]


@pytest.mark.parametrize("listed", ["../primary_doc.xml", "a/b/primary_doc.xml"])
def test_a_name_that_cannot_be_one_is_malformed_and_asks_for_nothing(
    repository_factory: RepositoryFactory, listed: str
) -> None:
    repository, routed = repository_factory({})
    cik, accession = Cik.parse(1162747), AccessionNumber.parse("0001143313-11-000114")
    with pytest.raises(MalformedPayload) as refused:
        repository.primary_document(_company(cik), accession, listed)
    assert refused.value.field == "primaryDocument"
    assert routed.requested == []
