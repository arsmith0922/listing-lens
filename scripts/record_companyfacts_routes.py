"""Coinbase's and Lotus's companyfacts (D88), which scripts/record_fixtures.py records with its
companyfacts_routes selector: the two route companies whose financials the memo now reads, as the
exact bytes the SEC sent, and nothing else (their submissions records are recorded already). Both
documents are fetched and checked before either is written, and nothing at all is written unless
neither file exists already and each document answered 200, holds at most 3,000,000 bytes, and is
a JSON object whose cik is the one asked for. A refusal is one fixed line naming the company and
the reason. It lives here so the recorder stays under the line cap, and record_fixtures.py imports
it by bare name and hands it its writer and its look at the committed fixtures."""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable
from typing import NamedTuple, NoReturn

from pydantic import JsonValue, TypeAdapter, ValidationError

from listinglens.core.errors import IngestionError
from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import company_facts_url
from listinglens.ingestion.payloads.companyfacts import CikNumber
from listinglens.ingestion.transport import EdgarTransport


class Company(NamedTuple):
    stem: str
    cik: str


COMPANIES = (Company("coinbase", "0001679788"), Company("lotus", "0001962746"))
CAP = 3_000_000  # bytes a document, above which Austin and the architect rule on a trim

WriteRaw = Callable[[str, bytes, str], None]  # filename, exact bytes, url
Committed = Callable[[str], bytes | None]  # a committed fixture's bytes, or None
_CIK: TypeAdapter[int] = TypeAdapter(CikNumber)  # the reader's own rule: an int or a digit string


def filename(company: Company) -> str:
    return f"companyfacts_{company.stem}.json"


def _stop(company: Company, reason: str) -> NoReturn:
    print(f"not recorded: {company.stem}: {reason}", file=sys.stderr)
    raise SystemExit(1)


def _problem(company: Company, status: int, body: bytes) -> str | None:
    """Why one fetched document is refused, or None when it passes every check."""
    if status != 200:
        return f"the SEC answered {status}, not 200"
    if len(body) > CAP:
        return f"{len(body):,} bytes, over the {CAP:,}-byte cap"
    try:
        document: JsonValue = json.loads(body)
    except ValueError:  # not JSON, or not text
        document = None
    if not isinstance(document, dict):
        return "the document is not a JSON object"
    try:
        held = _CIK.validate_python(document.get("cik"))
    except ValidationError:
        held = None
    if held != Cik.parse(company.cik).value:
        return f"its cik is not {company.cik}"
    return None


def _fetch(transport: EdgarTransport, company: Company) -> tuple[str, bytes]:
    """One document's URL and exact bytes, once every check on it has passed."""
    url = company_facts_url(Cik.parse(company.cik))
    try:
        response = transport.get(url)
    except IngestionError as error:
        _stop(company, f"the fetch failed ({type(error).__name__})")
    problem = _problem(company, response.status_code, response.content)
    if problem is not None:
        _stop(company, problem)
    return url, response.content


def record_companyfacts_routes(
    transport: EdgarTransport, write_raw: WriteRaw, committed: Committed
) -> tuple[int, int]:
    """Refuse if either file exists, then fetch and check both documents, and only then write
    each as the exact bytes the SEC sent. Returns how many files were written and their bytes in
    all (the manifest aside)."""
    for company in COMPANIES:
        if committed(filename(company)) is not None:
            _stop(company, f"{filename(company)} exists already")
    fetched: list[tuple[str, str, bytes]] = []
    for company in COMPANIES:  # both fetched and checked before either is written
        url, body = _fetch(transport, company)
        fetched.append((filename(company), url, body))
    for name, url, body in fetched:
        write_raw(name, body, url)
    for name, _, body in fetched:
        print(f"{name}: {len(body):,} bytes, sha256 {hashlib.sha256(body).hexdigest()}")
    return len(fetched), sum(len(body) for _, _, body in fetched)
