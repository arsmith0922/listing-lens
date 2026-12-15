"""The citations of the v2 kinds (D88), each rule written here by hand: every v2 fact cites the
submissions record only. A company fact cites its own field. The filer forms cite the list of
filings and the deciding filing's row. The route cites the list of filings and any filing rows,
and its question exactly what the route cites. A lookup cites the one filing it could not read. A
flag cites its own filing's row, the one its id is built from, and the late report's row when
there is one. The window and each search cite the list of filings, the deadlines that list and
the stopping filing's row when one stopped them. The auditor note cites the field or filing of
each fact it lists."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.core.errors import FactInvalid
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.values_v2 import AuditorNoteValue, DeadlinesValue, FilerFormsValue
from tests.memo_v2_sets import (
    ADDRESS,
    ANNUAL,
    CATEGORY,
    CIK,
    FORM25,
    HIGH,
    INCORPORATION,
    LATE,
    LIST,
    MISSED,
    NOTICE,
    OLDER,
    REGISTRATION,
    REPORT,
    changed,
    flag,
    load,
    row,
    sample,
)

FIELD = "a record citation names another field"
KINDS = "its citations are not of the kinds this kind of fact cites"
FILING = "a filing citation disagrees with the filing"
FLAG = "a flag's filing citations disagree with the flag"
COVERAGE = SecRecordCite(
    cik=CIK,
    record="companyfacts",
    field="concept_coverage",
    accession_no=None,
    form_type=None,
    filed_date=None,
    index_url=None,
)
STOP = row("0000000042-26-000008", "15-12G", date(2026, 7, 1))

REFUSED: list[tuple[str, str, tuple[SecRecordCite, ...], str]] = [
    ("incorporation_other_field", "issuer.incorporation", (ADDRESS,), FIELD),
    ("incorporation_and_list", "issuer.incorporation", (INCORPORATION, LIST), FIELD),
    ("incorporation_companyfacts", "issuer.incorporation", (COVERAGE,), KINDS),
    ("address_other_field", "issuer.business_address", (INCORPORATION,), FIELD),
    ("category_list", "issuer.filer_category.non-accelerated-filer", (LIST,), FIELD),
    ("forms_without_row", "issuer.filer_forms", (LIST,), FIELD),
    ("forms_without_list", "issuer.filer_forms", (ANNUAL,), FIELD),
    (
        "forms_row_of_another_form",
        "issuer.filer_forms",
        (row("0000000042-26-000001", "6-K", date(2026, 4, 30)), LIST),
        FILING,
    ),
    (
        "forms_row_of_another_day",
        "issuer.filer_forms",
        (row("0000000042-26-000001", "20-F", date(2026, 5, 1)), LIST),
        FILING,
    ),
    ("route_without_list", "route", (REGISTRATION,), FIELD),
    ("route_with_a_field", "route", (LIST, INCORPORATION), FIELD),
    ("lookup_list", "lookup.list_red_flags.form25.1", (LIST,), FIELD),
    ("lookup_two_rows", "lookup.list_red_flags.form25.1", (FORM25, NOTICE), FIELD),
    ("window_row", "flags.window", (ANNUAL,), FIELD),
    ("flag_another_filing", OLDER, (LATE, REPORT), FLAG),
    (
        "flag_its_accession_another_form",
        OLDER,
        (row("0000000042-21-000005", "20-F/A", date(2021, 4, 30)), REPORT),
        FLAG,
    ),
    ("flag_without_its_report", OLDER, (MISSED,), FIELD),
    (
        "flag_a_report_of_another_day",
        OLDER,
        (MISSED, row("0000000042-22-000006", "20-F", date(2022, 9, 2))),
        FLAG,
    ),
    ("flag_list", OLDER, (LIST, MISSED), FIELD),
    ("deadlines_a_row_with_no_stop", "flags.deadlines", (LIST, ANNUAL), FIELD),
    ("search_row", "search.notice", (NOTICE,), FIELD),
    ("note_without_its_forms", "flags.auditor_note", (ADDRESS, CATEGORY), FIELD),
    ("note_list", "flags.auditor_note", (ADDRESS, CATEGORY, ANNUAL, LIST), FIELD),
]


@pytest.mark.parametrize(
    ("fact_id", "cites", "message"), [c[1:] for c in REFUSED], ids=[c[0] for c in REFUSED]
)
def test_a_v2_fact_citing_what_its_kind_does_not_is_refused(
    fact_id: str, cites: tuple[SecRecordCite, ...], message: str
) -> None:
    with pytest.raises(FactInvalid, match=message):
        load(changed(fact_id, cites=cites))


def test_the_flags_cite_their_own_rows_and_the_late_reports() -> None:
    fact_set = load(sample())
    facts = {fact.id: fact for fact in fact_set.facts}
    table = fact_set.citations
    records = {key: cite for key, cite in table.items() if isinstance(cite, SecRecordCite)}
    rows = {
        fid: sorted(str(records[c].accession_no) for c in facts[fid].citations) for fid in facts
    }
    assert rows[HIGH] == ["0000000042-26-000003"]
    assert rows[OLDER] == ["0000000042-21-000005", "0000000042-22-000006"]
    assert REPORT.filed_date == date(2022, 9, 1)


def test_a_flag_with_no_late_report_cites_its_own_row_alone() -> None:
    on_time = flag(
        flag="missed_annual_report",
        window="before",
        on=date(2022, 5, 2),
        form_type="20-F",
        filed=date(2021, 4, 30),
        period=date(2021, 12, 31),
    )
    load(changed(OLDER, value=on_time, cites=(MISSED,)))
    with pytest.raises(FactInvalid, match=FIELD):
        load(changed(OLDER, value=on_time, cites=(MISSED, REPORT)))


def test_the_parts_a_value_leaves_out_change_what_it_cites() -> None:
    none = FilerFormsValue(
        files_as="no_deciding_filing", form_type=None, filed=None, as_of="cutoff"
    )
    load(changed("issuer.filer_forms", value=none, cites=(LIST,)))
    stopped = DeadlinesValue(
        status="computed", side="foreign_issuer_forms", years_checked=3, stopped_by="form_15"
    )
    load(changed("flags.deadlines", value=stopped, cites=(LIST, STOP)))
    with pytest.raises(FactInvalid, match=FIELD):
        load(changed("flags.deadlines", value=stopped, cites=(LIST,)))
    address_only = AuditorNoteValue(
        covers=1, business_address="F4", filer_category=None, filer_forms=None
    )
    load(changed("flags.auditor_note", value=address_only, cites=(ADDRESS,)))


def test_the_route_may_cite_the_list_alone_and_its_question_cites_what_it_cites() -> None:
    rows = changed("route", cites=(LIST,))
    with pytest.raises(FactInvalid, match="not the union of those it rests on"):
        load(rows)
    rows["route.question"] = changed("route.question", cites=(LIST,))["route.question"]
    load(rows)


def test_the_route_question_rests_on_the_route_alone() -> None:
    with pytest.raises(FactInvalid, match="rests on the route alone"):
        load(changed("route.question", rests_on=("issuer.filer_forms",), cites=(ANNUAL, LIST)))
