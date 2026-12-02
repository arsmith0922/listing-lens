from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from urllib.parse import urlencode

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.allowlist import NASDAQ_TRADER_HOST, assert_allowed

_DATA_SEC_GOV = "https://data.sec.gov"
_WWW_SEC_GOV = "https://www.sec.gov"
_EFTS_SEC_GOV = "https://efts.sec.gov"
_NASDAQ_TRADER = "https://" + NASDAQ_TRADER_HOST

_DOCUMENT_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# An XML form's record names its rendering, xsl{style}/{name}, which EDGAR serves for every XML
# form; the raw document is {name} (D81). Form-agnostic, so ingestion holds no form literal (D14).
_RAW_DOCUMENT_PATTERN = re.compile(r"(?:xsl[A-Za-z0-9_]+/)?([A-Za-z0-9][A-Za-z0-9._-]*)")


def submissions_url(cik: Cik) -> str:
    url = f"{_DATA_SEC_GOV}/submissions/CIK{cik.padded}.json"
    assert_allowed(url)
    return url


def submissions_overflow_url(cik: Cik, name: str) -> str:
    """Overflow file names come from upstream JSON, so they must match this CIK's exact shape."""
    if not re.fullmatch(rf"CIK{cik.padded}-submissions-[0-9]{{3}}\.json", name):
        raise InputValidationError(field="overflow_file_name", value=name)
    url = f"{_DATA_SEC_GOV}/submissions/{name}"
    assert_allowed(url)
    return url


def company_facts_url(cik: Cik) -> str:
    url = f"{_DATA_SEC_GOV}/api/xbrl/companyfacts/CIK{cik.padded}.json"
    assert_allowed(url)
    return url


def company_tickers_url() -> str:
    url = f"{_WWW_SEC_GOV}/files/company_tickers.json"
    assert_allowed(url)
    return url


def nasdaq_listed_url() -> str:
    """Nasdaq's listed-securities directory. A fixed URL: no argument can reach it."""
    url = f"{_NASDAQ_TRADER}/dynamic/SymDir/nasdaqlisted.txt"
    assert_allowed(url)
    return url


def filing_directory_url(cik: Cik, accession: AccessionNumber) -> str:
    url = f"{_WWW_SEC_GOV}/Archives/edgar/data/{cik.bare}/{accession.bare}/"
    assert_allowed(url)
    return url


def filing_index_url(cik: Cik, accession: AccessionNumber) -> str:
    url = f"{_WWW_SEC_GOV}/Archives/edgar/data/{cik.bare}/{accession.bare}/index.json"
    assert_allowed(url)
    return url


def document_name(name: str) -> str:
    """A document name from upstream (an Archives index, a full-text search hit) is untrusted, so
    only a plain file name passes (D23); anything else is refused before it can become a URL."""
    if not _DOCUMENT_NAME_PATTERN.fullmatch(name):
        raise InputValidationError(field="document_name", value=name)
    return name


def filing_document_url(cik: Cik, accession: AccessionNumber, filename: str) -> str:
    """Document names come from the Archives index (untrusted), so only a plain file name passes."""
    name = document_name(filename)
    url = f"{_WWW_SEC_GOV}/Archives/edgar/data/{cik.bare}/{accession.bare}/{name}"
    assert_allowed(url)
    return url


def raw_document_name(listed: str) -> str:
    """The raw document behind a primary document the submissions record names: the name itself
    when it is a plain file name, or the name after exactly one xsl{style}/ rendering prefix.
    Anything else is refused: the name is filer-supplied and becomes a URL."""
    match = _RAW_DOCUMENT_PATTERN.fullmatch(listed)
    if match is None:
        raise InputValidationError(field="primary_document", value=listed)
    return match.group(1)


def full_text_search_url(
    query: str,
    *,
    forms: frozenset[str] = frozenset(),
    ciks: Sequence[Cik] = (),
    start_date: date | None = None,
    end_date: date | None = None,
    from_offset: int = 0,
) -> str:
    """EFTS's search URL. ciks keeps only the filings of those companies (D84), each sent as its
    ten-digit CIK, sorted and joined by commas. No size is sent: EFTS's default of 100 a page is
    what the repository's arithmetic assumes (D24)."""
    params: dict[str, str] = {"q": query}
    if forms:
        params["forms"] = ",".join(sorted(forms))
    if ciks:
        params["ciks"] = ",".join(sorted({cik.padded for cik in ciks}))
    if start_date is not None or end_date is not None:
        params["dateRange"] = "custom"
        if start_date is not None:
            params["startdt"] = start_date.isoformat()
        if end_date is not None:
            params["enddt"] = end_date.isoformat()
    if from_offset:
        params["from"] = str(from_offset)
    url = f"{_EFTS_SEC_GOV}/LATEST/search-index?{urlencode(params)}"
    assert_allowed(url)
    return url
