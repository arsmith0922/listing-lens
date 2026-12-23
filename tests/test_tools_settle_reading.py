"""The reading windows (D95): each reads as its hand oracle, each company settles on its day with
the windows and records as overrides only, the recorded routes serve of them only four settling
filings' index pages, which the settle step reads (D97), so no other oracle moves, and each window
is the file its filing's index page types as the filing's form."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url, submissions_url
from listinglens.ingestion.payloads.index_page import parse_index_page
from listinglens.reader.settling import read_settling
from listinglens.tools.args import ClassifyPathwayArgs
from listinglens.tools.models_route import ClassifyPathwayResult
from tests import settling_oracles as o
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.index_page_oracles import FORMS
from tests.reading_settle_oracles import ANSWERS, DOCUMENTS
from tests.reading_stack import (
    CIKS,
    DAY,
    READING_CIKS,
    index_page,
    reading_routes,
    window_names,
    window_url,
)
from tests.settle_stack import settle_urls
from tests.tools_stack import NOW, recorded_routes, recorded_service

PHRASES = tuple(dict.fromkeys(phrase.phrase for phrase in o.TABLE))
STARTS = {stem: (NOW if stem in ("cnfinance", "ddc") else DAY) for stem in ANSWERS}


# The 424B4s of four of the listed companies the settling recordings hold, whose index pages were
# recorded with the windows.
FINALS = {
    "aacg": "0001145549-08-000165",
    "agmh": "0001213900-18-002113",
    "aixi": "0001213900-23-019350",
    "luckin": "0001047469-19-003174",
}


def _window(document: o.Document) -> str:
    return f"reading_{document.stem}_{document.filing}_{document.name}"


@pytest.mark.parametrize("document", DOCUMENTS, ids=_window)
def test_each_window_reads_as_its_oracle(document: o.Document) -> None:
    reading = read_settling(
        (EDGAR_FIXTURES_DIR / _window(document)).read_bytes(),
        document.name,
        cik=Cik.parse(CIKS[document.stem]),
        accession=AccessionNumber.parse(document.filing),
        phrases=PHRASES,
    )
    assert reading.not_read is None
    found = [
        (m.phrase, m.match.char_start, m.match.anchor_text, m.quote.char_start, m.quote.anchor_text)
        for m in reading.matches
    ]
    assert found == [
        (m.written.lower(), m.start, m.written, m.quoted, m.quote) for m in document.matches
    ]


def classify(tmp_path: Path, stem: str, *, served: bool = True) -> ClassifyPathwayResult:
    overrides = reading_routes() if served else None
    with recorded_service(tmp_path, overrides=overrides, start=STARTS[stem]) as (service, _, _):
        return service.classify_pathway(ClassifyPathwayArgs(cik=str(CIKS[stem])))


@pytest.mark.parametrize("stem", list(ANSWERS))
def test_each_company_settles_on_its_day_as_its_oracle(tmp_path: Path, stem: str) -> None:
    answer = ANSWERS[stem]
    result = classify(tmp_path, stem)
    route = None if result.route is None else result.route.value
    assert (result.outcome, route, result.stage) == answer[:3]
    settlement = result.settlement
    assert (settlement.status, settlement.text_rules, settlement.reading_rules) == (
        "read",
        "1",
        "1",
    )
    assert settlement.settled is not None and settlement.settled.value == answer.route
    assert result.ipo_header_lookup.status == "not_needed"
    names: dict[str | None, o.Document] = {d.filing: d for d in DOCUMENTS if d.stem == stem}
    shown = []
    for document in settlement.documents:
        assert (document.status, document.error, document.not_read) == ("read", None, None)
        oracle = names[document.filing.accession_no]
        assert document.document == oracle.name
        for found in document.found:
            assert found.status == "calibrated" and found.quote.section_label == "Settling phrase"
            (match,) = [m for m in oracle.matches if m.quoted == found.quote.char_start][:1]
            assert found.quote.anchor_text == match.quote
        shown.append(
            (
                document.filing.accession_no,
                *((f.route.value, f.phrase, f.uses, f.quote.char_start) for f in document.found),
            )
        )
    assert shown == [(s.filing, (s.route, s.phrase, s.uses, s.quoted)) for s in answer.documents]
    assert result.candidates is not None and settlement.settled in result.candidates.routes


def test_the_recorded_routes_serve_no_reading_recording() -> None:
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    reading = {entry["url"] for entry in manifest if entry["file"].startswith("reading_")}
    records = {submissions_url(Cik.parse(cik)) for cik in READING_CIKS.values()}
    assert len(reading) == 65 and len(records) == 3
    # The settle step reads each filing's index page before its document (D97).
    pages = {settle_urls(stem, accession)[0] for stem, accession in FINALS.items()}
    assert (reading | records) & set(recorded_routes()) == pages


@pytest.mark.parametrize("stem", ["cnfinance", "ddc"])
def test_without_the_windows_the_two_listed_companies_keep_todays_answer(
    tmp_path: Path, stem: str
) -> None:
    result = classify(tmp_path, stem, served=False)
    assert (result.outcome, result.stage, result.settlement.status) == (
        "candidates",
        "listed",
        "read",
    )
    assert result.settlement.settled is None
    assert [(d.status, d.error) for d in result.settlement.documents] == [
        ("unavailable", "filing_not_found"),
        ("unavailable", "filing_not_found"),
    ]


@pytest.mark.parametrize("name", window_names())
def test_each_window_is_the_file_its_index_page_types_as_the_form(name: str) -> None:
    """E1: the URL each window was recorded from names the one file the filing's own page types
    as the filing's form."""
    stem, accession = next(
        (d.stem, d.filing) for d in DOCUMENTS if name.startswith(f"reading_{d.stem}_{d.filing}_")
    )
    key = f"{stem}_{accession}"
    listed = parse_index_page(index_page(stem, accession), "u", AccessionNumber.parse(accession))
    (typed,) = [d.filename for d in listed if d.document_type == FORMS[key][0]]
    cik = Cik.parse(CIKS[stem])
    assert window_url(name) == filing_document_url(cik, AccessionNumber.parse(accession), typed)
