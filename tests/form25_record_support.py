"""What the mock serves the form25 selector's tests (D81), and the harness that runs the real
record_fixtures.py against it: the committed submissions records the run checks its examples
against, then for each of the six Form 25s its index under the company's own CIK and the raw
document that index lists, each as bytes a parse and re-serialize would change (odd spacing, CRLF,
a BOM). Nothing here touches the network."""

from __future__ import annotations

import json
from pathlib import Path
from types import ModuleType
from typing import NamedTuple, Protocol

import httpx
import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url, filing_index_url
from listinglens.ingestion.transport import EdgarTransport
from tests.conftest import FakeClock
from tests.test_scripts_record_fixtures import _load_script_module

CONTACT = "secret.person@example.com"
XSL = "xslF25X02/primary_doc.xml"
SEEDED = [
    {"file": "a.json", "fetched_at": "2026-01-01T00:00:00+00:00", "sha256": "0" * 64, "url": "u1"},
    {"file": "b.json", "fetched_at": "2026-01-02T00:00:00+00:00", "sha256": "1" * 64, "url": "u2"},
]


class Example(NamedTuple):
    stem: str
    cik: Cik
    accession: AccessionNumber
    form: str
    listed: str
    record: str
    raw: str  # the document the index lists and the run fetches
    written: str  # the document's fixture name


def _example(stem: str, cik: int, accession: str, form: str, listed: str, record: str) -> Example:
    raw = listed.rsplit("/", 1)[-1]
    suffix = raw[raw.rindex(".") :]
    parsed = AccessionNumber.parse(accession)
    return Example(
        stem, Cik.parse(cik), parsed, form, listed, record, raw, f"form25_{stem}{suffix}"
    )


EXAMPLES = (
    _example("lucid_25", 1811210, "0001104659-21-095409", "25", "tm2120294d7_25.htm",
             "submissions_lucid.json"),
    _example("lucid_25nse", 1811210, "0001354457-21-001150", "25-NSE", XSL,
             "submissions_lucid.json"),
    _example("lcaa_25nse", 1841024, "0001354457-24-000106", "25-NSE", XSL,
             "submissions_lcaa.json"),
    _example("luckin_25nse", 1767582, "0001354457-20-000301", "25-NSE", XSL,
             "submissions_luckin.json"),
    _example("puda_25nse", 1162747, "0001143313-11-000114", "25-NSE", XSL,
             "submissions_puda.json"),
    _example("credit_suisse_25nse", 1053092, "0001143362-23-000495", "25-NSE", XSL,
             "submissions_credit_suisse.json"),
)  # fmt: skip
RECORDS = sorted({example.record for example in EXAMPLES})
# Each file the run writes, in the order it writes them, with the URL it came from.
WRITTEN = [
    pair
    for e in EXAMPLES
    for pair in (
        (f"archives_index_{e.stem}.json", filing_index_url(e.cik, e.accession)),
        (e.written, filing_document_url(e.cik, e.accession, e.raw)),
    )
]


def record(rows: list[tuple[str, str, str]]) -> bytes:
    """A committed submissions record holding these rows (accession, form, primary document)."""
    columns = {
        "accessionNumber": [row[0] for row in rows],
        "form": [row[1] for row in rows],
        "primaryDocument": [row[2] for row in rows],
    }
    return (json.dumps({"cik": "x", "filings": {"recent": columns}}) + "\n").encode()


def records() -> dict[str, bytes]:
    """Every committed record, each with its examples' rows and a 10-K."""
    held: dict[str, bytes] = {}
    for name in RECORDS:
        rows = [(e.accession.dashed, e.form, e.listed) for e in EXAMPLES if e.record == name]
        held[name] = record([*rows, ("0000000000-26-000001", "10-K", "k.htm")])
    return held


def index(example: Example, names: tuple[str, ...] | None = None) -> bytes:
    listed = (example.raw, f"{example.accession.dashed}.txt") if names is None else names
    items = ",".join(
        f'{{"last-modified":"2021-10-12 16:08:19","name":"{name}","type":"text.gif","size":""}}'
        for name in listed
    )
    folder = f"/Archives/edgar/data/{example.cik.bare}/{example.accession.bare}"
    tail = f'"parent-dir":"/Archives/edgar/data/{example.cik.bare}"'
    return f'{{"directory":{{"item":[{items}] ,\r\n "name":"{folder}",{tail}}}}}\r\n'.encode()


def document(example: Example) -> bytes:
    """An HTML cover that prints the rule, or an XML form (Credit Suisse's after a BOM)."""
    if example.raw.endswith(".htm"):
        return b"<html><body>\r\n<p>&#9746; 17 CFR 240.12d2-2(c)</p>\r\n</body></html>\r\n"
    bom = "\ufeff\r\n" if example.stem == "credit_suisse_25nse" else ""
    xml = f'{bom}<?xml version="1.0"?>\r\n<edgarSubmission><x>{example.stem}</x></edgarSubmission>'
    return xml.encode()


def served() -> dict[str, bytes]:
    bodies: dict[str, bytes] = {}
    for example in EXAMPLES:
        bodies[filing_index_url(example.cik, example.accession)] = index(example)
        url = filing_document_url(example.cik, example.accession, example.raw)
        bodies[url] = document(example)
    return bodies


def sized(total: int) -> dict[str, bytes]:
    """The served files, with Lucid's HTML cover padded so all of them come to total."""
    bodies = served()
    padded = WRITTEN[1][1]
    others = sum(len(bodies[url]) for _, url in WRITTEN if url != padded)
    bodies[padded] = bodies[padded] + b" " * (total - others - len(bodies[padded]))
    return bodies


