"""The counts of a v2 set's red flags (D88): the window's counts rest on the flag facts of the
window, all of them, of one severity or of one kind, and cite what those flags cite. The tool's own
numbers (the flags before the window, those it omitted, the context entries) rest on nothing and
cite the list of filings, as every zero count does. Ruling 12's three checks hold the counts to
each other and to the flags listed: flags.before.all is the older flags listed plus those omitted
(here 2 = 1 + 1), flags.window.all is the high plus the medium flags (2 = 1 + 1) and the sum of its
kind counts (2 = 1 + 1), and each flag's window mark agrees with the window's two days."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.core.errors import FactInvalid
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.values_v2 import LookupValue
from tests.memo_v2_sets import (
    HIGH,
    LATE,
    LIST,
    MEDIUM,
    MISSED,
    NOTICE,
    OLDER,
    REPORT,
    Row,
    changed,
    count,
    flag,
    load,
    row,
    sample,
)

POPULATION = "a count that counts nothing must cite its population"
KIND = "flags.window.kind."


def quiet() -> dict[str, Row]:
    """The sample with no flag in the window: its window counts are zeros citing the list."""
    rows = sample()
    for fact_id in (HIGH, MEDIUM, f"count.{KIND}exchange_deficiency_notice"):
        del rows[fact_id]
    del rows[f"count.{KIND}late_filing_notice"]
    for name in ("flags.window.all", "flags.window.high", "flags.window.medium"):
        rows[f"count.{name}"] = Row(
            "primary" if name.endswith("all") else "context", count(name, 0), (LIST,)
        )
    return rows


def test_a_set_with_no_flag_in_the_window_counts_zeros_that_cite_the_list() -> None:
    fact_set = load(quiet(), {})
    counts = {f.id: f for f in fact_set.facts if f.kind == "count"}
    window_all = counts["count.flags.window.all"]
    assert (window_all.lead, window_all.rests_on) == ("primary", ())
    assert [fact_set.citations[c] for c in window_all.citations] == [LIST]


def test_a_zero_count_citing_anything_but_the_list_is_refused() -> None:
    rows = quiet()
    rows["count.flags.window.high"] = Row("context", count("flags.window.high", 0), (NOTICE,))
    with pytest.raises(FactInvalid, match=POPULATION):
        load(rows, {})


@pytest.mark.parametrize(
    ("fact_id", "cites"),
    [
        ("count.flags.before.all", (MISSED, REPORT)),
        ("count.flags.before.medium", (NOTICE,)),
        ("count.flags.before.omitted", (LIST, LATE)),
        ("count.context.window.officer_change", (NOTICE,)),
    ],
)
def test_a_count_of_the_tools_own_numbers_cites_the_list_alone(
    fact_id: str, cites: tuple[SecRecordCite, ...]
) -> None:
    with pytest.raises(FactInvalid, match=POPULATION):
        load(changed(fact_id, cites=cites))


def test_the_tools_own_numbers_rest_on_no_flag() -> None:
    with pytest.raises(FactInvalid, match="this count counts no facts"):
        load(changed("count.flags.before.all", rests_on=(OLDER,), cites=(MISSED, REPORT)))


@pytest.mark.parametrize(
    ("fact_id", "rests_on", "cites"),
    [
        ("count.flags.window.high", (MEDIUM,), (LATE,)),
        ("count.flags.window.all", (HIGH, OLDER), (MISSED, NOTICE, REPORT)),
        (f"count.{KIND}exchange_deficiency_notice", (MEDIUM,), (LATE,)),
    ],
)
def test_a_window_count_resting_on_a_flag_outside_it_is_refused(
    fact_id: str, rests_on: tuple[str, ...], cites: tuple[SecRecordCite, ...]
) -> None:
    with pytest.raises(FactInvalid, match="a count rests on a fact outside its population"):
        load(changed(fact_id, rests_on=rests_on, cites=cites))


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("flags.window.low", "a flag count that counts nothing defined"),
        ("flags.before.low", "a count the flags tool does not give"),
        ("flags.other", "a count the flags tool does not give"),
        ("context.window.press_release", "a count the flags tool does not give"),
    ],
)
def test_a_count_of_flags_that_names_nothing_defined_is_refused(name: str, message: str) -> None:
    rows = sample()
    rows[f"count.{name}"] = Row("context", count(name, 0), (LIST,))
    with pytest.raises(FactInvalid, match=message):
        load(rows)


def test_the_older_flags_are_those_listed_and_those_omitted() -> None:
    message = "the older flags are not those listed and those omitted"
    with pytest.raises(FactInvalid, match=message):
        load(changed("count.flags.before.all", value=count("flags.before.all", 3)))
    with pytest.raises(FactInvalid, match=message):
        load(changed("count.flags.before.omitted", value=count("flags.before.omitted", 0)))


def test_the_window_flags_are_the_high_and_the_medium_ones() -> None:
    rows = sample()
    rows["count.flags.window.high"] = Row("context", count("flags.window.high", 0), (LIST,))
    with pytest.raises(FactInvalid, match="the window's flags are not high and medium"):
        load(rows)


def test_the_window_flags_are_the_sum_of_the_kind_counts() -> None:
    rows = sample()
    del rows[f"count.{KIND}late_filing_notice"]
    with pytest.raises(FactInvalid, match="the window's flags are not its kind counts"):
        load(rows)


def test_a_flag_window_needs_its_counts_and_a_flag_needs_its_window() -> None:
    rows = sample()
    del rows["count.flags.before.omitted"]
    with pytest.raises(FactInvalid, match="a flag window without its flag counts"):
        load(rows)
    rows = sample()
    del rows["flags.window"]
    with pytest.raises(FactInvalid, match="a flag in a set with no flag window"):
        load(rows)


def older_flag(on: date, window: str, lead: str) -> dict[str, Row]:
    """The sample with its older flag moved to another date, under the id that date gives."""
    rows = sample()
    old = rows.pop(OLDER)
    value = flag(
        flag="missed_annual_report",
        window=window,
        on=on,
        form_type="20-F",
        filed=date(2021, 4, 30),
        period=date(2021, 12, 31),
        report_filed=date(2022, 9, 1),
    )
    rows[f"flag.missed_annual_report.{on}.0000000042-21-000005"] = Row(lead, value, old.cites)
    return rows


@pytest.mark.parametrize(
    ("on", "window", "lead"),
    [
        (date(2024, 1, 2), "before", "secondary"),
        (date(2023, 10, 31), "in", "primary"),
        (date(2026, 11, 1), "in", "primary"),
    ],
)
def test_a_flag_whose_window_mark_disagrees_with_the_window_is_refused(
    on: date, window: str, lead: str
) -> None:
    with pytest.raises(FactInvalid, match="a flag's window mark disagrees with the window"):
        load(older_flag(on, window, lead))


def test_a_flag_on_either_end_of_the_window_is_in_it() -> None:
    for on in (date(2023, 11, 1), date(2026, 10, 31)):
        rows = older_flag(on, "in", "primary")
        rows["count.flags.before.omitted"] = Row(
            "context", count("flags.before.omitted", 2), (LIST,)
        )
        load(rows)
    load(older_flag(date(2023, 10, 31), "before", "secondary"))


@pytest.mark.parametrize(
    "fact_id",
    [
        "lookup.list_red_flags.form25",
        "lookup.list_red_flags.form25.01",
        "lookup.list_red_flags.x.1",
    ],
)
def test_a_lookup_whose_id_is_not_built_from_its_value_is_refused(fact_id: str) -> None:
    rows = sample()
    rows[fact_id] = rows.pop("lookup.list_red_flags.form25.1")
    with pytest.raises(FactInvalid):
        load(rows)
    failed = LookupValue(tool="classify_pathway", lookup="ipo_header", error="malformed_payload")
    rows = sample()
    rows["lookup.classify_pathway.ipo_header"] = Row(
        "primary", failed, (row("0000000042-22-000009", "F-1", date(2022, 6, 1)),)
    )
    load(rows)
