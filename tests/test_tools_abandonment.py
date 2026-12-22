"""classify_pathway with the abandonment searches (D96), over the recorded stack. Jingrui Wang Pu
and Lafayette Energy on each day of their hand oracles, whole, with every request made. A company
with no staff action to explain asks for nothing more, and list_red_flags searches for none yet.
Each of the seven failures is shown by its kind, and no other error is caught. The findings reach
every step and a fourth search is never made, on three recorded records edited in memory for the
shapes no company has. The views refuse what does not fit, and every text is the approved one."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel

from listinglens.core.errors import IngestionError, InputValidationError
from listinglens.domain.identifiers import Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.ingestion.endpoints import submissions_url
from listinglens.tools.abandonment_step import abandonment_step
from listinglens.tools.args import ClassifyPathwayArgs, ListRedFlagsArgs
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_abandonment import AbandonmentLookupView, OtherRegistrationView
from listinglens.tools.models_route import (
    ClassifyPathwayResult,
    LookupFailure,
    RouteRegistrationView,
)
from tests.abandonment_oracles import DAYS, J_ORDER, JINGRUI_DAYS, LAFAYETTE_DAYS, Day
from tests.abandonment_stack import (
    BUSY,
    JINGRUI,
    LAFAYETTE,
    SEARCHED,
    STAFF,
    Added,
    edited_record,
    lafayette_routes,
    order_page,
    recorded_search,
    search_url,
    window_url,
)
from tests.abandonment_texts import ABANDONMENT_FIELDS
from tests.conftest import Route
from tests.reading_stack import reading_routes
from tests.routes_records import hand, row
from tests.test_tools_route_views import FAILURES
from tests.tools_stack import CIKS, ROUTE_CIKS, recorded_service

COMPANIES = {"jingrui_wang_pu": JINGRUI, "lafayette_energy": LAFAYETTE}
SEARCH_HOST = "https://efts.sec.gov/"


def classified(
    tmp_path: Path, cik: int, routes: dict[str, Route], on: str = "2026-10-31"
) -> tuple[ClassifyPathwayResult, list[str]]:
    start = datetime.fromisoformat(f"{on}T12:00:00").replace(tzinfo=UTC)
    with recorded_service(tmp_path, overrides=routes, start=start) as (service, routed, _):
        result = service.classify_pathway(ClassifyPathwayArgs(cik=str(cik)))
    return result, list(routed.requested)


def routes_of(day: Day) -> dict[str, Route]:
    routes = {**reading_routes(), **lafayette_routes()}
    return {**routes, recorded_search(day.stem): BUSY} if day.failing else routes


@pytest.mark.parametrize("day", DAYS, ids=lambda d: f"{d.stem}-{d.on}-{d.failing}")
def test_each_day_is_its_hand_oracle(tmp_path: Path, day: Day) -> None:
    cik = COMPANIES[day.stem]
    result, asked = classified(tmp_path, cik, routes_of(day), day.on)
    shown = result.model_dump(mode="json")
    assert (shown["outcome"], shown["route"], shown["stage"]) == (day.outcome, day.route, day.stage)
    assert shown["stages"] == day.stages
    assert shown["registration"] == day.registration
    assert (shown["other_registrations"], shown["other_registrations_omitted"]) == (day.others, 0)
    assert shown["events"] == day.events
    assert shown["abandonment_lookups"] == day.lookups
    settlement = result.settlement
    settled = None if settlement.settled is None else settlement.settled.value
    assert settled == day.settled
    read = [d for d in settlement.documents if d.status == "read"]
    assert [(d.filing.accession_no, len(d.found)) for d in read] == day.documents
    # The record, the one search when the plan names it (a 503 is tried three times), the document.
    search = recorded_search(day.stem)
    assert search == search_url(cik, SEARCHED[day.stem])
    times = 3 if day.failing else len(day.lookups)
    assert asked[: 1 + times] == [submissions_url(Cik.parse(cik)), *[search] * times]
    assert len(asked) == 2 + times and SEARCH_HOST not in asked[-1]
    if day.stem == "lafayette_energy":
        assert asked[-1] == window_url()


def test_the_oracles_hold_a_day_before_a_day_after_and_a_failed_search_of_each() -> None:
    for days in (JINGRUI_DAYS, LAFAYETTE_DAYS):
        assert {day.failing for day in days} == {True, False}
        assert {len(day.lookups) for day in days} == {0, 1}
    assert {day.stage for day in DAYS} == {"in_registration", "abandoned", None}


@pytest.mark.parametrize("stem", sorted({**CIKS, **ROUTE_CIKS}))
def test_no_other_recorded_company_is_searched_for(tmp_path: Path, stem: str) -> None:
    """Luckin's record holds a staff action too, and both of its registrations took effect."""
    result, asked = classified(tmp_path, {**CIKS, **ROUTE_CIKS}[stem], {})
    assert result.abandonment_lookups == ()
    assert [url for url in asked if url.startswith(SEARCH_HOST)] == []


