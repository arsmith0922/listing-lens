"""The statement recordings (D97) as routes: Fitness Fanatics' record, the 18 index pages and the
nine main documents, each at the exact URL it was recorded from, as the manifest lists it. A main
document over 400,000 bytes was committed as its first part only, and that part is what is served.
Also the whole prospectuses, for a test that reads one to its end. Nothing merges them into the
recorded routes, so no oracle that reads those moves. Last, a hand-built offering settled by the
real settle step, and the read step run on it."""

from __future__ import annotations

import json
import lzma
from collections.abc import Mapping
from functools import cache
from typing import Final, NamedTuple

from listinglens.core.errors import IngestionError
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import Cik
from listinglens.routes.document import NotRead
from listinglens.routes.models import RouteResult, SettlingDocument
from listinglens.routes.statements import earlier_statements
from listinglens.tools.project_route import NOT_NEEDED
from listinglens.tools.settle_step import SettleStep, settle_step
from listinglens.tools.statement_step import DocumentNotRead, StatementRead, statement_step
from tests.conftest import EDGAR_FIXTURES_DIR, Route
from tests.routes_records import classify, hand, row
from tests.routes_support import HAND
from tests.settle_stack import RecordedDocuments, filed
from tests.test_tools_step_back import CO

Served = Mapping[str, bytes | IngestionError]
Answer = StatementRead | DocumentNotRead | NotRead

_CIK: Final = Cik.parse(2065232)
FITNESS: Final = ResolvedCompany(
    cik=_CIK, issuer_name="Fitness Fanatics Ltd", ref=CompanyRef(cik=_CIK)
)
FITNESS_RECORD: Final = "submissions_fitness_fanatics.json"


@cache
def _recorded() -> dict[str, str]:
    """Each recording's file name and the URL it was fetched from."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {
        entry["file"]: entry["url"]
        for entry in manifest
        if entry["file"] == FITNESS_RECORD or entry["file"].startswith("statement_")
    }


def statement_url(name: str) -> str:
    """The URL the recording with this file name was fetched from."""
    return _recorded()[name]


def statement_routes() -> dict[str, Route]:
    return {url: (EDGAR_FIXTURES_DIR / name).read_bytes() for name, url in _recorded().items()}


def whole_routes(cik: int) -> dict[str, Route]:
    """The company's whole prospectuses, each at the URL it was fetched from, in place of the
    first part the other recordings serve there. None for a company that has none."""
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {
        entry["url"]: lzma.decompress((EDGAR_FIXTURES_DIR / entry["file"]).read_bytes())
        for entry in manifest
        if entry["file"].startswith("whole_") and f"/data/{cik}/" in entry["url"]
    }


class Case(NamedTuple):
    """A hand-built offering as classify_pathway leaves it: what its filings serve, its result
    before and after the settle step, that step, and the earlier statements the step was given."""

    served: Served
    before: RouteResult
    result: RouteResult
    step: SettleStep
    earlier: tuple[SettlingDocument, ...]


@cache
def case(*statements: bytes, final: bytes | None = None, name: str = "main.htm") -> Case:
    """Statements 1, 2 and on, a month apart, and with a final prospectus filing 9."""
    rows = [
        row(n, "S-1" if n == 1 else "S-1/A", f"2026-0{n}-05", "333-1", doc="ex5-1.htm")
        for n in range(1, len(statements) + 1)
    ]
    bodies = list(statements)
    if final is not None:
        effect = row(8, "EFFECT", "2026-06-01", "333-1", items="S-1,,2026-06-01 16:00:00")
        rows.append(row(9, "424B4", "2026-06-02", "333-1", doc="ex5-1.htm"))
        bodies.append(final)
    served: dict[str, bytes | IngestionError] = {}
    for each, body in zip(rows, bodies, strict=True):
        served |= filed(HAND, each.accession_no, each.form_type, name, body)
    record = hand(*rows, *(() if final is None else (effect,)))
    before = classify(record, "2026-10-31")
    earlier = earlier_statements(record, before)
    result, step = settle_step(RecordedDocuments(served), CO, before, NOT_NEEDED, (), earlier)
    assert result.route is not None and result.route.value == "traditional_ipo"
    return Case(served, before, result, step, earlier)


def stepped(
    made: Case,
    over: Served | None = None,
    *,
    company: ResolvedCompany = CO,
    result: RouteResult | None = None,
    step: SettleStep | None = None,
    earlier: tuple[SettlingDocument, ...] | None = None,
) -> tuple[Answer, list[str]]:
    """The read step on the case, any part of it replaced, and what it asked for."""
    documents = RecordedDocuments({**made.served, **(over or {})})
    answer = statement_step(
        documents,
        company,
        made.result if result is None else result,
        made.step if step is None else step,
        made.earlier if earlier is None else earlier,
    )
    return answer, documents.requested
