"""list_red_flags' 6-K notice step when something fails or the search is unusual (D84), on AGM
Group's recorded stack at 2026-10-31 with one route overridden or one facade method replaced: a
search that fails with each of the seven kinds is unavailable and the 6-K kinds were not looked
for; a document that fails is listed with its kind and the rest are read; a document not read to
an outcome is listed not_read; a contract exhibit is never read as a notice; a hit outside the
record is listed by its accession and never fetched; a search that fills its window is truncated,
its lists capped and its counts whole, whatever order EFTS returns; and any other error is not
caught."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from listinglens.core.errors import IngestionError, InputValidationError
from listinglens.domain.company import ResolvedCompany
from listinglens.domain.filing import RawDocument
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.search import FullTextSearchResult
from listinglens.flags.notice_search import notice_query
from listinglens.ingestion.endpoints import full_text_search_url, submissions_url
from listinglens.ingestion.service import IngestionService
from listinglens.tools.args import ListRedFlagsArgs
from listinglens.tools.models_flags import ListRedFlagsResult
from listinglens.tools.models_route import LookupFailure
from tests.conftest import EDGAR_FIXTURES_DIR, Route
from tests.notice_stack import document_url, search_url
from tests.notice_tool_oracles import SIX_FLAGS
from tests.test_tools_form25_lookups import with_rows
from tests.test_tools_route_views import FAILURES
from tests.tools_stack import recorded_service
from tests.warning_tool_oracles import WARNING_FLAGS

AGM = 1705402
NEWEST = "0001185185-26-004716"  # AGM Group's deficiency notice of 2026-10-13, its press release
RELEASE = "agmhex99-1.htm"
CONTRACT = ("0001185185-25-001265", "agmhex4-1.htm")  # an EX-4.1 of 2025-09-23
RELEASE_URL = document_url(AGM, NEWEST, RELEASE)
PAGE = EDGAR_FIXTURES_DIR / "efts_notices_agmh.json"
Hit = dict[str, object]


def call(
    tmp_path: Path, overrides: dict[str, Route] | None = None
) -> tuple[ListRedFlagsResult, list[str]]:
    with recorded_service(tmp_path, overrides=overrides) as (service, routed, _):
        result = service.list_red_flags(ListRedFlagsArgs(cik=str(AGM)))
    return result, list(routed.requested)


def recorded_hits() -> list[Hit]:
    hits: list[Hit] = json.loads(PAGE.read_bytes())["hits"]["hits"]
    return hits


def page_of(hits: list[Hit]) -> bytes:
    """AGM Group's recorded search page with these hits in place of its own."""
    page = json.loads(PAGE.read_bytes())
    page["hits"]["hits"] = hits
    page["hits"]["total"] = {"value": len(hits), "relation": "eq"}
    return json.dumps(page).encode()


def hit(accession: str, document: str, filed: str, file_type: str = "6-K") -> Hit:
    """A hit shaped as the recorded ones, for this accession, document, date and type."""
    found = json.loads(PAGE.read_bytes())["hits"]["hits"][0]
    found["_id"] = f"{accession}:{document}"
    found["_source"].update(adsh=accession, file_date=filed, file_type=file_type)
    made: Hit = found
    return made


def six_flags_in_window(result: ListRedFlagsResult) -> list[str]:
    return [f.on.isoformat() for f in result.flags if f.kind in SIX_FLAGS]


@pytest.mark.parametrize(("error", "kind"), FAILURES, ids=[kind for _, kind in FAILURES])
def test_a_search_that_fails_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: IngestionError, kind: LookupFailure
) -> None:
    def refuse(*_: object, **__: object) -> FullTextSearchResult:
        raise error

    monkeypatch.setattr(IngestionService, "search_documents", refuse)
    result, requested = call(tmp_path)
    search = result.notice_search
    assert (search.status, search.error, search.matched, search.read) == ("unavailable", kind, 0, 0)
    assert (search.notice_lookups, result.mentions, six_flags_in_window(result)) == ((), (), [])
    # Every search fails here, D87's two as well, so each one's kinds are not looked for.
    assert {c.kind for c in result.flag_counts if not c.looked_for} == SIX_FLAGS | WARNING_FLAGS
    for warning in (result.auditor_search, result.going_concern_search):
        assert (warning.status, warning.error) == ("unavailable", kind)
    assert not any("/Archives/edgar/data/1705402/" in url for url in requested)
    assert len(result.flags) == 5  # D82's flags stand: two missed reports, three NT 20-Fs