def test_list_red_flags_makes_no_abandonment_search_yet(tmp_path: Path) -> None:
    routes = {**reading_routes(), **lafayette_routes()}
    start = datetime(2026, 12, 19, 12, tzinfo=UTC)
    with recorded_service(tmp_path, overrides=routes, start=start) as (service, routed, _):
        for cik in COMPANIES.values():
            service.list_red_flags(ListRedFlagsArgs(cik=str(cik)))
    assert not {recorded_search(stem) for stem in SEARCHED} & set(routed.requested)


class Failing:
    """An ingestion service whose every search raises the error."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def search_documents(self, *args: object, **kwargs: object) -> object:
        raise self.error


def _searched_record() -> IssuerRecord:
    return hand(row(1, "F-1", "2025-03-18", "333-1"), row(2, STAFF, "2026-07-10"))


@pytest.mark.parametrize(("error", "kind"), FAILURES, ids=[kind for _, kind in FAILURES])
def test_each_of_the_seven_failures_is_shown_by_its_kind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: IngestionError, kind: LookupFailure
) -> None:
    with recorded_service(tmp_path, overrides=reading_routes()) as (service, _, _):
        monkeypatch.setattr(service._ingestion, "search_documents", Failing(error).search_documents)
        result = service.classify_pathway(ClassifyPathwayArgs(cik=str(JINGRUI)))
    (lookup,) = result.abandonment_lookups
    assert (lookup.status, lookup.error, lookup.order) == ("unavailable", kind, None)
    assert [other.abandonment for other in result.other_registrations] == ["unavailable"]
    assert str(error) not in result.model_dump_json()


def test_an_error_outside_the_seven_is_never_caught(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = Failing(InputValidationError("query", "x"))
    with recorded_service(tmp_path) as (service, _, _):
        monkeypatch.setattr(service._ingestion, "search_documents", broken.search_documents)
        with pytest.raises(InputValidationError):
            abandonment_step(service._ingestion, _searched_record(), datetime(2026, 12, 19).date())


LOTUS, LUCID = ROUTE_CIKS["lotus"], ROUTE_CIKS["lucid"]


def test_the_findings_reach_the_answer_given_after_the_counterparty_is_read(tmp_path: Path) -> None:
    """Lotus's record as it stood on 2024-01-31 without its EFFECT or listing, and an order after
    it: its F-4 is abandoned, and stays so once L Catterton's record names the partner."""
    later = ("EFFECT", "CERT", "CERTNAS", "8-A12B", "424B3")
    order = Added("9999999997-26-000001", "2026-06-01", STAFF)
    record = edited_record(
        "lotus", lambda r: r["form"] not in later and str(r["filingDate"]) <= "2024-01-31", [order]
    )
    routes: dict[str, Route] = {
        submissions_url(Cik.parse(LOTUS)): record,
        search_url(LOTUS, "333-275001"): order_page(LOTUS, order.accession),
    }
    result, _ = classified(tmp_path, LOTUS, routes)
    assert (result.counterparty_lookup.status, result.counterparty is None) == ("read", False)
    assert result.route is not None and result.route.value == "de_spac"
    assert result.stage == "abandoned" and result.registration is not None
    assert (result.registration.file_number, result.registration.abandonment) == (
        "333-275001",
        "abandoned",
    )


def test_the_findings_choose_the_entry_whose_header_is_read(tmp_path: Path) -> None:
    """Lucid's record with only its IPO registration, withdrawn, and an older one the SEC declared
    abandoned. Its IPO is then the entry, so its header is asked for and shows the blank check."""
    first, order = "333-1", Added("9999999997-20-000001", "2020-06-01", STAFF)
    others = ("S-1", "S-1/A", "S-4", "S-4/A", "POS AM", "EFFECT")
    record = edited_record(
        "lucid",
        lambda r: r["form"] not in others or r["fileNumber"] == "333-239856",
        [
            Added("0001234567-20-000001", "2020-05-01", "S-1", first),
            order,
            Added("0001234567-20-000002", "2020-09-01", "RW", "333-239856"),
        ],
    )
    routes: dict[str, Route] = {
        submissions_url(Cik.parse(LUCID)): record,
        search_url(LUCID, first): order_page(LUCID, order.accession),
    }
    result, _ = classified(tmp_path, LUCID, routes)
    assert result.ipo_header_lookup.status == "read"
    assert result.route is not None and result.route.value == "de_spac"
    assert [o.file_number for o in result.other_registrations] == [first]


