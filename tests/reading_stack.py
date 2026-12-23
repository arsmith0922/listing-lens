"""The reading recordings (D95) as routes: each of the seven windows at the URL it was recorded
from, as the manifest lists it, with its filing's own index page, and the three in-registration
companies' submissions records at their submissions URLs, with Jingrui Wang Pu's two abandonment
searches (D96), so its answer rests on the real search. They are overrides only, never in the
recorded routes, so no oracle that reads those routes moves. Also each recorded index page, and the
two days the pins are read on."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from functools import cache
from typing import Final

from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import submissions_url
from tests.abandonment_stack import search_routes
from tests.conftest import EDGAR_FIXTURES_DIR, Route
from tests.index_page_oracles import PAGES
from tests.notice_stack import NOTICE_CIKS

# The three companies in registration the recorder recorded (D94), and CNFinance and DDC.
READING_CIKS: Final = {
    "hacker_interstellar": 2070237,
    "jingrui_wang_pu": 1998284,
    "guitar_group": 2127447,
}
CIKS: Final = {**READING_CIKS, **NOTICE_CIKS}
DAY: Final = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)  # the recorder's DAY, at noon UTC
CUTOFF: Final = date(2026, 12, 19)
_PAGES: Final = ("reading_index_", "reading_header_", "reading_indexpage_")


@cache
def _windows() -> dict[str, str]:
    """Each recorded window's file name and the URL it was fetched from."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {
        entry["file"]: entry["url"]
        for entry in manifest
        if entry["file"].startswith("reading_") and not entry["file"].startswith(_PAGES)
    }


def window_routes() -> dict[str, bytes]:
    return {url: (EDGAR_FIXTURES_DIR / name).read_bytes() for name, url in _windows().items()}


def window_url(name: str) -> str:
    """The recorded URL of the window with this file name."""
    return _windows()[name]


def window_names() -> tuple[str, ...]:
    return tuple(sorted(_windows()))


def page_routes() -> dict[str, bytes]:
    """The index page of each window's filing, which types the window's document as the form."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    pages = {
        page
        for key, page in PAGES.items()
        if any(name.startswith(f"reading_{key}_") for name in _windows())
    }
    return {
        entry["url"]: (EDGAR_FIXTURES_DIR / entry["file"]).read_bytes()
        for entry in manifest
        if entry["file"] in pages
    }


def record_routes() -> dict[str, bytes]:
    return {
        submissions_url(Cik.parse(cik)): (
            EDGAR_FIXTURES_DIR / f"submissions_{stem}.json"
        ).read_bytes()
        for stem, cik in READING_CIKS.items()
    }


def reading_routes() -> dict[str, Route]:
    """The windows with their pages, the three records and Jingrui Wang Pu's searches, as overrides
    of the recorded routes."""
    searches = search_routes("jingrui_wang_pu")
    return {**window_routes(), **page_routes(), **record_routes(), **searches}


def index_page(stem: str, accession: str) -> bytes:
    return (EDGAR_FIXTURES_DIR / f"reading_indexpage_{stem}_{accession}.htm").read_bytes()
