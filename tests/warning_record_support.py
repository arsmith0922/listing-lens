"""What the mock serves the warnings selector's tests (D87), and the run's expected files. Each of
the fourteen companies' committed record, with every overflow page it lists, is both committed in
the harness and served as the SEC's live record. Each search page is built from the record's own
rows: a foreign issuer's first 6-K matched by both searches (its cover, its auditor's letter and
an EX-99.2), and every company's first annual report by the going-concern search, beside a hit
outside every record. Every document is about 30 KB of HTML with the anchors in its middle, so
what is kept is a part of it. The helpers that run the selector and read what it wrote are here
too. Nothing here touches the network."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import NamedTuple

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.flags.notice_search import NoticeQuery
from listinglens.flags.warning_search import auditor_query, going_concern_query
from listinglens.ingestion.endpoints import (
    filing_document_url,
    full_text_search_url,
    submissions_overflow_url,
    submissions_url,
)
from listinglens.reader import passage_words as pw
from listinglens.reader.passages import anchor_hits, pieces, sparse
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.efts_pages import hit, page
from tests.form25_record_support import Run, harness_builder

STEMS = {
    "aacg": 1420529, "agmh": 1705402, "aixi": 1935172, "credit_suisse": 1053092,
    "lotus": 1962746, "luckin": 1767582, "cnfinance": 1733868, "ddc": 1808110,
    "trans_american": 1990446, "ge": 40545, "lcaa": 1841024, "puda": 1162747,
    "coinbase": 1679788, "lucid": 1811210,
}  # fmt: skip
ANNUAL = ("20-F", "10-K", "10-K405", "10KSB")
LETTER, RELEASE = "ex16-1.htm", "ex99-2.htm"
GROUPS = {"auditor": pw.AUDITOR_ANCHORS, "going_concern": pw.GOING_CONCERN_ANCHORS}


class Doc(NamedTuple):
    cik: Cik
    accession: AccessionNumber
    name: str
    kind: str  # its file type in the search
    tags: tuple[str, ...]  # the searches that read it, in the manifest's order


def record(stem: str) -> bytes:
    return (EDGAR_FIXTURES_DIR / f"submissions_{stem}.json").read_bytes()


def pages_of(stem: str) -> list[str]:
    return [entry["name"] for entry in json.loads(record(stem))["filings"]["files"]]


def committed() -> dict[str, bytes]:
    """Every record and overflow page, as the repository holds them."""
    held = {f"submissions_{stem}.json": record(stem) for stem in STEMS}
    for stem in STEMS:
        held |= {name: (EDGAR_FIXTURES_DIR / name).read_bytes() for name in pages_of(stem)}
    return held


def _first(stem: str, forms: tuple[str, ...]) -> tuple[AccessionNumber, str] | None:
    """The record's first row of these forms: its accession and primary document."""
    recent = json.loads(record(stem))["filings"]["recent"]
    for at, form in enumerate(recent["form"]):
        if form in forms:
            return AccessionNumber.parse(recent["accessionNumber"][at]), recent["primaryDocument"][
                at
            ]
    return None


def search_url(query: NoticeQuery) -> str:
    return full_text_search_url(query.query, forms=query.forms, ciks=query.ciks)


def documents(stem: str) -> list[Doc]:
    """The documents the run fetches for this company, in the order it fetches them."""
    cik = Cik.parse(STEMS[stem])
    found: list[Doc] = []
    six_k = _first(stem, ("6-K",))
    if six_k is not None:
        accession, cover = six_k
        found += [Doc(cik, accession, cover, "6-K", ("auditor", "going_concern"))]
        found += [Doc(cik, accession, RELEASE, "EX-99.2", ("going_concern",))]
    annual = _first(stem, ANNUAL)
    if annual is not None:
        form = json.loads(record(stem))["filings"]["recent"]["form"]
        accession_list = json.loads(record(stem))["filings"]["recent"]["accessionNumber"]
        kind = form[accession_list.index(annual[0].dashed)]
        found.append(Doc(cik, annual[0], annual[1], kind, ("going_concern",)))
    return found


def auditor_page(stem: str) -> bytes:
    six_k = _first(stem, ("6-K",))
    assert six_k is not None
    accession, cover = six_k
    hits = [
        hit(1, adsh=accession.dashed, name=cover, form="6-K", file_type="6-K"),
        hit(2, adsh=accession.dashed, name=LETTER, form="6-K", file_type="EX-16.1"),
        hit(3, adsh="0009999999-24-000001", name="x.htm", form="6-K", file_type="6-K"),
    ]
    return page(hits, total=len(hits))


