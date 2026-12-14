"""The auditor-change and going-concern recordings as routes (D87): each recorded search page at the
exact URL it was recorded from, and each recorded document, rebuilt from its pieces as the recorder
checked it, at the URL its manifest entry names. Merged into the recorded routes, so list_red_flags
finds every search and document the recorder fetched, and nothing else: a document the recorder
did not keep is a 404, which the tool lists as unavailable."""

from __future__ import annotations

import json
from functools import cache

from tests import warning_read_support as rs
from tests.conftest import EDGAR_FIXTURES_DIR, Route
from tests.warning_record_support import STEMS

_PAGES = ("efts_auditor_", "efts_going_concern_")


@cache
def _manifest() -> tuple[tuple[str, str], ...]:
    entries = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return tuple((entry["file"], entry["url"]) for entry in entries)


def _stem(name: str) -> str:
    return next(stem for stem in STEMS if name.startswith(f"warning_{stem}_"))


def warning_routes() -> dict[str, Route]:
    routes: dict[str, Route] = {}
    for name, url in _manifest():
        if name.startswith(_PAGES):
            routes[url] = (EDGAR_FIXTURES_DIR / name).read_bytes()
        elif name.startswith("warning_"):
            stem = _stem(name)
            filing, _, document = name.removeprefix(f"warning_{stem}_").partition("_")
            routes[url] = rs.body(stem, filing, document)
    return routes


def page_url(search: str, stem: str) -> str:
    """The recorded URL of the company's auditor or going_concern search, as the tool asks."""
    wanted = f"efts_{search}_{stem}.json"
    return next(url for name, url in _manifest() if name == wanted)


def warning_url(stem: str, filing: str, document: str) -> str:
    """The recorded URL of one document, by the name it was recorded under."""
    wanted = rs.file_name(stem, filing, document)
    return next(url for name, url in _manifest() if name == wanted)
