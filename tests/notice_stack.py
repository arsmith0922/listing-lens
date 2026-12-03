"""The 6-K notice recordings as routes (D84): each recorded search page and document at the exact
URL it was recorded from, as the manifest lists it, and CNFinance's and DDC's submissions, the two
companies recorded with the notices. Merged into the recorded routes, so list_red_flags finds
every search and document the recorder fetched, and nothing else."""

from __future__ import annotations

import json
from functools import cache

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url
from tests.conftest import EDGAR_FIXTURES_DIR, Route

NOTICE_CIKS = {"cnfinance": 1733868, "ddc": 1808110}  # recorded with the notices, not in RECORDED
_NEW = tuple(f"submissions_{stem}.json" for stem in NOTICE_CIKS)


@cache
def _recorded() -> dict[str, str]:
    """Each notice recording's file name and the URL it was fetched from."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {
        entry["file"]: entry["url"]
        for entry in manifest
        if entry["file"].startswith(("efts_notices_", "notice_")) or entry["file"] in _NEW
    }


def notice_routes() -> dict[str, Route]:
    return {url: (EDGAR_FIXTURES_DIR / name).read_bytes() for name, url in _recorded().items()}


def search_url(stem: str) -> str:
    """The recorded URL of the company's notice search, the page the tool asks for."""
    return _recorded()[f"efts_notices_{stem}.json"]


def document_url(cik: int, accession: str, document: str) -> str:
    return filing_document_url(Cik.parse(cik), AccessionNumber.parse(accession), document)
