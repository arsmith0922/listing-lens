"""list_red_flags with the abandonment searches (D96), over the recorded stack: Jingrui Wang Pu and
Lafayette Energy on each day of their hand oracles, with the search answered and failing, and every
request made in order. Then the shapes no company has, on Lafayette's record edited in memory: one
order for three registrations, a fourth past the limit, an order the history does not cite and a
staff action no search matches. The views refuse what does not fit."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Final, NamedTuple

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import submissions_url
from listinglens.tools.args import ListRedFlagsArgs
from listinglens.tools.models_flags import FlagView, ListRedFlagsResult
from tests.abandonment_oracles import J_ORDER, L_ORDER, Shown
from tests.abandonment_stack import (
    BUSY,
    HAND_ORDER,
    JINGRUI,
    LAFAYETTE,
    LUCID,
    STAFF,
    Added,
    edited_record,
    four_registrations,
    lafayette_routes,
    lucid_with_an_abandoned_registration,
    recorded_search,
    search_routes,
    search_url,
)
from tests.conftest import Route
from tests.reading_stack import reading_routes
from tests.tools_stack import CIKS, ROUTE_CIKS, recorded_service

KIND: Final = "registration_abandoned"
SEARCH_HOST: Final = "https://efts.sec.gov/"


class Company(NamedTuple):
    """The one order of the company's record, by hand, and the registration it ended."""

    cik: int
    number: str
    order: Shown
    before: str  # the day before the order, when nothing is searched
    first_days: tuple[str, str, str]  # the window's first day on that day, the order's and DAY


DAY: Final = "2026-12-19"
COMPANIES: Final = {
    "jingrui_wang_pu": Company(
        JINGRUI, "333-285871", J_ORDER, "2026-07-09", ("2023-07-10", "2023-07-11", "2023-12-20")
    ),
    "lafayette_energy": Company(
        LAFAYETTE, "333-276319", L_ORDER, "2026-08-06", ("2023-08-07", "2023-08-08", "2023-12-20")
    ),
}


def flagged(
    tmp_path: Path, cik: int, routes: dict[str, Route], on: str = DAY
) -> tuple[ListRedFlagsResult, list[str]]:
    start = datetime.fromisoformat(f"{on}T12:00:00").replace(tzinfo=UTC)
    with recorded_service(tmp_path, overrides=routes, start=start) as (service, routed, _):
        result = service.list_red_flags(ListRedFlagsArgs(cik=str(cik)))
    return result, list(routed.requested)


def kind_count(result: ListRedFlagsResult) -> tuple[int, int, bool]:
    (count,) = [c for c in result.flag_counts if c.kind == KIND]
    return count.in_window, count.before_window, count.looked_for


@pytest.mark.parametrize("failing", [False, True], ids=["served", "failing"])
@pytest.mark.parametrize("day", [0, 1, 2], ids=["day-before", "order-day", "tool-day"])
@pytest.mark.parametrize("stem", sorted(COMPANIES))
def test_each_day_is_its_hand_oracle(tmp_path: Path, stem: str, day: int, failing: bool) -> None:
    """Neither record holds any other filing a flag or a context entry is made from, or an annual
    report, a 6-K or a Form 25, so nothing else is flagged, counted or asked for."""
    company, search = COMPANIES[stem], recorded_search(stem)
    order_day = company.order["filed_date"]
    on = (company.before, str(order_day), DAY)[day]
    routes = {**reading_routes(), **lafayette_routes(), **({search: BUSY} if failing else {})}
    result, asked = flagged(tmp_path, company.cik, routes, on)
    shown = result.model_dump(mode="json")
    searched, read = day > 0, day > 0 and not failing
    assert shown["window"] == {"first_day": company.first_days[day], "last_day": on}
    flag = {
        "kind": KIND, "severity": "high", "on": order_day, "filing": company.order, "item": None,
        "period": None, "report": None, "detail": None, "auditor_letter": None, "quote": None,
        "file_numbers": [company.number],
    }  # fmt: skip
    assert shown["flags"] == ([flag] if read else [])
    assert (shown["history"], shown["history_omitted"]) == ([], 0)
    assert kind_count(result) == (int(read), 0, read or not searched)
    assert all(
        (c.in_window, c.before_window, c.looked_for) == (0, 0, True)
        for c in result.flag_counts
        if c.kind != KIND
    )
    lookup = {
        "file_number": company.number, "status": "read" if read else "unavailable",
        "staff_actions": [company.order], "order": company.order if read else None,
        "document": "filename1.pdf" if read else None, "error": None if read else "upstream_error",
    }  # fmt: skip
    assert shown["abandonment_lookups"] == ([lookup] if searched else [])
    # The record, then the one search when a staff action calls for it (a 503 is tried three times).
    times = (3 if failing else 1) if searched else 0
    assert search == search_url(company.cik, company.number)
    assert asked == [submissions_url(Cik.parse(company.cik)), *[search] * times]
    assert sum(c.in_window + c.before_window for c in result.context) == 0


@pytest.mark.parametrize("stem", sorted({**CIKS, **ROUTE_CIKS}))
def test_no_other_recorded_company_is_searched_for(tmp_path: Path, stem: str) -> None:
    """Luckin's record holds a staff action too, and both of its registrations took effect."""
    result, asked = flagged(tmp_path, {**CIKS, **ROUTE_CIKS}[stem], {}, "2026-10-31")
    assert (result.abandonment_lookups, kind_count(result)) == ((), (0, 0, True))
    assert not [url for url in asked if "declared+abandoned" in url]


