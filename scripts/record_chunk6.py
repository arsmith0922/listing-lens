"""The original set (record_fixtures.py with no selector, or chunk6) and the Nasdaq set
(record_fixtures.py nasdaq), moved here so the recorder stays under the line cap (D96). The
writers stay in record_fixtures.py, which the tests patch, so they are handed in, as they are to
record_companyfacts. record_fixtures.py imports this module by bare name, as it does its other
siblings."""

from __future__ import annotations

from typing import Protocol

from record_companyfacts import GE_CIK, LUCKIN_CIK, TRANS_AMERICAN_CIK, WriteFixture
from record_trim import trim_filing_index_page

from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import company_facts_url, nasdaq_listed_url, submissions_url
from listinglens.ingestion.transport import EdgarTransport

# Verified live during chunk 6 planning: real S-1/F-1/overflow/EFTS-boundary cases.
APPLE_CIK = "0000320193"
AIXI_CIK = "0001935172"  # Xiao-I, a Nasdaq-listed US-GAAP 20-F filer
APPLE_ACCESSION_BARE = "000032019323000106"


class WriteRaw(Protocol):
    """record_fixtures.write_raw_fixture: the exact bytes, into the Nasdaq folder when asked."""

    def __call__(self, filename: str, body: bytes, url: str, *, nasdaq: bool = False) -> None: ...


def record_chunk6(transport: EdgarTransport, write_fixture: WriteFixture) -> None:
    submissions_base = "https://data.sec.gov/submissions"
    # Domestic S-1 and FPI F-1 filers, both full, no trim.
    url = f"{submissions_base}/CIK{TRANS_AMERICAN_CIK}.json"
    write_fixture("submissions_trans_american.json", transport.get(url).json(), url, trimmed=False)
    url = f"{submissions_base}/CIK{LUCKIN_CIK}.json"
    write_fixture("submissions_luckin.json", transport.get(url).json(), url, trimmed=False)
    # GE main submissions doc: trim filings.recent, keep filings.files intact.
    url = f"{submissions_base}/CIK{GE_CIK}.json"
    ge_doc = transport.get(url).json()
    ge_doc["filings"]["recent"] = trim_filing_index_page(ge_doc["filings"]["recent"])
    write_fixture("submissions_ge.json", ge_doc, url, trimmed=True)
    # GE's two overflow files, each trimmed the same deterministic way.
    overflow_names = (
        "CIK0000040545-submissions-001.json",
        "CIK0000040545-submissions-002.json",
    )
    for overflow_name in overflow_names:
        url = f"{submissions_base}/{overflow_name}"
        page = transport.get(url).json()
        trimmed_page = trim_filing_index_page(page)
        write_fixture(overflow_name, trimmed_page, url, trimmed=True)
    # Ticker map, trimmed to a deterministic prefix (800KB+ full, no test needs more).
    url = "https://www.sec.gov/files/company_tickers.json"
    tickers = transport.get(url).json()
    trimmed_tickers = {k: tickers[k] for k in list(tickers.keys())[:20]}
    write_fixture("company_tickers.json", trimmed_tickers, url, trimmed=True)

    # Archives index, full, already small.
    apple_cik_bare = APPLE_CIK.lstrip("0")
    url = f"https://www.sec.gov/Archives/edgar/data/{apple_cik_bare}/{APPLE_ACCESSION_BARE}/index.json"
    write_fixture("archives_index_aapl.json", transport.get(url).json(), url, trimmed=False)

    # EFTS pagination boundary pair, both full (already small).
    url = "https://efts.sec.gov/LATEST/search-index?q=%22the%22&forms=10-K&from=9900"
    write_fixture("efts_search_normal.json", transport.get(url).json(), url, trimmed=False)
    url = "https://efts.sec.gov/LATEST/search-index?q=%22the%22&forms=10-K&from=9901"
    write_fixture("efts_search_boundary_error.json", transport.get(url).json(), url, trimmed=False)


def record_nasdaq(transport: EdgarTransport, write_raw_fixture: WriteRaw) -> None:
    """One run, one day, exact bytes. The transport picks the contact-free agent for Nasdaq."""
    cik = Cik.parse(AIXI_CIK)
    for filename, url, is_nasdaq in (
        ("nasdaqlisted.txt", nasdaq_listed_url(), True),
        ("submissions_aixi.json", submissions_url(cik), False),
        ("companyfacts_aixi.json", company_facts_url(cik), False),
    ):
        body = transport.get(url).raise_for_status().content
        write_raw_fixture(filename, body, url, nasdaq=is_nasdaq)