@pytest.mark.parametrize(
    ("route", "kind"),
    [((503, b"busy"), "upstream_error"), ((200, b"not json"), "malformed_payload")],
    ids=["503", "not_json"],
)
def test_a_search_page_that_cannot_be_read_is_unavailable(
    tmp_path: Path, route: Route, kind: LookupFailure
) -> None:
    result, _ = call(tmp_path, {search_url("agmh"): route})
    assert (result.notice_search.status, result.notice_search.error) == ("unavailable", kind)


def _document_lookup(result: ListRedFlagsResult) -> tuple[object, ...]:
    first = result.notice_search.notice_lookups[0]
    filing = first.filing.accession_no if first.filing else None
    return first.status, filing, first.document, first.error, first.not_read


@pytest.mark.parametrize(("error", "kind"), FAILURES, ids=[kind for _, kind in FAILURES])
def test_a_document_that_fails_is_unavailable_and_the_rest_are_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: IngestionError, kind: LookupFailure
) -> None:
    original = IngestionService.primary_document

    def failing(
        self: IngestionService, company: ResolvedCompany, accession: AccessionNumber, listed: str
    ) -> RawDocument:
        if accession.dashed == NEWEST:
            raise error
        return original(self, company, accession, listed)

    monkeypatch.setattr(IngestionService, "primary_document", failing)
    result, _ = call(tmp_path)
    search = result.notice_search
    assert (search.matched, search.read, search.limit_reached) == (22, 19, 2)
    assert _document_lookup(result) == ("unavailable", NEWEST, RELEASE, kind, None)
    assert "2026-10-13" not in six_flags_in_window(result)
    assert len(six_flags_in_window(result)) == 6


@pytest.mark.parametrize(
    ("route", "kind"),
    [((404, b"not found"), "filing_not_found"), ((503, b"busy"), "upstream_error")],
    ids=["404", "503"],
)
def test_a_document_that_cannot_be_fetched_is_unavailable(
    tmp_path: Path, route: Route, kind: LookupFailure
) -> None:
    result, _ = call(tmp_path, {RELEASE_URL: route})
    assert _document_lookup(result) == ("unavailable", NEWEST, RELEASE, kind, None)
    assert result.notice_search.read == 19


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (b"<html><body><p>Nothing to report.</p></body></html>", "no_phrase"),
        (b"\xff\xfe<p>", "not_utf8"),
    ],
    ids=["no_phrase", "not_utf8"],
)
def test_a_document_read_to_no_outcome_is_not_read(
    tmp_path: Path, body: bytes, reason: str
) -> None:
    result, _ = call(tmp_path, {RELEASE_URL: (200, body)})
    assert _document_lookup(result) == ("not_read", NEWEST, RELEASE, None, reason)
    assert (result.notice_search.read, len(six_flags_in_window(result))) == (20, 6)


def test_a_document_that_is_not_text_is_fetched_and_not_read(tmp_path: Path) -> None:
    """The search names the press release as a PDF: it is fetched by that name, and the reader,
    whose rule alone decides what is text, says not_text."""
    hits = [
        hit(NEWEST, "agmhex99-1.pdf", "2026-10-13", "EX-99.1")
        if h["_id"] == f"{NEWEST}:{RELEASE}"
        else h
        for h in recorded_hits()
    ]
    pdf = document_url(AGM, NEWEST, "agmhex99-1.pdf")
    result, requested = call(
        tmp_path, {search_url("agmh"): (200, page_of(hits)), pdf: (200, b"%PDF-1.4")}
    )
    assert pdf in requested
    assert _document_lookup(result) == ("not_read", NEWEST, "agmhex99-1.pdf", None, "not_text")


def test_a_contract_exhibit_is_never_read_as_a_notice(tmp_path: Path) -> None:
    """The EX-4.1 of 2025-09-23 served with the words of a deficiency notice: a mention, since only
    a press release or the cover can announce one."""
    contract = document_url(AGM, *CONTRACT)
    result, _ = call(
        tmp_path,
        {contract: (200, (EDGAR_FIXTURES_DIR / f"notice_agmh_{NEWEST}_{RELEASE}").read_bytes())},
    )
    mention = next(m for m in result.mentions if m.filing.accession_no == CONTRACT[0])
    assert (mention.quote.document_name, mention.quote.section_label) == (
        CONTRACT[1],
        "Search match",
    )
    assert "2025-09-23" not in six_flags_in_window(result)


