from __future__ import annotations

import copy
from collections.abc import Callable

import pytest

from listinglens.core.errors import MalformedPayload
from listinglens.ingestion.payloads.search import SearchResponse
from listinglens.ingestion.search_hits import first_per_accession, project_hits

FixtureLoader = Callable[[str], object]


def test_parses_normal_search_response(load_edgar_fixture: FixtureLoader) -> None:
    raw = load_edgar_fixture("efts_search_normal.json")
    response = SearchResponse.parse(raw, "https://x/efts")
    assert len(response.hits.hits) > 0
    assert response.hits.total is not None
    assert response.hits.total.value >= 0


def test_null_file_description_becomes_none_on_real_data(
    load_edgar_fixture: FixtureLoader,
) -> None:
    raw = load_edgar_fixture("efts_search_normal.json")
    response = SearchResponse.parse(raw, "https://x/efts")
    descriptions = [hit.source.file_description for hit in response.hits.hits]
    assert any(value is None for value in descriptions)
    assert any(value is not None for value in descriptions)


def test_boundary_error_envelope_raises_malformed_payload(
    load_edgar_fixture: FixtureLoader,
) -> None:
    raw = load_edgar_fixture("efts_search_boundary_error.json")

    with pytest.raises(MalformedPayload) as excinfo:
        SearchResponse.parse(raw, "https://x/efts-boundary")

    assert excinfo.value.field == "hits"
    assert excinfo.value.url == "https://x/efts-boundary"


def test_first_per_accession_keeps_each_filing_s_first_hit_in_order(
    load_edgar_fixture: FixtureLoader,
) -> None:
    raw = load_edgar_fixture("efts_search_normal.json")
    response = SearchResponse.parse(raw, "https://x/efts")
    first, second = project_hits(response.hits.hits[:2], "https://x/efts")
    duplicate = second.model_copy(update={"accession": first.accession})

    deduped = first_per_accession([first, duplicate, second])

    assert deduped == [first, second]
    assert deduped[0] is first
    assert deduped[1] is second


def test_unknown_key_is_visible_but_not_blocking(load_edgar_fixture: FixtureLoader) -> None:
    raw = load_edgar_fixture("efts_search_normal.json")
    assert isinstance(raw, dict)
    mutated = copy.deepcopy(raw)
    mutated["futureField"] = "x"

    response = SearchResponse.parse(mutated, "https://x/efts")
    assert response.model_extra is not None
    assert response.model_extra["futureField"] == "x"


def _order_hit() -> dict[str, object]:
    """A hand-made hit on an SEC STAFF ACTION order, null and empty where both recorded orders'
    hits are (D96, fold-in 1): no period, no description, no xsl and no file number."""
    return {
        "adsh": "9999999997-26-000001",
        "ciks": ["0001234567"],
        "display_names": ["HAND-BUILT CO  (CIK 0001234567)"],
        "form": "SEC STAFF ACTION",
        "root_forms": ["SEC STAFF ACTION"],
        "file_date": "2026-07-10",
        "period_ending": None,
        "file_type": "ORDER",
        "file_description": None,
        "file_num": [],
        "film_num": [],
        "biz_states": [""],
        "biz_locations": [""],
        "inc_states": [""],
        "sics": [],
        "items": [],
        "sequence": 1,
        "xsl": None,
    }


def _order_page(source: dict[str, object]) -> dict[str, object]:
    hit = {"_id": "9999999997-26-000001:filename1.pdf", "_source": source}
    block = {"total": {"value": 1, "relation": "eq"}, "hits": [hit]}
    return {"took": 1, "hits": block, "aggregations": {}}


def test_an_order_s_hit_has_no_period_and_still_parses() -> None:
    response = SearchResponse.parse(_order_page(_order_hit()), "https://x/efts")
    source = response.hits.hits[0].source
    assert (source.period_ending, source.sequence, source.file_num) == (None, 1, [])
    assert (source.xsl, source.file_description) == (None, None)
    (found,) = project_hits(response.hits.hits, "https://x/efts")
    assert (found.accession.dashed, found.document_name, found.file_type) == (
        "9999999997-26-000001",
        "filename1.pdf",
        "ORDER",
    )


def test_a_hit_without_the_period_key_is_refused() -> None:
    source = _order_hit()
    del source["period_ending"]
    with pytest.raises(MalformedPayload) as excinfo:
        SearchResponse.parse(_order_page(source), "https://x/efts")
    assert "period_ending" in excinfo.value.field
