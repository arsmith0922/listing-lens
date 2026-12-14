"""The recorded warnings documents (D87) as the readers' tests use them: each body rebuilt from its
pieces at its offsets, as the recorder checked it, and each filing's facts as the company's
committed record lists them, with each document's role from the recorded search page. Nothing
here reads a document by the readers' rules."""

from __future__ import annotations

import json
from datetime import date
from functools import cache
from typing import Literal

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader.passages import rebuild
from listinglens.reader.quotes import Where
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.warning_record_support import STEMS

Role = Literal["cover", "release", "other"]
ANNUAL = frozenset({"10-K", "10-K405", "10KSB", "20-F"})


@cache
def _manifest() -> dict[str, dict[str, object]]:
    entries = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_text(encoding="utf-8"))
    return {entry["file"]: entry for entry in entries}


def file_name(stem: str, filing: str, document: str) -> str:
    return f"warning_{stem}_{filing}_{document}"


@cache
def body(stem: str, filing: str, document: str) -> bytes:
    """The document's whole body as the recorder rebuilt it: its pieces at their offsets."""
    name = file_name(stem, filing, document)
    entry = _manifest()[name]
    pieces = entry["pieces"]
    size = entry["full_size"]
    assert isinstance(pieces, list) and isinstance(size, int)
    spans = [(start, start + length) for start, length in pieces]
    return rebuild(size, spans, (EDGAR_FIXTURES_DIR / name).read_bytes())


def recorded(tag: str) -> list[tuple[str, str, str]]:
    """Every recorded document the search with this tag matched: stem, filing and document."""
    found = []
    for name, entry in _manifest().items():
        anchors = entry.get("anchors")
        if name.startswith("warning_") and isinstance(anchors, list) and tag in anchors:
            stem = next(s for s in STEMS if name.startswith(f"warning_{s}_"))
            filing, _, document = name.removeprefix(f"warning_{stem}_").partition("_")
            found.append((stem, filing, document))
    return found


@cache
def _rows(stem: str) -> dict[str, tuple[str, str, str]]:
    record = json.loads((EDGAR_FIXTURES_DIR / f"submissions_{stem}.json").read_text("utf-8"))
    tables = [record["filings"]["recent"]]
    for page in record["filings"]["files"]:
        tables.append(json.loads((EDGAR_FIXTURES_DIR / page["name"]).read_text("utf-8")))
    return {
        accession: (table["form"][at], table["filingDate"][at], table["reportDate"][at])
        for table in tables
        for at, accession in enumerate(table["accessionNumber"])
    }


def filed(stem: str, filing: str) -> date:
    return date.fromisoformat(_rows(stem)[filing][1])


def own_period(stem: str, filing: str) -> date | None:
    """An annual report's period as the record gives it; a 6-K has none."""
    form, _, report = _rows(stem)[filing]
    return date.fromisoformat(report) if form in ANNUAL else None


@cache
def _types(stem: str) -> dict[tuple[str, str], str]:
    page = json.loads((EDGAR_FIXTURES_DIR / f"efts_auditor_{stem}.json").read_text("utf-8"))
    types = {}
    for hit in page["hits"]["hits"]:
        accession, _, document = hit["_id"].partition(":")
        types[(accession, document)] = hit["_source"]["file_type"]
    return types


def role(stem: str, filing: str, document: str) -> Role:
    """The document's role by its type in the recorded auditor search: the 6-K's cover, a
    release (an EX-99), or another exhibit."""
    kind = _types(stem)[(filing, document)]
    return "cover" if kind == "6-K" else "release" if kind.startswith("EX-99") else "other"


def where(stem: str, filing: str, document: str) -> Where:
    return Where(Cik.parse(STEMS[stem]), AccessionNumber.parse(filing), document)
