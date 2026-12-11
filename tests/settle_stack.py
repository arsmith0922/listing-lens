"""The settling recordings as routes (D86): each recorded main document of a candidate filing at
the exact URL it was recorded from, as the manifest lists it, and Spotify's and Amplitude's
submissions, the two direct listings recorded with them. Only the documents classify_pathway asks
for are served: no index, no SEC header page, and not L Catterton's earlier statement, which no
tool reads. Merged into the recorded routes."""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import cache

from listinglens.core.errors import FilingNotFound, IngestionError
from listinglens.domain.company import ResolvedCompany
from listinglens.domain.filing import RawDocument
from listinglens.domain.identifiers import AccessionNumber
from listinglens.ingestion.endpoints import filing_document_url
from listinglens.ingestion.service import IngestionService
from tests.conftest import EDGAR_FIXTURES_DIR

SETTLE_CIKS = {"spotify": 1639920, "amplitude": 1866692}  # recorded with the documents (R5)
_RECORDS = tuple(f"submissions_{stem}.json" for stem in SETTLE_CIKS)


@cache
def _recorded() -> dict[str, str]:
    """Each served recording's file name and the URL it was fetched from."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {
        entry["file"]: entry["url"]
        for entry in manifest
        if entry["file"] in _RECORDS
        or (
            entry["file"].startswith("settling_")
            and entry["file"].endswith(".htm")
            and not entry["file"].startswith("settling_prior_")
        )
    }


def settle_routes() -> dict[str, bytes]:
    return {url: (EDGAR_FIXTURES_DIR / name).read_bytes() for name, url in _recorded().items()}


def settle_url(stem: str, accession: str) -> str:
    """The recorded URL of the company's main document in the filing."""
    (url,) = [
        url for name, url in _recorded().items() if name.startswith(f"settling_{stem}_{accession}_")
    ]
    return url


class RecordedDocuments(IngestionService):
    """The ingestion service as the settle step sees it on the recordings: each main document at
    its recorded URL, every other one not found, and each request kept in order. No client."""

    def __init__(self, overrides: Mapping[str, bytes | IngestionError] | None = None) -> None:
        self.requested: list[str] = []
        self._routes: dict[str, bytes | IngestionError] = {**settle_routes(), **(overrides or {})}

    def primary_document(
        self, company: ResolvedCompany, accession: AccessionNumber, listed: str
    ) -> RawDocument:
        url = filing_document_url(company.cik, accession, listed)
        self.requested.append(url)
        found = self._routes.get(url)
        if found is None:
            raise FilingNotFound(identifier=listed, identifier_kind="document")
        if isinstance(found, IngestionError):
            raise found
        return RawDocument(accession_no=accession, document_name=listed, url=url, content=found)