def test_a_fourth_registration_is_never_searched_and_as_the_entry_hides_the_stage(
    tmp_path: Path,
) -> None:
    """Lafayette's record with four S-1s only, and one order found for each of the newest three."""
    order = Added("9999999997-20-000001", "2020-06-01", STAFF)
    filed = [
        Added(f"0001234567-1{n}-000001", f"201{n}-03-01", "S-1", f"333-{n}") for n in range(1, 5)
    ]
    record = edited_record("lafayette_energy", lambda _: False, [*filed, order])
    searches = [search_url(LAFAYETTE, number) for number in ("333-4", "333-3", "333-2")]
    routes: dict[str, Route] = dict.fromkeys(searches, order_page(LAFAYETTE, order.accession))
    routes[submissions_url(Cik.parse(LAFAYETTE))] = record
    result, asked = classified(tmp_path, LAFAYETTE, routes)
    assert [url for url in asked if url.startswith(SEARCH_HOST)] == searches
    done = [(lookup.file_number, lookup.status) for lookup in result.abandonment_lookups]
    assert done[:3] == [("333-4", "read"), ("333-3", "read"), ("333-2", "read")]
    assert done[3:] == [("333-1", "limit_reached")]
    entry = result.registration
    assert entry is not None and result.stage is None
    assert (entry.file_number, entry.abandonment) == ("333-1", "limit_reached")


def test_a_view_names_its_order_exactly_when_it_was_abandoned(tmp_path: Path) -> None:
    result, _ = classified(tmp_path, JINGRUI, reading_routes(), "2026-12-19")
    (other,), entry = result.other_registrations, result.registration
    assert entry is not None and other.abandoned_by is not None
    order = other.abandoned_by
    assert order.model_dump(mode="json") == J_ORDER
    for view, parts in ((OtherRegistrationView, other), (RouteRegistrationView, entry)):
        fields = {name: getattr(parts, name) for name in view.model_fields}
        view.model_validate({**fields, "abandonment": "abandoned", "abandoned_by": order})
        for state in ("not_needed", "not_found", "unavailable", "limit_reached"):
            view.model_validate({**fields, "abandonment": state, "abandoned_by": None})
            with pytest.raises(InputValidationError):
                view.model_validate({**fields, "abandonment": state, "abandoned_by": order})
        with pytest.raises(InputValidationError):
            view.model_validate({**fields, "abandonment": "abandoned", "abandoned_by": None})


def test_a_lookup_s_status_fits_its_parts(tmp_path: Path) -> None:
    result, _ = classified(tmp_path, JINGRUI, reading_routes(), "2026-12-19")
    (lookup,) = result.abandonment_lookups
    read = {name: getattr(lookup, name) for name in AbandonmentLookupView.model_fields}
    nothing = {**read, "order": None, "document": None}
    failed = {**nothing, "status": "unavailable", "error": "upstream_error"}
    past = {**nothing, "status": "limit_reached"}
    for fit in (read, nothing, failed, past):
        AbandonmentLookupView.model_validate(fit)
    for unfit in (
        {**read, "error": "upstream_error"},
        {**failed, "error": None},
        {**past, "error": "upstream_error"},
        {**read, "document": None},
        {**read, "order": None},
        {**read, "status": "limit_reached"},
        {**read, "staff_actions": ()},
        {**read, "order": result.stages[0].filings[0]},  # the F-1, not one of its staff actions
    ):
        with pytest.raises(InputValidationError):
            AbandonmentLookupView.model_validate(unfit)


def test_the_result_withholds_a_stage_exactly_when_its_entry_is_unread(tmp_path: Path) -> None:
    day = next(d for d in LAFAYETTE_DAYS if d.failing)
    result, _ = classified(tmp_path, LAFAYETTE, routes_of(day), day.on)
    entry = result.registration
    assert entry is not None
    fields = {name: getattr(result, name) for name in ClassifyPathwayResult.model_fields}
    past = entry.model_copy(update={"abandonment": "limit_reached"})
    searched = entry.model_copy(update={"abandonment": "not_found"})
    ClassifyPathwayResult.model_validate({**fields, "registration": past})
    ClassifyPathwayResult.model_validate(
        {**fields, "registration": searched, "stage": "in_registration"}
    )
    for unfit in (
        {"stage": "in_registration"},  # an unread entry never shows it
        {"registration": searched},  # a searched one never withholds it
        {"stages": (), "stage": "in_registration"},
    ):
        with pytest.raises(InputValidationError) as refused:
            ClassifyPathwayResult.model_validate({**fields, **unfit})
        assert refused.value.field == "stage"


def test_each_view_is_closed_and_every_text_the_approved_one() -> None:
    views: tuple[type[BaseModel], ...] = (OtherRegistrationView, AbandonmentLookupView)
    published = {
        f"{view.__name__}.{field}": info.description
        for view in views
        for field, info in view.model_fields.items()
    }
    assert published == ABANDONMENT_FIELDS
    assert all(text.isascii() for text in ABANDONMENT_FIELDS.values())
    assert OtherRegistrationView.model_config == AbandonmentLookupView.model_config == TOOL_CONFIG
