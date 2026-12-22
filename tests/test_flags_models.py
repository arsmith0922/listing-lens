"""The flags layer's models (D82): strict, frozen and closed; every kind with its fixed severity
and in its fixed order; and the validators that tie each flag, context entry, the deadline facts
and the whole result to their parts."""

from __future__ import annotations

from datetime import date
from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import Cik
from listinglens.flags.models import (
    CONTEXT_KINDS,
    FLAG_KINDS,
    ITEM_KINDS,
    SEVERITY,
    ContextEntry,
    ContextKind,
    Deadlines,
    Flag,
    FlagKind,
    RedFlags,
    Stop,
)
from tests.routes_support import HAND, cited

D = date.fromisoformat
NOTICE = cited(1, "8-K", "2025-03-03")
ORDER = cited(5, "SEC STAFF ACTION", "2025-03-04")
REPORT = cited(2, "10-K", "2025-03-01")
NONE = Deadlines(
    status="no_annual_report",
    side=None,
    fiscal_year_end=None,
    first_report=None,
    latest_report=None,
    cycle_changes=(),
    years_checked=0,
    next_deadline=None,
    stopped_by=None,
)


def test_every_kind_is_listed_once_in_its_fixed_order() -> None:
    assert get_args(FlagKind) == FLAG_KINDS
    assert get_args(ContextKind) == CONTEXT_KINDS
    assert set(SEVERITY) == set(FLAG_KINDS)
    assert [kind for kind in FLAG_KINDS if SEVERITY[kind] == "high"] == [
        "listing_notice",
        "non_reliance",
        "bankruptcy",
        "missed_annual_report",
        "exchange_struck_class",
        "exchange_deficiency_notice",
        "exchange_delisting_step",
        "going_concern_doubt",
        "registration_abandoned",
    ]
    assert [kind for kind in FLAG_KINDS if SEVERITY[kind] == "medium"] == [
        "late_filing_notice",
        "auditor_change",
        "reported_auditor_change",
        "obligation_triggered",
    ]
    assert (len(FLAG_KINDS), len(CONTEXT_KINDS)) == (13, 8)  # D96's kind is the last high one
    assert CONTEXT_KINDS[-1] == "going_concern_alleviated"
    assert {
        "listing_notice",
        "non_reliance",
        "bankruptcy",
        "auditor_change",
        "obligation_triggered",
    } == ITEM_KINDS


@pytest.mark.parametrize("model", [Flag, ContextEntry, Stop, Deadlines, RedFlags])
def test_the_models_are_strict_frozen_and_closed(model: type[BaseModel]) -> None:
    assert model.model_config.get("strict") is True
    assert model.model_config.get("frozen") is True
    assert model.model_config.get("extra") == "forbid"


def _flag(**changes: object) -> Flag:
    fields: dict[str, object] = {
        "kind": "non_reliance",
        "severity": "high",
        "on": NOTICE.filed_date,
        "filing": NOTICE,
        "item": "4.02",
        "period": None,
        "report": None,
    }
    return Flag.model_validate({**fields, **changes})


def test_a_flag_fits_its_kind() -> None:
    assert _flag().kind == "non_reliance"
    late = cited(3, "10-K", "2025-06-02")
    missed = _flag(
        kind="missed_annual_report",
        item=None,
        on=D("2025-04-29"),
        filing=REPORT,
        period=D("2024-12-31"),
        report=late,
    )
    assert missed.report == late
    for wrong in (
        {"severity": "medium"},
        {"item": None},
        {"kind": "late_filing_notice", "severity": "medium"},  # an item on a notice
        {"period": D("2024-12-31")},
        {"report": late},
        {"on": D("2025-03-04")},
    ):
        with pytest.raises((InputValidationError, ValidationError)):
            _flag(**wrong)
    with pytest.raises((InputValidationError, ValidationError)):
        _flag(kind="missed_annual_report", item=None, on=D("2025-04-29"), filing=REPORT)