def test_a_hit_outside_the_record_is_listed_and_never_fetched(tmp_path: Path) -> None:
    outside = "0008888888-25-000001"
    hits = [*recorded_hits(), hit(outside, "o.htm", "2025-01-02")]
    result, requested = call(tmp_path, {search_url("agmh"): (200, page_of(hits))})
    search = result.notice_search
    assert (search.matched, search.read, search.not_in_record) == (22, 20, 1)
    last = search.notice_lookups[-1]
    assert (last.status, last.filing, last.accession_no) == ("not_in_record", None, outside)
    assert not any("888888825000001" in url for url in requested)


def _filled(reverse: bool) -> dict[str, Route]:
    """AGM Group's record with 18 older 6-Ks added by hand, and three full pages: its 26 recorded
    hits, one for each added 6-K, and 256 hits outside the record."""
    added = [
        (f"0009999999-10-{n:06d}", date(2010, 1, 4) + timedelta(days=30 * n)) for n in range(1, 19)
    ]
    rows = [
        {
            "accessionNumber": a,
            "filingDate": d.isoformat(),
            "acceptanceDateTime": f"{d.isoformat()}T12:00:00.000Z",
            "form": "6-K",
            "primaryDocument": "x.htm",
        }
        for a, d in added
    ]
    hits = recorded_hits()
    hits += [hit(a, "x.htm", d.isoformat()) for a, d in added]
    hits += [hit(f"0008888888-15-{n:06d}", "o.htm", "2015-01-01") for n in range(1, 257)]
    assert len(hits) == 300
    hits = hits[::-1] if reverse else hits
    query = notice_query(Cik.parse(AGM))
    pages = [
        full_text_search_url(query.query, forms=query.forms, ciks=query.ciks, from_offset=o)
        for o in (0, 100, 200)
    ]
    assert pages[0] == search_url("agmh")
    routes: dict[str, Route] = {
        url: (200, page_of(hits[i * 100 : (i + 1) * 100])) for i, url in enumerate(pages)
    }
    routes[submissions_url(Cik.parse(AGM))] = (200, with_rows("agmh", rows, {}))
    return routes


def test_a_search_that_fills_its_window_is_truncated_capped_and_whole(tmp_path: Path) -> None:
    result, requested = call(tmp_path / "a", _filled(reverse=False))
    search = result.notice_search
    assert search.truncated
    assert (search.matched, search.read, search.limit_reached, search.not_in_record) == (
        40,
        20,
        20,
        256,
    )
    statuses = [lookup.status for lookup in search.notice_lookups]
    assert statuses == ["limit_reached"] * 10 + ["not_in_record"] * 10
    limit = [
        str(lookup.filing.filed_date) for lookup in search.notice_lookups[:10] if lookup.filing
    ]
    assert limit[:2] == ["2020-02-05", "2018-11-16"]
    outside = [lookup.accession_no for lookup in search.notice_lookups[10:]]
    assert outside == [f"0008888888-15-{n:06d}" for n in range(1, 11)]
    pages = [url for url in requested if url.startswith(search_url("agmh"))]
    # The notice step's documents: those fetched before D87's first search page.
    end = next(
        at
        for at, url in enumerate(requested)
        if url.startswith("https://efts.sec.gov/") and not url.startswith(search_url("agmh"))
    )
    documents = [url for url in requested[:end] if "/Archives/edgar/data/1705402/" in url]
    assert (len(pages), len(documents)) == (3, 20)
    reversed_result, _ = call(tmp_path / "b", _filled(reverse=True))
    assert reversed_result.notice_search == search  # EFTS's order never decides what is shown


def test_an_unexpected_error_in_the_search_is_not_swallowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object, **__: object) -> FullTextSearchResult:
        raise InputValidationError(field="window", value="301")

    monkeypatch.setattr(IngestionService, "search_documents", refuse)
    with pytest.raises(InputValidationError):
        call(tmp_path)
