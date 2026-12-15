"""The companyfacts set (record_fixtures.py companyfacts), moved here so the recorder stays under
the line cap (D88): Trans American and Luckin as the exact bytes the SEC sent, GE trimmed. The
writers and the trim stay in record_fixtures.py, which the tests patch, so they are handed in.
record_fixtures.py imports this module by bare name, as it does its other siblings."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from pydantic import JsonValue

from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import company_facts_url
from listinglens.ingestion.transport import EdgarTransport

TRANS_AMERICAN_CIK = "0001990446"
LUCKIN_CIK = "0001767582"
GE_CIK = "0000040545"

WriteRaw = Callable[[str, bytes, str], None]  # filename, exact bytes, url
Trim = Callable[[dict[str, JsonValue]], dict[str, JsonValue]]  # trim_companyfacts


class WriteFixture(Protocol):
    def __call__(
        self, filename: str, data: JsonValue, url: str, trimmed: bool, *, compact: bool = False
    ) -> None: ...


def record_companyfacts(
    transport: EdgarTransport,
    write_raw_fixture: WriteRaw,
    write_fixture: WriteFixture,
    trim_companyfacts: Trim,
) -> None:
    # Clean domestic issuer and a China FPI: full, exact response bytes.
    url = company_facts_url(Cik.parse(TRANS_AMERICAN_CIK))
    write_raw_fixture("companyfacts_trans_american.json", transport.get(url).content, url)
    url = company_facts_url(Cik.parse(LUCKIN_CIK))
    write_raw_fixture("companyfacts_luckin.json", transport.get(url).content, url)

    # GE: null fy/fp facts, extra taxonomies, odd units. Trimmed deterministically, compact.
    url = company_facts_url(Cik.parse(GE_CIK))
    ge_doc: dict[str, JsonValue] = transport.get(url).json()
    write_fixture(
        "companyfacts_ge_edge.json", trim_companyfacts(ge_doc), url, trimmed=True, compact=True
    )
