"""What the mock serves the notices selector's tests (D84), and the run's expected files: the SEC's
ticker file; each company's submissions record (the six committed ones as recorded, CNFinance's
and DDC's made from Xiao-I's and Coinbase's with their own CIK and name, DDC's with an overflow
page); each company's search page at the exact URL the query builder makes; and every document
the plan reads, as bytes a parse and re-serialize would change (odd spacing, CRLF). The search
pages are built from each record's first 6-K, so what is chosen follows from the real records.
Nothing here touches the network."""

from __future__ import annotations

import json
from typing import NamedTuple

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.flags.notice_search import notice_query
from listinglens.ingestion.endpoints import (
    company_tickers_url,
    filing_document_url,
    full_text_search_url,
    submissions_overflow_url,
    submissions_url,
)
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.efts_pages import hit, page


class Company(NamedTuple):
    stem: str
    cik: Cik
    record: bytes  # the submissions record served
    matched: tuple[str, ...]  # the file types its search matches in its first 6-K


DDC_PAGE = "CIK0001808110-submissions-001.json"


def _fixture(name: str) -> bytes:
    return (EDGAR_FIXTURES_DIR / name).read_bytes()


def renamed(source: str, cik: str, name: str, pages: tuple[str, ...] = ()) -> bytes:
    """A committed record under another company's CIK and name, listing these overflow pages."""
    record = json.loads(_fixture(source))
    record["cik"], record["name"], record["formerNames"] = cik, name, []
    record["filings"]["files"] = [
        {"name": page, "filingCount": 1, "filingFrom": "2016-07-21", "filingTo": "2022-05-08"}
        for page in pages
    ]
    return (json.dumps(record) + "\r\n").encode()


COMPANIES = (
    Company("aacg", Cik.parse(1420529), _fixture("submissions_aacg.json"), ("EX-99.1",)),
    Company("agmh", Cik.parse(1705402), _fixture("submissions_agmh.json"), ("6-K", "EX-99.1")),
    Company("aixi", Cik.parse(1935172), _fixture("submissions_aixi.json"), ("6-K",)),
    Company("credit_suisse", Cik.parse(1053092), _fixture("submissions_credit_suisse.json"), ()),
    Company("lotus", Cik.parse(1962746), _fixture("submissions_lotus.json"), ("EX-99.1", "6-K")),
    Company("luckin", Cik.parse(1767582), _fixture("submissions_luckin.json"), ("EX-99.1",)),
    Company(
        "cnfinance",
        Cik.parse(1733868),
        renamed("submissions_aixi.json", "0001733868", "CNFinance Holdings Ltd."),
        ("EX-99.1",),
    ),
    Company(
        "ddc",
        Cik.parse(1808110),
        renamed("submissions_lotus.json", "0001808110", "DDC Enterprise Ltd", (DDC_PAGE,)),
        ("6-K",),
    ),
)
CS_PAGES = tuple(f"CIK0001053092-submissions-{n:03d}.json" for n in range(1, 23))
TICKERS = json.dumps(
    {
        "0": {"cik_str": 1733868, "ticker": "CNF", "title": "CNFinance Holdings Ltd."},
        "1": {"cik_str": 1808110, "ticker": "DDC", "title": "DDC Enterprise Ltd"},
    }
).encode()


def first_six_k(company: Company) -> tuple[AccessionNumber, str]:
    """The record's first 6-K row: its accession and its primary document, the cover."""
    recent = json.loads(company.record)["filings"]["recent"]
    at = recent["form"].index("6-K")
    return AccessionNumber.parse(recent["accessionNumber"][at]), recent["primaryDocument"][at]


def search_url(company: Company) -> str:
    query = notice_query(company.cik)
    return full_text_search_url(query.query, forms=query.forms, ciks=query.ciks)


def documents(company: Company) -> list[tuple[str, str]]:
    """The matched documents, as (name, file type), in the order the search gives them."""
    if not company.matched:
        return []
    _, cover = first_six_k(company)
    names = {"6-K": cover, "EX-99.1": f"ex99-1_{company.stem}.htm"}
    return [(names[kind], kind) for kind in company.matched]


def search_page(company: Company) -> bytes:
    if not company.matched:
        return page([])
    accession, _ = first_six_k(company)
    hits = [
        hit(n, adsh=accession.dashed, name=name, form="6-K", file_type=kind, cik=company.cik.padded)
        for n, (name, kind) in enumerate(documents(company))
    ]
    stray = hit(9, adsh="0009999999-26-000001", name="x.htm", form="6-K", file_type="6-K")
    return page([*hits, stray], total=len(hits) + 1)  # the stray is outside every record


def document(company: Company, name: str) -> bytes:
    return f"<html><body>\r\n<p>{company.stem}  {name}</p>\r\n</body></html>\r\n".encode()


def written(company: Company) -> list[tuple[str, str]]:
    """The files the run writes for this company, in order, with the URL each came from."""
    files = [(f"efts_notices_{company.stem}.json", search_url(company))]
    if company.stem in ("cnfinance", "ddc"):
        files.append((f"submissions_{company.stem}.json", submissions_url(company.cik)))
    if company.stem == "ddc":
        files.append((DDC_PAGE, submissions_overflow_url(company.cik, DDC_PAGE)))
    accession, _ = first_six_k(company) if company.matched else (None, "")
    chosen = sorted(documents(company), key=lambda doc: doc[1] != "EX-99.1")  # the exhibit first
    for name, _ in chosen:
        assert accession is not None
        url = filing_document_url(company.cik, accession, name)
        files.append((f"notice_{company.stem}_{accession.dashed}_{name}", url))
    return files


WRITTEN = [file for company in COMPANIES for file in written(company)]


def served() -> dict[str, bytes]:
    bodies: dict[str, bytes] = {company_tickers_url(): TICKERS}
    for company in COMPANIES:
        bodies[submissions_url(company.cik)] = company.record
        bodies[search_url(company)] = search_page(company)
        if company.matched:
            accession, _ = first_six_k(company)
            for name, _ in documents(company):
                bodies[filing_document_url(company.cik, accession, name)] = document(company, name)
    cs = COMPANIES[3].cik
    for name in CS_PAGES:
        bodies[submissions_overflow_url(cs, name)] = _fixture(name)
    ddc = COMPANIES[7].cik
    bodies[submissions_overflow_url(ddc, DDC_PAGE)] = _fixture("CIK0001679788-submissions-001.json")
    return bodies
