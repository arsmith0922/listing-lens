from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date

import pytest
from pydantic import ValidationError

from listinglens.core.errors import (
    InputValidationError,
    MalformedPayload,
    OutsideFullTextCoverage,
    UpstreamError,
)
from listinglens.domain.identifiers import Cik
from listinglens.domain.search import FullTextHit
from listinglens.ingestion import endpoints
from listinglens.ingestion.payloads.search import SearchResponse
from listinglens.ingestion.search_hits import project_hits
from tests.conftest import Route, SearchRepositoryFactory
from tests.efts_pages import hit, page

FixtureBytes = Callable[[str], bytes]

QUERY = "going concern"


def _url(
    offset: int,
    *,
    forms: frozenset[str] = frozenset(),
    start_date: date | None = None,
    end_date: date | None = None,
) -> str:
    return endpoints.full_text_search_url(
        QUERY, forms=forms, start_date=start_date, end_date=end_date, from_offset=offset
    )


def test_start_date_before_coverage_raises_and_fetches_nothing(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    repo, routed = search_repository_factory({})
    with pytest.raises(OutsideFullTextCoverage) as excinfo:
        repo.search(QUERY, start_date=date(2000, 12, 31))
    assert excinfo.value.start_date == date(2000, 12, 31)
    assert excinfo.value.coverage_start == date(2001, 1, 1)
    assert "2000-12-31" in str(excinfo.value)
    assert "2001-01-01" in str(excinfo.value)
    assert routed.requested == []


@pytest.mark.parametrize("start", [date(2001, 1, 1), None])
def test_coverage_boundary_and_no_start_date_do_not_trip_the_guard(
    search_repository_factory: SearchRepositoryFactory, start: date | None
) -> None:
    routes: dict[str, Route] = {_url(0, start_date=start): page([])}
    repo, _ = search_repository_factory(routes)
    result = repo.search(QUERY, start_date=start)
    assert result.hits == ()
    assert result.truncated is False


def test_real_recorded_pages_project_to_typed_hits(
    search_repository_factory: SearchRepositoryFactory, edgar_fixture_bytes: FixtureBytes
) -> None:
    routes: dict[str, Route] = {
        _url(0): edgar_fixture_bytes("efts_search_normal.json"),
        _url(100): page([]),
    }
    repo, routed = search_repository_factory(routes)
    result = repo.search(QUERY)
    assert len(result.hits) == 100
    assert result.truncated is False
    assert result.total == 10000
    assert result.total_is_estimate is True
    descriptions = [hit.file_description for hit in result.hits]
    assert any(d is None for d in descriptions)
    assert any(d is not None for d in descriptions)
    assert all(len(hit.ciks) >= 1 for hit in result.hits)
    assert routed.requested == [_url(0), _url(100)]


def test_shared_accession_is_deduped_across_the_collected_set(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    routes: dict[str, Route] = {
        _url(0): page([hit(1), hit(1)]),
        _url(2): page([hit(2)]),
    }
    repo, _ = search_repository_factory(routes, page_size=2, result_window=100)
    result = repo.search(QUERY)
    assert [hit.accession.dashed for hit in result.hits] == [
        "0000320193-23-000001",
        "0000320193-23-000002",
    ]


@pytest.mark.parametrize(("relation", "expected"), [("gte", True), ("eq", False)])
def test_total_is_estimate_follows_the_reported_relation(
    search_repository_factory: SearchRepositoryFactory, relation: str, expected: bool
) -> None:
    routes: dict[str, Route] = {_url(0): page([hit(1)], total=1, relation=relation)}
    repo, _ = search_repository_factory(routes, page_size=2)
    result = repo.search(QUERY)
    assert result.total == 1
    assert result.total_is_estimate is expected


def test_total_comes_from_the_first_page_only(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    routes: dict[str, Route] = {
        _url(0): page([hit(1), hit(2)], total=3, relation="eq"),
        _url(2): page([hit(3)], total=999, relation="gte"),
    }
    repo, _ = search_repository_factory(routes, page_size=2, result_window=100)
    result = repo.search(QUERY)
    assert result.total == 3
    assert result.total_is_estimate is False


def test_cap_guard_stops_at_the_last_in_window_page_and_never_requests_past_it(
    search_repository_factory: SearchRepositoryFactory, edgar_fixture_bytes: FixtureBytes
) -> None:
    routes: dict[str, Route] = {
        _url(0): page([hit(1), hit(2)]),
        _url(2): page([hit(3), hit(4)]),
        _url(4): page([hit(5), hit(6)]),
        _url(6): edgar_fixture_bytes("efts_search_boundary_error.json"),
    }
    repo, routed = search_repository_factory(routes, page_size=2, result_window=6)
    result = repo.search(QUERY)
    assert result.truncated is True
    assert len(result.hits) == 6
    assert not any("from=6" in url for url in routed.requested)
    assert routed.requested == [_url(0), _url(2), _url(4)]


def test_forms_and_dates_reach_the_request_url(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    forms = frozenset({"10-K"})
    url = _url(0, forms=forms, start_date=date(2020, 1, 1), end_date=date(2020, 12, 31))
    repo, routed = search_repository_factory({url: page([])})
    repo.search(QUERY, forms=forms, start_date=date(2020, 1, 1), end_date=date(2020, 12, 31))
    assert routed.requested == [url]


def test_unexpected_status_is_upstream_error(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    repo, _ = search_repository_factory({_url(0): (400, b"bad")})
    with pytest.raises(UpstreamError) as excinfo:
        repo.search(QUERY)
    assert excinfo.value.status_code == 400


def test_non_json_body_is_malformed_payload(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    repo, _ = search_repository_factory({_url(0): b"<html>nope</html>"})
    with pytest.raises(MalformedPayload) as excinfo:
        repo.search(QUERY)
    assert excinfo.value.url == _url(0)


# D84: every matching document, for the companies given, up to a per-call window.
CIK = Cik.parse(1935172)
SIX_K = frozenset({"6-K"})
COVER = hit(
    1, adsh="0001213900-25-125474", name="ea0270769-6k_xiao1.htm", form="6-K", file_type="6-K"
)
EXHIBIT = hit(
    2, adsh="0001213900-25-125474", name="ea027076901ex99-1_xiao1.htm", form="6-K",
    file_type="EX-99.1",
)  # fmt: skip


def _doc_url(offset: int) -> str:
    return endpoints.full_text_search_url(QUERY, forms=SIX_K, ciks=(CIK,), from_offset=offset)


def test_search_documents_keeps_a_filing_s_cover_and_its_exhibit(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    repo, routed = search_repository_factory({_doc_url(0): page([EXHIBIT, COVER], total=2)})
    result = repo.search_documents(QUERY, forms=SIX_K, ciks=(CIK,), window=300)
    assert [(h.accession.dashed, h.document_name, h.file_type) for h in result.hits] == [
        ("0001213900-25-125474", "ea027076901ex99-1_xiao1.htm", "EX-99.1"),
        ("0001213900-25-125474", "ea0270769-6k_xiao1.htm", "6-K"),
    ]
    assert (result.truncated, result.total) == (False, 2)
    assert routed.requested == [_doc_url(0)]
    assert "ciks=0001935172" in routed.requested[0]


def test_the_plain_search_still_keeps_one_hit_per_filing_with_its_document(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    repo, _ = search_repository_factory({_url(0): page([EXHIBIT, COVER])})
    result = repo.search(QUERY)
    assert [(h.accession.dashed, h.document_name) for h in result.hits] == [
        ("0001213900-25-125474", "ea027076901ex99-1_xiao1.htm")
    ]


def test_search_documents_stops_at_its_window_and_says_so(
    search_repository_factory: SearchRepositoryFactory,
) -> None:
    routes: dict[str, Route] = {
        _doc_url(0): page([hit(1), hit(2)]),
        _doc_url(2): page([hit(3), hit(4)]),
        _doc_url(4): page([hit(5), hit(6)]),
    }
    repo, routed = search_repository_factory(routes, page_size=2, result_window=100)
    result = repo.search_documents(QUERY, forms=SIX_K, ciks=(CIK,), window=6)
    assert (len(result.hits), result.truncated) == (6, True)
    assert routed.requested == [_doc_url(0), _doc_url(2), _doc_url(4)]


@pytest.mark.parametrize("window", [0, 5, 102, -2])
def test_a_window_that_is_not_whole_pages_within_the_result_window_is_refused(
    search_repository_factory: SearchRepositoryFactory, window: int
) -> None:
    repo, routed = search_repository_factory({}, page_size=2, result_window=100)
    with pytest.raises(InputValidationError):
        repo.search_documents(QUERY, forms=SIX_K, ciks=(CIK,), window=window)
    assert routed.requested == []


@pytest.mark.parametrize(
    "hit_id",
    [
        "0001213900-25-125475:ea0270769-6k_xiao1.htm",  # another filing's accession
        "ea0270769-6k_xiao1.htm",  # no accession at all
        "0001213900-25-125474:../index.json",  # a name that could reach another URL
        "0001213900-25-125474:",  # no name
    ],
)
def test_a_hit_whose_id_is_not_its_own_document_fails_loudly_with_the_page_url(
    search_repository_factory: SearchRepositoryFactory, hit_id: str
) -> None:
    bad = hit(1, adsh="0001213900-25-125474", hit_id=hit_id, form="6-K", file_type="6-K")
    repo, _ = search_repository_factory({_doc_url(0): page([bad])})
    with pytest.raises(MalformedPayload) as excinfo:
        repo.search_documents(QUERY, forms=SIX_K, ciks=(CIK,), window=300)
    assert (excinfo.value.url, excinfo.value.field) == (_doc_url(0), "_id")


def test_a_hit_is_strict_frozen_and_closed() -> None:
    found = project_hits(SearchResponse.parse(json.loads(page([COVER])), "u").hits.hits, "u")[0]
    with pytest.raises(ValidationError):
        found.model_copy().__setattr__("form", "6-K/A")
    with pytest.raises(ValidationError):
        FullTextHit.model_validate({**found.model_dump(), "extra": 1})
    with pytest.raises(ValidationError):
        FullTextHit.model_validate({**found.model_dump(), "ciks": ["0001935172"]})


@pytest.mark.parametrize("file_date", ["20240115", "0", "2024-01-15T00:00:00", "2024-13-01"])
def test_a_hit_whose_file_date_is_not_an_iso_date_is_malformed(
    search_repository_factory: SearchRepositoryFactory, file_date: str
) -> None:
    """D28's gate: a numeric string is never read as a timestamp (D84)."""
    bad = hit(1, adsh="0001213900-25-125474", form="6-K", file_type="6-K", file_date=file_date)
    repo, _ = search_repository_factory({_doc_url(0): page([bad])})
    with pytest.raises(MalformedPayload) as excinfo:
        repo.search_documents(QUERY, forms=SIX_K, ciks=(CIK,), window=300)
    assert excinfo.value.url == _doc_url(0)


def test_a_hit_s_file_date_is_a_date(search_repository_factory: SearchRepositoryFactory) -> None:
    repo, _ = search_repository_factory({_doc_url(0): page([COVER])})
    found = repo.search_documents(QUERY, forms=SIX_K, ciks=(CIK,), window=300).hits[0]
    assert found.file_date == date(2023, 11, 3)
