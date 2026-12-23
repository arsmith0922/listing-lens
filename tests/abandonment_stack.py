"""The abandonment recordings (D96) as routes: each search page, Lafayette Energy's record and its
latest statement's window and index page at the exact URL it was recorded from, as the manifest
lists it. They are overrides only, never in the recorded routes, so no other oracle moves. Also,
for the shapes no recorded company has, a recorded record with rows left out and added, and a
recorded search page naming another order: copies made in memory, so no recorded file changes."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from functools import cache
from typing import Final, NamedTuple

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import (
    filing_document_url,
    full_text_search_url,
    submissions_url,
)
from listinglens.ingestion.payloads.index_page import index_page_name
from listinglens.routes.abandonment import abandonment_query
from tests.conftest import EDGAR_FIXTURES_DIR, Route
from tests.tools_stack import ROUTE_CIKS

LAFAYETTE: Final = 1936031
JINGRUI: Final = 1998284
LUCID: Final = ROUTE_CIKS["lucid"]
SEARCHED: Final = {"jingrui_wang_pu": "333-285871", "lafayette_energy": "333-276319"}
BUSY: Final[Route] = (503, b"busy")
STAFF: Final = "SEC STAFF ACTION"
_RECORD: Final = "submissions_lafayette_energy.json"
# Its latest statement's window and that filing's index page, which the settle step reads (D97).
_WINDOW: Final = ("abandonment_lafayette_energy_", "abandonment_indexpage_lafayette_energy_")
HAND_ORDER: Final = "9999999997-20-000001"  # the order of the hand-built cases, of 2020-06-01


@cache
def _recorded() -> dict[str, str]:
    """Each recording's file name and the URL it was fetched from."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {
        entry["file"]: entry["url"]
        for entry in manifest
        if entry["file"].startswith(("abandonment_search_", *_WINDOW)) or entry["file"] == _RECORD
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


def page_url() -> str:
    """The index page of the same filing."""
    accession = AccessionNumber.parse("0001654954-25-003034")
    return filing_document_url(Cik.parse(LAFAYETTE), accession, index_page_name(accession))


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


def four_registrations(*more: Added) -> tuple[dict[str, Route], list[str]]:
    """Lafayette's record with four S-1s only, one order that every search finds, and any rows
    given, with the three searches a call makes, newest first: the fourth is past the limit."""
    filed = [
        Added(f"0001234567-1{n}-000001", f"201{n}-03-01", "S-1", f"333-{n}") for n in range(1, 5)
    ]
    added = [*filed, Added(HAND_ORDER, "2020-06-01", STAFF), *more]
    searches = [search_url(LAFAYETTE, number) for number in ("333-4", "333-3", "333-2")]
    routes: dict[str, Route] = dict.fromkeys(searches, order_page(LAFAYETTE, HAND_ORDER))
    routes[submissions_url(Cik.parse(LAFAYETTE))] = edited_record(
        "lafayette_energy", lambda _: False, added
    )
    return routes, searches


def lucid_with_an_abandoned_registration() -> dict[str, Route]:
    """Lucid's record with only its IPO registration, withdrawn, and an older one the SEC declared
    abandoned. Its IPO is then the entry, so its header is asked for and shows the blank check."""
    others = ("S-1", "S-1/A", "S-4", "S-4/A", "POS AM", "EFFECT")
    record = edited_record(
        "lucid",
        lambda r: r["form"] not in others or r["fileNumber"] == "333-239856",
        [
            Added("0001234567-20-000001", "2020-05-01", "S-1", "333-1"),
            Added(HAND_ORDER, "2020-06-01", STAFF),
            Added("0001234567-20-000002", "2020-09-01", "RW", "333-239856"),
        ],
    )
    return {
        submissions_url(Cik.parse(LUCID)): record,
        search_url(LUCID, "333-1"): order_page(LUCID, HAND_ORDER),
    }