def concern_page(stem: str) -> bytes:
    hits = [hit(9, adsh="0009999999-24-000002", name="y.htm", form="20-F", file_type="20-F")]
    for doc in documents(stem):
        kind = doc.kind
        hits.append(hit(1, adsh=doc.accession.dashed, name=doc.name, form=kind, file_type=kind))
    return page(hits, total=len(hits))


def body(doc: Doc) -> bytes:
    filler = b"<p style='margin:0'>" + doc.name.encode() * 3 + b"</p>\r\n"
    side = filler * (15_000 // len(filler))
    middle = (  # two doubt hits and one opinion hit, so a count given to the other anchor shows
        b"<p>Substantial&#160;doubt</span> <span>about its ability; the auditor; presents fairly"
        b"; substantial doubt</p>"
    )
    return b"<html><body>\r\n" + side + middle + b"</p>\r\n" + side + b"</body></html>\r\n"


def anchors(doc: Doc) -> tuple[re.Pattern[bytes], ...]:
    return tuple(anchor for tag in sorted(doc.tags) for anchor in GROUPS[tag])


def kept(doc: Doc) -> bytes:
    full = body(doc)
    return sparse(full, pieces(full, anchors(doc)))


def line(stem: str, doc: Doc) -> str:
    """The run's line for a document: its full size, each anchor's hits by name, what is kept."""
    full, held = body(doc), kept(doc)
    hits = ", ".join(f"{pw.ANCHOR_NAMES[a]} {len(anchor_hits(full, (a,)))}" for a in anchors(doc))
    sizes = f"{len(full):,} bytes, {hits}, {len(held):,} kept"
    return f"{stem}: {doc.accession.dashed} {doc.name}: {sizes}"


def rows(stem: str, form: str) -> list[tuple[str, str]]:
    """The record's recent rows of this form: each accession and primary document."""
    recent = json.loads(record(stem))["filings"]["recent"]
    return [
        (recent["accessionNumber"][at], recent["primaryDocument"][at])
        for at, found in enumerate(recent["form"])
        if found == form
    ]


def file_of(stem: str, doc: Doc) -> str:
    return f"warning_{stem}_{doc.accession.dashed}_{doc.name}"


def served() -> dict[str, bytes]:
    bodies: dict[str, bytes] = {}
    for stem, number in STEMS.items():
        cik = Cik.parse(number)
        bodies[submissions_url(cik)] = record(stem)
        for name in pages_of(stem):
            bodies[submissions_overflow_url(cik, name)] = (EDGAR_FIXTURES_DIR / name).read_bytes()
        if _first(stem, ("6-K",)) is not None:
            bodies[search_url(auditor_query(cik))] = auditor_page(stem)
        if documents(stem):
            bodies[search_url(going_concern_query(cik))] = concern_page(stem)
        for doc in documents(stem):
            bodies[filing_document_url(cik, doc.accession, doc.name)] = body(doc)
    return bodies


def written() -> dict[str, str]:
    """Every file the run writes, with the URL it came from."""
    files: dict[str, str] = {}
    for stem, number in STEMS.items():
        cik = Cik.parse(number)
        if _first(stem, ("6-K",)) is not None:
            files[f"efts_auditor_{stem}.json"] = search_url(auditor_query(cik))
        if documents(stem):
            files[f"efts_going_concern_{stem}.json"] = search_url(going_concern_query(cik))
        for doc in documents(stem):
            files[file_of(stem, doc)] = filing_document_url(cik, doc.accession, doc.name)
    return files


def untouched(harness: Run) -> bool:
    held = sorted(["manifest.json", *committed()])
    return harness.held() == held and (harness.edgar / "manifest.json").read_bytes() == (
        harness.seeded
    )


def refused(harness: Run, capsys: pytest.CaptureFixture[str]) -> str:
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["warnings"])
    assert caught.value.code == 1
    out, err = capsys.readouterr()
    assert "downloaded" not in out and "in all" not in out
    assert untouched(harness)
    return err


def built_refusal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, held: dict[str, bytes]) -> Run:
    """A run over these committed files, refused."""
    harness = harness_builder(tmp_path, monkeypatch)(served(), held)
    with pytest.raises(SystemExit):
        harness.module.main(["warnings"])
    return harness


def manifest(harness: Run) -> dict[str, dict[str, object]]:
    entries = json.loads((harness.edgar / "manifest.json").read_text(encoding="utf-8"))
    return {entry["file"]: entry for entry in entries}