def test_a_flag_names_registrations_exactly_when_an_order_abandoned_them() -> None:
    fields: dict[str, object] = {"kind": "registration_abandoned", "item": None}
    fields |= {"filing": ORDER, "on": ORDER.filed_date}
    for numbers in (("333-1",), ("333-1", "333-2")):
        assert _flag(**fields, file_numbers=numbers).file_numbers == numbers
    assert _flag().file_numbers == ()
    for wrong in (
        fields,
        {**fields, "file_numbers": ("333-1", "333-1")},
        {**fields, "file_numbers": ("333-1",), "severity": "medium"},
        {**fields, "file_numbers": ("333-1",), "item": "3.01"},
        {"file_numbers": ("333-1",)},  # an 8-K names none
    ):
        with pytest.raises((InputValidationError, ValidationError)):
            _flag(**wrong)


def test_a_context_entry_names_a_form_25_exactly_when_matched() -> None:
    form25 = cited(4, "25-NSE", "2025-03-05")
    ContextEntry(
        kind="listing_notice_matched", filing=NOTICE, matched=form25, matched_by="own_delisting"
    )
    ContextEntry(
        kind="exchange_notice_matched", filing=NOTICE, matched=form25, matched_by="own_delisting"
    )
    ContextEntry(kind="officer_change", filing=NOTICE, matched=None, matched_by=None)
    ContextEntry(kind="regained_compliance", filing=NOTICE, matched=None, matched_by=None)
    for kind, matched, by in (
        ("listing_notice_matched", None, None),
        ("listing_notice_matched", form25, None),
        ("exchange_notice_matched", None, None),
        ("exchange_notice_matched", None, "own_delisting"),
        ("officer_change", form25, "own_delisting"),
        ("regained_compliance", form25, "own_delisting"),
    ):
        with pytest.raises((InputValidationError, ValidationError)):
            ContextEntry.model_validate(
                {"kind": kind, "filing": NOTICE, "matched": matched, "matched_by": by}
            )


def test_the_deadline_facts_fit_their_status() -> None:
    computed = NONE.model_copy(
        update={
            "status": "computed",
            "side": "domestic_forms",
            "fiscal_year_end": "12-31",
            "first_report": REPORT,
            "latest_report": REPORT,
            "next_deadline": D("2026-04-29"),
        }
    )
    for wrong in (
        {**dict(computed), "next_deadline": None},
        {**dict(computed), "stopped_by": Stop(kind="form_15", filing=NOTICE)},
        {**dict(computed), "side": "no_deciding_filing"},
        {**dict(NONE), "years_checked": 1},
        {**dict(NONE), "first_report": REPORT},
        {**dict(computed), "years_checked": -1},
    ):
        with pytest.raises((InputValidationError, ValidationError)):
            Deadlines.model_validate(wrong)
    Deadlines.model_validate(dict(computed))


def _result(**changes: object) -> RedFlags:
    fields: dict[str, object] = {
        "cik": HAND,
        "cutoff": D("2026-11-25"),
        "first_day": D("2023-11-26"),
        "flags": (_flag(), _flag(on=D("2024-01-02"), filing=cited(5, "8-K", "2024-01-02"))),
        "context": (),
        "deadlines": NONE,
    }
    return RedFlags.model_validate({**fields, **changes})


def test_the_result_fits_its_cutoff_order_and_company() -> None:
    found = _result()
    assert found.counted(D("2023-11-26")) and not found.counted(D("2023-11-25"))
    later = _flag(on=D("2026-11-26"), filing=cited(6, "8-K", "2026-11-26"))
    for wrong in (
        {"first_day": D("2023-11-25")},
        {"flags": tuple(reversed(found.flags))},
        {"flags": (later,)},
        {"flags": (_flag(filing=cited(1, "8-K", "2025-03-03", cik=Cik.parse(7))),)},
    ):
        with pytest.raises((InputValidationError, ValidationError)):
            _result(**wrong)
