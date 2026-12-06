"""What the mock serves the settling selector's tests (D86): the SEC's ticker file, Spotify's
record made from Coinbase's with an overflow page and Amplitude's from Xiao-I's, and for each case
the route layer plans, each document's index and main document and each statement's index and
header. Also the changes a test makes to what is served or committed. Nothing touches the
network."""

from __future__ import annotations

import json
from collections.abc import Callable
from types import ModuleType

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import (
    company_tickers_url,
    filing_document_url,
    filing_index_url,
    submissions_overflow_url,
    submissions_url,
)
from listinglens.ingestion.payloads.header import header_document_name
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.notice_record_support import renamed

SPOTIFY, AMPLITUDE, COINBASE = (Cik.parse(c) for c in (1639920, 1866692, 1679788))
SPOTIFY_PAGE, COINBASE_PAGE = (f"CIK{c.padded}-submissions-001.json" for c in (SPOTIFY, COINBASE))
CB, LC, LO, LK = (f"submissions_{s}.json" for s in ("coinbase", "lcaa", "lotus", "luckin"))
AMP, SP = "Amplitude, Inc.", "Spotify Technology S.A."
STEMS = ("aacg", "agmh", "aixi", "luckin", "trans_american", "coinbase", "lcaa", "lotus")
COMMITTED = {
    name: (EDGAR_FIXTURES_DIR / name).read_bytes()
    for name in (*(f"submissions_{stem}.json" for stem in STEMS), COINBASE_PAGE)
}
TICKERS = b'{"0":{"cik_str":1639920,"ticker":"SPOT"},"1":{"cik_str":1866692,"ticker":"AMPL"}}'
Change = Callable[[dict[str, bytes], dict[str, bytes]], None]  # on the bodies and the committed


def _index(cik: Cik, accession: AccessionNumber, *names: str) -> bytes:
    held = (*names, header_document_name(accession), "ex1-1.htm")
    items = ",".join(f'{{"last-modified":"x","name":"{n}","type":"t","size":""}}' for n in held)
    folder = f"/Archives/edgar/data/{cik.bare}/{accession.bare}"
    return f'{{"directory":{{"item":[{items}] ,\r\n "name":"{folder}","parent-dir":"x"}}}}'.encode()


def served(settling: ModuleType) -> tuple[dict[str, bytes], list[tuple[str, str]]]:
    """What the mock serves, and each file the run writes, in order, with its URL."""
    page = submissions_overflow_url(SPOTIFY, SPOTIFY_PAGE)
    bodies = {
        company_tickers_url(): TICKERS,
        submissions_url(SPOTIFY): renamed(CB, SPOTIFY.padded, SP, (SPOTIFY_PAGE,)),
        page: COMMITTED[COINBASE_PAGE],
        submissions_url(AMPLITUDE): renamed("submissions_aixi.json", AMPLITUDE.padded, AMP),
    }
    written = [("submissions_spotify.json", submissions_url(SPOTIFY)), (SPOTIFY_PAGE, page)]
    written += [("submissions_amplitude.json", submissions_url(AMPLITUDE))]
    for case in settling.CASES:
        cik = Cik.parse(case.cik)
        held = bodies if case.words else settling._committed_record(case, COMMITTED.get)
        try:
            plan = settling.plan_of(case, held)
        except settling.Refused:  # then the run refuses it too
            continue
        for doc in plan.documents:
            index_url = filing_index_url(cik, doc.accession)
            url = filing_document_url(cik, doc.accession, doc.raw)
            bodies[index_url] = _index(cik, doc.accession, doc.raw)
            bodies[url] = f"<html><body>\r\n<p>{doc.raw}</p>\r\n</body></html>\r\n".encode()
            written += [(doc.listing, index_url), (doc.name, url)]
        for accession in plan.statements:
            index_url = filing_index_url(cik, accession)
            bodies.setdefault(index_url, _index(cik, accession, "main.htm"))
            name = f"settling_index_{case.stem}_{accession.dashed}.json"
            written += [] if name in dict(written) else [(name, index_url)]
            url = filing_document_url(cik, accession, header_document_name(accession))
            bodies[url] = f"<HTML><HEAD><TITLE>{accession.dashed}</TITLE></HEAD></HTML>".encode()
            written.append((f"settling_header_{case.stem}_{accession.dashed}.html", url))
    return bodies, written


def _set(url: str, body: bytes | None, *, committed: bool = False) -> Change:
    """Serve body at url, or a committed fixture by that name, or take either away."""

    def change(bodies: dict[str, bytes], held: dict[str, bytes]) -> None:
        target = held if committed else bodies
        if body is None:
            del target[url]
        else:
            target[url] = body

    return change


def _primary(stem: str, accession: str, listed: str) -> Change:
    def change(_: dict[str, bytes], committed: dict[str, bytes]) -> None:
        record = json.loads(committed[f"submissions_{stem}.json"])
        recent = record["filings"]["recent"]
        recent["primaryDocument"][recent["accessionNumber"].index(accession)] = listed
        committed[f"submissions_{stem}.json"] = json.dumps(record).encode()

    return change


def _as(source: str, cik: Cik, name: str) -> Change:
    return _set(submissions_url(cik), renamed(source, cik.padded, name))


LATER = "0001047469-21-000560"  # an S-1/A added to L Catterton's entry, after its cutoff


def _later_amendment(_: dict[str, bytes], committed: dict[str, bytes]) -> None:
    """L Catterton's role statement's row again, as filed 2021-03-10, the day of its EFFECT."""
    record = json.loads(committed[LC])
    recent = record["filings"]["recent"]
    at = recent["accessionNumber"].index("0001047469-21-000542")
    for values in recent.values():
        values.insert(at, values[at])
    recent["accessionNumber"][at], recent["filingDate"][at] = LATER, "2021-03-10"
    recent["acceptanceDateTime"][at] = "2021-03-10T09:00:00.000Z"
    committed[LC] = json.dumps(record).encode()
