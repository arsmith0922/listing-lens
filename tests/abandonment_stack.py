"""The abandonment recordings (D96) as routes: each search page, Lafayette Energy's record and its
latest statement's window at the exact URL it was recorded from, as the manifest lists it. They are
overrides only, never in the recorded routes, so no other oracle moves. Also, for the shapes no
recorded company has, a recorded record with rows left out and added, and a recorded search page
naming another order: copies made in memory, so no recorded file changes."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from functools import cache
from typing import Final, NamedTuple

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url, full_text_search_url
from listinglens.routes.abandonment import abandonment_query
from tests.conftest import EDGAR_FIXTURES_DIR, Route

LAFAYETTE: Final = 1936031
JINGRUI: Final = 1998284
SEARCHED: Final = {"jingrui_wang_pu": "333-285871", "lafayette_energy": "333-276319"}
BUSY: Final[Route] = (503, b"busy")
STAFF: Final = "SEC STAFF ACTION"
_RECORD: Final = "submissions_lafayette_energy.json"
_WINDOW: Final = "abandonment_lafayette_energy_"


@cache
def _recorded() -> dict[str, str]:
    """Each recording's file name and the URL it was fetched from. The index page is left out:
    no tool asks for it."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {
        entry["file"]: entry["url"]
        for entry in manifest
        if entry["file"].startswith(("abandonment_search_", _WINDOW)) or entry["file"] == _RECORD
    }


def search_routes(stem: str) -> dict[str, bytes]:
    """The company's recorded searches. Jingrui Wang Pu's second is the negative case, which no
    tool asks for."""
    return {
        url: (EDGAR_FIXTURES_DIR / name).read_bytes()
        for name, url in _recorded().items()
        if name.startswith(f"abandonment_search_{stem}_")
    }


def lafayette_routes() -> dict[str, Route]:
    own = {
        url: (EDGAR_FIXTURES_DIR / name).read_bytes()
        for name, url in _recorded().items()
        if name.startswith(_WINDOW) or name == _RECORD
    }
    return {**own, **search_routes("lafayette_energy")}


def recorded_search(stem: str) -> str:
    """The recorded URL of the one search the tool makes for the company."""
    return _recorded()[f"abandonment_search_{stem}_{SEARCHED[stem]}.json"]


def search_url(cik: int, file_number: str) -> str:
    """The URL the tool asks for a registration, built by the functions the recorder called."""
    query = abandonment_query(Cik.parse(cik), file_number)
    return full_text_search_url(query.query, forms=query.forms, ciks=query.ciks)


def window_url() -> str:
    accession = AccessionNumber.parse("0001654954-25-003034")
    return filing_document_url(Cik.parse(LAFAYETTE), accession, "lafa_s1a.htm")


def order_page(cik: int, accession: str) -> bytes:
    """Lafayette's recorded search page, its one hit naming another company's order."""
    page = json.loads((EDGAR_FIXTURES_DIR / _name_of("lafayette_energy")).read_bytes())
    (hit,) = page["hits"]["hits"]
    hit["_id"] = f"{accession}:filename1.pdf"
    hit["_source"] |= {"adsh": accession, "ciks": [f"{cik:010d}"]}
    return json.dumps(page).encode()


def _name_of(stem: str) -> str:
    return f"abandonment_search_{stem}_{SEARCHED[stem]}.json"


class Added(NamedTuple):
    """One row added to a recorded record: its accession, filing date, form and file number."""

    accession: str
    filed: str
    form: str
    number: str = ""


Row = Mapping[str, object]


def edited_record(stem: str, keep: Callable[[Row], bool], added: Sequence[Added]) -> bytes:
    """The company's recorded record with only the rows kept and the rows added, newest first as
    the SEC lists them. A column an added row does not name is empty, or zero for a number."""
    document = json.loads((EDGAR_FIXTURES_DIR / f"submissions_{stem}.json").read_bytes())
    held = document["filings"]["recent"]
    rows = [{key: held[key][n] for key in held} for n in range(len(held["form"]))]
    rows = [row for row in rows if keep(row)]
    blank = {key: 0 if isinstance(values[0], int) else "" for key, values in held.items()}
    for row in added:
        rows.append(
            blank
            | {"accessionNumber": row.accession, "filingDate": row.filed, "form": row.form}
            | {"acceptanceDateTime": f"{row.filed}T12:00:00.000Z", "fileNumber": row.number}
        )
    rows.sort(key=lambda row: str(row["filingDate"]), reverse=True)
    document["filings"]["recent"] = {key: [row[key] for row in rows] for key in held}
    return json.dumps(document).encode()