def test_one_order_for_three_registrations_is_one_flag_and_a_fourth_is_not_looked_for(
    tmp_path: Path,
) -> None:
    """The order of 2020-06-01 is before the window. The count is above zero and may be short."""
    routes, searches = four_registrations()
    result, asked = flagged(tmp_path, LAFAYETTE, routes)
    assert [url for url in asked if url.startswith(SEARCH_HOST)] == searches
    assert result.flags == () and result.history_omitted == 0
    (flag,) = result.history
    assert (flag.kind, flag.filing.accession_no) == (KIND, HAND_ORDER)
    assert flag.file_numbers == ("333-2", "333-3", "333-4")
    assert kind_count(result) == (0, 1, False)
    done = [(lookup.file_number, lookup.status) for lookup in result.abandonment_lookups]
    assert done[:3] == [("333-4", "read"), ("333-3", "read"), ("333-2", "read")]
    assert done[3:] == [("333-1", "limit_reached")]


def test_the_findings_choose_the_entry_whose_header_is_read(tmp_path: Path) -> None:
    """The search comes before the IPO header, and the header is the same one classify_pathway
    reads: without the findings the abandoned registration is the entry and none is read."""
    routes = lucid_with_an_abandoned_registration()
    result, asked = flagged(tmp_path, LUCID, routes, "2026-10-31")
    (lookup,) = result.abandonment_lookups
    assert (lookup.file_number, lookup.status) == ("333-1", "read")
    assert result.ipo_header_lookup.status == "read"
    assert asked[1] == search_url(LUCID, "333-1") and len(asked) > 2


def test_an_order_the_history_does_not_cite_is_still_counted(tmp_path: Path) -> None:
    """Ten late-filing notices of 2021, after the order and before the window, fill the history."""
    late = [Added(f"0001234567-21-0000{n}", f"2021-01-{n}", "NT 10-Q") for n in range(10, 20)]
    routes, _ = four_registrations(*late)
    result, _ = flagged(tmp_path, LAFAYETTE, routes)
    assert {flag.kind for flag in result.history} == {"late_filing_notice"}
    assert (len(result.history), result.history_omitted) == (10, 1)
    assert kind_count(result) == (0, 1, False)


def test_a_staff_action_no_search_matches_is_never_a_flag(tmp_path: Path) -> None:
    """Two registrations and two staff actions, each search answered with the recorded page that
    matched nothing."""
    rows = [
        Added("0001234567-24-000001", "2024-03-01", "S-1", "333-1"),
        Added("0001234567-25-000001", "2025-03-01", "S-1", "333-2"),
        Added("9999999997-25-000001", "2025-06-01", STAFF),
        Added("9999999997-25-000002", "2025-07-01", STAFF),
    ]
    negative = search_routes("jingrui_wang_pu")[search_url(JINGRUI, "333-298785")]
    searches = [search_url(LAFAYETTE, number) for number in ("333-1", "333-2")]
    routes: dict[str, Route] = dict.fromkeys(searches, negative)
    record = edited_record("lafayette_energy", lambda _: False, rows)
    routes[submissions_url(Cik.parse(LAFAYETTE))] = record
    result, _ = flagged(tmp_path, LAFAYETTE, routes)
    assert (result.flags, result.history, kind_count(result)) == ((), (), (0, 0, True))
    assert [(k.status, k.order) for k in result.abandonment_lookups] == [("read", None)] * 2
    assert [len(k.staff_actions) for k in result.abandonment_lookups] == [2, 2]


def test_a_flag_view_names_registrations_exactly_for_its_kind(tmp_path: Path) -> None:
    result, _ = flagged(tmp_path, JINGRUI, reading_routes())
    (flag,) = result.flags
    fields = {name: getattr(flag, name) for name in FlagView.model_fields}
    FlagView.model_validate({**fields, "file_numbers": ("333-1", "333-2")})
    other = {**fields, "kind": "late_filing_notice", "severity": "medium"}
    FlagView.model_validate({**other, "file_numbers": ()})
    for unfit in ({**fields, "file_numbers": ()}, other):
        with pytest.raises(InputValidationError):
            FlagView.model_validate(unfit)


def test_the_result_s_flags_are_the_orders_its_searches_found(tmp_path: Path) -> None:
    routes, _ = four_registrations()
    result, _ = flagged(tmp_path, LAFAYETTE, routes)
    fields = {name: getattr(result, name) for name in ListRedFlagsResult.model_fields}
    ListRedFlagsResult.model_validate(fields)
    (flag,), lookups = result.history, result.abandonment_lookups
    stranger = flag.filing.model_copy(update={"accession_no": "9999999997-20-000002"})
    seen = [
        c.model_copy(update={"looked_for": True}) if c.kind == KIND else c
        for c in result.flag_counts
    ]
    none = [c.model_copy(update={"before_window": 0}) for c in result.flag_counts]
    for unfit in (
        {"history": (), "flag_counts": tuple(none)},  # an order found, and no flag
        {"history": (flag.model_copy(update={"file_numbers": flag.file_numbers[::-1]}),)},
        {"history": (flag.model_copy(update={"file_numbers": flag.file_numbers[:2]}),)},
        {"history": (flag.model_copy(update={"filing": stranger}),)},
        {"abandonment_lookups": lookups[3:]},  # a flag whose order no search found
        {"flag_counts": tuple(seen)},  # looked for, with a registration past the limit
    ):
        with pytest.raises(InputValidationError):
            ListRedFlagsResult.model_validate({**fields, **unfit})
