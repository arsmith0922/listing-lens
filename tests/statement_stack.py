"""The statement recordings (D97) as routes: Fitness Fanatics' record, the 18 index pages and the
nine main documents, each at the exact URL it was recorded from, as the manifest lists it. A main
document over 400,000 bytes was committed as its first part only, and that part is what is served.
Nothing merges them into the recorded routes, so no oracle that reads those moves."""

from __future__ import annotations

import json
from functools import cache
from typing import Final

from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import Cik
from tests.conftest import EDGAR_FIXTURES_DIR, Route

_CIK: Final = Cik.parse(2065232)
FITNESS: Final = ResolvedCompany(
    cik=_CIK, issuer_name="Fitness Fanatics Ltd", ref=CompanyRef(cik=_CIK)
)
FITNESS_RECORD: Final = "submissions_fitness_fanatics.json"


@cache
def _recorded() -> dict[str, str]:
    """Each recording's file name and the URL it was fetched from."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {
        entry["file"]: entry["url"]
        for entry in manifest
        if entry["file"] == FITNESS_RECORD or entry["file"].startswith("statement_")
    }


def statement_url(name: str) -> str:
    """The URL the recording with this file name was fetched from."""
    return _recorded()[name]


def statement_routes() -> dict[str, Route]:
    return {url: (EDGAR_FIXTURES_DIR / name).read_bytes() for name, url in _recorded().items()}