def _rows(record: str, change: tuple[str, str, str] | None) -> list[tuple[str, str, str]]:
    rows = [(e.accession.dashed, e.form, e.listed) for e in EXAMPLES if e.record == record]
    return rows if change is None else [change if r[0] == change[0] else r for r in rows]


LCAA, LUCKIN, PUDA = EXAMPLES[2], EXAMPLES[3], EXAMPLES[4]
# A committed record that does not list an example as given: the record, its rows (None when
# it is not committed), and what the run says.
UNLISTED = {
    "not_committed": (
        "submissions_credit_suisse.json",
        None,
        "credit_suisse_25nse: submissions_credit_suisse.json is not committed",
    ),
    "absent": (
        LCAA.record,
        [],
        f"lcaa_25nse: submissions_lcaa.json lists {LCAA.accession.dashed} 0 times",
    ),
    "twice": (
        LCAA.record,
        _rows(LCAA.record, None) * 2,
        f"lcaa_25nse: submissions_lcaa.json lists {LCAA.accession.dashed} 2 times",
    ),
    "another_form": (
        LUCKIN.record,
        _rows(LUCKIN.record, (LUCKIN.accession.dashed, "25", XSL)),
        f"luckin_25nse: submissions_luckin.json has {LUCKIN.accession.dashed} as 25 '{XSL}'",
    ),
    "another_document": (
        PUDA.record,
        _rows(PUDA.record, (PUDA.accession.dashed, "25-NSE", "primary_doc.xml")),
        f"puda_25nse: submissions_puda.json has {PUDA.accession.dashed} as 25-NSE "
        "'primary_doc.xml'",
    ),
}

# A document the run refuses: its place in WRITTEN, the bytes served, and what the run says.
SCANS = {
    "not_utf8": (3, b'<?xml version="1.0"?>\r\n<x>\xff\xfe</x>', "primary_doc.xml is not UTF-8"),
    "no_declaration": (
        7,
        b"<html><body><img src='scan.gif'></body></html>",
        "primary_doc.xml does not begin with an XML declaration",
    ),
    "a_cover_without_the_rule": (
        1,
        b"<html><body><img src='scan.gif'></body></html>",
        "tm2120294d7_25.htm does not print 12d2-2, as a Form 25 cover does",
    ),
    "empty": (9, b"", "primary_doc.xml is empty"),
}


def missing(at: int) -> str:
    """What the run says when the file at this place in WRITTEN is 404."""
    example = EXAMPLES[at // 2]
    if at % 2 == 0:
        return f"not recorded: {example.stem}: no index under CIK {example.cik.padded}\n"
    return f"not recorded: {example.stem}: {example.raw} is 404\n"


class _FakeSettings:
    sec_edgar_contact = CONTACT


class Run:
    def __init__(self, module: ModuleType, root: Path, bodies: dict[str, bytes]) -> None:
        self.module = module
        self.edgar = root / "edgar"
        self.nasdaq = root / "nasdaq"
        self.bodies = bodies
        self.statuses: dict[str, int] = {}  # a status other than 200 or 404 for a URL
        self.seen: list[httpx.Request] = []
        self.seeded = b""  # the manifest's bytes before the run

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        url = str(request.url)
        body = self.bodies.get(url)
        status = self.statuses.get(url, 404 if body is None else 200)
        return httpx.Response(status, content=b"not found" if body is None else body)

    def transport(self, contact: str, clock: FakeClock) -> EdgarTransport:
        return EdgarTransport(contact, transport=httpx.MockTransport(self.handler), clock=clock)

    def asked(self) -> list[str]:
        return [str(request.url) for request in self.seen]

    def held(self) -> list[str]:
        return sorted(path.name for path in self.edgar.iterdir())

    def untouched(self, *kept: str) -> bool:
        """Nothing written but the committed records and the files kept, and the manifest exactly
        as it was."""
        same = (self.edgar / "manifest.json").read_bytes() == self.seeded
        committed = [name for name in RECORDS if (self.edgar / name).exists()]
        return self.held() == sorted(["manifest.json", *committed, *kept]) and same


class Builder(Protocol):
    def __call__(
        self, bodies: dict[str, bytes], committed: dict[str, bytes] | None = None
    ) -> Run: ...


def harness_builder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Builder:
    def _build(bodies: dict[str, bytes], committed: dict[str, bytes] | None = None) -> Run:
        module = _load_script_module()
        harness = Run(module, tmp_path, bodies)
        harness.edgar.mkdir()
        (harness.edgar / "manifest.json").write_text(
            json.dumps(SEEDED, indent=2, sort_keys=True), encoding="utf-8", newline="\n"
        )
        harness.seeded = (harness.edgar / "manifest.json").read_bytes()
        for name, body in (records() if committed is None else committed).items():
            (harness.edgar / name).write_bytes(body)
        monkeypatch.setattr(module, "FIXTURES_DIR", harness.edgar)
        monkeypatch.setattr(module, "MANIFEST_PATH", harness.edgar / "manifest.json")
        monkeypatch.setattr(module, "NASDAQ_DIR", harness.nasdaq)
        monkeypatch.setattr(module, "NASDAQ_MANIFEST_PATH", harness.nasdaq / "manifest.json")
        monkeypatch.setattr(module, "MANIFEST", [])
        monkeypatch.setattr(module, "NASDAQ_MANIFEST", [])
        monkeypatch.setattr(module, "Settings", _FakeSettings)
        monkeypatch.setattr(module, "EdgarTransport", harness.transport)
        monkeypatch.setattr(module, "RealClock", FakeClock)
        monkeypatch.setenv("LISTINGLENS_ALLOW_NETWORK", "1")
        return harness

    return _build
