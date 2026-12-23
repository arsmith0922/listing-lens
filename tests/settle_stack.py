"""The settling recordings as routes (D86): each recorded main document of a candidate filing at
the exact URL it was recorded from, as the manifest lists it, with its filing's own index page,
which types it as the form (D97), and Spotify's and Amplitude's submissions, the two direct
listings recorded with them. Only what classify_pathway asks for is served: no index.json, no SEC
header page, and not L Catterton's earlier statement, which no tool reads. Merged into the recorded
routes. Also a hand-built filing as routes: its page and the one file the page types."""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import cache

from listinglens.core.errors import FilingNotFound, IngestionError
from listinglens.domain.company import ResolvedCompany
from listinglens.domain.filing import ListedDocument, RawDocument
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url
from listinglens.ingestion.payloads.index_page import index_page_name, parse_index_page
from listinglens.ingestion.service import IngestionService
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.index_page_oracles import PAGES
from tests.test_payloads_index_page import FORMAT, _doc, _page, _table

SETTLE_CIKS = {"spotify": 1639920, "amplitude": 1866692}  # recorded with the documents (R5)
_RECORDS = tuple(f"submissions_{stem}.json" for stem in SETTLE_CIKS)


@cache
def _recorded() -> dict[str, str]:
    """Each served recording's file name and the URL it was fetched from."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    documents = [
        entry["file"]
        for entry in manifest
        if entry["file"].startswith("settling_")
        and entry["file"].endswith(".htm")
        and not entry["file"].startswith("settling_prior_")
    ]
    pages = [
        page
        for key, page in PAGES.items()
        if any(name.startswith(f"settling_{key}_") for name in documents)
    ]
    served = {*_RECORDS, *documents, *pages}
    return {entry["file"]: entry["url"] for entry in manifest if entry["file"] in served}


def settle_routes() -> dict[str, bytes]:
    return {url: (EDGAR_FIXTURES_DIR / name).read_bytes() for name, url in _recorded().items()}


def settle_url(stem: str, accession: str) -> str:
    """The recorded URL of the company's main document in the filing."""
    (url,) = [
        url for name, url in _recorded().items() if name.startswith(f"settling_{stem}_{accession}_")
    ]
    return url


def settle_urls(stem: str, accession: str) -> list[str]:
    """What the settle step asks for to read the filing: its index page, then the document."""
    return [_recorded()[PAGES[f"{stem}_{accession}"]], settle_url(stem, accession)]


def filed(
    cik: Cik, accession: AccessionNumber, form: str, name: str, body: bytes
) -> dict[str, bytes]:
    """A hand-built filing: its index page, which types this one file as the form, and the file."""
    page = _page(_table(FORMAT, _doc("1", "x", name, form)), named=accession.dashed)
    return {
        filing_document_url(cik, accession, index_page_name(accession)): page,
        filing_document_url(cik, accession, name): body,
    }


class RecordedDocuments(IngestionService):
    """The ingestion service as the settle step sees it on the recordings: each index page and
    main document at its recorded URL, every other one not found, and each request kept in order.
    No client."""

    def __init__(self, overrides: Mapping[str, bytes | IngestionError] | None = None) -> None:
        self.requested: list[str] = []
        self._routes: dict[str, bytes | IngestionError] = {**settle_routes(), **(overrides or {})}

    def _get(self, url: str, name: str) -> bytes:
        self.requested.append(url)
        found = self._routes.get(url)
        if found is None:
            raise FilingNotFound(identifier=name, identifier_kind="document")
        if isinstance(found, IngestionError):
            raise found
        return found

    def filing_documents(
        self, company: ResolvedCompany, accession: AccessionNumber
    ) -> tuple[ListedDocument, ...]:
        name = index_page_name(accession)
        url = filing_document_url(company.cik, accession, name)
        return parse_index_page(self._get(url, name), url, accession)

    def primary_document(
        self, company: ResolvedCompany, accession: AccessionNumber, listed: str
    ) -> RawDocument:
        url = filing_document_url(company.cik, accession, listed)
        content = self._get(url, listed)
        return RawDocument(accession_no=accession, document_name=listed, url=url, content=content)
